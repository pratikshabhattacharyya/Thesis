"""
Debug script to understand why no trades were executed
"""

import pandas as pd
import numpy as np
import glob
import os

def load_sentiment_data():
    """Load sentiment data"""
    print("Loading sentiment data...")
    sentiment_files = glob.glob("data/sentiment/*_with_sentiment_*.csv")
    
    all_data = []
    for file in sentiment_files[:5]:  # Just first 5 for debugging
        df = pd.read_csv(file)
        if 'symbol' in df.columns and 'sentiment_compound' in df.columns:
            all_data.append(df)
    
    combined = pd.concat(all_data, ignore_index=True)
    
    # Find date column
    date_col = None
    for col in ['published_at', 'created_at', 'date', 'timestamp']:
        if col in combined.columns:
            date_col = col
            break
    
    if date_col:
        combined['date'] = pd.to_datetime(combined[date_col], errors='coerce')
        combined['date'] = combined['date'].dt.tz_localize(None)
        combined = combined.dropna(subset=['date'])
    
    return combined

def analyze_sentiment_distribution(df):
    """Analyze sentiment scores"""
    print("\n" + "="*70)
    print("SENTIMENT DISTRIBUTION ANALYSIS")
    print("="*70)
    
    print(f"\nTotal records: {len(df)}")
    print(f"Unique tickers: {df['symbol'].nunique()}")
    
    print(f"\nSentiment Compound Stats:")
    print(f"  Mean: {df['sentiment_compound'].mean():.4f}")
    print(f"  Median: {df['sentiment_compound'].median():.4f}")
    print(f"  Std: {df['sentiment_compound'].std():.4f}")
    print(f"  Min: {df['sentiment_compound'].min():.4f}")
    print(f"  Max: {df['sentiment_compound'].max():.4f}")
    
    print(f"\nSentiment Score Distribution:")
    print(f"  Positive (>0.1): {sum(df['sentiment_compound'] > 0.1)} ({sum(df['sentiment_compound'] > 0.1)/len(df)*100:.1f}%)")
    print(f"  Slightly Positive (0-0.1): {sum((df['sentiment_compound'] > 0) & (df['sentiment_compound'] <= 0.1))} ({sum((df['sentiment_compound'] > 0) & (df['sentiment_compound'] <= 0.1))/len(df)*100:.1f}%)")
    print(f"  Neutral (0): {sum(df['sentiment_compound'] == 0)} ({sum(df['sentiment_compound'] == 0)/len(df)*100:.1f}%)")
    print(f"  Slightly Negative (-0.1-0): {sum((df['sentiment_compound'] < 0) & (df['sentiment_compound'] >= -0.1))} ({sum((df['sentiment_compound'] < 0) & (df['sentiment_compound'] >= -0.1))/len(df)*100:.1f}%)")
    print(f"  Negative (<-0.1): {sum(df['sentiment_compound'] < -0.1)} ({sum(df['sentiment_compound'] < -0.1)/len(df)*100:.1f}%)")
    
    print(f"\nStrong Signal Analysis:")
    print(f"  Strong Buy signals (>0.5): {sum(df['sentiment_compound'] > 0.5)} ({sum(df['sentiment_compound'] > 0.5)/len(df)*100:.1f}%)")
    print(f"  Strong Sell signals (<-0.5): {sum(df['sentiment_compound'] < -0.5)} ({sum(df['sentiment_compound'] < -0.5)/len(df)*100:.1f}%)")
    
    if 'confidence_score' in df.columns:
        print(f"\nConfidence Score Stats:")
        print(f"  Mean: {df['confidence_score'].mean():.4f}")
        print(f"  High confidence (>0.7): {sum(df['confidence_score'] > 0.7)} ({sum(df['confidence_score'] > 0.7)/len(df)*100:.1f}%)")

def analyze_by_ticker(df):
    """Analyze sentiment by ticker"""
    print("\n" + "="*70)
    print("SENTIMENT BY TICKER")
    print("="*70)
    
    ticker_summary = df.groupby('symbol').agg({
        'sentiment_compound': ['mean', 'min', 'max', 'count']
    }).round(4)
    
    ticker_summary.columns = ['Mean Sentiment', 'Min', 'Max', 'Count']
    ticker_summary = ticker_summary.sort_values('Mean Sentiment', ascending=False)
    
    print("\n" + str(ticker_summary))
    
    print("\n\nMost Positive Tickers:")
    positive = ticker_summary[ticker_summary['Mean Sentiment'] > 0.1].head(5)
    print(positive)
    
    print("\n\nMost Negative Tickers:")
    negative = ticker_summary[ticker_summary['Mean Sentiment'] < -0.1].head(5)
    print(negative)

