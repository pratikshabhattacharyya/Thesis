"""
Validates prediction file in recommendations directory
"""

import os
import json
import glob
import yfinance as yf
from datetime import datetime, timedelta
from pathlib import Path


class ComprehensiveValidator:
    """Validate prediction file"""

    def __init__(self):
        self.script_dir = os.path.dirname(os.path.abspath(__file__))
        self.thesis_dir = os.path.dirname(self.script_dir)

        default_dir = os.path.join(self.thesis_dir, 'data', 'recommendations')
        test_fallback = os.path.join(self.thesis_dir, 'testing', 'data', 'recommendations')
        self.recommendations_dir = os.getenv('RECS_DIR', default_dir)

        if (not os.path.exists(self.recommendations_dir)) and os.path.exists(test_fallback):
            self.recommendations_dir = test_fallback

        print(f"\nRecommendations directory: {self.recommendations_dir}")
        print(f"Directory exists: {os.path.exists(self.recommendations_dir)}\n")

        self.pattern = os.getenv('RECS_GLOB', 'forward_30day_*.json')

        self.min_age_hours = float(os.getenv('MIN_AGE_HOURS', '24'))

    def get_actual_performance(self, ticker, start_date, days=7):
        """Get actual stock performance"""
        try:
            end_date = start_date + timedelta(days=days + 2)  # extra for weekends/holidays
            stock = yf.Ticker(ticker)
            hist = stock.history(start=start_date, end=end_date)

            if hist.empty or len(hist) < 2:
                return None

            start_price = hist['Close'].iloc[0]
            end_price = hist['Close'].iloc[-1]
            actual_return = (end_price / start_price - 1) * 100

            return {
                'start_price': float(start_price),
                'end_price': float(end_price),
                'return_pct': float(actual_return),
                'days': int(len(hist))
            }
        except Exception:
            return None

    def validate_single_file(self, file_path, file_num, total_files):
        """Validate prediction file"""
        filename = os.path.basename(file_path)

        print("\n" + "=" * 70)
        print(f"FILE {file_num}/{total_files}: {filename}")
        print("=" * 70)

        try:
            with open(file_path, 'r') as f:
                data = json.load(f)

            # Get metadata
            generated_str = data.get('generated_at', '')
            if generated_str:
                file_date = datetime.strptime(generated_str, '%Y-%m-%d %H:%M:%S')
            else:
                file_date = datetime.fromtimestamp(os.path.getmtime(file_path))

            age_td = datetime.now() - file_date
            days_old = age_td.days
            hours_old = age_td.total_seconds() / 3600.0
            profile = data.get('profile', 'unknown')

            print(f"Generated: {file_date.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"Age: {days_old} days ({hours_old:.1f} hours) old")
            print(f"Profile: {profile}")

            # Get recommendations
            recommendations = data.get('recommendations', {})
            buy_signals = recommendations.get('buy', [])
            sell_signals = recommendations.get('sell', [])
            hold_signals = recommendations.get('hold', [])

            print(f"Signals: {len(buy_signals)} buy, {len(sell_signals)} sell, {len(hold_signals)} hold")

            if hours_old < self.min_age_hours:
                print(f"\n⏳ File is too recent to validate ({hours_old:.1f}h old)")
                print(f"   Need at least {self.min_age_hours:.0f} hours for stock data (override with MIN_AGE_HOURS).")
                return {
                    'filename': filename,
                    'profile': profile,
                    'days_old': days_old,
                    'status': 'too_recent',
                    'buy_total': len(buy_signals),
                    'sell_total': len(sell_signals),
                    'hold_total': len(hold_signals)
                }

            # No changing signals
            if len(buy_signals) == 0 and len(sell_signals) == 0:
                print(f"\nNo buy/sell signals to validate (only {len(hold_signals)} hold signals)")

                if hold_signals:
                    print(f"\n📊 Sample hold signals:")
                    sorted_holds = sorted(hold_signals, key=lambda x: abs(x.get('signal', 0.0)), reverse=True)
                    for i, signal in enumerate(sorted_holds[:5], 1):
                        ticker = signal.get('ticker', 'Unknown')
                        signal_val = signal.get('signal', 0.0)
                        sentiment = signal.get('sentiment', 0.0)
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

            print("\n" + "-" * 70)

            # Validate signals
            results = {'buy': [], 'sell': []}

            # Validate buys
            if buy_signals:
                print(f"\nVALIDATING {len(buy_signals)} BUY SIGNALS:")
                print(f"{'Ticker':<8} {'Predicted':<10} {'Actual':<10} {'Result':<12} {'Details':<25}")
                print("-" * 70)

                for signal in buy_signals:
                    ticker = signal.get('ticker', '')
                    predicted_signal = float(signal.get('signal', 0.0))

                    actual = self.get_actual_performance(ticker, file_date, 7)
                    if actual:
                        correct = actual['return_pct'] > 0
                        result = "CORRECT" if correct else "WRONG"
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
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    {'N/A':<10} {' NO DATA':<12}")

            # Validate sells
            if sell_signals:
                print(f"\nVALIDATING {len(sell_signals)} SELL SIGNALS:")
                print(f"{'Ticker':<8} {'Predicted':<10} {'Actual':<10} {'Result':<12} {'Details':<25}")
                print("-" * 70)

                for signal in sell_signals:
                    ticker = signal.get('ticker', '')
                    predicted_signal = float(signal.get('signal', 0.0))

                    actual = self.get_actual_performance(ticker, file_date, 7)
                    if actual:
                        correct = actual['return_pct'] < 0
                        result = "CORRECT" if correct else "WRONG"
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
                        print(f"{ticker:<8} {predicted_signal:>+6.3f}    {'N/A':<10} {' NO DATA':<12}")

            # Accuracy
            buy_correct = sum(1 for r in results['buy'] if r['correct'])
            buy_total = len(results['buy'])
            sell_correct = sum(1 for r in results['sell'] if r['correct'])
            sell_total = len(results['sell'])
            total_correct = buy_correct + sell_correct
            total_predictions = buy_total + sell_total
            overall_accuracy = (total_correct / total_predictions * 100) if total_predictions > 0 else 0.0

            print(f"\n📊 ACCURACY FOR THIS FILE:")
            if buy_total > 0:
                print(f"  Buy: {buy_correct}/{buy_total} ({buy_correct / buy_total * 100:.1f}%)")
                avg_buy_return = sum(r['actual_return'] for r in results['buy']) / buy_total
                print(f"  Average buy return: {avg_buy_return:+.2f}%")
            if sell_total > 0:
                print(f"  Sell: {sell_correct}/{sell_total} ({sell_correct / sell_total * 100:.1f}%)")
                avg_sell_return = sum(r['actual_return'] for r in results['sell']) / sell_total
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
            print(f"\nERROR reading/validating file: {e}")
            import traceback
            traceback.print_exc()
            return {
                'filename': filename,
                'status': 'error',
                'error': str(e)
            }

    def run_comprehensive_validation(self):
        """Validate file"""

        print("\n" + "=" * 70)
        print("COMPREHENSIVE VALIDATION - ALL FILES")
        print("=" * 70)

        if not os.path.exists(self.recommendations_dir):
            print(f"\nDirectory not found: {self.recommendations_dir}")
            return

        rec_dir = Path(self.recommendations_dir)
        pat = self.pattern
        files = sorted({str(p) for p in rec_dir.rglob(pat)}, key=os.path.getmtime, reverse=True)

        if not files:
            fallback = sorted({str(p) for p in rec_dir.rglob("*.json")}, key=os.path.getmtime, reverse=True)
            print(f"\nNo prediction files found")
            print(f"Searched recursively under: {self.recommendations_dir}")
            print(f"Pattern: {pat}")
            if fallback:
                print(f"\nFound {len(fallback)} JSON file(s) with a broader pattern (*.json).")
                print(f"Try running with: RECS_GLOB='*.json'")
            return

        print(f"\nFound {len(files)} prediction file(s)")
        print("Processing each file\n")

        all_results = []
        for i, file_path in enumerate(files, 1):
            result = self.validate_single_file(file_path, i, len(files))
            all_results.append(result)

        self.print_comprehensive_summary(all_results)
        self.save_comprehensive_report(all_results)

    def print_comprehensive_summary(self, all_results):
        """Print summary of all validations"""

        print("\n" + "=" * 70)
        print("COMPREHENSIVE SUMMARY - ALL FILES")
        print("=" * 70 + "\n")

        validated = [r for r in all_results if r.get('status') == 'validated']
        no_signals = [r for r in all_results if r.get('status') == 'no_signals']
        too_recent = [r for r in all_results if r.get('status') == 'too_recent']
        errors = [r for r in all_results if r.get('status') == 'error']

        print(f"FILE STATUS BREAKDOWN:")
        print(f"  Total files: {len(all_results)}")
        print(f"Validated (with signals): {len(validated)}")
        print(f"No buy/sell signals: {len(no_signals)}")
        print(f"Too recent: {len(too_recent)}")
        print(f"Errors: {len(errors)}")

        if validated:
            total_buy_correct = sum(r['buy_correct'] for r in validated)
            total_buy = sum(r['buy_total'] for r in validated)
            total_sell_correct = sum(r['sell_correct'] for r in validated)
            total_sell = sum(r['sell_total'] for r in validated)
            total_correct = sum(r['total_correct'] for r in validated)
            total_predictions = sum(r['total_predictions'] for r in validated)

            print(f"\nAGGREGATE ACCURACY (Validated Files Only):")
            print(f"  Total predictions: {total_predictions}")
            print(f"  Correct predictions: {total_correct}")
            print(f"  Overall accuracy: {total_correct / total_predictions * 100 if total_predictions > 0 else 0:.1f}%")

            print(f"\n  Buy signals: {total_buy_correct}/{total_buy} "
                  f"({total_buy_correct / total_buy * 100 if total_buy > 0 else 0:.1f}%)")
            print(f"  Sell signals: {total_sell_correct}/{total_sell} "
                  f"({total_sell_correct / total_sell * 100 if total_sell > 0 else 0:.1f}%)")

            overall_acc = total_correct / total_predictions * 100 if total_predictions > 0 else 0
            if overall_acc > 50:
                print(f"\n {overall_acc - 50:.1f}% better than random (50%)!")
            elif overall_acc < 50:
                print(f"\n  {50 - overall_acc:.1f}% worse than random (50%)")
            else:
                print(f"\n  = Same as random guessing (50%)")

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

        print(f"\nDETAILED RESULTS BY FILE:")
        print(f"\n{'Status':<12} {'Profile':<14} {'Age':<8} {'Buy':<10} {'Sell':<10} {'Accuracy':<10} {'Filename'}")
        print("-" * 70)

        for r in all_results:
            status_icon = {
                'validated': 'Valid',
                'no_signals': 'No Signal',
                'too_recent': 'Recent',
                'error': 'Error'
            }.get(r.get('status', 'unknown'), 'Unknown')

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

            filename = r.get('filename', '')[:40]
            print(f"{status_icon:<12} {profile:<14} {days:<8} {buy_str:<10} {sell_str:<10} {acc_str:<10} {filename}")

        print("\n" + "=" * 70 + "\n")

    def save_comprehensive_report(self, all_results):
        """Save validation report"""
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

        print(f"Comprehensive report saved to: {output_file}")


def main():
    """Main execution"""
    validator = ComprehensiveValidator()
    validator.run_comprehensive_validation()


if __name__ == "__main__":
    main()
