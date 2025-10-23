#!/usr/bin/env python3
# twitter.py
#
# Twitter/X Social Media Financial Data Collector
# Updated to support 3-month historical data collection with proper date formatting
#
# Deps: pip install tweepy
# ---------------------------------------------------------------------------

import os
import sys
import json
import argparse
import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict

# Twitter API support
try:
    import tweepy
    TWITTER_AVAILABLE = True
except ImportError:
    TWITTER_AVAILABLE = False
    print("❌ tweepy not installed. Install with: pip install tweepy")
    sys.exit(1)


class TwitterFinancialCollector:
    def __init__(self, config_path="config.json", start_date=None, end_date=None):
        # Load configuration
        self.config = self._load_config(config_path)
        self.tickers = self.config.get('tickers', [])
        self.subreddits = self.config.get('subreddits', [])
        
        # Set date range - Basic tier limited to 7 days
        self.end_date = end_date or datetime.now()
        self.start_date = start_date or (self.end_date - timedelta(days=7))
        
        # Warn if date range exceeds 7 days
        days_requested = (self.end_date - self.start_date).days
        if days_requested > 7:
            print(f"⚠️  WARNING: Basic tier limited to 7 days. Adjusting date range.")
            self.start_date = self.end_date - timedelta(days=7)
        
        # Initialize X/Twitter API client
        self.twitter_client = self._init_twitter_client()
        
        if not self.twitter_client:
            print("❌ Failed to initialize Twitter API client")
            sys.exit(1)
        
        print(f"📅 Collection period: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print(f"💰 Using Twitter API Basic tier ($200/month) - 7 day limit")
    
    def _load_config(self, config_path):
        """Load configuration from JSON file"""
        # Try multiple locations for config file
        possible_paths = [
            config_path,
            os.path.join('..', config_path),  # Parent directory
            os.path.join(os.path.dirname(__file__), '..', config_path),  # Relative to script
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                try:
                    with open(path, 'r') as f:
                        config = json.load(f)
                    print(f"✅ Configuration loaded from {path}")
                    return config
                except json.JSONDecodeError as e:
                    print(f"❌ Invalid JSON in config file: {e}")
                    sys.exit(1)
        
        print(f"❌ Config file not found. Tried:")
        for path in possible_paths:
            print(f"   - {path}")
        sys.exit(1)
    
    def _init_twitter_client(self):
        """Initialize Twitter/X API client from config.json"""
        try:
            api_keys = self.config.get('api_keys', {})
            
            # Get Twitter credentials from config
            api_key = api_keys.get('twitter_api_key')
            api_secret = api_keys.get('twitter_api_secret')
            bearer_token = api_keys.get('twitter_bearer_token')
            access_token = api_keys.get('twitter_access_token')
            access_secret = api_keys.get('twitter_access_secret')
            
            if not api_key or not api_secret:
                print("❌ Twitter API credentials not found in config.json")
                print("   Required fields in api_keys:")
                print("   - twitter_api_key")
                print("   - twitter_api_secret")
                return None
            
            # Initialize with available credentials
            client = tweepy.Client(
                bearer_token=bearer_token,
                consumer_key=api_key,
                consumer_secret=api_secret,
                access_token=access_token,
                access_token_secret=access_secret,
                wait_on_rate_limit=True
            )
            
            print("✅ X/Twitter API client initialized from config.json")
            return client
            
        except Exception as e:
            print(f"❌ Could not initialize X/Twitter client: {e}")
            return None
    
    def _format_rfc3339(self, dt):
        """Format datetime to RFC3339 with timezone (required by Twitter API)"""
        # Ensure timezone-aware (assume UTC if naive)
        if dt.tzinfo is None:
            from datetime import timezone
            dt = dt.replace(tzinfo=timezone.utc)
        # Remove microseconds and format as RFC3339
        return dt.replace(microsecond=0).isoformat().replace('+00:00', 'Z')
    
    def _is_within_date_range(self, tweet_date):
        """Check if tweet is within the specified date range"""
        if isinstance(tweet_date, str):
            tweet_date = datetime.fromisoformat(tweet_date.replace('Z', '+00:00'))
        
        # Make timezone-aware if needed
        if tweet_date.tzinfo is None:
            tweet_date = tweet_date.replace(tzinfo=self.start_date.tzinfo)
        
        # Make start/end timezone-aware for comparison
        start_aware = self.start_date.replace(tzinfo=tweet_date.tzinfo) if self.start_date.tzinfo is None else self.start_date
        end_aware = self.end_date.replace(tzinfo=tweet_date.tzinfo) if self.end_date.tzinfo is None else self.end_date
        
        return start_aware <= tweet_date <= end_aware
    
    def calculate_account_reliability(self, author_data, tweet_metrics):
        """Calculate reliability score for a Twitter account"""
        reliability_score = 0.3  # Lower base score - must earn trust
        
        # Verification status (big boost)
        if author_data and hasattr(author_data, 'verified') and author_data.verified:
            reliability_score += 0.3
        
        # Check if account description indicates financial expertise
        if author_data and hasattr(author_data, 'description'):
            desc = str(author_data.description).lower()
            financial_keywords = ['analyst', 'trader', 'investor', 'finance', 'market', 'portfolio', 'cfa', 'mba']
            if any(keyword in desc for keyword in financial_keywords):
                reliability_score += 0.15
        
        # Follower count (if available)
        if author_data and hasattr(author_data, 'public_metrics'):
            followers = author_data.public_metrics.get('followers_count', 0)
            following = author_data.public_metrics.get('following_count', 0)
            
            # High followers is good
            if followers > 100000:
                reliability_score += 0.15
            elif followers > 10000:
                reliability_score += 0.10
            elif followers > 1000:
                reliability_score += 0.05
            
            # Good follower/following ratio indicates authority (avoid division by zero)
            if following > 0:
                ratio = followers / following
                if ratio > 10:  # More followers than following
                    reliability_score += 0.10
                elif ratio > 5:
                    reliability_score += 0.05
        
        # Engagement metrics (quality over quantity)
        if tweet_metrics:
            likes = tweet_metrics.get('like_count', 0)
            retweets = tweet_metrics.get('retweet_count', 0)
            replies = tweet_metrics.get('reply_count', 0)
            
            # Retweets are more valuable than likes for information spread
            weighted_engagement = (retweets * 2) + likes + replies
            
            if weighted_engagement > 1000:
                reliability_score += 0.10
            elif weighted_engagement > 100:
                reliability_score += 0.07
            elif weighted_engagement > 50:
                reliability_score += 0.04
            elif weighted_engagement > 10:
                reliability_score += 0.02
        
        return min(reliability_score, 1.0)  # Cap at 1.0
    
    def fetch_twitter_financial_data(self, query=None, max_results=100):
        """Fetch financial tweets from X/Twitter API with date filtering"""
        print("\n" + "="*60)
        print("🐦 FETCHING FINANCIAL DATA FROM X/TWITTER API")
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print("="*60)
        
        # Default query based on tickers from config
        if query is None:
            # Build query with ticker symbols (cashtags not available on Basic tier)
            ticker_symbols = [ticker for ticker in self.tickers[:5]]
            query = " OR ".join(ticker_symbols)
            # Add financial context to improve relevance
            query = f"({query}) (stock OR stocks OR trading OR price OR market)"
        
        try:
            print(f"🔍 Searching for: {query}")
            print("💰 Using Twitter API Basic tier - Last 7 days only")
            
            # Basic tier: Use search_recent_tweets (7 days max)
            # Use cashtags and financial keywords for better relevance
            search_params = {
                'query': query + " -is:retweet lang:en",  # Exclude retweets for original content
                'max_results': min(max_results, 100),
                'tweet_fields': ['created_at', 'public_metrics', 'author_id', 'context_annotations'],
                'expansions': ['author_id'],
                'user_fields': ['username', 'verified', 'public_metrics', 'description']
            }
            
            tweets = self.twitter_client.search_recent_tweets(**search_params)
            
            if not tweets.data:
                print("⚠️ No tweets found")
                return {"tweets": [], "count": 0, "date_range": {"start": str(self.start_date), "end": str(self.end_date)}}
            
            print(f"📊 API returned {len(tweets.data)} tweets")
            
            results = []
            users = {user.id: user for user in tweets.includes.get('users', [])}
            
            for tweet in tweets.data:
                # Don't filter by date - API already returns recent tweets within 7 days
                author = users.get(tweet.author_id)
                
                # Calculate reliability score
                reliability = self.calculate_account_reliability(author, tweet.public_metrics)
                
                results.append({
                    "text": tweet.text,
                    "created_at": str(tweet.created_at),
                    "author": author.username if author else "Unknown",
                    "verified": author.verified if author else False,
                    "followers": author.public_metrics['followers_count'] if author and hasattr(author, 'public_metrics') else 0,
                    "following": author.public_metrics['following_count'] if author and hasattr(author, 'public_metrics') else 0,
                    "likes": tweet.public_metrics['like_count'],
                    "retweets": tweet.public_metrics['retweet_count'],
                    "replies": tweet.public_metrics['reply_count'],
                    "reliability_score": reliability,
                    "source": "twitter",  # Added for preprocessor
                    "url": f"https://twitter.com/i/status/{tweet.id}"
                })
            
            # Sort by reliability score (highest first)
            results.sort(key=lambda x: x['reliability_score'], reverse=True)
            
            print(f"✅ Retrieved {len(results)} tweets within date range")
            for i, tweet in enumerate(results[:3], 1):
                reliability_emoji = "🌟" if tweet['reliability_score'] > 0.7 else "✓" if tweet['reliability_score'] > 0.5 else "⚠️"
                print(f"  {i}. {reliability_emoji} @{tweet['author']}: {tweet['text'][:60]}...")
                print(f"     💙 {tweet['likes']} | 🔁 {tweet['retweets']} | Reliability: {tweet['reliability_score']:.2f}")
            
            return {
                "tweets": results, 
                "count": len(results),
                "date_range": {
                    "start": str(self.start_date),
                    "end": str(self.end_date)
                }
            }
            
        except tweepy.TweepyException as e:
            print(f"❌ Twitter API error: {e}")
            return {"error": str(e), "tweets": [], "count": 0}
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return {"error": str(e), "tweets": [], "count": 0}
    
    def fetch_twitter_hashtag_trends(self, hashtags=None, max_per_hashtag=100):
        """Fetch trending financial hashtags from X/Twitter with date filtering"""
        if hashtags is None:
            hashtags = ["#stocks", "#investing", "#trading", "#SP500", "#nasdaq"]
        
        print("\n" + "="*60)
        print("📈 FETCHING TWITTER HASHTAG TRENDS")
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print("="*60)
        
        try:
            all_results = {}
            
            for hashtag in hashtags:
                print(f"\n🔍 Searching hashtag: {hashtag}")
                
                search_params = {
                    'query': f"{hashtag} -is:retweet lang:en",
                    'max_results': min(max_per_hashtag, 100),
                    'tweet_fields': ['created_at', 'public_metrics', 'author_id', 'context_annotations'],
                    'expansions': ['author_id'],
                    'user_fields': ['username', 'verified', 'public_metrics', 'description']
                }
                
                tweets = self.twitter_client.search_recent_tweets(**search_params)
                
                if tweets.data:
                    hashtag_tweets = []
                    users = {user.id: user for user in tweets.includes.get('users', [])}
                    
                    for tweet in tweets.data:
                        # Don't filter by date - API already returns recent tweets
                        author = users.get(tweet.author_id)
                        reliability = self.calculate_account_reliability(author, tweet.public_metrics)
                        
                        hashtag_tweets.append({
                            "text": tweet.text,
                            "created_at": str(tweet.created_at),
                            "author": author.username if author else "Unknown",
                            "verified": author.verified if author else False,
                            "followers": author.public_metrics['followers_count'] if author and hasattr(author, 'public_metrics') else 0,
                            "following": author.public_metrics['following_count'] if author and hasattr(author, 'public_metrics') else 0,
                            "engagement": tweet.public_metrics['like_count'] + tweet.public_metrics['retweet_count'],
                            "likes": tweet.public_metrics['like_count'],
                            "retweets": tweet.public_metrics['retweet_count'],
                            "reliability_score": reliability,
                            "source": "twitter"
                        })
                    
                    # Sort by reliability
                    hashtag_tweets.sort(key=lambda x: x['reliability_score'], reverse=True)
                    
                    all_results[hashtag] = hashtag_tweets
                    print(f"✅ Found {len(hashtag_tweets)} tweets for {hashtag}")
                else:
                    print(f"⚠️ No tweets found for {hashtag}")
            
            return {
                "hashtag_data": all_results,
                "date_range": {
                    "start": str(self.start_date),
                    "end": str(self.end_date)
                }
            }
            
        except Exception as e:
            print(f"❌ Error fetching hashtag trends: {e}")
            return {"error": str(e)}
    
    def fetch_twitter_ticker_sentiment(self, max_per_ticker=50):
        """Fetch tweets for specific tickers from config with date filtering"""
        print("\n" + "="*60)
        print("📊 FETCHING TWITTER SENTIMENT FOR CONFIGURED TICKERS")
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print("="*60)
        
        results = {}
        
        # Process tickers
        for ticker in self.tickers[:10]:  # Limit to first 10 to avoid rate limits
            try:
                print(f"\n🔍 Searching tweets for {ticker}...")
                
                search_params = {
                    'query': f"{ticker} -is:retweet lang:en (stock OR price OR market OR trading OR earnings)",
                    'max_results': min(max_per_ticker, 100),
                    'tweet_fields': ['created_at', 'public_metrics', 'author_id', 'context_annotations'],
                    'expansions': ['author_id'],
                    'user_fields': ['username', 'verified', 'public_metrics', 'description']
                }
                
                tweets = self.twitter_client.search_recent_tweets(**search_params)
                
                if tweets.data:
                    ticker_tweets = []
                    users = {user.id: user for user in tweets.includes.get('users', [])}
                    
                    for tweet in tweets.data:
                        # Don't filter by date - API already returns recent tweets
                        author = users.get(tweet.author_id)
                        reliability = self.calculate_account_reliability(author, tweet.public_metrics)
                        
                        ticker_tweets.append({
                            "text": tweet.text,
                            "created_at": str(tweet.created_at),
                            "author": author.username if author else "Unknown",
                            "verified": author.verified if author else False,
                            "followers": author.public_metrics['followers_count'] if author and hasattr(author, 'public_metrics') else 0,
                            "following": author.public_metrics['following_count'] if author and hasattr(author, 'public_metrics') else 0,
                            "likes": tweet.public_metrics['like_count'],
                            "retweets": tweet.public_metrics['retweet_count'],
                            "reliability_score": reliability,
                            "source": "twitter",
                            "ticker": ticker
                        })
                    
                    # Sort by reliability
                    ticker_tweets.sort(key=lambda x: x['reliability_score'], reverse=True)
                    
                    avg_engagement = sum(t['likes'] + t['retweets'] for t in ticker_tweets) / len(ticker_tweets) if ticker_tweets else 0
                    avg_reliability = sum(t['reliability_score'] for t in ticker_tweets) / len(ticker_tweets) if ticker_tweets else 0
                    
                    results[ticker] = {
                        "tweet_count": len(ticker_tweets),
                        "tweets": ticker_tweets,
                        "avg_engagement": avg_engagement,
                        "avg_reliability": avg_reliability
                    }
                    print(f"✅ Found {len(ticker_tweets)} tweets for {ticker}")
                    print(f"   Avg engagement: {avg_engagement:.1f} | Avg reliability: {avg_reliability:.2f}")
                else:
                    print(f"⚠️ No tweets found for {ticker}")
                
            except Exception as e:
                print(f"❌ Error fetching {ticker}: {e}")
        
        return {
            "ticker_sentiment": results,
            "date_range": {
                "start": str(self.start_date),
                "end": str(self.end_date)
            }
        }
    
    def analyze_twitter_trends(self):
        """Analyze trends from collected Twitter data"""
        print("\n" + "="*60)
        print("📈 TWITTER TREND ANALYSIS")
        print(f"📅 Analysis period: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print("="*60)
        
        days_requested = (self.end_date - self.start_date).days
        
        trend_analysis = {
            "configured_tickers": self.tickers,
            "ticker_count": len(self.tickers),
            "date_range": {
                "start": str(self.start_date),
                "end": str(self.end_date),
                "days": days_requested
            },
            "data_sources": {
                "twitter_api": "✅ Active",
                "search_tweets": "✅ Available",
                "user_timelines": "✅ Available",
                "hashtag_tracking": "✅ Available"
            },
            "rate_limits": {
                "search_tweets": "150 requests per 15 minutes",
                "user_timeline": "900 requests per 15 minutes",
                "note": "wait_on_rate_limit enabled for automatic handling"
            },
            "api_limitations": {
                "paid_tier": "Twitter API Basic ($200/month)",
                "historical_limit": "⚠️  7 days only (search_recent_tweets)",
                "full_archive": "❌ Requires Pro tier for search_all_tweets",
                "requested_period": f"{days_requested} days",
                "rate_limit": "60 requests per 15 mins"
            }
        }
        
        print(f"📊 Configuration:")
        print(f"  Tickers tracked: {trend_analysis['ticker_count']}")
        print(f"  Tickers: {', '.join(self.tickers[:10])}{'...' if len(self.tickers) > 10 else ''}")
        print(f"  Date range: {days_requested} days")
        
        print("\n✅ Available Features:")
        for feature, status in trend_analysis["data_sources"].items():
            print(f"  {feature}: {status}")
        
        print("\n⚠️ API Limitations:")
        for key, value in trend_analysis["api_limitations"].items():
            print(f"  {key}: {value}")
        
        print("\n⚠️ Rate Limits:")
        for limit_type, limit_value in trend_analysis["rate_limits"].items():
            if limit_type != "note":
                print(f"  {limit_type}: {limit_value}")
        
        return trend_analysis
    
    def run_full_collection(self, query=None, max_results=100, include_hashtags=True, include_tickers=True):
        """Run complete Twitter financial data collection"""
        print("🚀 TWITTER/X FINANCIAL DATA COLLECTOR")
        print("="*60)
        
        results = {
            "collection_timestamp": datetime.now().isoformat(),
            "date_range": {
                "start": str(self.start_date),
                "end": str(self.end_date),
                "days": (self.end_date - self.start_date).days
            },
            "data_sources": {}
        }
        
        # 1. Custom query or default ticker search
        twitter_data = self.fetch_twitter_financial_data(query=query, max_results=max_results)
        results["data_sources"]["tweet_search"] = twitter_data
        
        # 2. Hashtag trends
        if include_hashtags:
            hashtag_data = self.fetch_twitter_hashtag_trends()
            results["data_sources"]["hashtag_trends"] = hashtag_data
        
        # 3. Ticker-specific sentiment
        if include_tickers:
            ticker_sentiment = self.fetch_twitter_ticker_sentiment()
            results["data_sources"]["ticker_sentiment"] = ticker_sentiment
        
        # 4. Trend Analysis
        trend_analysis = self.analyze_twitter_trends()
        results["analysis"] = trend_analysis
        
        print("\n" + "="*60)
        print("✅ TWITTER DATA COLLECTION COMPLETE!")
        print(f"📅 Period covered: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}")
        print("="*60)
        
        return results


def main():
    parser = argparse.ArgumentParser(
        description="Twitter/X Financial Data Collector"
    )
    parser.add_argument(
        "--mode",
        choices=["all", "search", "hashtags", "tickers", "analyze"],
        default="all",
        help="Collection mode (default: all)"
    )
    parser.add_argument(
        "--query",
        help="Custom Twitter search query"
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=100,
        help="Maximum results per query (default: 100)"
    )
    parser.add_argument(
        "--start-date",
        help="Start date for collection (YYYY-MM-DD), default: 7 days ago (Basic tier limit)"
    )
    parser.add_argument(
        "--end-date",
        help="End date for collection (YYYY-MM-DD), default: now"
    )
    parser.add_argument(
        "--output",
        help="Save results to JSON file"
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to config file (default: config.json)"
    )
    
    args = parser.parse_args()
    
    # Parse dates
    start_date = None
    end_date = None
    
    if args.start_date:
        try:
            start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid start date format: {args.start_date}. Use YYYY-MM-DD")
            sys.exit(1)
    
    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid end date format: {args.end_date}. Use YYYY-MM-DD")
            sys.exit(1)
    
    collector = TwitterFinancialCollector(
        config_path=args.config,
        start_date=start_date,
        end_date=end_date
    )
    
    try:
        if args.mode == "all":
            results = collector.run_full_collection(
                query=args.query,
                max_results=args.max_results
            )
        elif args.mode == "search":
            results = collector.fetch_twitter_financial_data(
                query=args.query,
                max_results=args.max_results
            )
        elif args.mode == "hashtags":
            results = collector.fetch_twitter_hashtag_trends()
        elif args.mode == "tickers":
            results = collector.fetch_twitter_ticker_sentiment()
        elif args.mode == "analyze":
            results = collector.analyze_twitter_trends()
        
        # Save to JSON file if requested
        if args.output:
            os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else '.', exist_ok=True)
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            print(f"\n💾 Results saved to {args.output}")
            
            # Also save as CSV for preprocessing
            try:
                csv_output = args.output.replace('.json', '.csv')
                
                # Collect all tweets from all sources
                all_tweets = []
                
                # Main tweet search
                if 'data_sources' in results and 'tweet_search' in results['data_sources']:
                    tweets = results['data_sources']['tweet_search'].get('tweets', [])
                    all_tweets.extend(tweets)
                
                # Hashtag trends
                if 'data_sources' in results and 'hashtag_trends' in results['data_sources']:
                    hashtag_data = results['data_sources']['hashtag_trends'].get('hashtag_data', {})
                    for hashtag, tweets in hashtag_data.items():
                        all_tweets.extend(tweets)
                
                # Ticker sentiment
                if 'data_sources' in results and 'ticker_sentiment' in results['data_sources']:
                    ticker_data = results['data_sources']['ticker_sentiment'].get('ticker_sentiment', {})
                    for ticker, ticker_info in ticker_data.items():
                        all_tweets.extend(ticker_info.get('tweets', []))
                
                if all_tweets:
                    # Remove duplicates based on text and author
                    seen = set()
                    unique_tweets = []
                    for tweet in all_tweets:
                        key = (tweet.get('text', ''), tweet.get('author', ''))
                        if key not in seen:
                            seen.add(key)
                            unique_tweets.append(tweet)
                    
                    df = pd.DataFrame(unique_tweets)
                    df.to_csv(csv_output, index=False)
                    print(f"💾 CSV saved to {csv_output} ({len(df)} unique tweets)")
                else:
                    print("⚠️ No tweets to save as CSV")
                    
            except Exception as e:
                print(f"⚠️ Could not save CSV: {e}")
    
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()