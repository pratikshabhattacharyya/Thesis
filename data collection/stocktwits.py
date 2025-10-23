"""
collectors/stocktwits_collector.py
StockTwits API collector for financial sentiment - returns clean DataFrames
Updated to support 3-month date range collection
"""

import pandas as pd
import requests
import time
from datetime import datetime, timedelta
import os
import logging
import argparse
from ticker_list import RECOMMENDED_30_DIVERSE as TICKERS

logger = logging.getLogger(__name__)

class StockTwitsCollector:
    def __init__(self, config, start_date=None, end_date=None):
        """
        Initialize with config dict containing settings
        
        Args:
            config: Configuration dictionary
            start_date: Start date for data collection (datetime or None for 3 months ago)
            end_date: End date for data collection (datetime or None for today)
        """
        self.data_dir = f"{config.get('data_directory', 'data')}/stocktwits"
        self.tickers = config.get('tickers', ['AAPL', 'MSFT', 'GOOGL'])
        self.base_url = "https://api.stocktwits.com/api/2"
        
        # Set date range (default to 3 months)
        self.end_date = end_date or datetime.now()
        self.start_date = start_date or (self.end_date - timedelta(days=90))
        
        logger.info(f"Collection period: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'StockTwits-Research-Bot/1.0'
        })
        
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _is_within_date_range(self, created_at):
        """Check if a timestamp is within the specified date range"""
        if pd.isna(created_at):
            return False
        
        # Ensure timezone-aware comparison
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=None)
        if self.start_date.tzinfo is None:
            start_compare = self.start_date.replace(tzinfo=None)
            end_compare = self.end_date.replace(tzinfo=None)
        else:
            start_compare = self.start_date
            end_compare = self.end_date
            
        return start_compare <= created_at <= end_compare
    
    def get_symbol_stream(self, symbol, limit=30, max_id=None):
        """
        Get StockTwits messages for a symbol with date filtering
        
        Args:
            symbol: Stock ticker symbol
            limit: Number of messages per request (max 30)
            max_id: ID for pagination (gets older messages)
        
        Returns: DataFrame with columns [id, body, created_at, user, user_followers, sentiment, likes, source, symbol]
        NOTE: StockTwits API may require authentication (returns 403 without proper access)
        """
        try:
            url = f"{self.base_url}/streams/symbol/{symbol}.json"
            params = {"limit": limit}
            if max_id:
                params['max'] = max_id
            
            response = self.session.get(url, params=params, timeout=10)
            
            if response.status_code == 403:
                logger.warning(f"StockTwits API access restricted (403). May require API key or premium access.")
                return None
            
            if response.status_code == 429:
                logger.warning(f"Rate limited for ${symbol}, waiting...")
                time.sleep(60)
                return None
            
            if response.status_code != 200:
                logger.error(f"HTTP {response.status_code} for ${symbol}")
                return None
            
            data = response.json()
            
            if 'messages' not in data or not data['messages']:
                return None
            
            records = []
            for msg in data['messages']:
                created_at = pd.to_datetime(msg.get('created_at'), errors='coerce')
                
                # Filter by date range
                if not self._is_within_date_range(created_at):
                    continue
                
                sentiment_data = msg.get('entities', {}).get('sentiment', {})
                sentiment_label = sentiment_data.get('basic') if sentiment_data else None
                
                records.append({
                    'id': msg.get('id'),
                    'body': msg.get('body', ''),
                    'created_at': created_at,
                    'user': msg.get('user', {}).get('username', 'Anonymous'),
                    'user_followers': msg.get('user', {}).get('followers', 0),
                    'sentiment': sentiment_label,
                    'likes': msg.get('likes', {}).get('total', 0),
                    'source': msg.get('source', {}).get('title', 'StockTwits'),
                    'symbol': symbol
                })
            
            return pd.DataFrame(records) if records else None
            
        except Exception as e:
            logger.error(f"Failed to fetch ${symbol}: {str(e)}")
            return None
    
    def get_symbol_stream_historical(self, symbol, max_requests=100):
        """
        Get historical StockTwits messages by paginating backwards
        
        Args:
            symbol: Stock ticker symbol
            max_requests: Maximum number of API requests to make
        
        Returns: DataFrame with all messages within date range
        NOTE: StockTwits free API has limited historical access. This attempts to paginate
        back to collect as much data as possible within the 3-month window.
        """
        logger.info(f"Collecting historical data for ${symbol}")
        all_messages = []
        max_id = None
        requests_made = 0
        
        while requests_made < max_requests:
            df = self.get_symbol_stream(symbol, limit=30, max_id=max_id)
            
            if df is None or df.empty:
                break
            
            all_messages.append(df)
            requests_made += 1
            
            # Check if we've gone too far back in time
            oldest_date = df['created_at'].min()
            if oldest_date < self.start_date:
                logger.info(f"Reached start date for ${symbol}, stopping pagination")
                break
            
            # Get the oldest message ID for next pagination
            max_id = df['id'].min()
            
            logger.info(f"${symbol}: Collected {len(df)} messages (total: {sum(len(m) for m in all_messages)})")
            time.sleep(1)  # Rate limiting
        
        if all_messages:
            combined_df = pd.concat(all_messages, ignore_index=True)
            # Remove duplicates and filter by date range one more time
            combined_df = combined_df.drop_duplicates(subset=['id'])
            combined_df = combined_df[combined_df['created_at'].apply(self._is_within_date_range)]
            return combined_df
        
        return None
    
    def get_trending_symbols(self):
        """
        Get trending symbols from StockTwits
        Returns: DataFrame with columns [symbol, title, exchange, sector]
        NOTE: This returns current trending symbols, not historical
        """
        try:
            url = f"{self.base_url}/trending/symbols.json"
            response = self.session.get(url, timeout=10)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            symbols = data.get('symbols', [])
            
            records = []
            for symbol_data in symbols:
                records.append({
                    'symbol': symbol_data.get('symbol'),
                    'title': symbol_data.get('title'),
                    'exchange': symbol_data.get('exchange'),
                    'sector': symbol_data.get('sector'),
                    'timestamp': datetime.now()
                })
            
            return pd.DataFrame(records) if records else None
            
        except Exception as e:
            logger.error(f"Failed to fetch trending: {str(e)}")
            return None
    
    def search_messages(self, query, limit=20):
        """
        Search StockTwits for specific terms
        Returns: DataFrame with columns [body, user, created_at, sentiment, likes, query]
        NOTE: Search results are typically recent and may not support full historical range
        """
        try:
            url = f"{self.base_url}/search.json"
            params = {"q": query, "limit": limit}
            
            response = self.session.get(url, params=params, timeout=10)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            results = data.get('results', [])
            
            records = []
            for result in results:
                if result.get('type') == 'message':
                    msg = result.get('message', {})
                    created_at = pd.to_datetime(msg.get('created_at'), errors='coerce')
                    
                    # Filter by date range
                    if not self._is_within_date_range(created_at):
                        continue
                    
                    sentiment_data = msg.get('entities', {}).get('sentiment', {})
                    
                    records.append({
                        'body': msg.get('body', ''),
                        'user': msg.get('user', {}).get('username', 'Anonymous'),
                        'created_at': created_at,
                        'sentiment': sentiment_data.get('basic') if sentiment_data else None,
                        'likes': msg.get('likes', {}).get('total', 0),
                        'query': query
                    })
            
            return pd.DataFrame(records) if records else None
            
        except Exception as e:
            logger.error(f"Search failed for '{query}': {str(e)}")
            return None
    
    def calculate_sentiment_metrics(self, df):
        """
        Calculate sentiment metrics from messages DataFrame
        Returns: DataFrame with columns [symbol, total_messages, bullish_count, bearish_count, neutral_count, bullish_pct, bearish_pct, total_likes, avg_likes]
        """
        if df is None or df.empty:
            return None
        
        metrics = []
        
        for symbol in df['symbol'].unique():
            symbol_df = df[df['symbol'] == symbol]
            
            total = len(symbol_df)
            bullish = len(symbol_df[symbol_df['sentiment'] == 'Bullish'])
            bearish = len(symbol_df[symbol_df['sentiment'] == 'Bearish'])
            neutral = total - bullish - bearish
            
            total_sentiment = bullish + bearish
            bullish_pct = (bullish / total_sentiment * 100) if total_sentiment > 0 else 0
            bearish_pct = (bearish / total_sentiment * 100) if total_sentiment > 0 else 0
            
            total_likes = symbol_df['likes'].sum()
            avg_likes = total_likes / total if total > 0 else 0
            
            # Calculate date range coverage
            date_range_start = symbol_df['created_at'].min()
            date_range_end = symbol_df['created_at'].max()
            
            metrics.append({
                'symbol': symbol,
                'total_messages': total,
                'bullish_count': bullish,
                'bearish_count': bearish,
                'neutral_count': neutral,
                'bullish_pct': round(bullish_pct, 1),
                'bearish_pct': round(bearish_pct, 1),
                'total_likes': int(total_likes),
                'avg_likes': round(avg_likes, 2),
                'date_range_start': date_range_start,
                'date_range_end': date_range_end,
                'timestamp': datetime.now()
            })
        
        return pd.DataFrame(metrics) if metrics else None
    
    def collect(self, use_historical=True):
        """
        Main collection method called by orchestrator
        
        Args:
            use_historical: If True, attempts to collect historical data via pagination
        
        Returns: List of DataFrames collected
        """
        logger.info(f"Starting StockTwits collection for {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        all_data = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Collect trending symbols (current only)
        try:
            trending_df = self.get_trending_symbols()
            if trending_df is not None and not trending_df.empty:
                filename = f"{self.data_dir}/trending_{timestamp}.csv"
                trending_df.to_csv(filename, index=False)
                all_data.append(trending_df)
                logger.info(f"Collected {len(trending_df)} trending symbols")
        except Exception as e:
            logger.error(f"Failed to collect trending: {str(e)}")
        
        # Collect messages for each ticker
        all_messages = []
        for ticker in self.tickers:
            try:
                if use_historical:
                    # Try to collect historical data via pagination
                    df = self.get_symbol_stream_historical(ticker, max_requests=30)
                else:
                    # Just get recent messages
                    df = self.get_symbol_stream(ticker, limit=30)
                
                if df is not None and not df.empty:
                    all_messages.append(df)
                    date_range = f"{df['created_at'].min().strftime('%Y-%m-%d')} to {df['created_at'].max().strftime('%Y-%m-%d')}"
                    logger.info(f"Collected {len(df)} messages for ${ticker} ({date_range})")
                else:
                    logger.warning(f"No messages found for ${ticker} in date range")
                
                time.sleep(2)  # Be respectful to API
            except Exception as e:
                logger.error(f"Failed to collect ${ticker}: {str(e)}")
        
        # Save all messages
        if all_messages:
            messages_df = pd.concat(all_messages, ignore_index=True)
            filename = f"{self.data_dir}/messages_{timestamp}.csv"
            messages_df.to_csv(filename, index=False)
            all_data.append(messages_df)
            
            total_messages = len(messages_df)
            date_coverage = f"{messages_df['created_at'].min().strftime('%Y-%m-%d')} to {messages_df['created_at'].max().strftime('%Y-%m-%d')}"
            logger.info(f"Collected {total_messages} total messages across all tickers")
            logger.info(f"Date coverage: {date_coverage}")
            
            # Calculate and save sentiment metrics
            metrics_df = self.calculate_sentiment_metrics(messages_df)
            if metrics_df is not None:
                filename = f"{self.data_dir}/sentiment_metrics_{timestamp}.csv"
                metrics_df.to_csv(filename, index=False)
                all_data.append(metrics_df)
                logger.info(f"Calculated sentiment metrics for {len(metrics_df)} symbols")
        else:
            logger.warning("No messages collected from any ticker")
        
        logger.info("StockTwits collection complete")
        return all_data


# Standalone usage with command-line arguments
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    parser = argparse.ArgumentParser(description="StockTwits Collector with 3-month support")
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD), default: 3 months ago')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD), default: today')
    parser.add_argument('--tickers', nargs='+', help='List of tickers to collect')
    parser.add_argument('--no-historical', action='store_true', help='Skip historical pagination')
    parser.add_argument('--data-dir', default='data', help='Data directory')
    
    args = parser.parse_args()
    
    # Parse dates
    start_date = None
    end_date = None
    
    if args.start_date:
        try:
            start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid start date format: {args.start_date}. Use YYYY-MM-DD")
            exit(1)
    
    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid end date format: {args.end_date}. Use YYYY-MM-DD")
            exit(1)
    
    # Configuration
    config = {
        'data_directory': args.data_dir,
        'tickers': args.tickers if args.tickers else ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'NVDA']
    }
    
    collector = StockTwitsCollector(config, start_date=start_date, end_date=end_date)
    
    print("=" * 60)
    print("StockTwits Collector - 3 Month Mode")
    print("=" * 60)
    print(f"Date Range: {collector.start_date.strftime('%Y-%m-%d')} to {collector.end_date.strftime('%Y-%m-%d')}")
    print(f"Tickers: {', '.join(config['tickers'])}")
    print("=" * 60)
    
    # Run collection
    use_historical = not args.no_historical
    all_data = collector.collect(use_historical=use_historical)
    
    print(f"\n✅ Collection complete! Collected {len(all_data)} datasets")
    print(f"📁 Data saved to: {collector.data_dir}")