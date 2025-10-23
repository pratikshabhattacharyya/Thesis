"""
run_sentiment_analysis.py
Batch processing script for sentiment analysis on preprocessed data
FIXED: Handles date column inconsistencies and folder structure
"""

import os
import glob
import pandas as pd
from datetime import datetime
import logging
import sys
from pathlib import Path

# Determine the correct path - sentiment is at ROOT level, not in pipeline
current_dir = Path(__file__).parent.absolute()
root_dir = current_dir.parent  # Go up from pipeline to Thesis Code

# Sentiment folder is at root level: Thesis Code/sentiment
sentiment_dir = root_dir / 'sentiment'

# Add sentiment directory to path
sys.path.insert(0, str(sentiment_dir))
sys.path.insert(0, str(root_dir))

# Debug: Check if sentiment_analyzer.py exists
sentiment_analyzer_path = sentiment_dir / 'sentiment_analyzer.py'
print(f"Looking for sentiment modules at: {sentiment_dir}")
print(f"sentiment_analyzer.py exists: {sentiment_analyzer_path.exists()}")

if not sentiment_analyzer_path.exists():
    print(f"✗ sentiment_analyzer.py NOT FOUND at {sentiment_analyzer_path}")
    print(f"\nSearching for sentiment directory...")
    
    # Try alternative locations
    alt_locations = [
        root_dir / 'sentiment',
        current_dir / 'sentiment',
        Path.cwd() / 'sentiment',
        Path.cwd().parent / 'sentiment'
    ]
    
    found = False
    for loc in alt_locations:
        test_path = loc / 'sentiment_analyzer.py'
        print(f"  Checking: {loc} ... {'✓ FOUND' if test_path.exists() else '✗'}")
        if test_path.exists():
            sentiment_dir = loc
            sys.path.insert(0, str(sentiment_dir))
            found = True
            break
    
    if not found:
        print(f"\n✗ Cannot find sentiment modules!")
        print(f"\nExpected location: {root_dir / 'sentiment' / 'sentiment_analyzer.py'}")
        print(f"Current working directory: {Path.cwd()}")
        sys.exit(1)

# Try importing
try:
    import sentiment_analyzer
    import sentiment_tester
    SentimentAnalyzer = sentiment_analyzer.SentimentAnalyzer
    SentimentTester = sentiment_tester.SentimentTester
    print("✓ Successfully imported sentiment modules\n")
except ImportError as e:
    print(f"✗ Failed to import sentiment modules: {e}")
    print(f"\nSentiment directory: {sentiment_dir}")
    print(f"Files in sentiment directory:")
    if sentiment_dir.exists():
        for item in sentiment_dir.iterdir():
            print(f"  - {item.name}")
    sys.exit(1)# Running from pipeline directory
    sentiment_path = current_dir / 'sentiment'
else:
    # Running from root directory
    sentiment_path = current_dir / 'pipeline' / 'sentiment'

# Add sentiment directory to path
sys.path.insert(0, str(sentiment_path.parent))
sys.path.insert(0, str(sentiment_path))

try:
    from sentiment.sentiment_analyzer import SentimentAnalyzer
    from sentiment.sentiment_tester import SentimentTester
except ImportError:
    try:
        from sentiment_analyzer import SentimentAnalyzer
        from sentiment_tester import SentimentTester
    except ImportError:
        print("ERROR: Cannot import sentiment modules")
        print(f"Current directory: {os.getcwd()}")
        print(f"Sentiment path: {sentiment_path}")
        print(f"Python path: {sys.path}")
        sys.exit(1)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def detect_date_column(df):
    """
    Detect which date column is present in the dataframe
    
    Returns:
        str or None: Name of the date column
    """
    date_columns = ['created_at', 'date', 'published_at', 'timestamp', 'datetime']
    
    for col in date_columns:
        if col in df.columns:
            return col
    
    return None


def get_data_paths():
    """
    Determine correct data paths based on folder structure
    Data is at ROOT level: Thesis Code/data/, not pipeline/data/
    
    Returns:
        tuple: (processed_dir, output_dir)
    """
    current_dir = Path(__file__).parent.absolute()
    root_dir = current_dir.parent  # Go up from pipeline to Thesis Code
    
    # Data is at root level: Thesis Code/data/
    processed_dir = root_dir / 'data' / 'processed'
    output_dir = root_dir / 'data' / 'sentiment'
    
    return str(processed_dir), str(output_dir)


