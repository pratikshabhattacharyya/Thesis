"""
preprocessing/data_preprocessor.py
Step 2: Data Preprocessing Pipeline
Cleans and normalizes collected financial data
"""

import pandas as pd
import re
from datetime import datetime, time
import numpy as np
import logging

logger = logging.getLogger(__name__)

class DataPreprocessor:
    def __init__(self):
        # Company name to ticker mapping
        self.company_to_ticker = {
            'apple': 'AAPL', 'iphone': 'AAPL', 'ipad': 'AAPL', 'mac': 'AAPL',
            'microsoft': 'MSFT', 'windows': 'MSFT', 'azure': 'MSFT', 'office': 'MSFT',
            'google': 'GOOGL', 'alphabet': 'GOOGL', 'youtube': 'GOOGL', 'android': 'GOOGL',
            'amazon': 'AMZN', 'aws': 'AMZN', 'prime': 'AMZN', 'bezos': 'AMZN',
            'tesla': 'TSLA', 'elon musk': 'TSLA', 'model 3': 'TSLA', 'model y': 'TSLA',
            'nvidia': 'NVDA', 'meta': 'META', 'facebook': 'META', 'instagram': 'META',
            'jpmorgan': 'JPM', 'chase': 'JPM', 'visa': 'V', 'walmart': 'WMT'
        }
        
        # Spam/promotional keywords
        self.spam_keywords = [
            'guaranteed returns', 'risk free', 'cant lose', 'get rich quick',
            'hot stock tip', 'insider information', 'pump', 'moon', 'to the moon',
            'diamond hands', 'buy now', 'limited time', 'act fast', 'urgent',
            'penny stock', 'otc stock', 'pink sheet', 'crypto scam'
        ]
        
        # Financial terms to preserve (don't lowercase these)
        self.financial_terms = [
            'GDP', 'CPI', 'NASDAQ', 'NYSE', 'S&P', 'DOW', 'ETF', 'IPO',
            'FOMC', 'Fed', 'SEC', 'FTC', 'CEO', 'CFO', 'M&A', 'P/E'
        ]
        
    def clean_text(self, text):
        """Clean and normalize text data"""
        if pd.isna(text) or text == '':
            return ''
        
        text = str(text)
        
        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Expand common contractions
        contractions = {
            "won't": "will not", "can't": "cannot", "n't": " not",
            "'re": " are", "'ve": " have", "'ll": " will",
            "'d": " would", "'m": " am"
        }
        for contraction, expansion in contractions.items():
            text = text.replace(contraction, expansion)
        
        return text
    
    def extract_tickers(self, text):
        """Extract stock tickers from text"""
        if pd.isna(text):
            return []
        
        text = str(text).lower()
        tickers = set()
        
        # Find cashtags ($AAPL)
        cashtags = re.findall(r'\$([A-Z]{1,5})\b', str(text).upper())
        tickers.update(cashtags)
        
        # Find company names and map to tickers
        for company, ticker in self.company_to_ticker.items():
            if company in text:
                tickers.add(ticker)
        
        return list(tickers)
    
    def standardize_tickers(self, text):
        """Replace company names with tickers"""
        if pd.isna(text):
            return ''
        
        text_lower = str(text).lower()
        
        for company, ticker in self.company_to_ticker.items():
            # Replace company name with ticker
            pattern = r'\b' + re.escape(company) + r'\b'
            text_lower = re.sub(pattern, f'${ticker}', text_lower)
        
        return text_lower
    
    def is_spam(self, text, author=None, account_age_days=None):
        """Detect spam/bot content"""
        if pd.isna(text):
            return True
        
        text = str(text).lower()
        
        # Check for spam keywords
        for keyword in self.spam_keywords:
            if keyword in text:
                return True
        
        # Too short (likely spam)
        if len(text.split()) < 3:
            return True
        
        # Excessive hashtags
        hashtag_count = text.count('#')
        if hashtag_count > 5:
            return True
        
        # Excessive exclamation marks
        if text.count('!') > 3:
            return True
        
        # All caps (likely spam)
        if len(text) > 10 and text.upper() == text:
            return True
        
        # Account age check (if provided)
        if account_age_days is not None and account_age_days < 30:
            return True
        
        # Generic promotional phrases
        generic_phrases = ['click here', 'link in bio', 'dm me', 'check out my']
        if any(phrase in text for phrase in generic_phrases):
            return True
        
        return False
    
    def is_trading_day(self, dt):
        """Check if datetime is a trading day (Monday-Friday, 9:30 AM - 4:00 PM ET)"""
        if pd.isna(dt):
            return False
        
        # Check if weekday (Monday=0, Sunday=6)
        if dt.weekday() >= 5:  # Saturday or Sunday
            return False
        
        return True
    
    def get_market_session(self, dt):
        """Categorize time into market sessions"""
        if pd.isna(dt):
            return 'unknown'
        
        hour = dt.hour
        weekday = dt.weekday()
        
        # Weekend
        if weekday >= 5:
            return 'weekend'
        
        # Pre-market: 4:00 AM - 9:30 AM ET
        if 4 <= hour < 9 or (hour == 9 and dt.minute < 30):
            return 'pre_market'
        
        # Market hours: 9:30 AM - 4:00 PM ET
        if (hour == 9 and dt.minute >= 30) or (10 <= hour < 16):
            return 'market_hours'
        
        # After-hours: 4:00 PM - 8:00 PM ET
        if 16 <= hour < 20:
            return 'after_hours'
        
        # Overnight
        return 'overnight'
    
    def assign_market_weight(self, dt):
        """Assign weight based on when news/posts occur relative to market"""
        session = self.get_market_session(dt)
        
        weights = {
            'market_hours': 1.0,      # Highest weight - immediate impact
            'after_hours': 0.8,        # High weight - next day impact
            'pre_market': 0.9,         # High weight - same day impact
            'weekend': 0.5,            # Lower weight - delayed impact
            'overnight': 0.6,          # Medium weight
            'unknown': 0.3             # Low confidence
        }
        
        # Friday after-hours gets extra weight (impacts Monday)
        if session == 'after_hours' and dt.weekday() == 4:  # Friday
            return 0.9
        
        return weights.get(session, 0.3)
    
    def calculate_source_confidence(self, source, author_followers=None):
        """Assign confidence score to different sources"""
        source_scores = {
            'reuters': 0.95,
            'bloomberg': 0.95,
            'wsj': 0.90,
            'cnbc': 0.85,
            'financial times': 0.90,
            'alpha_vantage': 0.80,
            'reddit': 0.60,
            'twitter': 0.50,
            'stocktwits': 0.55
        }
        
        base_score = source_scores.get(source.lower(), 0.50)
        
        # Boost score for high-follower accounts on social media
        if author_followers is not None and source.lower() in ['twitter', 'reddit', 'stocktwits']:
            if author_followers > 100000:
                base_score += 0.15
            elif author_followers > 10000:
                base_score += 0.10
            elif author_followers > 1000:
                base_score += 0.05
        
        return min(base_score, 1.0)
    
    def preprocess_dataframe(self, df, source_type='social'):
        """
        Main preprocessing method for a DataFrame
        
        Args:
            df: DataFrame with columns like 'text', 'created_at', 'author', etc.
            source_type: 'social', 'news', or 'economic'
        """
        logger.info(f"Preprocessing {len(df)} records from {source_type}")
        
        if df.empty:
            return df
        
        df = df.copy()
        
        # Clean text columns
        text_cols = ['text', 'title', 'body', 'description', 'selftext']
        for col in text_cols:
            if col in df.columns:
                df[col] = df[col].apply(self.clean_text)
        
        # Standardize company names to tickers
        if 'text' in df.columns:
            df['text_normalized'] = df['text'].apply(self.standardize_tickers)
            df['mentioned_tickers'] = df['text'].apply(self.extract_tickers)
        
        # Mark spam (only for social media)
        if source_type == 'social':
            df['is_spam'] = df.apply(
                lambda row: self.is_spam(
                    row.get('text', ''),
                    row.get('author'),
                    row.get('account_age_days')
                ), axis=1
            )
            
            # Remove spam
            spam_count = df['is_spam'].sum()
            df = df[~df['is_spam']].copy()
            logger.info(f"Removed {spam_count} spam records")
        
        # Process timestamps
        timestamp_cols = ['created_at', 'published_at', 'time_published', 'date']
        for col in timestamp_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')
                
                # Add market session info
                df['market_session'] = df[col].apply(self.get_market_session)
                df['market_weight'] = df[col].apply(self.assign_market_weight)
                df['is_trading_day'] = df[col].apply(self.is_trading_day)
                break
        
        # Assign source confidence scores - FIXED LINE
        if 'source' in df.columns or 'source_name' in df.columns:
            source_col = 'source' if 'source' in df.columns else 'source_name'
            
            # Helper function that returns a single value
            def get_confidence(row):
                try:
                    source_val = row.get(source_col, 'unknown')
                    # Handle if source_val is a Series or has multiple values
                    if isinstance(source_val, pd.Series):
                        source_val = source_val.iloc[0] if len(source_val) > 0 else 'unknown'
                    
                    followers_val = row.get('user_followers', row.get('followers', None))
                    # Handle if followers is a Series
                    if isinstance(followers_val, pd.Series):
                        followers_val = followers_val.iloc[0] if len(followers_val) > 0 else None
                    
                    return self.calculate_source_confidence(source_val, followers_val)
                except Exception as e:
                    logger.warning(f"Error calculating confidence: {e}, returning default 0.5")
                    return 0.5
            
            df['confidence_score'] = df.apply(get_confidence, axis=1)
        
        # Tag content type
        df['content_type'] = source_type
        
        logger.info(f"Preprocessing complete. {len(df)} records remaining")
        
        return df
    
    def preprocess_all_sources(self, data_dict):
        """
        Preprocess data from all sources
        
        Args:
            data_dict: Dict with keys like 'news', 'reddit', 'twitter', etc.
                      and DataFrames as values
        
        Returns:
            Dict of preprocessed DataFrames
        """
        processed = {}
        
        source_types = {
            'news': 'news',
            'alpha_vantage': 'news',
            'reddit': 'social',
            'twitter': 'social',
            'stocktwits': 'social',
            'fred': 'economic',
            'government': 'economic'
        }
        
        for source_name, df in data_dict.items():
            if df is None or df.empty:
                continue
            
            source_type = source_types.get(source_name, 'social')
            processed[source_name] = self.preprocess_dataframe(df, source_type)
        
        return processed


