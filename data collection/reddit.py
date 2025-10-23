"""
reddit_collector.py
Collects financial sentiment data from Reddit with 3-month historical support
UPDATED: Added support for company-specific, sector, and strategy subreddits
"""

import os
import time
import json
import logging
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

import praw
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RedditCollector:
    def __init__(self, config: Dict[str, Any], start_date: Optional[datetime] = None, end_date: Optional[datetime] = None):
        """
        Initialize with config dict containing api_keys and settings
        
        Args:
            config: Configuration dictionary
            start_date: Start date for data collection (default: 3 months ago)
            end_date: End date for data collection (default: today)
        """
        api_keys = config.get('api_keys', {})
        self.client_id = api_keys.get('reddit_client_id', '')
        self.client_secret = api_keys.get('reddit_client_secret', '')
        self.user_agent = api_keys.get('reddit_user_agent', 'ThesisFinancialAnalysis/1.0')

        self.data_dir = f"{config.get('data_directory', 'data')}/reddit"
        self.tickers: List[str] = config.get('tickers', [])
        
        # Load all subreddit categories
        self.subreddits: List[str] = config.get('subreddits', [
            'investing', 'stocks', 'StockMarket', 'SecurityAnalysis', 'wallstreetbets'
        ])
        self.subreddits_company: List[str] = config.get('subreddits_company_specific', [])
        self.subreddits_sector: List[str] = config.get('subreddits_sector', [])
        self.subreddits_strategy: List[str] = config.get('subreddits_strategy', [])
        
        # Combine all subreddits for collection (remove duplicates)
        all_subs = list(set(
            self.subreddits + 
            self.subreddits_company + 
            self.subreddits_sector + 
            self.subreddits_strategy
        ))
        self.all_subreddits = all_subs
        
        logger.info(f"📊 Configured subreddits:")
        logger.info(f"  - General: {len(self.subreddits)}")
        logger.info(f"  - Company-specific: {len(self.subreddits_company)}")
        logger.info(f"  - Sector: {len(self.subreddits_sector)}")
        logger.info(f"  - Strategy: {len(self.subreddits_strategy)}")
        logger.info(f"  - Total unique: {len(self.all_subreddits)}")

        # Set date range (default to 3 months)
        self.end_date = end_date or datetime.now()
        self.start_date = start_date or (self.end_date - timedelta(days=90))
        
        logger.info(f"📅 Collection period: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")

        os.makedirs(self.data_dir, exist_ok=True)

        # Initialize Reddit API
        try:
            self.reddit = praw.Reddit(
                client_id=self.client_id,
                client_secret=self.client_secret,
                user_agent=self.user_agent,
                ratelimit_seconds=1,
            )
            # Test connection (will be None for script apps, but call to validate creds)
            _ = self.reddit.user.me()
            logger.info("✓ Reddit API connected successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Reddit API: {e}")
            self.reddit = None

    # ---------------------------
    # Internal helpers
    # ---------------------------
    def _is_within_date_range(self, created_utc: float) -> bool:
        """Check if a post timestamp is within the specified date range"""
        try:
            post_date = datetime.fromtimestamp(created_utc)
            # Make timezone-naive comparison
            start = self.start_date.replace(tzinfo=None) if self.start_date.tzinfo else self.start_date
            end = self.end_date.replace(tzinfo=None) if self.end_date.tzinfo else self.end_date
            post_date = post_date.replace(tzinfo=None)
            return start <= post_date <= end
        except:
            return False

    def _normalize_and_save(self, df: pd.DataFrame, filename: str) -> pd.DataFrame:
        """
        Normalize schema to:
          - created_at: ISO 8601 (UTC) string
          - mentioned_tickers: list[str]
        Then save to CSV.
        """
        df = df.copy()

        # 1) Ensure created_at (UTC, ISO8601: 2025-10-07T20:30:12Z)
        if 'created_at' in df.columns:
            df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce', utc=True)
        elif 'created_utc' in df.columns:
            # created_utc may be epoch seconds (float) or datetime-like
            try:
                df['created_at'] = pd.to_datetime(df['created_utc'], unit='s', errors='raise', utc=True)
            except Exception:
                df['created_at'] = pd.to_datetime(df['created_utc'], errors='coerce', utc=True)
        else:
            df['created_at'] = pd.NaT

        df = df.dropna(subset=['created_at']).copy()
        df['created_at'] = df['created_at'].dt.strftime('%Y-%m-%dT%H:%M:%SZ')

        # 2) Ensure mentioned_tickers (list[str]) exists
        if 'mentioned_tickers' not in df.columns:
            if 'ticker' in df.columns:
                df['mentioned_tickers'] = df['ticker'].apply(
                    lambda x: [str(x).strip().upper()] if pd.notna(x) and str(x).strip() else []
                )
            elif 'tickers' in df.columns:
                df['mentioned_tickers'] = df['tickers'].fillna('').apply(
                    lambda s: [t.strip().upper() for t in str(s).split(',') if t.strip()]
                )
            else:
                df['mentioned_tickers'] = [[] for _ in range(len(df))]

        # 3) Basic hygiene
        for col in ['title', 'text', 'author', 'subreddit']:
            if col in df.columns:
                df[col] = df[col].fillna('')

        # 4) Consistent column ordering
        preferred = [
            'post_id', 'subreddit', 'author', 'created_at',
            'title', 'text', 'mentioned_tickers',
            'score', 'upvote_ratio', 'num_comments',
            'url', 'permalink', 'created_utc'  # keep raw for debugging if present
        ]
        cols = [c for c in preferred if c in df.columns] + [c for c in df.columns if c not in preferred]
        df = df[cols]

        # Save
        df.to_csv(filename, index=False)
        logger.info(f"✓ Saved {len(df)} rows to {filename}")
        return df

    # ---------------------------
    # Public collection methods
    # ---------------------------
    def search_ticker_posts(self, subreddit_name: str, ticker: str, limit: int = 100, time_filter: str = 'all') -> List[Dict[str, Any]]:
        """
        Search for posts mentioning a specific ticker with date filtering
        
        Args:
            subreddit_name: Name of subreddit to search
            ticker: Ticker symbol to search for
            limit: Maximum number of posts to retrieve
            time_filter: Reddit time filter ('hour', 'day', 'week', 'month', 'year', 'all')
        """
        if not self.reddit:
            return []

        posts: List[Dict[str, Any]] = []

        try:
            subreddit = self.reddit.subreddit(subreddit_name)

            # Search for ticker with $ prefix and plain ticker
            search_queries = [f"${ticker}", ticker]

            for query in search_queries:
                try:
                    # Use 'all' time filter to get maximum historical data
                    for submission in subreddit.search(query, limit=limit, time_filter=time_filter, sort='new'):
                        # Check if within date range
                        created_utc = float(getattr(submission, 'created_utc', 0))
                        if not self._is_within_date_range(created_utc):
                            continue
                        
                        # Check if ticker is actually mentioned
                        text = f"{submission.title} {getattr(submission, 'selftext', '')}".upper()
                        if ticker.upper() in text or f"${ticker.upper()}" in text:
                            posts.append({
                                'ticker': ticker.upper(),
                                'mentioned_tickers': [ticker.upper()],
                                'subreddit': subreddit_name,
                                'post_id': submission.id,
                                'title': submission.title,
                                'text': getattr(submission, 'selftext', ''),
                                'author': str(submission.author),
                                'score': submission.score,
                                'upvote_ratio': getattr(submission, 'upvote_ratio', None),
                                'num_comments': submission.num_comments,
                                'created_utc': created_utc,
                                'url': submission.url,
                                'permalink': f"https://reddit.com{submission.permalink}"
                            })

                    time.sleep(0.5)  # Rate limiting

                except Exception as e:
                    logger.warning(f"Error searching '{query}' in r/{subreddit_name}: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error accessing r/{subreddit_name}: {e}")

        # Remove duplicates based on post_id
        seen_ids = set()
        unique_posts = []
        for post in posts:
            if post['post_id'] not in seen_ids:
                seen_ids.add(post['post_id'])
                unique_posts.append(post)

        return unique_posts

    def get_new_financial_posts(self, subreddit_name: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """
        Get new posts from a subreddit with date filtering
        This retrieves more posts to cover the 3-month period
        """
        if not self.reddit:
            return []

        posts: List[Dict[str, Any]] = []

        try:
            subreddit = self.reddit.subreddit(subreddit_name)

            for submission in subreddit.new(limit=limit):
                # Check if within date range
                created_utc = float(getattr(submission, 'created_utc', 0))
                if not self._is_within_date_range(created_utc):
                    # If we've gone past the start date, we can stop
                    if created_utc < self.start_date.timestamp():
                        break
                    continue
                
                # Look for ticker mentions in title/text
                text = f"{submission.title} {getattr(submission, 'selftext', '')}".upper()

                mentioned_tickers: List[str] = []
                for ticker in self.tickers:
                    T = ticker.upper()
                    if T in text or f"${T}" in text:
                        mentioned_tickers.append(T)

                if mentioned_tickers:
                    posts.append({
                        'tickers': ','.join(mentioned_tickers),
                        'mentioned_tickers': mentioned_tickers,
                        'subreddit': subreddit_name,
                        'post_id': submission.id,
                        'title': submission.title,
                        'text': getattr(submission, 'selftext', ''),
                        'author': str(submission.author),
                        'score': submission.score,
                        'upvote_ratio': getattr(submission, 'upvote_ratio', None),
                        'num_comments': submission.num_comments,
                        'created_utc': created_utc,
                        'url': submission.url,
                        'permalink': f"https://reddit.com{submission.permalink}"
                    })

        except Exception as e:
            logger.error(f"Error getting new posts from r/{subreddit_name}: {e}")

        return posts

    def get_hot_financial_posts(self, subreddit_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get hot posts from a subreddit and capture any ticker mentions with date filtering"""
        if not self.reddit:
            return []

        posts: List[Dict[str, Any]] = []

        try:
            subreddit = self.reddit.subreddit(subreddit_name)

            for submission in subreddit.hot(limit=limit):
                # Check if within date range
                created_utc = float(getattr(submission, 'created_utc', 0))
                if not self._is_within_date_range(created_utc):
                    continue
                
                # Look for ticker mentions in title/text
                text = f"{submission.title} {getattr(submission, 'selftext', '')}".upper()

                mentioned_tickers: List[str] = []
                for ticker in self.tickers:
                    T = ticker.upper()
                    if T in text or f"${T}" in text:
                        mentioned_tickers.append(T)

                if mentioned_tickers:
                    posts.append({
                        'tickers': ','.join(mentioned_tickers),
                        'mentioned_tickers': mentioned_tickers,
                        'subreddit': subreddit_name,
                        'post_id': submission.id,
                        'title': submission.title,
                        'text': getattr(submission, 'selftext', ''),
                        'author': str(submission.author),
                        'score': submission.score,
                        'upvote_ratio': getattr(submission, 'upvote_ratio', None),
                        'num_comments': submission.num_comments,
                        'created_utc': created_utc,
                        'url': submission.url,
                        'permalink': f"https://reddit.com{submission.permalink}"
                    })

        except Exception as e:
            logger.error(f"Error getting hot posts from r/{subreddit_name}: {e}")

        return posts

    def collect(self) -> List[pd.DataFrame]:
        """
        Main collection method called by orchestrator
        Returns: List of DataFrames collected
        """
        if not self.reddit:
            logger.error("Reddit API not initialized. Check your credentials.")
            return []

        logger.info(f"Starting Reddit collection for {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        all_data: List[pd.DataFrame] = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Use all_subreddits for comprehensive collection
        subreddits_to_use = self.all_subreddits[:25]  # Limit to 25 to stay within rate limits
        
        print(f"\n🔍 Reddit Collection Summary")
        print(f"=" * 70)
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print(f"📊 Tickers: {len(self.tickers)}")
        print(f"📱 Subreddits: {len(subreddits_to_use)} (limited from {len(self.all_subreddits)} total)")
        print(f"   - General investing: {len([s for s in subreddits_to_use if s in self.subreddits])}")
        print(f"   - Company-specific: {len([s for s in subreddits_to_use if s in self.subreddits_company])}")
        print(f"   - Sector-focused: {len([s for s in subreddits_to_use if s in self.subreddits_sector])}")
        print(f"   - Strategy-focused: {len([s for s in subreddits_to_use if s in self.subreddits_strategy])}")
        print(f"=" * 70)

        # Collect ticker-specific posts with 'all' time filter for historical data
        print(f"\n🔍 Collecting ticker-specific posts...")
        print(f"   Searching for {min(20, len(self.tickers))} tickers across {len(subreddits_to_use)} subreddits")

        ticker_posts: List[Dict[str, Any]] = []
        for ticker in self.tickers[:20]:  # Limit to 20 tickers to stay within rate limits
            print(f"\n  ${ticker}:")
            for subreddit in subreddits_to_use:
                try:
                    # Use 'all' time filter to get historical data
                    posts = self.search_ticker_posts(subreddit, ticker, limit=100, time_filter='all')
                    ticker_posts.extend(posts)

                    if posts:
                        print(f"    r/{subreddit}: {len(posts)} posts")

                    time.sleep(1)  # Rate limiting between subreddits

                except Exception as e:
                    logger.error(f"Error collecting {ticker} from r/{subreddit}: {e}")
                    continue

        if ticker_posts:
            df_ticker = pd.DataFrame(ticker_posts).drop_duplicates(subset=['post_id'])
            filename = f"{self.data_dir}/ticker_posts_{timestamp}.csv"
            df_ticker = self._normalize_and_save(df_ticker, filename)
            all_data.append(df_ticker)
            
            # Show date coverage
            if 'created_utc' in df_ticker.columns:
                dates = pd.to_datetime(df_ticker['created_utc'], unit='s')
                date_range = f"{dates.min().strftime('%Y-%m-%d')} to {dates.max().strftime('%Y-%m-%d')}"
                logger.info(f"✓ Saved {len(df_ticker)} ticker-specific posts (coverage: {date_range})")
                print(f"\n✓ Ticker posts: {len(df_ticker)} posts ({date_range})")
            else:
                logger.info(f"✓ Saved {len(df_ticker)} ticker-specific posts")
                print(f"\n✓ Ticker posts: {len(df_ticker)} posts")

        # Collect new posts from all subreddits for better historical coverage
        print(f"\n🔍 Collecting new posts from subreddits for historical data...")

        new_posts: List[Dict[str, Any]] = []
        for subreddit in subreddits_to_use:
            try:
                posts = self.get_new_financial_posts(subreddit, limit=1000)
                new_posts.extend(posts)

                if posts:
                    print(f"  r/{subreddit}: {len(posts)} posts with ticker mentions")

                time.sleep(1)

            except Exception as e:
                logger.error(f"Error collecting new posts from r/{subreddit}: {e}")
                continue

        if new_posts:
            df_new = pd.DataFrame(new_posts).drop_duplicates(subset=['post_id'])
            filename = f"{self.data_dir}/new_posts_{timestamp}.csv"
            df_new = self._normalize_and_save(df_new, filename)
            all_data.append(df_new)
            
            # Show date coverage
            if 'created_utc' in df_new.columns:
                dates = pd.to_datetime(df_new['created_utc'], unit='s')
                date_range = f"{dates.min().strftime('%Y-%m-%d')} to {dates.max().strftime('%Y-%m-%d')}"
                logger.info(f"✓ Saved {len(df_new)} new posts (coverage: {date_range})")
                print(f"\n✓ New posts: {len(df_new)} posts ({date_range})")
            else:
                logger.info(f"✓ Saved {len(df_new)} new posts")
                print(f"\n✓ New posts: {len(df_new)} posts")

        # Collect hot posts from all subreddits (current trending with date filter)
        print(f"\n🔥 Collecting hot posts from subreddits...")

        hot_posts: List[Dict[str, Any]] = []
        for subreddit in subreddits_to_use:
            try:
                posts = self.get_hot_financial_posts(subreddit, limit=100)
                hot_posts.extend(posts)

                if posts:
                    print(f"  r/{subreddit}: {len(posts)} posts with ticker mentions")

                time.sleep(1)

            except Exception as e:
                logger.error(f"Error collecting hot posts from r/{subreddit}: {e}")
                continue

        if hot_posts:
            df_hot = pd.DataFrame(hot_posts).drop_duplicates(subset=['post_id'])
            filename = f"{self.data_dir}/hot_posts_{timestamp}.csv"
            df_hot = self._normalize_and_save(df_hot, filename)
            all_data.append(df_hot)
            logger.info(f"✓ Saved {len(df_hot)} hot posts")
            print(f"\n✓ Hot posts: {len(df_hot)} posts")

        # Summary
        total_posts = sum(len(df) for df in all_data)
        print(f"\n{'=' * 70}")
        print(f"✅ Reddit collection complete!")
        print(f"{'=' * 70}")
        print(f"  Total unique posts collected: {total_posts}")
        print(f"  Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")

        if all_data:
            all_posts = pd.concat(all_data, ignore_index=True).drop_duplicates(subset=['post_id'])
            print(f"\n  📊 Posts by subreddit:")
            subreddit_counts = all_posts['subreddit'].value_counts().head(10)
            for sub, count in subreddit_counts.items():
                print(f"     r/{sub}: {count}")
            
            if len(subreddit_counts) < len(all_posts['subreddit'].unique()):
                print(f"     ... and {len(all_posts['subreddit'].unique()) - 10} more")
            
            # Show actual date coverage
            if 'created_utc' in all_posts.columns:
                dates = pd.to_datetime(all_posts['created_utc'], unit='s')
                print(f"\n  📅 Actual date coverage: {dates.min().strftime('%Y-%m-%d')} to {dates.max().strftime('%Y-%m-%d')}")
                print(f"  📆 Total days covered: {(dates.max() - dates.min()).days}")
            
            # Show ticker distribution
            if 'mentioned_tickers' in all_posts.columns:
                print(f"\n  💹 Top mentioned tickers:")
                all_tickers = []
                for tickers_list in all_posts['mentioned_tickers']:
                    if isinstance(tickers_list, list):
                        all_tickers.extend(tickers_list)
                    elif isinstance(tickers_list, str):
                        all_tickers.extend([t.strip() for t in tickers_list.split(',') if t.strip()])
                
                if all_tickers:
                    ticker_counts = pd.Series(all_tickers).value_counts().head(10)
                    for ticker, count in ticker_counts.items():
                        print(f"     ${ticker}: {count} mentions")

        logger.info(f"Reddit collection complete. Collected {len(all_data)} datasets with {total_posts} total posts")
        return all_data


# Standalone usage
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reddit Collector with 3-month support and expanded subreddit coverage")
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD), default: 3 months ago')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD), default: today')
    parser.add_argument('--config', default='data collection/config.json', help='Path to config file')
    
    args = parser.parse_args()
    
    print("Reddit Collector - Enhanced Edition")
    print("=" * 70)
    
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

    # Load config
    try:
        with open(args.config, 'r') as f:
            config_data = json.load(f)

        config = {
            'api_keys': config_data.get('api_keys', {}),
            'data_directory': config_data.get('data_directory', 'data'),
            'tickers': config_data.get('tickers', []),
            'subreddits': config_data.get('subreddits', []),
            'subreddits_company_specific': config_data.get('subreddits_company_specific', []),
            'subreddits_sector': config_data.get('subreddits_sector', []),
            'subreddits_strategy': config_data.get('subreddits_strategy', []),
        }

    except Exception as e:
        print(f"❌ Error loading config: {e}")
        print("Please ensure config.json has reddit_client_id and reddit_client_secret")
        raise SystemExit(1)

    # Test collector
    collector = RedditCollector(config, start_date=start_date, end_date=end_date)

    if collector.reddit:
        print("\n✓ Reddit API connected")
        print(f"📅 Collection period: {collector.start_date.strftime('%Y-%m-%d')} to {collector.end_date.strftime('%Y-%m-%d')}")
        print("\n" + "=" * 70)
        print("Running full collection...")
        all_data = collector.collect()
        print(f"\n✅ Collected {len(all_data)} datasets")
    else:
        print("\n✗ Reddit API connection failed")
        print("Please check your credentials in config.json")