def simulate_signal_generation(df):
    """Simulate what signals would be generated"""
    print("\n" + "="*70)
    print("SIGNAL GENERATION SIMULATION")
    print("="*70)
    
    # Aggregate daily
    daily = df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).agg({
        'sentiment_compound': 'mean',
        'confidence_score': 'mean' if 'confidence_score' in df.columns else 'size'
    }).reset_index()
    
    mention_counts = df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).size()
    daily['mention_count'] = mention_counts.values
    daily = daily.rename(columns={'symbol': 'ticker'})
    
    print(f"\nDaily aggregated records: {len(daily)}")
    
    # Test different thresholds
    thresholds = [0.3, 0.4, 0.5, 0.6, 0.7]
    min_mentions = [3, 5, 10]
    
    print("\nSignal Count by Threshold:")
    print(f"{'Threshold':<12} {'Min Mentions':<15} {'Buy Signals':<15} {'Sell Signals':<15}")
    print("-"*70)
    
    for threshold in thresholds:
        for min_mention in min_mentions:
            # Filter by mention count
            filtered = daily[daily['mention_count'] >= min_mention]
            
            # Count signals
            buy_signals = sum(filtered['sentiment_compound'] > threshold)
            sell_signals = sum(filtered['sentiment_compound'] < -threshold)
            
            print(f"{threshold:<12.1f} {min_mention:<15} {buy_signals:<15} {sell_signals:<15}")
    
    print("\n\nBest candidates for trading (mean sentiment > 0.3, mentions >= 5):")
    good_signals = daily[(daily['sentiment_compound'] > 0.3) & (daily['mention_count'] >= 5)]
    if len(good_signals) > 0:
        print(good_signals[['ticker', 'date', 'sentiment_compound', 'mention_count']].head(10))
    else:
        print("  No strong signals found!")
    
    print("\n\nWorst candidates (mean sentiment < -0.3, mentions >= 5):")
    bad_signals = daily[(daily['sentiment_compound'] < -0.3) & (daily['mention_count'] >= 5)]
    if len(bad_signals) > 0:
        print(bad_signals[['ticker', 'date', 'sentiment_compound', 'mention_count']].head(10))
    else:
        print("  No strong sell signals found!")

def main():
    print("="*70)
    print("SENTIMENT SIGNAL DEBUG TOOL")
    print("="*70)
    
    # Load data
    df = load_sentiment_data()
    
    # Run analyses
    analyze_sentiment_distribution(df)
    analyze_by_ticker(df)
    simulate_signal_generation(df)
    
    print("\n" + "="*70)
    print("DIAGNOSIS & RECOMMENDATIONS")
    print("="*70)
    
    mean_sentiment = df['sentiment_compound'].mean()
    
    if abs(mean_sentiment) < 0.1:
        print("\n⚠️  ISSUE: Sentiment is mostly NEUTRAL")
        print("  The average sentiment is very close to 0")
        print("  This means most news is neither positive nor negative")
        print("\n  SOLUTIONS:")
        print("  1. Lower the signal threshold (try 0.2-0.3 instead of 0.5-0.7)")
        print("  2. Collect more data over a longer time period")
        print("  3. Use a different sentiment model or ensemble")
        print("  4. Weight recent sentiment more heavily")
    
    if len(df[df['sentiment_compound'] > 0.5]) < 10:
        print("\n⚠️  ISSUE: Very few STRONG POSITIVE signals")
        print(f"  Only {len(df[df['sentiment_compound'] > 0.5])} records with sentiment > 0.5")
        print("\n  SOLUTIONS:")
        print("  1. Lower buy threshold to 0.3 or 0.2")
        print("  2. Use cumulative sentiment over multiple days")
        print("  3. Combine sentiment with other signals")
    
    print("\n" + "="*70)

if __name__ == "__main__":
    main()