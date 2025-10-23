"""
Comprehensive Backtesting & Forward Testing System
Tests multiple timeframes: 30-day, optimal entry, 7-day, and forward predictions
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import os
import glob
import sys
from collections import defaultdict

try:
    from backtesting_engine import BacktestEngine, BacktestConfig
except ImportError:
    print("ERROR: Cannot find backtesting_engine.py")
    sys.exit(1)


class MultiPeriodBacktest:
    """
    Backtesting system that tests multiple entry points and provides forward predictions
    """
    
    def __init__(self, risk_profile='moderate'):
        # Risk profiles
        profiles = {
            'conservative': {
                'sentiment_weight': 0.60,
                'min_confidence': 0.50,
                'min_mentions': 3,
                'position_size': 0.08,
                'max_positions': 8,
                'cash_reserve': 0.20,
                'buy_threshold': 0.15,
                'sell_threshold': -0.12,
                'holding_period': 7
            },
            'moderate': {
                'sentiment_weight': 0.65,
                'min_confidence': 0.55,
                'min_mentions': 2,
                'position_size': 0.10,
                'max_positions': 10,
                'cash_reserve': 0.15,
                'buy_threshold': 0.05,
                'sell_threshold': -0.05,
                'holding_period': 5
            },
            'aggressive': {
                'sentiment_weight': 0.70,
                'min_confidence': 0.50,
                'min_mentions': 1,
                'position_size': 0.12,
                'max_positions': 10,
                'cash_reserve': 0.10,
                'buy_threshold': 0.08,
                'sell_threshold': -0.08,
                'holding_period': 3
            }
        }
        
        self.profile = profiles.get(risk_profile, profiles['moderate'])
        self.risk_profile = risk_profile
        self.position_entry_dates = {}
    
    def load_sentiment_data(self, sentiment_dir='data/sentiment'):
        """Load all sentiment files with proper date handling"""
        print("\n📊 Loading sentiment data...")
        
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
            combined = combined.sort_values('date')
        else:
            print("  ⚠️  No date column found")
            return pd.DataFrame()
        
        print(f"\n✓ Total: {len(combined):,} records")
        print(f"✓ Tickers: {combined['symbol'].nunique()}")
        print(f"✓ Date range: {combined['date'].min().date()} to {combined['date'].max().date()}")
        
        return combined
    
    def aggregate_daily_sentiment(self, sentiment_df):
        """Aggregate sentiment by ticker and day"""
        daily = sentiment_df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).agg({
            'sentiment_compound': 'mean',
            'confidence_score': 'mean' if 'confidence_score' in sentiment_df.columns else 'size'
        }).reset_index()
        
        mention_counts = sentiment_df.groupby(['symbol', pd.Grouper(key='date', freq='D')]).size()
        daily['mention_count'] = mention_counts.values
        daily = daily.rename(columns={'symbol': 'ticker'})
        
        return daily
    
    def calculate_signal(self, sentiment_row, technical_row):
        """Calculate trading signal"""
        # Sentiment component
        if sentiment_row['mention_count'] < self.profile['min_mentions']:
            sentiment_signal = 0.0
        else:
            sentiment_signal = sentiment_row['sentiment_compound']
            if 'confidence_score' in sentiment_row and pd.notna(sentiment_row['confidence_score']):
                confidence = min(sentiment_row['confidence_score'], 1.0)
                sentiment_signal *= (0.5 + 0.5 * confidence)
        
        # Technical component
        technical_signal = 0.0
        technical_weight = 1.0 - self.profile['sentiment_weight']
        technical_count = 0
        
        if 'RSI' in technical_row and pd.notna(technical_row['RSI']):
            rsi = technical_row['RSI']
            if rsi < 30:
                technical_signal += 0.6
            elif rsi < 40:
                technical_signal += 0.3
            elif rsi > 70:
                technical_signal -= 0.6
            elif rsi > 60:
                technical_signal -= 0.3
            technical_count += 1
        
        if 'MACD' in technical_row and 'MACD_Signal' in technical_row:
            if pd.notna(technical_row['MACD']) and pd.notna(technical_row['MACD_Signal']):
                macd_diff = technical_row['MACD'] - technical_row['MACD_Signal']
                technical_signal += max(-0.4, min(0.4, macd_diff / 10))
                technical_count += 1
        
        if 'SMA_20' in technical_row and 'SMA_50' in technical_row and 'Close' in technical_row:
            if pd.notna(technical_row['SMA_20']) and pd.notna(technical_row['SMA_50']):
                close = technical_row['Close']
                if isinstance(close, pd.Series):
                    close = close.iloc[0]
                sma_20 = technical_row['SMA_20']
                sma_50 = technical_row['SMA_50']
                
                if sma_20 > sma_50 and close > sma_20:
                    technical_signal += 0.3
                elif sma_20 < sma_50 and close < sma_20:
                    technical_signal -= 0.3
                technical_count += 1
        
        if technical_count > 0:
            technical_signal = technical_signal / technical_count
        
        combined = (sentiment_signal * self.profile['sentiment_weight'] + 
                   technical_signal * technical_weight)
        
        return max(-1.0, min(1.0, combined))
    
    def run_backtest_period(self, start_date, end_date, daily_sentiment, price_data, 
                           initial_capital=10000, period_name=""):
        """Run backtest for a specific period"""
        
        print(f"\n{'='*70}")
        print(f"BACKTEST: {period_name}")
        print(f"📅 Period: {start_date} to {end_date}")
        print(f"{'='*70}")
        
        config = BacktestConfig(
            initial_capital=initial_capital,
            start_date=str(start_date),
            end_date=str(end_date)
        )
        
        engine = BacktestEngine(config)
        self.position_entry_dates = {}
        
        # Get trading dates
        all_dates = set()
        for df in price_data.values():
            all_dates.update(df.index)
        all_dates = sorted([d for d in all_dates if start_date <= d.date() <= end_date])
        
        if not all_dates:
            print("⚠️  No trading days in this period")
            return None
        
        print(f"Processing {len(all_dates)} trading days...")
        
        for date in all_dates:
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
            
            engine.update_positions(current_prices)
            portfolio_value = engine.get_portfolio_value()
            
            max_investable = portfolio_value * (1 - self.profile['cash_reserve'])
            currently_invested = sum(pos.value for pos in engine.positions.values())
            available_to_invest = max(0, max_investable - currently_invested)
            
            # Generate signals
            signals = []
            for ticker in price_data.keys():
                if ticker not in current_prices:
                    continue
                
                lookback_date = date - pd.Timedelta(days=7)
                ticker_sentiment = daily_sentiment[
                    (daily_sentiment['ticker'] == ticker) & 
                    (daily_sentiment['date'] >= lookback_date) &
                    (daily_sentiment['date'] <= date)
                ]
                
                if ticker_sentiment.empty:
                    continue
                
                sentiment_row = {
                    'sentiment_compound': ticker_sentiment['sentiment_compound'].mean(),
                    'confidence_score': ticker_sentiment['confidence_score'].mean() if 'confidence_score' in ticker_sentiment.columns else 0.5,
                    'mention_count': ticker_sentiment['mention_count'].sum()
                }
                
                if sentiment_row['confidence_score'] < self.profile['min_confidence']:
                    continue
                
                if date not in price_data[ticker].index:
                    continue
                technical_data = price_data[ticker].loc[date]
                
                signal = self.calculate_signal(pd.Series(sentiment_row), technical_data)
                
                signals.append({
                    'ticker': ticker,
                    'signal': signal,
                    'price': current_prices[ticker]
                })
            
            signals.sort(key=lambda x: x['signal'], reverse=True)
            
            # Execute sells
            for ticker in list(engine.positions.keys()):
                if ticker in self.position_entry_dates:
                    days_held = (date - self.position_entry_dates[ticker]).days
                    if days_held < self.profile['holding_period']:
                        continue
                
                ticker_signal = next((s for s in signals if s['ticker'] == ticker), None)
                if ticker_signal and ticker_signal['signal'] < self.profile['sell_threshold']:
                    shares = engine.positions[ticker].shares
                    engine.execute_sell(date, ticker, shares, current_prices[ticker])
                    if ticker in self.position_entry_dates:
                        del self.position_entry_dates[ticker]
            
            # Execute buys
            if len(engine.positions) < self.profile['max_positions'] and available_to_invest > 100:
                for sig in signals[:5]:
                    if sig['ticker'] in engine.positions:
                        continue
                    
                    if sig['signal'] > self.profile['buy_threshold']:
                        if len(engine.positions) >= self.profile['max_positions']:
                            break
                        if available_to_invest <= 100:
                            break
                        
                        position_value = min(
                            portfolio_value * self.profile['position_size'],
                            available_to_invest
                        )
                        
                        shares = int(position_value / sig['price'])
                        if shares > 0:
                            success = engine.execute_buy(date, sig['ticker'], shares, sig['price'])
                            if success:
                                self.position_entry_dates[sig['ticker']] = date
                                available_to_invest -= shares * sig['price']
            
            engine.portfolio_value_history.append(portfolio_value)
        
        return engine
    
    def find_optimal_entry(self, start_date, end_date, daily_sentiment, price_data, initial_capital=10000):
        """Find the best entry point between start and end dates"""
        
        print(f"\n{'='*70}")
        print(f"FINDING OPTIMAL ENTRY POINT")
        print(f"📅 Testing range: {start_date} to {end_date}")
        print(f"{'='*70}")
        
        test_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        results = []
        
        for test_date in test_dates:
            engine = self.run_backtest_period(
                test_date.date(),
                datetime.now().date(),
                daily_sentiment,
                price_data,
                initial_capital,
                period_name=f"Entry: {test_date.date()}"
            )
            
            if engine and engine.portfolio_value_history:
                final_value = engine.portfolio_value_history[-1]
                returns = ((final_value / initial_capital) - 1) * 100
                
                results.append({
                    'entry_date': test_date.date(),
                    'final_value': final_value,
                    'return_pct': returns,
                    'engine': engine
                })
        
        if not results:
            print("⚠️  No valid entry points found")
            return None
        
        # Find best performer
        best = max(results, key=lambda x: x['return_pct'])
        
        print(f"\n{'='*70}")
        print(f"OPTIMAL ENTRY ANALYSIS")
        print(f"{'='*70}")
        print(f"\n🎯 Best Entry Date: {best['entry_date']}")
        print(f"💰 Return: {best['return_pct']:.2f}%")
        print(f"📊 Final Value: ${best['final_value']:,.2f}")
        
        return best
    
    def generate_forward_predictions(self, daily_sentiment, price_data):
        """Generate predictions for next week"""
        
        print(f"\n{'='*70}")
        print(f"FORWARD PREDICTIONS (NEXT WEEK)")
        print(f"{'='*70}")
        
        today = datetime.now().date()
        recommendations = {'buy': [], 'sell': [], 'hold': []}
        
        # Analyze each ticker
        for ticker in daily_sentiment['ticker'].unique():
            if ticker not in price_data:
                continue
            
            # Get recent sentiment (last 7 days)
            lookback_date = pd.Timestamp(today) - pd.Timedelta(days=7)
            recent_sentiment = daily_sentiment[
                (daily_sentiment['ticker'] == ticker) &
                (daily_sentiment['date'] >= lookback_date)
            ]
            
            if recent_sentiment.empty:
                continue
            
            sentiment_row = {
                'sentiment_compound': recent_sentiment['sentiment_compound'].mean(),
                'confidence_score': recent_sentiment['confidence_score'].mean() if 'confidence_score' in recent_sentiment.columns else 0.5,
                'mention_count': recent_sentiment['mention_count'].sum()
            }
            
            if sentiment_row['confidence_score'] < self.profile['min_confidence']:
                continue
            
            # Get latest technical data
            latest_date = price_data[ticker].index[-1]
            technical_data = price_data[ticker].loc[latest_date]
            
            signal = self.calculate_signal(pd.Series(sentiment_row), technical_data)
            
            latest_price = technical_data['Close']
            if isinstance(latest_price, pd.Series):
                latest_price = latest_price.iloc[0]
            
            recommendation = {
                'ticker': ticker,
                'signal': signal,
                'sentiment': sentiment_row['sentiment_compound'],
                'confidence': sentiment_row['confidence_score'],
                'mentions': int(sentiment_row['mention_count']),
                'current_price': float(latest_price),
                'date': str(latest_date.date())
            }
            
            if signal > self.profile['buy_threshold']:
                recommendations['buy'].append(recommendation)
            elif signal < self.profile['sell_threshold']:
                recommendations['sell'].append(recommendation)
            else:
                recommendations['hold'].append(recommendation)
        
        # Sort by signal strength
        recommendations['buy'].sort(key=lambda x: x['signal'], reverse=True)
        recommendations['sell'].sort(key=lambda x: x['signal'])
        
        print(f"\n🟢 BUY Signals: {len(recommendations['buy'])}")
        for rec in recommendations['buy'][:5]:
            print(f"   {rec['ticker']}: Signal={rec['signal']:.3f}, Price=${rec['current_price']:.2f}")
        
        print(f"\n🔴 SELL Signals: {len(recommendations['sell'])}")
        for rec in recommendations['sell'][:5]:
            print(f"   {rec['ticker']}: Signal={rec['signal']:.3f}, Price=${rec['current_price']:.2f}")
        
        return recommendations
    
    def run_full_analysis(self, sentiment_dir='data/sentiment', initial_capital=10000):
        """Run complete multi-period analysis"""
        
        print(f"\n{'='*70}")
        print(f"MULTI-PERIOD BACKTEST & FORWARD PREDICTIONS")
        print(f"Profile: {self.risk_profile.upper()}")
        print(f"{'='*70}")
        
        # Load data
        sentiment_df = self.load_sentiment_data(sentiment_dir)
        if sentiment_df.empty:
            print("ERROR: No sentiment data")
            return None
        
        daily_sentiment = self.aggregate_daily_sentiment(sentiment_df)
        
        # Get tickers
        tickers = daily_sentiment['ticker'].unique().tolist()
        tickers = [t for t in tickers if isinstance(t, str) and t != 'nan']
        
        # Determine date ranges
        today = datetime.now().date()
        date_30_days_ago = today - timedelta(days=30)
        date_7_days_ago = today - timedelta(days=7)
        
        # Download price data
        print(f"\n📈 Downloading price data for {len(tickers)} tickers...")
        from backtesting_engine import BacktestEngine, BacktestConfig
        temp_engine = BacktestEngine()
        price_data = temp_engine.download_historical_data(tickers, str(date_30_days_ago), str(today))
        
        if not price_data:
            print("ERROR: No price data")
            return None
        
        # Add technical indicators
        print(f"\n📊 Calculating technical indicators...")
        for ticker in list(price_data.keys()):
            try:
                price_data[ticker] = temp_engine.calculate_technical_indicators(price_data[ticker])
            except:
                del price_data[ticker]
        
        results = {}
        
        # 1. 30-Day Backtest
        engine_30 = self.run_backtest_period(
            date_30_days_ago,
            today,
            daily_sentiment,
            price_data,
            initial_capital,
            "30-DAY BACKTEST"
        )
        if engine_30:
            results['30_day'] = engine_30
        
        # 2. Optimal Entry
        optimal = self.find_optimal_entry(
            date_30_days_ago,
            date_7_days_ago,
            daily_sentiment,
            price_data,
            initial_capital
        )
        if optimal:
            results['optimal'] = optimal['engine']
            results['optimal_date'] = optimal['entry_date']
            results['optimal_return'] = optimal['return_pct']
        
        # 3. 7-Day Backtest
        engine_7 = self.run_backtest_period(
            date_7_days_ago,
            today,
            daily_sentiment,
            price_data,
            initial_capital,
            "7-DAY BACKTEST"
        )
        if engine_7:
            results['7_day'] = engine_7
        
        # 4. Forward Predictions
        forward_recs = self.generate_forward_predictions(daily_sentiment, price_data)
        results['forward'] = forward_recs
        
        # Print comparison
        self.print_comparison(results, initial_capital)
        
        # Save results
        self.save_results(results)
        
        return results
    
    def print_comparison(self, results, initial_capital):
        """Print comparison of all backtest periods"""
        
        print(f"\n{'='*70}")
        print(f"PERFORMANCE COMPARISON")
        print(f"{'='*70}")
        
        print(f"\n{'Period':<25} {'Return':<12} {'Final Value':<15} {'Trades':<8}")
        print("-" * 70)
        
        if '30_day' in results:
            engine = results['30_day']
            if engine.portfolio_value_history:
                final = engine.portfolio_value_history[-1]
                ret = ((final / initial_capital) - 1) * 100
                print(f"{'30-Day Entry':<25} {ret:>10.2f}% ${final:>12,.2f} {len(engine.trades):>6}")
        
        if 'optimal' in results:
            engine = results['optimal']
            if engine.portfolio_value_history:
                final = engine.portfolio_value_history[-1]
                ret = ((final / initial_capital) - 1) * 100
                opt_date = results.get('optimal_date', 'N/A')
                print(f"{'Optimal Entry (' + str(opt_date) + ')':<25} {ret:>10.2f}% ${final:>12,.2f} {len(engine.trades):>6}")
        
        if '7_day' in results:
            engine = results['7_day']
            if engine.portfolio_value_history:
                final = engine.portfolio_value_history[-1]
                ret = ((final / initial_capital) - 1) * 100
                print(f"{'7-Day Entry':<25} {ret:>10.2f}% ${final:>12,.2f} {len(engine.trades):>6}")
        
        print("-" * 70)
        
        # Forward predictions summary
        if 'forward' in results:
            forward = results['forward']
            print(f"\n📈 Forward Predictions (Next Week):")
            print(f"   🟢 Buy signals: {len(forward['buy'])}")
            print(f"   🔴 Sell signals: {len(forward['sell'])}")
            print(f"   ⚪ Hold signals: {len(forward['hold'])}")
    
    def save_results(self, results):
        """Save all results to files"""
        
        os.makedirs('data/backtests', exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save individual backtest reports
        for period_name, engine in results.items():
            if period_name == 'forward' or period_name in ['optimal_date', 'optimal_return']:
                continue
            
            if hasattr(engine, 'generate_report'):
                report_path = f"data/backtests/{self.risk_profile}_{period_name}_{timestamp}.json"
                engine.generate_report(report_path)
        
        # Save forward predictions
        if 'forward' in results:
            forward_path = f"data/recommendations/forward_predictions_{timestamp}.json"
            os.makedirs('data/recommendations', exist_ok=True)
            with open(forward_path, 'w') as f:
                json.dump(results['forward'], f, indent=2, default=str)
            print(f"\n💾 Forward predictions saved to: {forward_path}")


def main():
    """Main execution"""
    
    print("="*70)
    print("COMPREHENSIVE BACKTESTING & FORWARD TESTING")
    print("="*70)
    
    # Select profile
    if len(sys.argv) > 1:
        profile = sys.argv[1].lower()
        if profile not in ['conservative', 'moderate', 'aggressive']:
            print(f"Invalid profile: {profile}")
            print("Usage: python run_multi_backtest.py [conservative|moderate|aggressive]")
            return
    else:
        profile = 'moderate'
    
    # Run analysis
    analyzer = MultiPeriodBacktest(risk_profile=profile)
    results = analyzer.run_full_analysis(
        sentiment_dir='data/sentiment',
        initial_capital=10000
    )
    
    if results:
        print(f"\n{'='*70}")
        print(f"ANALYSIS COMPLETE")
        print(f"{'='*70}")
        print(f"\n✓ Tested 3 historical entry points")
        print(f"✓ Found optimal entry timing")
        print(f"✓ Generated forward predictions")
        print(f"✓ Results saved to data/backtests/ and data/recommendations/")
    
    print(f"\n{'='*70}\n")


if __name__ == "__main__":
    main()