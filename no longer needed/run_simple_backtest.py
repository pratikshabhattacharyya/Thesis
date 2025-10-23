"""
Simple Backtest Runner
Standalone script that doesn't require separate strategy files
"""

import pandas as pd
import numpy as np
from datetime import datetime
import json
import os
import glob
import sys

# Try to import backtesting engine
try:
    from backtesting_engine import BacktestEngine, BacktestConfig
except ImportError:
    print("ERROR: Cannot find backtesting_engine.py")
    print("Make sure backtesting_engine.py is in the same directory")
    sys.exit(1)


class SimpleStrategy:
    """
    Simple sentiment + technical trading strategy
    All in one file for easy execution
    """
    
    def __init__(self, risk_profile='moderate'):
        # Define profile parameters
        profiles = {
            'conservative': {
                'sentiment_weight': 0.5,
                'min_confidence': 0.45,  # Lower threshold
                'min_mentions': 5,
                'position_size': 0.015,  # 1.5% per position
                'max_positions': 15,
                'cash_reserve': 0.25,  # Keep 25% cash
                'buy_threshold': 0.12,  # Lower buy threshold
                'sell_threshold': -0.10
            },
            'moderate': {
                'sentiment_weight': 0.6,
                'min_confidence': 0.48,
                'min_mentions': 3,
                'position_size': 0.04,  # 4% per position
                'max_positions': 15,
                'cash_reserve': 0.20,  # Keep 20% cash
                'buy_threshold': 0.08,
                'sell_threshold': -0.08
            },
            'aggressive': {
                'sentiment_weight': 0.7,
                'min_confidence': 0.48,
                'min_mentions': 2,
                'position_size': 0.05,  # 5% per position
                'max_positions': 12,
                'cash_reserve': 0.15,  # Keep 15% cash minimum
                'buy_threshold': 0.05,
                'sell_threshold': -0.05
            }
        }
        
        self.profile = profiles.get(risk_profile, profiles['moderate'])
        self.risk_profile = risk_profile
    
    def load_sentiment_data(self, sentiment_dir='data/sentiment'):
        """Load all sentiment files"""
        print("\nLoading sentiment data...")
        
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
        
        # Find date column
        date_col = None
        for col in ['published_at', 'created_at', 'date', 'timestamp']:
            if col in combined.columns:
                date_col = col
                break
        
        if date_col:
            combined['date'] = pd.to_datetime(combined[date_col], errors='coerce')
            # Remove timezone info to match price data
            combined['date'] = combined['date'].dt.tz_localize(None)
            combined = combined.dropna(subset=['date'])
            combined = combined.sort_values('date')
        else:
            print("  ⚠️  No date column found")
            return pd.DataFrame()
        
        print(f"\n✓ Total: {len(combined)} records")
        print(f"✓ Tickers: {combined['symbol'].nunique()}")
        print(f"✓ Date range: {combined['date'].min().date()} to {combined['date'].max().date()}")
        
        return combined
    
    def aggregate_daily_sentiment(self, sentiment_df):
        """Aggregate sentiment by ticker and day"""
        print("\nAggregating daily sentiment...")
        
        daily = sentiment_df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).agg({
            'sentiment_compound': 'mean',
            'confidence_score': 'mean' if 'confidence_score' in sentiment_df.columns else 'size'
        }).reset_index()
        
        # Count mentions
        mention_counts = sentiment_df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).size()
        daily['mention_count'] = mention_counts.values
        
        daily = daily.rename(columns={'symbol': 'ticker'})
        
        print(f"✓ {len(daily)} daily ticker-sentiment records")
        
        return daily
    
    def calculate_signal(self, sentiment_row, technical_row):
        """Calculate combined trading signal (-1 to 1)"""
        
        # Sentiment signal
        if sentiment_row['mention_count'] < self.profile['min_mentions']:
            sentiment_signal = 0.0
        else:
            sentiment_signal = sentiment_row['sentiment_compound']
            # Adjust by confidence if available
            if 'confidence_score' in sentiment_row and pd.notna(sentiment_row['confidence_score']):
                sentiment_signal *= min(sentiment_row['confidence_score'], 1.0)
        
        # Technical signal (simplified)
        technical_signal = 0.0
        technical_weight = 1.0 - self.profile['sentiment_weight']
        
        if 'RSI' in technical_row and pd.notna(technical_row['RSI']):
            rsi = technical_row['RSI']
            if rsi < 30:
                technical_signal += 0.5
            elif rsi > 70:
                technical_signal -= 0.5
        
        if 'MACD' in technical_row and 'MACD_Signal' in technical_row:
            if pd.notna(technical_row['MACD']) and pd.notna(technical_row['MACD_Signal']):
                if technical_row['MACD'] > technical_row['MACD_Signal']:
                    technical_signal += 0.3
                else:
                    technical_signal -= 0.3
        
        # Combined signal
        combined = (sentiment_signal * self.profile['sentiment_weight'] + 
                   technical_signal * technical_weight)
        
        return combined
    
    def run_backtest(self, sentiment_dir='data/sentiment', initial_capital=10000):
        """Run complete backtest"""
        
        print("\n" + "="*70)
        print("RUNNING SIMPLE BACKTEST")
        print("="*70)
        print(f"Profile: {self.risk_profile}")
        print(f"  Buy threshold: {self.profile['buy_threshold']}")
        print(f"  Sell threshold: {self.profile['sell_threshold']}")
        print(f"  Min confidence: {self.profile['min_confidence']}")
        print(f"  Position size: {self.profile['position_size']*100:.1f}%")
        print(f"  Cash reserve: {self.profile['cash_reserve']*100:.0f}%")
        
        # Load sentiment
        sentiment_df = self.load_sentiment_data(sentiment_dir)
        if sentiment_df.empty:
            print("ERROR: No sentiment data")
            return None
        
        # Aggregate daily
        daily_sentiment = self.aggregate_daily_sentiment(sentiment_df)
        
        # Get tickers
        tickers = daily_sentiment['ticker'].unique().tolist()
        tickers = [t for t in tickers if isinstance(t, str) and t != 'nan']
        print(f"\n✓ Trading universe: {len(tickers)} stocks")
        
        # Set up backtest for 3 MONTHS of data
        sentiment_end = daily_sentiment['date'].max().date()
        sentiment_start = daily_sentiment['date'].min().date()
        
        # Use last 3 months from available data
        from datetime import timedelta
        end_date = str(sentiment_end)
        start_date = str(sentiment_end - timedelta(days=90))  # 3 months back
        
        # Make sure we have data in this range
        if pd.to_datetime(start_date) < daily_sentiment['date'].min():
            start_date = str(sentiment_start)
        
        print(f"\n📅 Backtest Period: {start_date} to {end_date} (3 months)")
        
        config = BacktestConfig(
            initial_capital=initial_capital,
            start_date=start_date,
            end_date=end_date
        )
        
        engine = BacktestEngine(config)
        
        # Download price data
        print("\nDownloading price data...")
        price_data = engine.download_historical_data(tickers, start_date, end_date)
        
        if not price_data:
            print("ERROR: No price data downloaded")
            return None
        
        # Add technical indicators
        print("\nCalculating technical indicators...")
        for ticker in list(price_data.keys()):
            try:
                price_data[ticker] = engine.calculate_technical_indicators(price_data[ticker])
                print(f"  ✓ {ticker}")
            except:
                del price_data[ticker]
        
        # Run backtest day by day
        print("\nRunning backtest...")
        
        all_dates = set()
        for df in price_data.values():
            all_dates.update(df.index)
        all_dates = sorted(list(all_dates))
        
        print(f"Processing {len(all_dates)} trading days...\n")
        
        progress_interval = max(1, len(all_dates) // 10)  # Show 10 progress updates
        
        for i, date in enumerate(all_dates):
            if i % progress_interval == 0:
                print(f"  Progress: {i}/{len(all_dates)} days ({i/len(all_dates)*100:.0f}%)")
            
            # Get current prices
            current_prices = {}
            for ticker in price_data.keys():
                try:
                    if date in price_data[ticker].index:
                        price = price_data[ticker].loc[date, 'Close']
                        if isinstance(price, pd.Series):
                            price = price.iloc[0]
                        current_prices[ticker] = float(price)
                except:
                    continue
            
            # Update positions
            engine.update_positions(current_prices)
            portfolio_value = engine.get_portfolio_value()
            
            # Calculate how much we can invest (respecting cash reserve)
            max_investable = portfolio_value * (1 - self.profile['cash_reserve'])
            currently_invested = sum(pos.value for pos in engine.positions.values())
            available_to_invest = max_investable - currently_invested
            
            # Generate signals
            signals = []
            for ticker in price_data.keys():
                if ticker not in current_prices:
                    continue
                
                # Get sentiment for this ticker up to this date
                ticker_sentiment = daily_sentiment[
                    (daily_sentiment['ticker'] == ticker) & 
                    (daily_sentiment['date'] <= date)
                ]
                
                if ticker_sentiment.empty:
                    continue
                
                latest_sentiment = ticker_sentiment.iloc[-1]
                
                # Check confidence
                if 'confidence_score' in latest_sentiment:
                    if latest_sentiment['confidence_score'] < self.profile['min_confidence']:
                        continue
                
                # Get technical data
                if date not in price_data[ticker].index:
                    continue
                technical_data = price_data[ticker].loc[date]
                
                # Calculate signal
                signal = self.calculate_signal(latest_sentiment, technical_data)
                
                signals.append({
                    'ticker': ticker,
                    'signal': signal,
                    'price': current_prices[ticker]
                })
            
            # Sort by signal strength
            signals.sort(key=lambda x: x['signal'], reverse=True)
            
            # Execute sells first
            for sig in signals:
                if sig['signal'] < self.profile['sell_threshold']:
                    if sig['ticker'] in engine.positions:
                        shares = engine.positions[sig['ticker']].shares
                        engine.execute_sell(date, sig['ticker'], shares, sig['price'])
            
            # Execute buys
            for sig in signals:
                if sig['signal'] > self.profile['buy_threshold']:
                    # Check if we have room for more positions
                    if len(engine.positions) >= self.profile['max_positions']:
                        break
                    
                    # Check if we can still invest more
                    if available_to_invest <= 0:
                        break
                    
                    # Calculate position size
                    position_value = min(
                        portfolio_value * self.profile['position_size'],
                        available_to_invest
                    )
                    
                    shares = int(position_value / sig['price'])
                    if shares > 0:
                        success = engine.execute_buy(date, sig['ticker'], shares, sig['price'])
                        if success:
                            available_to_invest -= shares * sig['price']
            
            # Record portfolio value
            engine.portfolio_value_history.append(portfolio_value)
        
        print(f"\n✓ Backtest complete")
        print(f"✓ Total trades: {len(engine.trades)}")
        print(f"✓ Trading days: {len(all_dates)}")
        
        return engine


def main():
    """Main execution"""
    
    print("="*70)
    print("SIMPLE BACKTEST RUNNER")
    print("="*70)
    
    # Check command line arguments
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
    else:
        mode = 'compare'
    
    profiles = ['conservative', 'moderate', 'aggressive']
    results = {}
    
    if mode == 'compare':
        # Test all profiles
        for profile_name in profiles:
            print("\n" + "="*70)
            print(f"TESTING: {profile_name.upper()}")
            print("="*70)
            
            strategy = SimpleStrategy(risk_profile=profile_name)
            
            engine = strategy.run_backtest(
                sentiment_dir='data/sentiment',
                initial_capital=10000
            )
            
            if engine:
                results[profile_name] = engine
                engine.print_summary()
                
                # Save report
                os.makedirs('data/backtests', exist_ok=True)
                report_path = f"data/backtests/{profile_name}_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                engine.generate_report(report_path)
        
        # Comparison
        if results:
            print("\n" + "="*70)
            print("COMPARISON")
            print("="*70)
            print(f"\n{'Profile':<15} {'Return':<12} {'Sharpe':<10} {'Max DD':<10}")
            print("-"*70)
            
            for name, engine in results.items():
                report = engine.generate_report()
                perf = report['performance']
                print(f"{name:<15} "
                      f"{perf['total_return_pct']:>10.2f}% "
                      f"{perf['sharpe_ratio']:>9.2f} "
                      f"{perf['max_drawdown_pct']:>9.2f}%")
    
    elif mode in profiles:
        # Single profile
        strategy = SimpleStrategy(risk_profile=mode)
        
        engine = strategy.run_backtest(
            sentiment_dir='data/sentiment',
            initial_capital=10000
        )
        
        if engine:
            engine.print_summary()
            
            os.makedirs('data/backtests', exist_ok=True)
            report_path = f"data/backtests/{mode}_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            engine.generate_report(report_path)
    
    else:
        print(f"Unknown mode: {mode}")
        print("Usage:")
        print("  python run_simple_backtest.py compare")
        print("  python run_simple_backtest.py conservative")
        print("  python run_simple_backtest.py moderate")
        print("  python run_simple_backtest.py aggressive")
    
    print("\n" + "="*70)
    print("COMPLETE")
    print("="*70)


if __name__ == "__main__":
    main()