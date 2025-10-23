"""
Flask Backend for Trading System Interface
Connects the web UI to your Python trading system
"""

from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import subprocess
import json
import os
import pandas as pd
from datetime import datetime
import glob

app = Flask(__name__)
CORS(app)

@app.route('/')
def index():
    """Serve the main dashboard"""
    return render_template('dashboard.html')

@app.route('/api/portfolio/status')
def get_portfolio_status():
    """Get current portfolio status"""
    try:
        portfolio_file = 'data/paper_trading/portfolio.json'
        
        if os.path.exists(portfolio_file):
            with open(portfolio_file, 'r') as f:
                portfolio = json.load(f)
            
            cash = portfolio.get('cash', 10000)
            positions = portfolio.get('positions', {})
            
            positions_value = sum(
                pos['shares'] * pos['avg_price'] 
                for pos in positions.values()
            )
            
            total_value = cash + positions_value
            initial_capital = 10000
            total_return = (total_value / initial_capital - 1) * 100
            
            return jsonify({
                'total_value': total_value,
                'cash': cash,
                'positions_value': positions_value,
                'num_positions': len(positions),
                'total_return': total_return,
                'positions': positions,
                'trades': portfolio.get('trades', [])
            })
        else:
            return jsonify({
                'total_value': 10000,
                'cash': 10000,
                'positions_value': 0,
                'num_positions': 0,
                'total_return': 0,
                'positions': {},
                'trades': []
            })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/signals/current')
def get_current_signals():
    """Get current trading signals"""
    try:
        sentiment_files = glob.glob('data/sentiment/*_with_sentiment_*.csv')
        
        if not sentiment_files:
            return jsonify({'error': 'No sentiment data available'}), 404
        
        latest_file = max(sentiment_files, key=os.path.getctime)
        df = pd.read_csv(latest_file)
        
        if 'symbol' in df.columns and 'sentiment_compound' in df.columns:
            signals = df.groupby('symbol').agg({
                'sentiment_compound': 'mean',
                'confidence_score': 'mean' if 'confidence_score' in df.columns else lambda x: 0.5
            }).reset_index()
            
            mention_counts = df.groupby('symbol').size().reset_index(name='mentions')
            signals = signals.merge(mention_counts, on='symbol')
            
            def get_signal(sentiment):
                if sentiment > 0.3:
                    return 'STRONG BUY'
                elif sentiment > 0.15:
                    return 'BUY'
                elif sentiment < -0.3:
                    return 'SELL'
                elif sentiment < -0.15:
                    return 'WEAK SELL'
                else:
                    return 'HOLD'
            
            signals['signal'] = signals['sentiment_compound'].apply(get_signal)
            signals = signals.sort_values('sentiment_compound', ascending=False)
            
            signals_list = signals.head(10).to_dict('records')
            
            return jsonify({
                'signals': signals_list,
                'updated_at': datetime.now().isoformat()
            })
        else:
            return jsonify({'error': 'Invalid sentiment data format'}), 500
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/backtest/run', methods=['POST'])
def run_backtest():
    """Run backtest with specified parameters"""
    try:
        data = request.json
        profile = data.get('profile', 'moderate')
        
        result = subprocess.run(
            ['python3', 'run_simple_backtest.py', profile],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        if result.returncode == 0:
            report_files = glob.glob('data/backtests/*_backtest_*.json')
            if report_files:
                latest_report = max(report_files, key=os.path.getctime)
                with open(latest_report, 'r') as f:
                    report_data = json.load(f)
                
                return jsonify({
                    'success': True,
                    'results': report_data,
                    'output': result.stdout
                })
            else:
                return jsonify({
                    'success': True,
                    'output': result.stdout
                })
        else:
            return jsonify({
                'success': False,
                'error': result.stderr
            }), 500
    
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Backtest timed out'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/data/collect', methods=['POST'])
def collect_data():
    """Trigger data collection"""
    try:
        result = subprocess.run(
            ['python3', 'run_all_collectors.py'],
            capture_output=True,
            text=True,
            timeout=3600
        )
        
        return jsonify({
            'success': result.returncode == 0,
            'output': result.stdout,
            'error': result.stderr if result.returncode != 0 else None
        })
    
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Data collection timed out'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/sentiment/analyze', methods=['POST'])
def run_sentiment_analysis():
    """Run sentiment analysis on collected data"""
    try:
        result = subprocess.run(
            ['python3', 'run_sentiment_analysis.py'],
            capture_output=True,
            text=True,
            timeout=600
        )
        
        return jsonify({
            'success': result.returncode == 0,
            'output': result.stdout,
            'error': result.stderr if result.returncode != 0 else None
        })
    
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Sentiment analysis timed out'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/preprocessing/run', methods=['POST'])
def run_preprocessing():
    """Run data preprocessing"""
    try:
        result = subprocess.run(
            ['python3', 'run_preprocessing.py'],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        return jsonify({
            'success': result.returncode == 0,
            'output': result.stdout,
            'error': result.stderr if result.returncode != 0 else None
        })
    
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Preprocessing timed out'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/settings/get')
def get_settings():
    """Get current settings"""
    try:
        profile_file = 'data/preferences/samples/moderate_default.json'
        
        if os.path.exists(profile_file):
            with open(profile_file, 'r') as f:
                settings = json.load(f)
            return jsonify(settings)
        else:
            return jsonify({
                'risk_management': {
                    'max_position_size': 0.05,
                    'stop_loss': 0.10
                },
                'sentiment_parameters': {
                    'min_confidence_threshold': 0.5,
                    'min_mention_volume': 5,
                    'news_weight': 0.6,
                    'social_media_weight': 0.4
                }
            })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/settings/save', methods=['POST'])
