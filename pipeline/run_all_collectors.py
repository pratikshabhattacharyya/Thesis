"""
run_all_collectors.py
Configured to run data collection for the most recent 30 days/7 days for X
"""

import subprocess
import sys
from datetime import datetime, timedelta
import os


def run_collector(script_path, name, args=None):
    """Run a collector script and return success to connection"""
    print("=" * 70)
    print(f"Running {name}")
    print("=" * 70)

    try:
        cmd = [sys.executable, script_path]
        if args:
            cmd.extend(args)

        result = subprocess.run(
            cmd,
            capture_output=False,
            text=True,
            check=False
        )

        success = result.returncode == 0
        status = "SUCCESS" if success else "FAILED"
        print(f"\n{status}: {name}\n")
        return success

    except Exception as e:
        print(f"\nERROR running {name}: {str(e)}\n")
        return False


def main():
    """Main function"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)

    start_str = start_date.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d")

    print("\n" + "=" * 70)
    print("FINANCIAL DATA COLLECTION SYSTEM")
    print("Running all collector scripts for tickers")
    print("=" * 70 + "\n")
    print(f"Date window: {start_str} → {end_str} (30 days)")

    start_time = datetime.now()

    # Path setup

    script_dir = os.path.dirname(os.path.abspath(__file__))

    thesis_dir = os.path.dirname(script_dir)

    # Path to data collection directory
    data_collection_dir = os.path.join(thesis_dir, "data collection")

    print(f"Script directory: {script_dir}")
    print(f"Thesis directory: {thesis_dir}")
    print(f"Data collection directory: {data_collection_dir}")
    print(f"Data collection exists: {os.path.exists(data_collection_dir)}")


    try:
        os.chdir(thesis_dir)
        print(f"Changed working directory to: {thesis_dir}")
        print(f"Current working directory: {os.getcwd()}\n")
    except Exception as e:
        print(f"WARNING: Could not change working directory to {thesis_dir}: {e}\n")

    data_collection_dir = os.path.join(thesis_dir, "data collection")

    date_args = ["--start-date", start_str, "--end-date", end_str]

    # Config path argument
    config_path = os.path.join(data_collection_dir, "config.json")
    config_args = ["--config", config_path]

    # Check if config exists
    if not os.path.exists(config_path):
        print(f"WARNING: config.json not found at {config_path}")
        print("   Collectors requiring config may fail\n")

    # Combined date + config arguments
    date_config_args = date_args + config_args

    # Collector definitions

    collectors = [
        # Government/Economic Data (30 days)
        (
            os.path.join(data_collection_dir, "fred_collector.py"),
            "FRED (Economic Data)",
            date_args,
        ),
        (
            os.path.join(data_collection_dir, "government.py"),
            "Government APIs (BLS, Treasury, Census)",
            date_args,
        ),

        # Stock Market Data
        (
            os.path.join(data_collection_dir, "alpha_vantage_collector.py"),
            "Alpha Vantage (Stocks & News)",
            None,
        ),

        # News Data
        (
            os.path.join(data_collection_dir, "newsapi_collector.py"),
            "NewsAPI (Financial News)",
            date_config_args,
        ),

        # Social Media Data
        (
            os.path.join(data_collection_dir, "reddit.py"),
            "Reddit (Social Sentiment)",
            date_config_args,
        ),
        (
            os.path.join(data_collection_dir, "twitter.py"),
            "Twitter/X (Social Media - 7 day limit)",
            [
                "--mode",
                "all",
                "--output",
                "data/twitter/twitter_data.json",
            ]
            + date_args
            + config_args,
        ),

        # Optional
        (
            os.path.join(data_collection_dir, "stocktwits.py"),
            "StockTwits (may be restricted)",
            None,
        ),

    ]

    # Run collectors

    results = {}
    for script_path, name, arglist in collectors:
        if os.path.exists(script_path):
            results[name] = run_collector(script_path, name, arglist)
        else:
            print(f"WARNING: {script_path} not found, skipping")
            print(f"   Looking for: {os.path.abspath(script_path)}\n")
            results[name] = False

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("\n" + "=" * 70)
    print("COLLECTION SUMMARY")
    print("=" * 70)

    successful = sum(1 for success in results.values() if success)
    total = len(results)

    print(f"\nCompleted in {duration:.1f} seconds ({duration/60:.1f} minutes)")
    print(f"Date window: {start_str} → {end_str} (30 days)")
    print(f"Successful: {successful}/{total}")

    print("\nCollection Results:")
    for name, success in results.items():
        status_symbol = "yes" if success else "no"
        print(f"  {status_symbol} {name}")

    print("\n💾 Data files saved to:")
    # These are now interpreted relative to Thesis Code because of chdir
    data_dirs = [
        "data/fred/",
        "data/alpha_vantage/",
        "data/news/",
        "data/government/",
        "data/reddit/",
        "data/twitter/",
        "data/stocktwits/",
    ]
    for dir_path in data_dirs:
        if os.path.exists(dir_path):
            file_count = len(
                [
                    f
                    for f in os.listdir(dir_path)
                    if os.path.isfile(os.path.join(dir_path, f))
                ]
            )
            print(f"  {dir_path} ({file_count} files)")
        else:
            print(f"  {dir_path} (not created yet)")

    print("\n" + "=" * 70)

    # Performance notes
    if successful == total:
        print("All collectors completed successfully")
    elif successful > 0:
        print(f"{total - successful} collector(s) failed. Check logs above for details.")
    else:
        print("All collectors failed. Please check API credentials in config.json")
        print(
            " verify that collector scripts exist in the 'data collection' directory."
        )

    print("=" * 70 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCollection interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\nerror: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