# Standalone usage
if __name__ == "__main__":
    preprocessor = DataPreprocessor()
    
    # Example: Clean text
    sample_text = "Check out $AAPL!!! iPhone sales CRUSHING IT! http://spam.com #stocks #investing"
    cleaned = preprocessor.clean_text(sample_text)
    print("Cleaned:", cleaned)
    
    # Example: Extract tickers
    tickers = preprocessor.extract_tickers("Apple and Microsoft are doing great")
    print("Tickers:", tickers)
    
    # Example: Check spam
    is_spam = preprocessor.is_spam("GUARANTEED RETURNS!!! Buy now!!!")
    print("Is spam:", is_spam)
    
    # Example: Process sample DataFrame
    df = pd.DataFrame({
        'text': [
            'Apple earnings beat expectations',
            'SPAM SPAM GUARANTEED RETURNS!!!',
            'Microsoft Azure growth strong'
        ],
        'created_at': [
            '2024-01-15 14:30:00',
            '2024-01-15 09:00:00',
            '2024-01-13 18:00:00'  # Weekend
        ],
        'source': ['reuters', 'unknown', 'bloomberg']
    })
    
    processed = preprocessor.preprocess_dataframe(df, source_type='news')
    print("\nProcessed DataFrame:")
    print(processed[['text', 'market_session', 'market_weight', 'confidence_score']])