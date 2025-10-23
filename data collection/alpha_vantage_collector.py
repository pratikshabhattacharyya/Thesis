"""
collectors/alpha_vantage_collector.py
Alpha Vantage API data collector - returns clean DataFrames
"""

import pandas as pd
import requests
import time
from datetime import datetime
import os
import logging
from ticker_list import RECOMMENDED_30_DIVERSE as TICKERS


logger = logging.getLogger(__name__)

class AlphaVantageCollector:
    def __init__(self, config):
        """Initialize with config dict containing api_keys and settings"""
        self.api_key = config.get('api_keys', {}).get('alpha_vantage', '')
        self.base_url = "https://www.alphavantage.co/query"
        self.data_dir = f"{config.get('data_directory', 'data')}/alpha_vantage"
        self.tickers = config.get('tickers', ['AAPL', 'MSFT', 'GOOGL'])
        self.request_count = 0
        self.last_request_time = 0
        
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _rate_limit_check(self):
        """Enforce 5 requests/minute (12 seconds between requests)"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < 12:
            sleep_time = 12 - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
        self.request_count += 1
    
    def _make_request(self, params):
        """Make API request with rate limiting and error handling"""
        self._rate_limit_check()
        params['apikey'] = self.api_key
        
        try:
            response = requests.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Check for API errors
            if any(key in data for key in ['Error Message', 'Note', 'Information']):
                logger.warning(f"API response: {data}")
                return None
            
            return data
        except Exception as e:
            logger.error(f"Request failed: {str(e)}")
            return None
    
    def get_stock_daily(self, symbol, outputsize='compact'):
        """
        Get daily stock prices
        Returns: DataFrame with columns [date, symbol, open, high, low, close, volume]
        """
        params = {
            'function': 'TIME_SERIES_DAILY',
            'symbol': symbol,
            'outputsize': outputsize
        }
        
        data = self._make_request(params)
        if not data or 'Time Series (Daily)' not in data:
            return None
        
        records = []
        for date_str, values in data['Time Series (Daily)'].items():
            records.append({
                'date': pd.to_datetime(date_str),
                'symbol': symbol,
                'open': float(values['1. open']),
                'high': float(values['2. high']),
                'low': float(values['3. low']),
                'close': float(values['4. close']),
                'volume': int(values['5. volume'])
            })
        
        if not records:
            return None
        
        df = pd.DataFrame(records)
        df = df.sort_values('date')
        return df
    
    def get_stock_intraday(self, symbol, interval='5min'):
        """
        Get intraday stock prices
        Returns: DataFrame with columns [datetime, symbol, open, high, low, close, volume]
        """
        params = {
            'function': 'TIME_SERIES_INTRADAY',
            'symbol': symbol,
            'interval': interval
        }
        
        data = self._make_request(params)
        time_series_key = f'Time Series ({interval})'
        
        if not data or time_series_key not in data:
            return None
        
        records = []
        for datetime_str, values in data[time_series_key].items():
            records.append({
                'datetime': pd.to_datetime(datetime_str),
                'symbol': symbol,
                'open': float(values['1. open']),
                'high': float(values['2. high']),
                'low': float(values['3. low']),
                'close': float(values['4. close']),
                'volume': int(values['5. volume'])
            })
        
        if not records:
            return None
        
        df = pd.DataFrame(records)
        df = df.sort_values('datetime')
        return df
    
    def get_news_sentiment(self, tickers=None, limit=50):
        """
        Get news sentiment data
        Returns: DataFrame with sentiment scores per article/ticker
        """
        params = {
            'function': 'NEWS_SENTIMENT',
            'limit': min(limit, 50)
        }
        
        if tickers:
            params['tickers'] = ','.join(tickers)
        
        data = self._make_request(params)
        if not data or 'feed' not in data:
            return None
        
        records = []
        for article in data['feed']:
            base_data = {
                'time_published': pd.to_datetime(
                    article.get('time_published', ''), 
                    format='%Y%m%dT%H%M%S', 
                    errors='coerce'
                ),
                'title': article.get('title', ''),
                'url': article.get('url', ''),
                'summary': article.get('summary', ''),
                'source': article.get('source', ''),
                'overall_sentiment_score': float(article.get('overall_sentiment_score', 0)),
                'overall_sentiment_label': article.get('overall_sentiment_label', '')
            }
            
            # If ticker-specific sentiment exists, create separate records
            if 'ticker_sentiment' in article:
                for ticker_data in article['ticker_sentiment']:
                    record = base_data.copy()
                    record.update({
                        'ticker': ticker_data.get('ticker', ''),
                        'ticker_sentiment_score': float(ticker_data.get('ticker_sentiment_score', 0)),
                        'ticker_sentiment_label': ticker_data.get('ticker_sentiment_label', '')
                    })
                    records.append(record)
            else:
                records.append(base_data)
        
        return pd.DataFrame(records) if records else None
    
    def get_economic_indicator(self, indicator):
        """
        Get economic indicator data
        Available: REAL_GDP, CPI, INFLATION, RETAIL_SALES, DURABLES, UNEMPLOYMENT, NONFARM_PAYROLL
        Returns: DataFrame with columns [date, value, indicator]
        """
        valid_indicators = {
            'REAL_GDP', 'CPI', 'INFLATION', 'RETAIL_SALES', 
            'DURABLES', 'UNEMPLOYMENT', 'NONFARM_PAYROLL'
        }
        
        if indicator not in valid_indicators:
            logger.warning(f"Invalid indicator: {indicator}. Valid: {valid_indicators}")
            return None
        
        params = {'function': indicator}
        data = self._make_request(params)
        
        if not data or 'data' not in data:
            return None
        
        records = []
        for item in data['data']:
            if item['value'] != '.':
                records.append({
                    'date': pd.to_datetime(item['date']),
                    'value': float(item['value']),
                    'indicator': indicator
                })
        
        if not records:
            return None
        
        df = pd.DataFrame(records)
        df = df.sort_values('date')
        return df
    
    def collect(self):
        """
        Main collection method called by orchestrator
        Returns: List of DataFrames collected
        """
        logger.info("Starting Alpha Vantage collection")
        all_data = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Collect stock prices (limit to avoid hitting rate limit)
        for ticker in self.tickers[:10]:  # Max 10 stocks for free tier
            try:
                df = self.get_stock_daily(ticker)
                if df is not None and not df.empty:
                    # Save to file
                    filename = f"{self.data_dir}/{ticker}_daily_{timestamp}.csv"
                    df.to_csv(filename, index=False)
                    all_data.append(df)
                    logger.info(f"Collected {len(df)} records for {ticker}")
            except Exception as e:
                logger.error(f"Failed to collect {ticker}: {str(e)}")
        
        # Collect news sentiment
        try:
            news_df = self.get_news_sentiment(tickers=self.tickers[:10])
            if news_df is not None and not news_df.empty:
                filename = f"{self.data_dir}/news_sentiment_{timestamp}.csv"
                news_df.to_csv(filename, index=False)
                all_data.append(news_df)
                logger.info(f"Collected {len(news_df)} news articles")
        except Exception as e:
            logger.error(f"Failed to collect news: {str(e)}")
        
        logger.info(f"Alpha Vantage collection complete. Requests: {self.request_count}/500")
        return all_data


# Standalone usage example
if __name__ == "__main__":
    config = {
        'api_keys': {'alpha_vantage': 'B2SOM4GK93OHU8Q7'},
        'data_directory': 'data',
        'tickers': ['AAPL', 'MSFT', 'GOOGL']
    }
    
    collector = AlphaVantageCollector(config)
    
    # Test individual methods
    print("Testing Alpha Vantage Collector")
    print("=" * 50)
    
    # Get stock data
    df = collector.get_stock_daily('AAPL')
    if df is not None:
        print(f"\nAAPL Daily Data: {len(df)} records")
        print(df.head())
    
    # Get news sentiment
    news_df = collector.get_news_sentiment(tickers=['AAPL'])
    if news_df is not None:
        print(f"\nNews Sentiment: {len(news_df)} articles")
        print(news_df.head())
    
    # Run full collection
    print("\n" + "=" * 50)
    print("Running full collection...")
    all_data = collector.collect()
    print(f"Collected {len(all_data)} datasets")