def save_settings():
    """Save user settings"""
    try:
        settings = request.json
        
        os.makedirs('data/preferences/custom', exist_ok=True)
        settings_file = 'data/preferences/custom/user_settings.json'
        
        with open(settings_file, 'w') as f:
            json.dump(settings, f, indent=2)
        
        return jsonify({'success': True})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats/summary')
def get_stats_summary():
    """Get overall system statistics"""
    try:
        stats = {
            'data_collection': {
                'news_articles': 0,
                'last_update': None
            },
            'sentiment_analysis': {
                'total_records': 0,
                'avg_sentiment': 0,
                'bullish_pct': 0,
                'bearish_pct': 0
            }
        }
        
        news_files = glob.glob('data/news/*.csv')
        if news_files:
            total_news = sum(len(pd.read_csv(f)) for f in news_files[:5])
            stats['data_collection']['news_articles'] = total_news
        
        sentiment_files = glob.glob('data/sentiment/*_with_sentiment_*.csv')
        if sentiment_files:
            latest_sentiment = max(sentiment_files, key=os.path.getctime)
            df = pd.read_csv(latest_sentiment)
            
            stats['sentiment_analysis']['total_records'] = len(df)
            if 'sentiment_compound' in df.columns:
                stats['sentiment_analysis']['avg_sentiment'] = float(df['sentiment_compound'].mean())
                stats['sentiment_analysis']['bullish_pct'] = float((df['sentiment_compound'] > 0.1).sum() / len(df) * 100)
                stats['sentiment_analysis']['bearish_pct'] = float((df['sentiment_compound'] < -0.1).sum() / len(df) * 100)
        
        return jsonify(stats)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/paper-trading/update', methods=['POST'])
def update_paper_trading():
    """Run daily paper trading update"""
    try:
        result = subprocess.run(
            ['python3', 'live_paper_trading.py', '--update'],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        return jsonify({
            'success': result.returncode == 0,
            'output': result.stdout,
            'error': result.stderr if result.returncode != 0 else None
        })
    
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Paper trading update timed out'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    print("="*70)
    print("TRADING SYSTEM WEB INTERFACE")
    print("="*70)
    print("\nStarting server...")
    print("Open your browser and go to: http://localhost:8080")
    print("\nPress Ctrl+C to stop the server")
    print("="*70)
    
    app.run(debug=True, host='127.0.0.1', port=8080)