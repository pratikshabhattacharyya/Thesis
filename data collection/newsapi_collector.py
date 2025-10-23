"""
collectors/newsapi_collector.py
NewsAPI collector for financial news - returns clean DataFrames
Updated to support 3-month historical data collection with proper rate limiting
UPDATED: Added support for all 30 diverse tickers
"""

import pandas as pd
import requests
import time
import argparse
from datetime import datetime, timedelta
import os
import logging
from ticker_list import RECOMMENDED_30_DIVERSE as TICKERS


logger = logging.getLogger(__name__)

class NewsAPICollector:
    def __init__(self, config, start_date=None, end_date=None):
        """
        Initialize with config dict containing api_keys and settings
        
        Args:
            config: Configuration dictionary
            start_date: Start date for data collection (default: 3 months ago)
            end_date: End date for data collection (default: today)
        """
        self.api_key = config.get('api_keys', {}).get('newsapi', '')
        self.base_url = "https://newsapi.org/v2"
        self.data_dir = f"{config.get('data_directory', 'data')}/news"
        self.tickers = config.get('tickers', TICKERS)
        self.request_count = 0
        
        # Set date range (default to 3 months, but NewsAPI free tier limited to 1 month)
        self.end_date = end_date or datetime.now()
        self.start_date = start_date or (self.end_date - timedelta(days=90))
        
        # Check if requested range exceeds NewsAPI free tier limit (1 month)
        days_requested = (self.end_date - self.start_date).days
        if days_requested > 30:
            logger.warning(f"NewsAPI free tier limited to 1 month of historical data")
            logger.warning(f"Requested {days_requested} days, will only collect last 30 days")
            self.start_date = self.end_date - timedelta(days=30)
        
        logger.info(f"📅 Collection period: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        
        # Rate limiting settings
        self.min_delay_between_requests = 2.0  # 2 seconds between requests
        self.last_request_time = 0
        self.max_retries = 3
        self.retry_delay = 5  # seconds to wait before retry
        
        # Company name mappings for search - ALL 30 TICKERS
        self.company_terms = {
            # Technology & AI
            'NVDA': ['Nvidia', 'GPU', 'AI chip', 'Jensen Huang'],
            'APP': ['AppLovin', 'mobile app', 'gaming ads', 'Adam Foroughi'],
            'NOW': ['ServiceNow', 'SaaS', 'workflow automation', 'Bill McDermott'],
            'MSFT': ['Microsoft', 'Windows', 'Azure', 'Office', 'Satya Nadella'],
            'AMZN': ['Amazon', 'AWS', 'Prime', 'Bezos', 'Andy Jassy'],
            'META': ['Meta', 'Facebook', 'Instagram', 'WhatsApp', 'Mark Zuckerberg'],
            'GOOGL': ['Google', 'Alphabet', 'YouTube', 'Android', 'Sundar Pichai'],
            'CRM': ['Salesforce', 'CRM software', 'Marc Benioff'],
            
            # Finance
            'GS': ['Goldman Sachs', 'Goldman', 'David Solomon'],
            'MS': ['Morgan Stanley', 'investment bank', 'James Gorman'],
            'AXP': ['American Express', 'AmEx', 'credit card', 'Stephen Squeri'],
            'JPM': ['JPMorgan', 'JP Morgan', 'Chase', 'Jamie Dimon'],
            'V': ['Visa', 'payment network', 'credit card'],
            'PYPL': ['PayPal', 'digital payment', 'Venmo', 'Dan Schulman'],
            
            # Healthcare
            'LLY': ['Eli Lilly', 'Lilly', 'pharmaceutical', 'diabetes', 'Mounjaro'],
            'UNH': ['UnitedHealth', 'United Health', 'Optum', 'Andrew Witty'],
            'JNJ': ['Johnson & Johnson', 'J&J', 'pharmaceutical'],
            'PFE': ['Pfizer', 'pharmaceutical', 'vaccine', 'Albert Bourla'],
            
            # Consumer & Retail
            'COST': ['Costco', 'wholesale', 'retail'],
            'WMT': ['Walmart', 'retail', 'Doug McMillon'],
            'NKE': ['Nike', 'sportswear', 'athletic', 'sneaker'],
            'SBUX': ['Starbucks', 'coffee', 'Laxman Narasimhan'],
            'MCD': ['McDonald\'s', 'McDonalds', 'fast food', 'restaurant'],
            
            # Entertainment
            'NFLX': ['Netflix', 'streaming', 'Reed Hastings'],
            'DIS': ['Disney', 'Marvel', 'Star Wars', 'ESPN', 'Bob Iger'],
            'ROKU': ['Roku', 'streaming', 'Anthony Wood'],
            
            # Industrial
            'BA': ['Boeing', 'aircraft', 'airplane', 'aerospace'],
            'CAT': ['Caterpillar', 'construction equipment', 'machinery'],
            
            # Auto
            'TSLA': ['Tesla', 'Elon Musk', 'electric vehicle', 'Model', 'EV'],
            
            # Professional Services
            'ACN': ['Accenture', 'consulting', 'IT services', 'Julie Sweet'],
        }
        
        # Financial news sources
        self.financial_sources = [
            'reuters', 'bloomberg', 'cnbc', 'financial-times',
            'the-wall-street-journal', 'business-insider', 'fortune',
            'marketwatch', 'seeking-alpha'
        ]
        
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _wait_for_rate_limit(self):
        """Enforce minimum delay between requests"""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_delay_between_requests:
            sleep_time = self.min_delay_between_requests - time_since_last_request
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    def _make_request(self, endpoint, params):
        """Make API request with error handling and rate limiting"""
        url = f"{self.base_url}/{endpoint}"
        params['apiKey'] = self.api_key
        
        for attempt in range(self.max_retries):
            try:
                # Enforce rate limiting
                self._wait_for_rate_limit()
                
                self.request_count += 1
                response = requests.get(url, params=params, timeout=30)
                
                # Handle rate limit specifically
                if response.status_code == 429:
                    retry_after = int(response.headers.get('Retry-After', self.retry_delay))
                    logger.warning(f"Rate limit hit (429). Waiting {retry_after} seconds before retry...")
                    time.sleep(retry_after)
                    continue
                
                response.raise_for_status()
                data = response.json()
                
                if data.get('status') != 'ok':
                    logger.warning(f"NewsAPI error: {data.get('message')}")
                    return None
                
                return data
                
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    wait_time = self.retry_delay * (attempt + 1)
                    logger.warning(f"Rate limit exceeded. Attempt {attempt + 1}/{self.max_retries}. Waiting {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"HTTP error: {str(e)}")
                    return None
            except Exception as e:
                logger.error(f"NewsAPI request failed: {str(e)}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                else:
                    return None
        
        logger.error(f"Failed after {self.max_retries} attempts")
        return None
    
    def get_everything(self, query=None, sources=None, from_date=None, to_date=None, page_size=100):
        """
        Search articles using 'everything' endpoint with date filtering
        Returns: DataFrame with columns [title, description, content, url, source_name, author, published_at, url_to_image]
        """
        params = {
            'pageSize': min(page_size, 100),
            'sortBy': 'publishedAt',
            'language': 'en'
        }
        
        if query:
            params['q'] = query
        if sources:
            params['sources'] = sources
        
        # Use instance date range if not provided
        params['from'] = from_date or self.start_date.strftime('%Y-%m-%d')
        params['to'] = to_date or self.end_date.strftime('%Y-%m-%d')
        
        data = self._make_request('everything', params)
        if not data or 'articles' not in data:
            return None
        
        records = []
        for article in data['articles']:
            records.append({
                'title': article.get('title', ''),
                'description': article.get('description', ''),
                'content': article.get('content', ''),
                'url': article.get('url', ''),
                'source_name': article.get('source', {}).get('name', ''),
                'author': article.get('author', ''),
                'published_at': pd.to_datetime(article.get('publishedAt', ''), errors='coerce'),
                'url_to_image': article.get('urlToImage', '')
            })
        
        df = pd.DataFrame(records) if records else None
        
        # Additional date filtering to ensure within range - FIXED TIMEZONE ISSUE
        if df is not None and not df.empty:
            df = df.dropna(subset=['published_at'])
            # Convert to timezone-aware timestamps for comparison
            start_ts = pd.Timestamp(self.start_date).tz_localize('UTC')
            end_ts = pd.Timestamp(self.end_date).tz_localize('UTC')
            df = df[
                (df['published_at'] >= start_ts) &
                (df['published_at'] <= end_ts)
            ]
        
        return df if df is not None and not df.empty else None
    
    def get_top_headlines(self, country='us', category='business', page_size=100):
        """
        Get top headlines (NOTE: This endpoint doesn't support date ranges, returns recent only)
        Returns: DataFrame with same structure as get_everything
        """
        params = {
            'country': country,
            'category': category,
            'pageSize': min(page_size, 100)
        }
        
        data = self._make_request('top-headlines', params)
        if not data or 'articles' not in data:
            return None
        
        records = []
        for article in data['articles']:
            records.append({
                'title': article.get('title', ''),
                'description': article.get('description', ''),
                'content': article.get('content', ''),
                'url': article.get('url', ''),
                'source_name': article.get('source', {}).get('name', ''),
                'author': article.get('author', ''),
                'published_at': pd.to_datetime(article.get('publishedAt', ''), errors='coerce'),
                'url_to_image': article.get('urlToImage', '')
            })
        
        df = pd.DataFrame(records) if records else None
        
        # Filter by date range - FIXED TIMEZONE ISSUE
        if df is not None and not df.empty:
            df = df.dropna(subset=['published_at'])
            # Convert to timezone-aware timestamps for comparison
            start_ts = pd.Timestamp(self.start_date).tz_localize('UTC')
            end_ts = pd.Timestamp(self.end_date).tz_localize('UTC')
            df = df[
                (df['published_at'] >= start_ts) &
                (df['published_at'] <= end_ts)
            ]
        
        return df if df is not None and not df.empty else None
    
    def get_company_news(self, symbol, max_articles=50):
        """
        Get news for a specific company within the date range
        Returns: DataFrame with additional columns [symbol, company_name, relevance_score]
        """
        if symbol not in self.company_terms:
            logger.warning(f"Unknown symbol: {symbol}, using generic search")
            # Fallback: just search for the ticker symbol itself
            company_terms = [symbol, f"{symbol} stock"]
        else:
            company_terms = self.company_terms[symbol]
        
        # Build search query from company terms (use top 2-3 most specific terms)
        query_parts = [f'"{term}"' for term in company_terms[:2]]
        query = ' OR '.join(query_parts)
        
        # Use instance date range
        to_date = self.end_date.strftime('%Y-%m-%d')
        from_date = self.start_date.strftime('%Y-%m-%d')
        
        # Try with financial sources first (SINGLE REQUEST ONLY)
        sources_str = ','.join(self.financial_sources[:5])
        
        df = self.get_everything(
            query=query,
            sources=sources_str,
            from_date=from_date,
            to_date=to_date,
            page_size=max_articles
        )
        
        if df is not None and not df.empty:
            df['symbol'] = symbol
            df['company_name'] = company_terms[0]
            df = self._calculate_relevance(df, company_terms)
        
        return df
    
    def _calculate_relevance(self, df, company_terms):
        """Calculate relevance score based on company term mentions"""
        if df.empty:
            return df
        
        def score_article(row):
            text = (str(row.get('title', '')) + ' ' + 
                   str(row.get('description', '')) + ' ' +
                   str(row.get('content', ''))).lower()
            score = sum(text.count(term.lower()) for term in company_terms)
            return score
        
        df['relevance_score'] = df.apply(score_article, axis=1)
        df = df[df['relevance_score'] > 0]  # Filter irrelevant articles
        df = df.sort_values(['relevance_score', 'published_at'], ascending=[False, False])
        
        return df
    
    def collect(self):
        """
        Main collection method called by orchestrator
        Returns: List of DataFrames collected
        """
        logger.info(f"Starting NewsAPI collection for {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        all_data = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        days_coverage = (self.end_date - self.start_date).days
        
        print(f"\n📰 NewsAPI Collection")
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')} ({days_coverage} days)")
        
        if days_coverage > 30:
            print(f"⚠️  Note: NewsAPI free tier limited to 1 month. Collecting last 30 days only.")
        
        # Get general business headlines (within date range)
        try:
            print("\nFetching business headlines...")
            headlines_df = self.get_top_headlines(category='business', page_size=100)
            if headlines_df is not None and not headlines_df.empty:
                filename = f"{self.data_dir}/headlines_{timestamp}.csv"
                headlines_df.to_csv(filename, index=False)
                all_data.append(headlines_df)
                
                date_range = f"{headlines_df['published_at'].min().strftime('%Y-%m-%d')} to {headlines_df['published_at'].max().strftime('%Y-%m-%d')}"
                logger.info(f"Collected {len(headlines_df)} business headlines ({date_range})")
                print(f"✓ Collected {len(headlines_df)} business headlines ({date_range})")
        except Exception as e:
            logger.error(f"Failed to collect headlines: {str(e)}")
            print(f"✗ Failed to collect headlines: {str(e)}")
        
        # Get company-specific news for the date range
        max_companies = min(15, len(self.tickers))
        
        print(f"\nCollecting news for {max_companies} companies over {days_coverage}-day period...")
        print(f"This will take approximately {max_companies * 2} seconds (rate limiting)...")
        
        for i, symbol in enumerate(self.tickers[:max_companies], 1):
            try:
                print(f"  [{i}/{max_companies}] {symbol}...", end=' ', flush=True)
                
                company_df = self.get_company_news(symbol, max_articles=50)
                
                if company_df is not None and not company_df.empty:
                    filename = f"{self.data_dir}/{symbol}_news_{timestamp}.csv"
                    company_df.to_csv(filename, index=False)
                    all_data.append(company_df)
                    
                    date_range = f"{company_df['published_at'].min().strftime('%Y-%m-%d')} to {company_df['published_at'].max().strftime('%Y-%m-%d')}"
                    print(f"✓ {len(company_df)} articles ({date_range})")
                else:
                    print("✗ No articles in date range")
                
            except Exception as e:
                logger.error(f"Failed to collect news for {symbol}: {str(e)}")
                print(f"✗ Error: {str(e)}")
        
        print(f"\n✅ NewsAPI collection complete!")
        print(f"  Total datasets: {len(all_data)}")
        print(f"  API requests used: {self.request_count}/1000 monthly limit")
        print(f"  Estimated remaining runs this month: {1000 // (self.request_count or 1)}")
        
        # Show overall date coverage
        if all_data:
            all_articles = pd.concat(all_data, ignore_index=True)
            if not all_articles.empty and 'published_at' in all_articles.columns:
                all_articles = all_articles.dropna(subset=['published_at'])
                if not all_articles.empty:
                    actual_range = f"{all_articles['published_at'].min().strftime('%Y-%m-%d')} to {all_articles['published_at'].max().strftime('%Y-%m-%d')}"
                    print(f"  Actual date coverage: {actual_range}")
                    print(f"  Total articles collected: {len(all_articles)}")
        
        logger.info(f"NewsAPI collection complete. Collected {len(all_data)} datasets")
        return all_data


# Standalone usage example
if __name__ == "__main__":
    import json
    
    parser = argparse.ArgumentParser(description="NewsAPI Collector - Free tier: last 30 days only")
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD), default: 30 days ago (free tier limit)')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD), default: today')
    parser.add_argument('--config', default='data collection/config.json', help='Path to config file')
    
    args = parser.parse_args()
    
    # Parse dates - DEFAULT TO LAST 30 DAYS (NewsAPI free tier limit)
    start_date = None
    end_date = None
    
    if args.start_date:
        try:
            start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid start date format: {args.start_date}. Use YYYY-MM-DD")
            exit(1)
    else:
        # Default to 30 days ago (NewsAPI free tier limit)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
    
    if args.end_date and not start_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid end date format: {args.end_date}. Use YYYY-MM-DD")
            exit(1)
    
    # Load config from file
    try:
        with open(args.config, 'r') as f:
            config_data = json.load(f)
        
        api_keys = config_data.get('api_keys', {})
        
        config = {
            'api_keys': {'newsapi': api_keys.get('newsapi', '')},
            'data_directory': config_data.get('data_directory', 'data'),
            'tickers': config_data.get('tickers', TICKERS)
        }
        
    except Exception as e:
        print(f"ERROR loading config: {e}")
        exit(1)
    
    collector = NewsAPICollector(config, start_date=start_date, end_date=end_date)
    
    print("\nNewsAPI Collector - 3 Month Mode")
    print("=" * 70)
    print(f"📅 Date range: {collector.start_date.strftime('%Y-%m-%d')} to {collector.end_date.strftime('%Y-%m-%d')}")
    
    if (collector.end_date - collector.start_date).days > 30:
        print("⚠️  NewsAPI free tier limited to 1 month - collecting last 30 days only")
    
    print("=" * 70)
    
    # Run full collection
    print("\nRunning collection...")
    all_data = collector.collect()
    print(f"\n✅ Collected {len(all_data)} datasets")
    print(f"✅ API requests used: {collector.request_count}/1000")