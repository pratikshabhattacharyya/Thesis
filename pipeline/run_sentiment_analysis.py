"""
Processing script for sentiment analysis on preprocessed data
"""

import os
import glob
import sys
import logging
from datetime import datetime
from pathlib import Path
import pandas as pd

# Set paths and models

CURRENT_DIR = Path(__file__).parent.resolve()
ROOT_DIR = CURRENT_DIR.parent 
SENTIMENT_DIR_CANDIDATES = [
    ROOT_DIR / "sentiment",
    CURRENT_DIR / "sentiment",
    Path.cwd() / "sentiment",
    Path.cwd().parent / "sentiment",
]

def import_sentiment_modules():
    for cand in SENTIMENT_DIR_CANDIDATES:
        target = cand / "sentiment_analyzer.py"
        if target.exists():
            sys.path.insert(0, str(cand))
            sys.path.insert(0, str(ROOT_DIR))
            try:
                import sentiment_analyzer
                import sentiment_tester
                print(f"Using sentiment modules from: {cand}\n")
                return sentiment_analyzer.SentimentAnalyzer, sentiment_tester.SentimentTester
            except Exception as e:
                print(f"Failed to import from {cand}: {e}")
    try:
        import sentiment_analyzer 
        import sentiment_tester   
        print("Using sentiment modules found on sys.path\n")
        return sentiment_analyzer.SentimentAnalyzer, sentiment_tester.SentimentTester
    except Exception as e:
        print("Cannot find/import sentiment modules.")
        print(f"Looked in: {SENTIMENT_DIR_CANDIDATES}")
        print(f"Working directory: {Path.cwd()}")
        print(f"Python path size: {len(sys.path)}")
        raise e

SentimentAnalyzer, SentimentTester = import_sentiment_modules()

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Helpers
def detect_date_column(df: pd.DataFrame):
    for col in ("created_at", "date", "published_at", "timestamp", "datetime"):
        if col in df.columns:
            return col
    return None

def get_data_paths():
    default_processed = ROOT_DIR / "data" / "processed"
    default_output = ROOT_DIR / "data" / "sentiment"

    processed_dir = Path(os.getenv("SA_PROCESSED_DIR", str(default_processed)))
    output_dir = Path(os.getenv("SA_OUTPUT_DIR", str(default_output)))

    os.environ.setdefault("SA_INPUT_GLOB", "*_processed_*.csv")

    return processed_dir, output_dir

def collect_input_files(processed_dir: Path):
    patterns = [
        os.getenv("SA_INPUT_GLOB", "*_processed_*.csv"),
        "*_processed_*.csv",  # default
        "*.csv",             
    ]
    seen = set()
    files = []

    for pat in patterns:
        for f in glob.glob(str(processed_dir / "**" / pat), recursive=True):
            if f not in seen:
                files.append(f)
                seen.add(f)

    if not files:
        alt = CURRENT_DIR / "data"
        for pat in patterns:
            for f in glob.glob(str(alt / "**" / pat), recursive=True):
                if f not in seen:
                    files.append(f)
                    seen.add(f)

    return files


