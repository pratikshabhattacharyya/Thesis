"""
validate_every_file.py
Validates EVERY prediction file in recommendations directory
Shows results for all files, even those with 0 buy/sell signals
"""

import os
import json
import glob
import yfinance as yf
from datetime import datetime, timedelta


class ComprehensiveValidator:
    """Validate every single prediction file"""
    
    def __init__(self):
        self.script_dir = os.path.dirname(os.path.abspath(__file__))
        self.thesis_dir = os.path.dirname(self.script_dir)
        self.recommendations_dir = os.path.join(self.thesis_dir, 'data', 'recommendations')
        
        print(f"\n📁 Recommendations directory: {self.recommendations_dir}")
        print(f"📁 Directory exists: {os.path.exists(self.recommendations_dir)}\n")
    
    def get_actual_performance(self, ticker, start_date, days=7):
        """Get actual stock performance"""
        try:
            end_date = start_date + timedelta(days=days+2)
            stock = yf.Ticker(ticker)
            hist = stock.history(start=start_date, end=end_date)
            
            if hist.empty or len(hist) < 2:
                return None
            
            start_price = hist['Close'].iloc[0]
            end_price = hist['Close'].iloc[-1]
            actual_return = (end_price / start_price - 1) * 100
            
            return {
                'start_price': start_price,
                'end_price': end_price,
                'return_pct': actual_return,
                'days': len(hist)
            }
        except Exception as e:
            return None
    
    def validate_single_file(self, file_path, file_num, total_files):
        """Validate a single prediction file"""
        
        filename = os.path.basename(file_path)
        
        print("\n" + "="*70)
        print(f"FILE {file_num}/{total_files}: {filename}")
        print("="*70)
        
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
            
            # Get metadata
            generated_str = data.get('generated_at', '')
            if generated_str:
                file_date = datetime.strptime(generated_str, '%Y-%m-%d %H:%M:%S')
            else:
                file_date = datetime.fromtimestamp(os.path.getmtime(file_path))
            
            days_old = (datetime.now() - file_date).days
            profile = data.get('profile', 'unknown')
            
            print(f"📅 Generated: {file_date.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"⏰ Age: {days_old} days old")
            print(f"🎯 Profile: {profile}")
            
            # Get recommendations
            recommendations = data.get('recommendations', {})
            buy_signals = recommendations.get('buy', [])
            sell_signals = recommendations.get('sell', [])
            hold_signals = recommendations.get('hold', [])
            
            print(f"📊 Signals: {len(buy_signals)} buy, {len(sell_signals)} sell, {len(hold_signals)} hold")
            
            # Check if file is old enough to validate
            if days_old < 1:
                print(f"\n⏳ File is too recent to validate (only {days_old} days old)")
                print("   Need at least 1 day for stock data")
                return {
                    'filename': filename,
                    'profile': profile,
                    'days_old': days_old,
                    'status': 'too_recent',
                    'buy_total': len(buy_signals),
                    'sell_total': len(sell_signals),
                    'hold_total': len(hold_signals)
                }
            
            # Check if file has actionable signals
            if len(buy_signals) == 0 and len(sell_signals) == 0:
                print(f"\n⚠️  No buy/sell signals to validate (only {len(hold_signals)} hold signals)")
                print("   This means all stocks were in the 'neutral' range")
                
                if hold_signals:
                    print(f"\n📊 Sample hold signals (closest to thresholds):")
                    sorted_holds = sorted(hold_signals, key=lambda x: abs(x.get('signal', 0)), reverse=True)
                    for i, signal in enumerate(sorted_holds[:5], 1):
                        ticker = signal.get('ticker', 'Unknown')
                        signal_val = signal.get('signal', 0)
                        sentiment = signal.get('sentiment', 0)
                        print(f"   {i}. {ticker}: signal={signal_val:+.3f}, sentiment={sentiment:+.2f}")
                
                return {
                    'filename': filename,
                    'profile': profile,
                    'days_old': days_old,
                    'status': 'no_signals',
                    'buy_total': 0,
                    'sell_total': 0,
                    'hold_total': len(hold_signals)
                }
            
            print("\n" + "-"*70)
            
            # Validate signals
            results = {'buy': [], 'sell': []}
            
            # Validate buy signals
            if buy_signals:
                print(f"\n📈 VALIDATING {len(buy_signals)} BUY SIGNALS:")
                print(f"{'Ticker':<8} {'Predicted':<10} {'Actual':<10} {'Result':<12} {'Details':<25}")
                print("-"*70)
                
                for signal in buy_signals:
                    ticker = signal.get('ticker', '')
                    predicted_signal = signal.get('signal', 0)
                    
                    actual = self.get_actual_performance(ticker, file_date, 7)
                    
                    if actual:
                        correct = actual['return_pct'] > 0
                        result = "✅ CORRECT" if correct else "❌ WRONG"
                        details = f"{actual['return_pct']:+.2f}% ({actual['days']} days)"
                        
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    "
                              f"{actual['return_pct']:>+7.2f}%  {result:<12} {details:<25}")
                        
                        results['buy'].append({
                            'ticker': ticker,
                            'predicted_signal': predicted_signal,
                            'actual_return': actual['return_pct'],
                            'correct': correct
                        })
                    else:
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    {'N/A':<10} {'⚠️  NO DATA':<12}")
            
            # Validate sell signals
            if sell_signals:
                print(f"\n📉 VALIDATING {len(sell_signals)} SELL SIGNALS:")
                print(f"{'Ticker':<8} {'Predicted':<10} {'Actual':<10} {'Result':<12} {'Details':<25}")
                print("-"*70)
                
                for signal in sell_signals:
                    ticker = signal.get('ticker', '')
                    predicted_signal = signal.get('signal', 0)
                    
                    actual = self.get_actual_performance(ticker, file_date, 7)
                    
                    if actual:
                        correct = actual['return_pct'] < 0
                        result = "✅ CORRECT" if correct else "❌ WRONG"
                        details = f"{actual['return_pct']:+.2f}% ({actual['days']} days)"
                        
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    "
                              f"{actual['return_pct']:>+7.2f}%  {result:<12} {details:<25}")
                        
                        results['sell'].append({
                            'ticker': ticker,
                            'predicted_signal': predicted_signal,
                            'actual_return': actual['return_pct'],
                            'correct': correct
                        })
                    else:
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    {'N/A':<10} {'⚠️  NO DATA':<12}")
            
            # Calculate accuracy
            buy_correct = sum(1 for r in results['buy'] if r['correct'])
            buy_total = len(results['buy'])
            sell_correct = sum(1 for r in results['sell'] if r['correct'])
            sell_total = len(results['sell'])
            
            total_correct = buy_correct + sell_correct
            total_predictions = buy_total + sell_total
            overall_accuracy = (total_correct / total_predictions * 100) if total_predictions > 0 else 0
            
            print(f"\n📊 ACCURACY FOR THIS FILE:")
            if buy_total > 0:
                print(f"  Buy: {buy_correct}/{buy_total} ({buy_correct/buy_total*100:.1f}%)")
                avg_buy_return = sum(r['actual_return'] for r in results['buy']) / len(results['buy'])
                print(f"  Average buy return: {avg_buy_return:+.2f}%")
            if sell_total > 0:
                print(f"  Sell: {sell_correct}/{sell_total} ({sell_correct/sell_total*100:.1f}%)")
                avg_sell_return = sum(r['actual_return'] for r in results['sell']) / len(results['sell'])
                print(f"  Average sell return: {avg_sell_return:+.2f}%")
            print(f"  Overall: {total_correct}/{total_predictions} ({overall_accuracy:.1f}%)")
            
            return {
                'filename': filename,
                'profile': profile,
                'days_old': days_old,
                'status': 'validated',
                'buy_correct': buy_correct,
                'buy_total': buy_total,
                'sell_correct': sell_correct,
                'sell_total': sell_total,
                'total_correct': total_correct,
                'total_predictions': total_predictions,
                'overall_accuracy': overall_accuracy,
                'hold_total': len(hold_signals),
                'results': results
            }
            
        except Exception as e:
            print(f"\n❌ ERROR reading/validating file: {e}")
            import traceback
            traceback.print_exc()
            return {
                'filename': filename,
                'status': 'error',
                'error': str(e)
            }
    
    def run_comprehensive_validation(self):
        """Validate every single file"""
        
        print("\n" + "="*70)
        print("COMPREHENSIVE VALIDATION - ALL FILES")
        print("="*70)
        
        if not os.path.exists(self.recommendations_dir):
            print(f"\n❌ Directory not found: {self.recommendations_dir}")
            return
        
        # Find ALL prediction files
        pattern = os.path.join(self.recommendations_dir, "forward_30day_*.json")
        files = glob.glob(pattern)
        
        if not files:
            print(f"\n❌ No prediction files found")
            print(f"Searched: {pattern}")
            return
        
        # Sort by date (newest first)
        files.sort(key=os.path.getmtime, reverse=True)
        
        print(f"\nFound {len(files)} prediction file(s)")
        print("Processing each one...\n")
        
        # Validate each file
        all_results = []
        for i, file_path in enumerate(files, 1):
            result = self.validate_single_file(file_path, i, len(files))
            all_results.append(result)
        
        # Print comprehensive summary
        self.print_comprehensive_summary(all_results)
        
        # Save detailed report
        self.save_comprehensive_report(all_results)
    
    def print_comprehensive_summary(self, all_results):
        """Print comprehensive summary of all validations"""
        
        print("\n" + "="*70)
        print("COMPREHENSIVE SUMMARY - ALL FILES")
        print("="*70 + "\n")
        
        # Categorize results
        validated = [r for r in all_results if r.get('status') == 'validated']
        no_signals = [r for r in all_results if r.get('status') == 'no_signals']
        too_recent = [r for r in all_results if r.get('status') == 'too_recent']
        errors = [r for r in all_results if r.get('status') == 'error']
        
        print(f"📊 FILE STATUS BREAKDOWN:")
        print(f"  Total files: {len(all_results)}")
        print(f"  ✅ Validated (with signals): {len(validated)}")
        print(f"  ⚠️  No buy/sell signals: {len(no_signals)}")
        print(f"  ⏳ Too recent: {len(too_recent)}")
        print(f"  ❌ Errors: {len(errors)}")
        
        # Aggregate statistics for validated files
        if validated:
            total_buy_correct = sum(r['buy_correct'] for r in validated)
            total_buy = sum(r['buy_total'] for r in validated)
            total_sell_correct = sum(r['sell_correct'] for r in validated)
            total_sell = sum(r['sell_total'] for r in validated)
            total_correct = sum(r['total_correct'] for r in validated)
            total_predictions = sum(r['total_predictions'] for r in validated)
            
            print(f"\n📈 AGGREGATE ACCURACY (Validated Files Only):")
            print(f"  Total predictions: {total_predictions}")
            print(f"  Correct predictions: {total_correct}")
            print(f"  Overall accuracy: {total_correct/total_predictions*100 if total_predictions > 0 else 0:.1f}%")
            print(f"\n  Buy signals: {total_buy_correct}/{total_buy} ({total_buy_correct/total_buy*100 if total_buy > 0 else 0:.1f}%)")
            print(f"  Sell signals: {total_sell_correct}/{total_sell} ({total_sell_correct/total_sell*100 if total_sell > 0 else 0:.1f}%)")
            
            # Comparison to random
            overall_acc = total_correct/total_predictions*100 if total_predictions > 0 else 0
            if overall_acc > 50:
                print(f"\n  ✅ {overall_acc - 50:.1f}% better than random (50%)!")
            elif overall_acc < 50:
                print(f"\n  ⚠️  {50 - overall_acc:.1f}% worse than random (50%)")
            else:
                print(f"\n  = Same as random guessing (50%)")
            
            # Calculate hypothetical returns
            all_buy_returns = []
            for r in validated:
                if 'results' in r and 'buy' in r['results']:
                    all_buy_returns.extend([b['actual_return'] for b in r['results']['buy']])
            
            if all_buy_returns:
                avg_return = sum(all_buy_returns) / len(all_buy_returns)
                total_return = sum(all_buy_returns)
                print(f"\n💰 HYPOTHETICAL PORTFOLIO (All Buy Signals):")
                print(f"  Total return: {total_return:+.2f}%")
                print(f"  Average per stock: {avg_return:+.2f}%")
                print(f"  Number of buys: {len(all_buy_returns)}")
        
        # Detailed file-by-file results
        print(f"\n📋 DETAILED RESULTS BY FILE:")
        print(f"\n{'Status':<12} {'Profile':<14} {'Age':<8} {'Buy':<10} {'Sell':<10} {'Accuracy':<10} {'Filename'}")
        print("-"*70)
        
        for r in all_results:
            status_icon = {
                'validated': '✅ Valid',
                'no_signals': '⚠️  NoSig',
                'too_recent': '⏳ Recent',
                'error': '❌ Error'
            }.get(r.get('status', 'unknown'), '❓ Unknown')
            
            profile = r.get('profile', 'N/A')
            days = f"{r.get('days_old', 0)}d"
            
            if r.get('status') == 'validated':
                buy_str = f"{r['buy_correct']}/{r['buy_total']}"
                sell_str = f"{r['sell_correct']}/{r['sell_total']}"
                acc_str = f"{r['overall_accuracy']:.1f}%"
            else:
                buy_str = f"0/{r.get('buy_total', 0)}"
                sell_str = f"0/{r.get('sell_total', 0)}"
                acc_str = "N/A"
            
            filename = r['filename'][:40]  # Truncate if too long
            
            print(f"{status_icon:<12} {profile:<14} {days:<8} {buy_str:<10} {sell_str:<10} {acc_str:<10} {filename}")
        
        # Profile comparison
        if validated:
            print(f"\n📊 ACCURACY BY RISK PROFILE:")
            profile_stats = {}
            for r in validated:
                profile = r['profile']
                if profile not in profile_stats:
                    profile_stats[profile] = {'correct': 0, 'total': 0, 'files': 0}
                profile_stats[profile]['correct'] += r['total_correct']
                profile_stats[profile]['total'] += r['total_predictions']
                profile_stats[profile]['files'] += 1
            
            for profile in sorted(profile_stats.keys()):
                stats = profile_stats[profile]
                acc = stats['correct'] / stats['total'] * 100 if stats['total'] > 0 else 0
                print(f"  {profile.upper():12s}: {stats['correct']}/{stats['total']} ({acc:.1f}%) - {stats['files']} file(s)")
        
        print("\n" + "="*70 + "\n")
    
    def save_comprehensive_report(self, all_results):
        """Save comprehensive validation report"""
        output_dir = os.path.join(self.thesis_dir, 'data', 'validation')
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = os.path.join(output_dir, f"comprehensive_validation_{timestamp}.json")
        
        report = {
            'validated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_files': len(all_results),
            'results': all_results
        }
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"💾 Comprehensive report saved to: {output_file}")


def main():
    """Main execution"""
    validator = ComprehensiveValidator()
    validator.run_comprehensive_validation()


if __name__ == "__main__":
    main()