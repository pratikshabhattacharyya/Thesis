# AI-Driven Sentiment Analysis for Retail Stock Trading

A model for collecting, analyzing, and trading based on sentiment signals from retail trading communities and financial news sources.

## Overview

This project implements an end-to-end pipeline for sentiment-driven algorithmic trading, pairing natural language processing with quantitative backtesting frameworks. The system collects data from multiple sources, processes it through sentiment analysis models, and executes trading strategies based on the resulting signals.

├── app/                        # Application files
│
├── data/                       # Data storage
│
├── data_collection/            # Data collection modules
│   ├── alpha_vantage_collector.py
│   ├── config.json
│   ├── fred_collector.py
│   ├── government.py
│   ├── newsapi_collector.py
│   ├── reddit.py
│   ├── stocktwits.py
│   ├── ticker_list.py
│   └── twitter.py
│
├── pipeline/                   # Pipeline orchestration
│   ├── data/
│   ├── behavioral_tracking.py
│   ├── run_all_collectors.py
│   ├── run_preprocessing.py
│   ├── run_sentiment_analysis.py
│   └── requirements_sentiment.txt
│
├── preprocessing/              # Data preprocessing
│   └── data_preprocessor.py
│
├── sentiment/                  # Sentiment analysis
│   ├── sentiment_analyzer.py
│   └── sentiment_tester.py
│
├── static/                     # Static files
│
├── testing/                    # Backtesting and validation
│   ├── data/
│   ├── backtesting_engine.py
│   ├── forward_testing.py
│   ├── run_multi_backtest.py
│   └── validate_forward_testing.py
│
├── venv/                       # Virtual environment
│
├── .gitignore
├── README.md                   # This file
├── requirements.txt            # Python dependencies
├── trading_app.py              # Main trading application
└── user_preference_system.py  # Configuration management

## Key Components

### Data Collection (`run_all_collectors.py`)
Pulls data from multiple sources including:
- Reddit (WallStreetBets, investing communities)
- Twitter/X (financial influencers, market sentiment)
- Financial news APIs
- Market data providers

### Preprocessing (`run_preprocessing.py`)
Cleans and normalizes raw data:
- Text normalization and tokenization
- Duplicate removal
- Timestamp standardization
- Feature engineering

### Sentiment Analysis (`run_sentiment_analysis.py`)
Implements multiple sentiment scoring approaches:
- Transformer-based models (FinBERT, DistilBERT)
- Lexicon-based methods
- Ensemble techniques
- Real-time sentiment scoring

### Behavioral Tracking (`behavioral_tracking.py`)
Monitors and logs system behavior for analysis and optimization.

### Backtesting Engine
Comprehensive backtesting framework with:
- Realistic transaction costs
- Slippage modeling
- Multiple timeframe support
- Performance metrics (Sharpe ratio, max drawdown, win rate)
- Position sizing strategies

## Installation

1. Clone the repository:
```bash
git clone [repository-url]
cd thesis-code
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up configuration files and API keys as needed.

## Usage

### Running the Full Pipeline

1. **Collect Data**:
```bash
python pipeline/run_all_collectors.py
```

2. **Preprocess Data**:
```bash
python pipeline/run_preprocessing.py
```

3. **Generate Sentiment Signals**:
```bash
python pipeline/run_sentiment_analysis.py
```

4. **Backtest Strategies**:
```bash
python testing/run_multi_backtest.py
```
5. **Backtest Strategies**:
```bash
python testing/forward_testing.py
```

### Running the Trading Application

```bash
python trading_app.py
```


## Methodology

### Sentiment Scoring
- Utilizes FinBERT fine-tuned on financial text
- Aggregates sentiment at daily/hourly frequencies
- Normalizes scores across different platforms

### Signal Generation
- Converts raw sentiment into actionable trading signals
- Implements threshold-based and momentum-based approaches
- Combines multiple sentiment sources

### Risk Management
- Position sizing based on signal confidence
- Stop-loss and take-profit levels
- Maximum position and exposure limits

### Testing
- Historical data from [specify date range]
- Out-of-sample validation
- Monte Carlo simulation for robustness testing
- Forward testing by predicting stock trading in advance

## Requirements

- Python 3.8+
- See `requirements.txt` for complete package list
- API keys for data sources (Reddit API, Twitter API, etc.)

## Data Sources

- **Reddit API**: WallStreetBets, r/stocks, r/investing
- **Twitter API**: Financial influencers and market sentiment
- **News APIs**: Financial Times, Bloomberg, Reuters
- **Market Data**: Yahoo Finance, Alpha Vantage

## Performance Metrics

The system tracks:
- Total return
- Sharpe ratio
- Maximum drawdown
- Win rate
- Average profit per trade
- Calmar ratio


## Contact

Praiksha Bhattacharyya
Yale University, Class of 2026 
pratiksha.bhattacharyya@yale.edu

---

**Note**: This system is for research purposes only. Past performance does not guarantee future results. Do not use for actual trading without proper risk assessment and regulatory compliance.