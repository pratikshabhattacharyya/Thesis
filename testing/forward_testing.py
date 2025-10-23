"""
Enhanced Forward Testing with 30-Day Historical Analysis
Uses last month of data for more accurate predictions
FIXED: All error handling for None values and Series
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import os
import glob
import yfinance as yf
from collections import defaultdict


class EnhancedForwardTesting:
    """
    Forward testing that analyzes the last 30 days of data
    to generate next week's predictions
    """
    
    def __init__(self, risk_profile='moderate'):
        # Risk profiles
        profiles = {
            'conservative': {
                'sentiment_weight': 0.60,
                'min_confidence': 0.50,
                'min_mentions': 3,
                'position_size': 0.08,
                'buy_threshold': 0.15,
                'sell_threshold': -0.12,
                'momentum_weight': 0.20,
                'volatility_penalty': 0.15
            },
            'moderate': {
                'sentiment_weight': 0.65,
                'min_confidence': 0.55,
                'min_mentions': 2,
                'position_size': 0.10,
                'buy_threshold': 0.05,
                'sell_threshold': -0.05,
                'momentum_weight': 0.25,
                'volatility_penalty': 0.10
            },
            'aggressive': {
                'sentiment_weight': 0.70,
                'min_confidence': 0.50,
                'min_mentions': 1,
                'position_size': 0.12,
                'buy_threshold': 0.08,
                'sell_threshold': -0.08,
                'momentum_weight': 0.30,
                'volatility_penalty': 0.05
            }
        }
        
        self.profile = profiles.get(risk_profile, profiles['moderate'])
        self.risk_profile = risk_profile
    
    def load_sentiment_data(self, sentiment_dir='data/sentiment', lookback_days=30):
        """Load sentiment data from the last N days"""
        print(f"\n📊 Loading sentiment data (last {lookback_days} days)...")
        
        sentiment_files = glob.glob(f"{sentiment_dir}/*_with_sentiment_*.csv")
        
        if not sentiment_files:
            print(f"  ✗ No sentiment files found in {sentiment_dir}")
            return pd.DataFrame()
        
        all_data = []
        for file in sentiment_files:
            try:
                df = pd.read_csv(file)
                if 'symbol' in df.columns and 'sentiment_compound' in df.columns:
                    all_data.append(df)
                    print(f"  ✓ {os.path.basename(file)}: {len(df)} records")
            except Exception as e:
                print(f"  ✗ Error loading {file}: {e}")
        
        if not all_data:
            return pd.DataFrame()
        
        combined = pd.concat(all_data, ignore_index=True)
        
        # Find and process date column
        date_col = None
        for col in ['published_at', 'created_at', 'date', 'timestamp']:
            if col in combined.columns:
                date_col = col
                break
        
        if date_col:
            combined['date'] = pd.to_datetime(combined[date_col], errors='coerce')
            combined['date'] = combined['date'].dt.tz_localize(None)
            combined = combined.dropna(subset=['date'])
            
            # Filter to last N days
            cutoff_date = datetime.now() - timedelta(days=lookback_days)
            combined = combined[combined['date'] >= cutoff_date]
            combined = combined.sort_values('date')
        else:
            print("  ⚠️  No date column found")
            return pd.DataFrame()
        
        print(f"\n✓ Total records (last {lookback_days} days): {len(combined):,}")
        print(f"✓ Unique tickers: {combined['symbol'].nunique()}")
        print(f"✓ Date range: {combined['date'].min().date()} to {combined['date'].max().date()}")
        
        return combined
    
    def calculate_sentiment_trend(self, ticker_sentiment):
        """Calculate sentiment trend over last 30 days"""
        if len(ticker_sentiment) < 2:
            return 0.0
        
        # Split into recent vs older
        mid_point = len(ticker_sentiment) // 2
        older_half = ticker_sentiment.iloc[:mid_point]
        recent_half = ticker_sentiment.iloc[mid_point:]
        
        older_avg = older_half['sentiment_compound'].mean()
        recent_avg = recent_half['sentiment_compound'].mean()
        
        # Convert to scalar if needed
        if isinstance(older_avg, pd.Series):
            older_avg = older_avg.iloc[0] if len(older_avg) > 0 else 0
        if isinstance(recent_avg, pd.Series):
            recent_avg = recent_avg.iloc[0] if len(recent_avg) > 0 else 0
        
        older_avg = float(older_avg)
        recent_avg = float(recent_avg)
        
        # Trend: positive if sentiment is improving
        trend = recent_avg - older_avg
        
        return trend
    
    def calculate_momentum(self, price_data):
        """Calculate price momentum from last 30 days"""
        if len(price_data) < 20:
            return 0.0
        
        # Recent momentum (last 7 days vs previous 7 days)
        recent_7 = price_data['Close'].iloc[-7:].mean()
        previous_7 = price_data['Close'].iloc[-14:-7].mean()
        
        # Convert to scalar if Series
        if isinstance(recent_7, pd.Series):
            recent_7 = recent_7.iloc[0] if len(recent_7) > 0 else 0
        if isinstance(previous_7, pd.Series):
            previous_7 = previous_7.iloc[0] if len(previous_7) > 0 else 0
        
        recent_7 = float(recent_7)
        previous_7 = float(previous_7)
        
        if previous_7 == 0:
            return 0.0
        
        momentum = ((recent_7 / previous_7) - 1)
        
        return momentum
    
    def calculate_volatility(self, price_data):
        """Calculate price volatility from last 30 days"""
        if len(price_data) < 20:
            return 0.0
        
        returns = price_data['Close'].pct_change().dropna()
        volatility = returns.std()
        
        # Convert to scalar if needed
        if isinstance(volatility, pd.Series):
            volatility = volatility.iloc[0] if len(volatility) > 0 else 0
        
        volatility = float(volatility)
        
        return volatility
    
    def calculate_technical_score(self, technical_data):
        """Calculate technical indicator score"""
        score = 0.0
        count = 0
        
        # Helper function to extract scalar value
        def get_value(data, key):
            """Safely extract scalar value from dict or Series"""
            if not isinstance(data, dict):
                return None
            
            val = data.get(key)
            if val is None:
                return None
            
            if isinstance(val, pd.Series):
                if len(val) == 0:
                    return None
                val = val.iloc[0]
            
            # Check for NaN
            if pd.isna(val):
                return None
            
            return val
        
        # RSI
        rsi = get_value(technical_data, 'RSI')
        if rsi is not None:
            try:
                rsi = float(rsi)
                if rsi < 30:
                    score += 0.6
                elif rsi < 40:
                    score += 0.3
                elif rsi > 70:
                    score -= 0.6
                elif rsi > 60:
                    score -= 0.3
                count += 1
            except (ValueError, TypeError):
                pass
        
        # MACD
        macd = get_value(technical_data, 'MACD')
        macd_signal = get_value(technical_data, 'MACD_Signal')
        
        if macd is not None and macd_signal is not None:
            try:
                macd = float(macd)
                macd_signal = float(macd_signal)
                macd_diff = macd - macd_signal
                score += max(-0.4, min(0.4, macd_diff / 10))
                count += 1
            except (ValueError, TypeError):
                pass
        
        # Moving Averages
        close = get_value(technical_data, 'Close')
        sma_20 = get_value(technical_data, 'SMA_20')
        sma_50 = get_value(technical_data, 'SMA_50')
        
        if close is not None and sma_20 is not None and sma_50 is not None:
            try:
                close = float(close)
                sma_20 = float(sma_20)
                sma_50 = float(sma_50)
                
                if sma_20 > sma_50 and close > sma_20:
                    score += 0.3
                elif sma_20 < sma_50 and close < sma_20:
                    score -= 0.3
                count += 1
            except (ValueError, TypeError):
                pass
        
        if count > 0:
            score = score / count
        
        return score
    
    def calculate_enhanced_signal(self, ticker, sentiment_data, price_data):
        """
        Calculate comprehensive signal using:
        - 30-day sentiment (average + trend)
        - Technical indicators
        - Price momentum
        - Volume trends
        - Volatility adjustment
        """
        
        try:
            # 1. Sentiment Analysis (30-day window)
            avg_sentiment = sentiment_data['sentiment_compound'].mean()
            sentiment_trend = self.calculate_sentiment_trend(sentiment_data)
            mention_count = len(sentiment_data)
            
            # Convert to scalar if needed
            if isinstance(avg_sentiment, pd.Series):
                avg_sentiment = avg_sentiment.iloc[0] if len(avg_sentiment) > 0 else 0
            avg_sentiment = float(avg_sentiment)
            
            # Confidence score
            if 'confidence_score' in sentiment_data.columns:
                avg_confidence = sentiment_data['confidence_score'].mean()
                if isinstance(avg_confidence, pd.Series):
                    avg_confidence = avg_confidence.iloc[0] if len(avg_confidence) > 0 else 0.5
                avg_confidence = float(avg_confidence)
            else:
                avg_confidence = 0.5
            
            # Check minimum requirements
            if mention_count < self.profile['min_mentions']:
                return None
            
            if avg_confidence < self.profile['min_confidence']:
                return None
            
            # Enhanced sentiment signal (includes trend)
            sentiment_signal = avg_sentiment * (0.7 + 0.3 * avg_confidence)
            sentiment_signal += sentiment_trend * 0.3  # Add trend component
            
            # 2. Technical Analysis
            if len(price_data) == 0:
                return None
            
            latest_date = price_data.index[-1]
            technical_data = price_data.loc[latest_date]
            
            # Convert to dict for easier access
            if isinstance(technical_data, pd.Series):
                technical_dict = technical_data.to_dict()
            else:
                technical_dict = technical_data
            
            technical_signal = self.calculate_technical_score(technical_dict)
            
            # 3. Momentum Analysis
            momentum = self.calculate_momentum(price_data)
            
            # 4. Volatility Analysis (risk adjustment)
            volatility = self.calculate_volatility(price_data)
            
            # 5. Volume Analysis
            if 'Volume' in price_data.columns:
                recent_volume = price_data['Volume'].iloc[-7:].mean()
                avg_volume = price_data['Volume'].mean()
                
                # Convert to scalar
                if isinstance(recent_volume, pd.Series):
                    recent_volume = recent_volume.iloc[0] if len(recent_volume) > 0 else 0
                if isinstance(avg_volume, pd.Series):
                    avg_volume = avg_volume.iloc[0] if len(avg_volume) > 0 else 0
                
                recent_volume = float(recent_volume)
                avg_volume = float(avg_volume)
                
                volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0
            else:
                volume_ratio = 1.0
            
            # Combine all signals with weights
            sentiment_weight = self.profile['sentiment_weight']
            technical_weight = 1.0 - sentiment_weight - self.profile['momentum_weight']
            momentum_weight = self.profile['momentum_weight']
            
            combined_signal = (
                sentiment_signal * sentiment_weight +
                technical_signal * technical_weight +
                momentum * momentum_weight * 10  # Scale momentum
            )
            
            # Adjust for volatility (penalize high volatility)
            volatility_adjustment = 1.0 - (volatility * self.profile['volatility_penalty'] * 100)
            volatility_adjustment = max(0.5, min(1.0, volatility_adjustment))
            
            combined_signal *= volatility_adjustment
            
            # Boost for high volume
            if volume_ratio > 1.5:
                combined_signal *= 1.1
            elif volume_ratio < 0.7:
                combined_signal *= 0.9
            
            # Clip to [-1, 1]
            combined_signal = max(-1.0, min(1.0, combined_signal))
            
            # Get current price - handle multiple cases
            current_price = None
            
            # Try different ways to get the closing price
            if 'Close' in technical_dict and technical_dict['Close'] is not None:
                current_price = technical_dict['Close']
            elif 'close' in technical_dict and technical_dict['close'] is not None:
                current_price = technical_dict['close']
            elif len(price_data) > 0 and 'Close' in price_data.columns:
                current_price = price_data['Close'].iloc[-1]
            
            # Convert to scalar if Series
            if isinstance(current_price, pd.Series):
                if len(current_price) > 0:
                    current_price = current_price.iloc[0]
                else:
                    current_price = None
            
            # Check for NaN
            if current_price is not None and pd.isna(current_price):
                current_price = None
            
            # Final check
            if current_price is None:
                return None
            
            current_price = float(current_price)
            
            return {
                'ticker': ticker,
                'signal': float(combined_signal),
                'sentiment': float(avg_sentiment),
                'sentiment_trend': float(sentiment_trend),
                'confidence': float(avg_confidence),
                'mentions': int(mention_count),
                'momentum': float(momentum),
                'volatility': float(volatility),
                'technical_score': float(technical_signal),
                'volume_ratio': float(volume_ratio),
                'current_price': current_price,
                'date': str(latest_date.date())
            }
        
        except Exception as e:
            # Silent failure - just return None
            return None
    
    def generate_forward_predictions(self, sentiment_dir='data/sentiment', lookback_days=30):
        """Generate predictions using last 30 days of data"""
        
        print("\n" + "="*70)
        print("ENHANCED FORWARD PREDICTIONS (30-DAY ANALYSIS)")
        print("="*70)
        print(f"Profile: {self.risk_profile.upper()}")
        print(f"Analysis Window: Last {lookback_days} days")
        
        # Load sentiment data
        sentiment_df = self.load_sentiment_data(sentiment_dir, lookback_days)
        if sentiment_df.empty:
            print("ERROR: No sentiment data")
            return None
        
        # Get unique tickers
        tickers = sentiment_df['symbol'].unique().tolist()
        tickers = [t for t in tickers if isinstance(t, str) and t != 'nan']
        
        print(f"\n📈 Downloading price data for {len(tickers)} tickers...")
        
        # Download price data for last 30 days
        today = datetime.now().date()
        start_date = today - timedelta(days=lookback_days)
        
        price_data = {}
        for ticker in tickers:
            try:
                data = yf.download(ticker, start=str(start_date), end=str(today), 
                                 progress=False, auto_adjust=True)
                if not data.empty:
                    # Add technical indicators
                    price_data[ticker] = self.add_technical_indicators(data)
                    print(f"  ✓ {ticker}: {len(data)} days")
            except Exception as e:
                print(f"  ✗ {ticker}: {e}")
        
        if not price_data:
            print("ERROR: No price data downloaded")
            return None
        
        # Calculate signals for each ticker
        print(f"\n🔍 Analyzing {len(price_data)} tickers...")
        
        all_signals = []
        errors = []
        
        for ticker in price_data.keys():
            # Get sentiment for this ticker
            ticker_sentiment = sentiment_df[sentiment_df['symbol'] == ticker]
            
            if ticker_sentiment.empty:
                continue
            
            # Calculate enhanced signal
            signal_data = self.calculate_enhanced_signal(ticker, ticker_sentiment, price_data[ticker])
            
            if signal_data:
                all_signals.append(signal_data)
                print(f"  ✓ {ticker}: Signal={signal_data['signal']:.3f}")
            else:
                errors.append(ticker)
        
        if errors:
            print(f"\n⚠️  Could not analyze {len(errors)} tickers: {', '.join(errors[:10])}")
            if len(errors) > 10:
                print(f"    ... and {len(errors) - 10} more")
        
        if not all_signals:
            print("\n❌ No valid signals generated")
            return None
        
        # Categorize signals
        recommendations = {'buy': [], 'sell': [], 'hold': []}
        
        for signal_data in all_signals:
            if signal_data['signal'] > self.profile['buy_threshold']:
                recommendations['buy'].append(signal_data)
            elif signal_data['signal'] < self.profile['sell_threshold']:
                recommendations['sell'].append(signal_data)
            else:
                recommendations['hold'].append(signal_data)
        
        # Sort by signal strength
        recommendations['buy'].sort(key=lambda x: x['signal'], reverse=True)
        recommendations['sell'].sort(key=lambda x: x['signal'])
        
        # Print results
        self.print_recommendations(recommendations)
        
        # Save results
        self.save_predictions(recommendations)
        
        return recommendations
    
    def add_technical_indicators(self, df):
        """Add technical indicators to price data"""
        df = df.copy()
        
        # Ensure we have enough data
        if len(df) < 14:
            return df
        
        # Simple Moving Averages
        close_series = df['Close'].squeeze() if isinstance(df['Close'], pd.DataFrame) else df['Close']
        df['SMA_20'] = close_series.rolling(window=min(20, len(df))).mean()
        df['SMA_50'] = close_series.rolling(window=min(50, len(df))).mean()
        
        # Exponential Moving Average
        df['EMA_12'] = close_series.ewm(span=min(12, len(df)), adjust=False).mean()
        df['EMA_26'] = close_series.ewm(span=min(26, len(df)), adjust=False).mean()
        
        # MACD
        ema_12 = df['EMA_12'].squeeze() if isinstance(df['EMA_12'], pd.DataFrame) else df['EMA_12']
        ema_26 = df['EMA_26'].squeeze() if isinstance(df['EMA_26'], pd.DataFrame) else df['EMA_26']
        df['MACD'] = ema_12 - ema_26
        macd_series = df['MACD'].squeeze() if isinstance(df['MACD'], pd.DataFrame) else df['MACD']
        df['MACD_Signal'] = macd_series.ewm(span=min(9, len(df)), adjust=False).mean()
        
        # RSI
        delta = close_series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=min(14, len(df))).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=min(14, len(df))).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        return df
    
    def print_recommendations(self, recommendations):
        """Print formatted recommendations"""
        
        print("\n" + "="*70)
        print("🟢 TOP BUY RECOMMENDATIONS (NEXT WEEK)")
        print("="*70)
        
        if recommendations['buy']:
            print(f"\n{'Ticker':<8} {'Signal':<8} {'Sent':<7} {'Trend':<7} {'Mom':<7} {'Vol':<7} {'Price':<10} {'Mentions':<8}")
            print("-"*70)
            
            for rec in recommendations['buy'][:10]:
                print(f"{rec['ticker']:<8} "
                      f"{rec['signal']:>6.3f}  "
                      f"{rec['sentiment']:>5.2f}  "
                      f"{rec['sentiment_trend']:>5.2f}  "
                      f"{rec['momentum']:>5.2%}  "
                      f"{rec['volatility']:>5.2%}  "
                      f"${rec['current_price']:>7.2f}  "
                      f"{rec['mentions']:>6}")
            
            print(f"\n📊 Total Buy Signals: {len(recommendations['buy'])}")
            
            # Highlight top 3
            if len(recommendations['buy']) >= 3:
                print("\n🌟 TOP 3 PICKS:")
                for i, rec in enumerate(recommendations['buy'][:3], 1):
                    print(f"  {i}. {rec['ticker']}: Signal={rec['signal']:.3f}, "
                          f"Sentiment={rec['sentiment']:+.2f} (trend: {rec['sentiment_trend']:+.2f}), "
                          f"Momentum={rec['momentum']:+.2%}")
        else:
            print("\n  No strong buy signals at this time")
        
        print("\n" + "="*70)
        print("🔴 TOP SELL RECOMMENDATIONS")
        print("="*70)
        
        if recommendations['sell']:
            print(f"\n{'Ticker':<8} {'Signal':<8} {'Sent':<7} {'Trend':<7} {'Mom':<7} {'Vol':<7} {'Price':<10} {'Mentions':<8}")
            print("-"*70)
            
            for rec in recommendations['sell'][:10]:
                print(f"{rec['ticker']:<8} "
                      f"{rec['signal']:>6.3f}  "
                      f"{rec['sentiment']:>5.2f}  "
                      f"{rec['sentiment_trend']:>5.2f}  "
                      f"{rec['momentum']:>5.2%}  "
                      f"{rec['volatility']:>5.2%}  "
                      f"${rec['current_price']:>7.2f}  "
                      f"{rec['mentions']:>6}")
            
            print(f"\n📊 Total Sell Signals: {len(recommendations['sell'])}")
        else:
            print("\n  No strong sell signals")
        
        print("\n" + "="*70)
        print("SUMMARY")
        print("="*70)
        print(f"🟢 Buy Signals:  {len(recommendations['buy'])}")
        print(f"🔴 Sell Signals: {len(recommendations['sell'])}")
        print(f"⏸️  Hold Signals: {len(recommendations['hold'])}")
        
        # Risk analysis
        if recommendations['buy']:
            avg_volatility = sum(r['volatility'] for r in recommendations['buy']) / len(recommendations['buy'])
            print(f"\n📊 Average Volatility (Buy Signals): {avg_volatility:.2%}")
            
            high_momentum = sum(1 for r in recommendations['buy'] if r['momentum'] > 0.05)
            print(f"🚀 High Momentum Stocks: {high_momentum}")
    
    def save_predictions(self, recommendations):
        """Save predictions to file"""
        
        os.makedirs('data/recommendations', exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        output_file = f"data/recommendations/forward_30day_{self.risk_profile}_{timestamp}.json"
        
        with open(output_file, 'w') as f:
            json.dump({
                'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'profile': self.risk_profile,
                'analysis_window': '30 days',
                'recommendations': recommendations
            }, f, indent=2, default=str)
        
        print(f"\n💾 Predictions saved to: {output_file}")


def main():
    """Main execution"""
    import sys
    
    print("="*70)
    print("ENHANCED FORWARD TESTING (30-DAY ANALYSIS)")
    print("="*70)
    
    # Select profile
    if len(sys.argv) > 1:
        profile = sys.argv[1].lower()
        if profile not in ['conservative', 'moderate', 'aggressive']:
            print(f"Invalid profile: {profile}")
            print("Usage: python forward_testing.py [conservative|moderate|aggressive]")
            return
    else:
        profile = 'moderate'
    
    # Run analysis
    tester = EnhancedForwardTesting(risk_profile=profile)
    recommendations = tester.generate_forward_predictions(
        sentiment_dir='data/sentiment',
        lookback_days=30
    )
    
    if recommendations:
        print("\n" + "="*70)
        print("ANALYSIS COMPLETE")
        print("="*70)
        print("\n✅ Used 30 days of historical data")
        print("✅ Analyzed sentiment trends")
        print("✅ Calculated price momentum")
        print("✅ Adjusted for volatility")
        print("✅ Generated next week predictions")
        
        print("\n⚠️  DISCLAIMER:")
        print("These predictions are for research purposes only.")
        print("Not financial advice. Always do your own research.")
    
    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    main()