def main():
    print("\n" + "=" * 70)
    print("SENTIMENT ANALYSIS PIPELINE - STEP 3")
    print("=" * 70 + "\n")

    processed_dir, output_dir = get_data_paths()
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Working directory: {os.getcwd()}")
    print(f"Processed data directory: {processed_dir}")
    print(f"Output directory: {output_dir}\n")

    # Initialize
    print("Initializing Sentiment Analyzer")
    try:
        analyzer = SentimentAnalyzer(use_finbert=True, use_vader=True, use_textblob=True)
    except Exception as e:
        logger.error(f"Failed to initialize analyzer with FinBERT: {e}")
        print("\nTrying fallback (VADER + TextBlob only)...")
        analyzer = SentimentAnalyzer(use_finbert=False, use_vader=True, use_textblob=True)

    print("\nAvailable models:")
    print(f"  FinBERT: {analyzer.models.get('finbert', False)}")
    print(f"  VADER: {analyzer.models.get('vader', False)}")
    print(f"  TextBlob: {analyzer.models.get('textblob', False)}")

    # Model comparison
    print("\n" + "=" * 70)
    print("MODEL TESTING AND COMPARISON")
    print("=" * 70)

    tester = SentimentTester(analyzer)
    comparison_df = tester.compare_all_models()
    comparison_file = output_dir / f"model_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    comparison_df.to_csv(comparison_file, index=False)
    print(f"\nComparison results saved to: {comparison_file}")

    # Process preprocessed data
    print("\n" + "=" * 70)
    print("PROCESSING PREPROCESSED DATA")
    print("=" * 70)

    files = collect_input_files(processed_dir)
    if not files:
        print(f"No preprocessed files found in {processed_dir}")
        print(f"\nLooking for pattern(s) under {processed_dir}:")
        print(f"  - {os.getenv('SA_INPUT_GLOB', '*_processed_*.csv')}")
        print("Also tried fallbacks and pipeline/data/*")
        return

    results_summary = {}

    for file_path in files:
        filename = os.path.basename(file_path)
        source_name = filename.split("_processed_")[0] if "_processed_" in filename else Path(filename).stem

        print("\n" + "=" * 70)
        print(f"Processing: {source_name.upper()}")
        print("=" * 70)

        try:
            df = pd.read_csv(file_path)
            logger.info(f"Loaded {len(df)} records from {filename}")

            text_cols = ["text", "title", "body", "description", "text_normalized", "content"]
            text_column = next((c for c in text_cols if c in df.columns), None)
            if text_column is None:
                logger.warning(f"No text column found in {filename}. Available: {df.columns.tolist()}")
                continue

            # Analyze
            logger.info(f"Analyzing sentiment for {len(df)} rows using '{text_column}'")
            df_with_sentiment = analyzer.analyze_dataframe(df, text_column=text_column)

            if "mentioned_tickers" in df_with_sentiment.columns:
                date_col = detect_date_column(df_with_sentiment)
                if date_col:
                    logger.info(f"Aggregating daily sentiment using date '{date_col}' and ticker 'mentioned_tickers'")
                    try:
                        aggregated = analyzer.aggregate_daily_sentiment(
                            df_with_sentiment,
                            date_column=date_col,
                            ticker_column="mentioned_tickers"
                        )
                        if not aggregated.empty:
                            agg_file = output_dir / f"{source_name}_daily_sentiment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                            aggregated.to_csv(agg_file, index=False)
                            logger.info(f"Saved aggregated sentiment to {agg_file}")

                            # small summary
                            print("\nDaily Sentiment Summary:")
                            print(f"  Ticker-Date rows: {len(aggregated)}")
                            print(f"  Unique tickers: {aggregated['ticker'].nunique()}")
                            if "date" in aggregated.columns:
                                print(f"  Date range: {aggregated['date'].min()} to {aggregated['date'].max()}")
                            if "sentiment_label" in aggregated.columns:
                                print(f"  Bullish: {(aggregated['sentiment_label']=='bullish').sum()}")
                                print(f"  Neutral: {(aggregated['sentiment_label']=='neutral').sum()}")
                                print(f"  Bearish: {(aggregated['sentiment_label']=='bearish').sum()}")
                    except Exception as agg_err:
                        logger.error(f"Aggregation error for {filename}: {agg_err}")

            if "sentiment_full" in df_with_sentiment.columns:
                df_with_sentiment = df_with_sentiment.drop(columns=["sentiment_full"])
            out_file = output_dir / f"{source_name}_with_sentiment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df_with_sentiment.to_csv(out_file, index=False)
            logger.info(f"Saved sentiment analysis to {out_file}")

            results_summary[source_name] = {
                "records": len(df_with_sentiment),
                "sentiment_distribution": {
                    "bullish": (df_with_sentiment.get("sentiment_label") == "bullish").sum() if "sentiment_label" in df_with_sentiment else 0,
                    "neutral": (df_with_sentiment.get("sentiment_label") == "neutral").sum() if "sentiment_label" in df_with_sentiment else 0,
                    "bearish": (df_with_sentiment.get("sentiment_label") == "bearish").sum() if "sentiment_label" in df_with_sentiment else 0,
                },
                "avg_sentiment": df_with_sentiment.get("sentiment_compound", pd.Series(dtype=float)).mean(),
                "output_file": str(out_file),
            }

        except Exception as e:
            logger.error(f"Error processing {filename}: {e}", exc_info=True)
            continue

    # Summary
    print("\n" + "=" * 70)
    print("SENTIMENT ANALYSIS SUMMARY")
    print("=" * 70)

    if not results_summary:
        print("\nNo files were successfully processed!")
        print("  - No text columns, or every file failed. Check logs above.")
        return

    total_records = sum(r["records"] for r in results_summary.values())
    total_bullish = sum(r["sentiment_distribution"]["bullish"] for r in results_summary.values())
    total_neutral = sum(r["sentiment_distribution"]["neutral"] for r in results_summary.values())
    total_bearish = sum(r["sentiment_distribution"]["bearish"] for r in results_summary.values())

    print(f"\nTotal records analyzed: {total_records:,}")
    if total_records:
        print("Overall sentiment distribution:")
        print(f"  Bullish: {total_bullish:,} ({total_bullish/total_records*100:.1f}%)")
        print(f"  Neutral: {total_neutral:,} ({total_neutral/total_records*100:.1f}%)")
        print(f"  Bearish: {total_bearish:,} ({total_bearish/total_records*100:.1f}%)")

    print("\nDetailed results by source:")
    for source, stats in results_summary.items():
        recs = stats["records"]
        print(f"\n  {source.upper()}:")
        print(f"    Records: {recs:,}")
        print(f"    Avg Sentiment: {stats['avg_sentiment'] if pd.notna(stats['avg_sentiment']) else 'NA'}")
        print("    Distribution:")
        for label, cnt in stats["sentiment_distribution"].items():
            pct = (cnt / recs * 100) if recs else 0.0
            print(f"      {label.capitalize()}: {cnt} ({pct:.1f}%)")

    print(f"\n\nSentiment analysis results saved to: {output_dir}/")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSentiment analysis interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        sys.exit(1)