def main():
    """Main execution"""
    print("\n" + "="*70)
    print("SENTIMENT ANALYSIS PIPELINE - STEP 3")
    print("="*70 + "\n")
    
    # Configuration - use dynamic path detection
    processed_dir, output_dir = get_data_paths()
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Working directory: {os.getcwd()}")
    print(f"Processed data directory: {processed_dir}")
    print(f"Output directory: {output_dir}")
    print()
    
    # Check if preprocessed data exists
    if not os.path.exists(processed_dir):
        print(f"Error: {processed_dir} not found")
        print("Please run preprocessing first: python run_preprocessing.py")
        print("\nSearching for alternative data locations...")
        
        # Try alternative paths
        alt_paths = [
            "data/processed",
            "pipeline/data/processed",
            "../data/processed"
        ]
        
        found = False
        for alt_path in alt_paths:
            if os.path.exists(alt_path):
                processed_dir = alt_path
                print(f"Found data at: {alt_path}")
                found = True
                break
        
        if not found:
            print("No preprocessed data found in any location!")
            return
    
    # Initialize sentiment analyzer
    print("Initializing Sentiment Analyzer...")
    print("This may take a few minutes on first run (downloading FinBERT model)")
    print()
    
    try:
        analyzer = SentimentAnalyzer(
            use_finbert=True,
            use_vader=True,
            use_textblob=True
        )
    except Exception as e:
        logger.error(f"Failed to initialize analyzer: {str(e)}")
        print("\nTrying with fallback configuration (VADER + TextBlob only)...")
        analyzer = SentimentAnalyzer(
            use_finbert=False,
            use_vader=True,
            use_textblob=True
        )
    
    print("\nAvailable models:")
    print(f"  FinBERT: {analyzer.models.get('finbert', False)}")
    print(f"  VADER: {analyzer.models.get('vader', False)}")
    print(f"  TextBlob: {analyzer.models.get('textblob', False)}")
    
    # Run model comparison/testing
    print("\n" + "="*70)
    print("MODEL TESTING AND COMPARISON")
    print("="*70)
    
    tester = SentimentTester(analyzer)
    comparison_df = tester.compare_all_models()
    
    # Save comparison results
    comparison_file = f"{output_dir}/model_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    comparison_df.to_csv(comparison_file, index=False)
    print(f"\nComparison results saved to: {comparison_file}")
    
    # Process each preprocessed file
    print("\n" + "="*70)
    print("PROCESSING PREPROCESSED DATA")
    print("="*70)
    
    processed_files = glob.glob(f"{processed_dir}/*_processed_*.csv")
    
    if not processed_files:
        print(f"No preprocessed files found in {processed_dir}")
        print(f"\nLooking for pattern: {processed_dir}/*_processed_*.csv")
        print(f"Files in directory:")
        if os.path.exists(processed_dir):
            for f in os.listdir(processed_dir):
                print(f"  - {f}")
        return
    
    results_summary = {}
    
    for file_path in processed_files:
        filename = os.path.basename(file_path)
        source_name = filename.split('_processed_')[0]
        
        print(f"\n{'='*70}")
        print(f"Processing: {source_name.upper()}")
        print(f"{'='*70}")
        
        try:
            # Load data
            df = pd.read_csv(file_path)
            logger.info(f"Loaded {len(df)} records from {filename}")
            
            # Determine text column
            text_cols = ['text', 'title', 'body', 'description', 'text_normalized', 'content']
            text_column = None
            for col in text_cols:
                if col in df.columns:
                    text_column = col
                    break
            
            if text_column is None:
                logger.warning(f"No text column found in {filename}")
                logger.info(f"Available columns: {df.columns.tolist()}")
                continue
            
            # Analyze sentiment
            logger.info(f"Analyzing sentiment for {len(df)} records using column '{text_column}'")
            df_with_sentiment = analyzer.analyze_dataframe(df, text_column=text_column)
            
            # Aggregate daily sentiment by ticker
            if 'mentioned_tickers' in df_with_sentiment.columns:
                # Detect the date column
                date_column = detect_date_column(df_with_sentiment)
                
                if date_column is None:
                    logger.warning(f"No date column found in {filename}, skipping aggregation")
                else:
                    logger.info(f"Using date column: '{date_column}' for aggregation")
                    
                    try:
                        aggregated = analyzer.aggregate_daily_sentiment(
                            df_with_sentiment,
                            date_column=date_column,
                            ticker_column='mentioned_tickers'
                        )
                        
                        if not aggregated.empty:
                            # Save aggregated data
                            agg_file = f"{output_dir}/{source_name}_daily_sentiment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                            aggregated.to_csv(agg_file, index=False)
                            logger.info(f"Saved aggregated sentiment to {agg_file}")
                            
                            # Print summary
                            print(f"\nDaily Sentiment Summary:")
                            print(f"  Ticker-Date combinations: {len(aggregated)}")
                            print(f"  Unique tickers: {aggregated['ticker'].nunique()}")
                            print(f"  Date range: {aggregated['date'].min()} to {aggregated['date'].max()}")
                            print(f"  Sentiment distribution:")
                            print(f"    Bullish: {sum(aggregated['sentiment_label'] == 'bullish')}")
                            print(f"    Neutral: {sum(aggregated['sentiment_label'] == 'neutral')}")
                            print(f"    Bearish: {sum(aggregated['sentiment_label'] == 'bearish')}")
                            print(f"    Low volume days: {sum(aggregated['low_volume'])}")
                    except Exception as agg_error:
                        logger.error(f"Error aggregating sentiment: {str(agg_error)}")
                        logger.info("Continuing without aggregation...")
            
            # Save full results with sentiment
            output_file = f"{output_dir}/{source_name}_with_sentiment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            
            # Drop the full sentiment dict column (not CSV-friendly)
            if 'sentiment_full' in df_with_sentiment.columns:
                df_with_sentiment = df_with_sentiment.drop('sentiment_full', axis=1)
            
            df_with_sentiment.to_csv(output_file, index=False)
            logger.info(f"Saved sentiment analysis to {output_file}")
            
            # Store results
            results_summary[source_name] = {
                'records': len(df_with_sentiment),
                'sentiment_distribution': {
                    'bullish': sum(df_with_sentiment['sentiment_label'] == 'bullish'),
                    'neutral': sum(df_with_sentiment['sentiment_label'] == 'neutral'),
                    'bearish': sum(df_with_sentiment['sentiment_label'] == 'bearish')
                },
                'avg_sentiment': df_with_sentiment['sentiment_compound'].mean(),
                'output_file': output_file
            }
            
        except Exception as e:
            logger.error(f"Error processing {filename}: {str(e)}")
            import traceback
            traceback.print_exc()
            continue
    
    # Final Summary
    print("\n" + "="*70)
    print("SENTIMENT ANALYSIS SUMMARY")
    print("="*70)
    
    if not results_summary:
        print("\n⚠️  No files were successfully processed!")
        print("\nPossible issues:")
        print("  1. No text columns found in preprocessed files")
        print("  2. All files failed to process")
        print("  3. Check logs above for specific errors")
        return
    
    total_records = sum(r['records'] for r in results_summary.values())
    total_bullish = sum(r['sentiment_distribution']['bullish'] for r in results_summary.values())
    total_neutral = sum(r['sentiment_distribution']['neutral'] for r in results_summary.values())
    total_bearish = sum(r['sentiment_distribution']['bearish'] for r in results_summary.values())
    
    print(f"\nTotal records analyzed: {total_records:,}")
    print(f"\nOverall sentiment distribution:")
    print(f"  Bullish: {total_bullish:,} ({total_bullish/total_records*100:.1f}%)")
    print(f"  Neutral: {total_neutral:,} ({total_neutral/total_records*100:.1f}%)")
    print(f"  Bearish: {total_bearish:,} ({total_bearish/total_records*100:.1f}%)")
    
    print(f"\nDetailed results by source:")
    for source, stats in results_summary.items():
        print(f"\n  {source.upper()}:")
        print(f"    Records: {stats['records']:,}")
        print(f"    Avg Sentiment: {stats['avg_sentiment']:.3f}")
        print(f"    Distribution:")
        for sentiment, count in stats['sentiment_distribution'].items():
            pct = count / stats['records'] * 100
            print(f"      {sentiment.capitalize()}: {count} ({pct:.1f}%)")
    
    print(f"\n\nSentiment analysis results saved to: {output_dir}/")
    print("\nNext steps:")
    print("  1. Review sentiment results in the dashboard")
    print("  2. Generate trading recommendations")
    print("  3. Review and confirm positions")
    
    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSentiment analysis interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)