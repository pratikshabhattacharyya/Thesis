"""
run_preprocessing.py
Batch preprocessing script for all collected data
"""

import os
import glob
import pandas as pd
from datetime import datetime
import logging
import sys

# Add preprocessing directory to path
sys.path.insert(0, 'preprocessing')
from data_preprocessor import DataPreprocessor

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_csv_files(data_dir, source_type):
    """Load all CSV files for a given source type"""
    pattern = f"{data_dir}/{source_type}/*.csv"
    files = glob.glob(pattern)
    
    if not files:
        logger.warning(f"No files found for {source_type}")
        return None
    
    logger.info(f"Found {len(files)} files for {source_type}")
    
    # Load and combine all files
    dfs = []
    for file in files:
        try:
            df = pd.read_csv(file)
            dfs.append(df)
        except Exception as e:
            logger.error(f"Error loading {file}: {str(e)}")
    
    if not dfs:
        return None
    
    combined = pd.concat(dfs, ignore_index=True)
    logger.info(f"Loaded {len(combined)} total records for {source_type}")
    
    return combined

def main():
    """Main preprocessing execution"""
    print("\n" + "="*70)
    print("DATA PREPROCESSING PIPELINE - STEP 2")
    print("="*70 + "\n")
    
    # Configuration
    data_dir = "data"
    output_dir = "data/processed"
    os.makedirs(output_dir, exist_ok=True)
    
    # Initialize preprocessor
    preprocessor = DataPreprocessor()
    
    # Sources to process
    sources = {
        'alpha_vantage': 'news',
        'news': 'news',
        'reddit': 'social',
        'stocktwits': 'social',
        'twitter': 'social',
        'fred': 'economic',
        'government': 'economic'
    }
    
    results = {}
    
    # Process each source
    for source_name, source_type in sources.items():
        print(f"\n{'='*70}")
        print(f"Processing {source_name.upper()} data")
        print(f"{'='*70}")
        
        # Load data
        df = load_csv_files(data_dir, source_name)
        
        if df is None or df.empty:
            logger.warning(f"No data to process for {source_name}")
            continue
        
        logger.info(f"Raw data: {len(df)} records")
        
        # Preprocess
        try:
            processed_df = preprocessor.preprocess_dataframe(df, source_type=source_type)
            
            if processed_df.empty:
                logger.warning(f"No data remaining after preprocessing {source_name}")
                continue
            
            # Save processed data
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = f"{output_dir}/{source_name}_processed_{timestamp}.csv"
            processed_df.to_csv(output_file, index=False)
            
            results[source_name] = {
                'raw_count': len(df),
                'processed_count': len(processed_df),
                'removed': len(df) - len(processed_df),
                'output_file': output_file
            }
            
            logger.info(f"Saved {len(processed_df)} processed records to {output_file}")
            
            # Display sample statistics
            if 'confidence_score' in processed_df.columns:
                avg_confidence = processed_df['confidence_score'].mean()
                logger.info(f"Average confidence score: {avg_confidence:.2f}")
            
            if 'market_session' in processed_df.columns:
                session_counts = processed_df['market_session'].value_counts()
                logger.info(f"Market session distribution:\n{session_counts}")
            
        except Exception as e:
            logger.error(f"Error processing {source_name}: {str(e)}")
            import traceback
            traceback.print_exc()
    
    # Summary
    print("\n" + "="*70)
    print("PREPROCESSING SUMMARY")
    print("="*70)
    
    total_raw = sum(r['raw_count'] for r in results.values())
    total_processed = sum(r['processed_count'] for r in results.values())
    total_removed = sum(r['removed'] for r in results.values())
    
    print(f"\nTotal records processed:")
    print(f"  Raw: {total_raw:,}")
    print(f"  Processed: {total_processed:,}")
    print(f"  Removed (spam/invalid): {total_removed:,}")
    print(f"  Retention rate: {total_processed/total_raw*100:.1f}%")
    
    print(f"\nDetailed results by source:")
    for source, stats in results.items():
        retention = stats['processed_count'] / stats['raw_count'] * 100
        print(f"\n  {source.upper()}:")
        print(f"    Raw: {stats['raw_count']:,}")
        print(f"    Processed: {stats['processed_count']:,}")
        print(f"    Removed: {stats['removed']:,}")
        print(f"    Retention: {retention:.1f}%")
        print(f"    File: {stats['output_file']}")
    
    print(f"\n\nProcessed data saved to: {output_dir}/")
    print("\nNext steps:")
    print("  Step 3: Sentiment Analysis Engine")
    print("  Step 4: User Preference System")
    print("  Step 5: Model Integration")
    
    print("\n" + "="*70 + "\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nPreprocessing interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)