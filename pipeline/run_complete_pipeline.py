#!/usr/bin/env python3
"""
Complete Pipeline Runner
Single command to run entire thesis workflow from data collection to recommendations
"""

import subprocess
import sys
from pathlib import Path
from datetime import datetime
import time


def print_step(step_num, step_name):
    """Print formatted step header"""
    print("\n" + "="*70)
    print(f"STEP {step_num}: {step_name}")
    print("="*70 + "\n")


def run_script(script_name, step_name):
    """Run a Python script and handle errors"""
    print(f"Running: {script_name}")
    print("-"*70)
    
    start_time = time.time()
    
    try:
        result = subprocess.run(
            [sys.executable, script_name],
            check=True,
            capture_output=False,
            text=True
        )
        
        elapsed = time.time() - start_time
        print("-"*70)
        print(f"✅ {step_name} completed in {elapsed:.1f} seconds\n")
        return True
        
    except subprocess.CalledProcessError as e:
        elapsed = time.time() - start_time
        print("-"*70)
        print(f"❌ {step_name} failed after {elapsed:.1f} seconds")
        print(f"   Error code: {e.returncode}\n")
        return False
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Pipeline interrupted by user")
        sys.exit(1)


def main():
    """Run complete pipeline"""
    
    print("\n" + "="*70)
    print("COMPLETE THESIS PIPELINE")
    print("="*70)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\nThis will run the complete workflow:")
    print("  1. Data Collection (News, Economic Data, Stock Prices)")
    print("  2. Data Preprocessing (Cleaning, Normalization)")
    print("  3. Sentiment Analysis (FinBERT, VADER, TextBlob)")
    print("  4. User Preferences & Stock Recommendations")
    print("\nEstimated time: 2-5 minutes")
    
    response = input("\nProceed? (y/n): ").strip().lower()
    if response != 'y':
        print("Pipeline cancelled.")
        return
    
    pipeline_start = time.time()
    
    # STEP 1: Data Collection
    print_step(1, "DATA COLLECTION")
    if not run_script("run_all_collectors.py", "Data Collection"):
        print("\n⚠️  Data collection failed, but continuing with existing data...")
    
    # STEP 2: Data Preprocessing
    print_step(2, "DATA PREPROCESSING")
    if not run_script("run_preprocessing.py", "Data Preprocessing"):
        print("\n❌ Preprocessing failed. Cannot continue.")
        return
    
    # STEP 3: Sentiment Analysis
    print_step(3, "SENTIMENT ANALYSIS")
    if not run_script("run_sentiment_analysis.py", "Sentiment Analysis"):
        print("\n❌ Sentiment analysis failed. Cannot continue.")
        return
    
    # STEP 4: User Preferences & Recommendations
    print_step(4, "USER PREFERENCES & STOCK RECOMMENDATIONS")
    if not run_script("user_preference_system.py", "User Preferences & Recommendations"):
        print("\n❌ Recommendation system failed.")
        return
    
    # Final Summary
    total_time = time.time() - pipeline_start
    
    print("\n" + "="*70)
    print("PIPELINE COMPLETE")
    print("="*70)
    print(f"\nTotal time: {total_time:.1f} seconds ({total_time/60:.1f} minutes)")
    print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Show data locations
    print("\n" + "-"*70)
    print("Generated Files:")
    print("-"*70)
    
    data_locations = {
        "Raw Data": "data/news",
        "Economic Data": "data/fred",
        "Stock Data": "data/alpha_vantage",
        "Processed Data": "data/processed",
        "Sentiment Results": "data/sentiment",
        "User Profiles": "data/preferences/samples",
        "Stock Recommendations": "data/preferences/recommendations"
    }
    
    for name, path in data_locations.items():
        p = Path(path)
        if p.exists():
            files = list(p.glob("*.csv")) + list(p.glob("*.json"))
            if files:
                latest = max(files, key=lambda f: f.stat().st_mtime)
                print(f"{name:25s}: {len(files):3d} files (latest: {latest.name})")
            else:
                print(f"{name:25s}: Empty")
        else:
            print(f"{name:25s}: Not found")
    
    print("\n" + "="*70)
    print("\nNext Steps:")
    print("  1. Review recommendations in data/preferences/recommendations/")
    print("  2. Choose a user profile from data/preferences/samples/")
    print("  3. Proceed to Step 5: Model Integration")
    print("  4. Proceed to Step 6: Risk Management Layer")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()