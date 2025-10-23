"""
Data Loading Functions - WITH EXCLUSIONS SUPPORT
"""

import pandas as pd
import glob
from pathlib import Path
from app.config import PREFERENCES_DIR, SENTIMENT_DIR
from app.utils import company_cache

def load_portfolio_data(user_email, user_id=None):
    """Load portfolio recommendation data for a user - FILTERED BY EXCLUSIONS"""
    user_id_str = user_email.replace('@', '_').replace('.', '_')
    
    # Try user-specific files first
    rec_files = glob.glob(str(PREFERENCES_DIR / 'users' / f'{user_id_str}_*.csv'))
    
    # Fall back to general recommendations
    if not rec_files:
        rec_files = glob.glob(str(PREFERENCES_DIR / 'recommendations' / '*.csv'))
    
    # Fall back to any CSV in data directory
    if not rec_files:
        rec_files = glob.glob(str(Path('data') / '**' / '*.csv'), recursive=True)
    
    if not rec_files:
        return None
    
    try:
        latest = max(rec_files, key=lambda x: Path(x).stat().st_mtime)
        df = pd.read_csv(latest)
        
        if 'company_name' not in df.columns and 'ticker' in df.columns:
            df['company_name'] = df['ticker'].apply(company_cache.get_company_name)
        
        # Apply exclusions if user_id provided
        if user_id is not None:
            try:
                from app.exclusions import ExclusionsManager
                exclusions_mgr = ExclusionsManager()
                excluded_tickers = exclusions_mgr.get_excluded_tickers(user_id)
                
                if excluded_tickers and 'ticker' in df.columns:
                    original_count = len(df)
                    df = df[~df['ticker'].isin(excluded_tickers)]
                    filtered_count = original_count - len(df)
                    if filtered_count > 0:
                        print(f"Filtered out {filtered_count} excluded companies")
            except Exception as e:
                print(f"Could not apply exclusions: {e}")
        
        return df
    except Exception as e:
        print(f"Error loading portfolio data: {e}")
        return None

def load_sentiment_data(user_id=None):
    """Load sentiment analysis data - FILTERED BY EXCLUSIONS"""
    # Try to find sentiment files
    files = glob.glob(str(SENTIMENT_DIR / 'news_with_sentiment_*.csv'))
    
    # Fall back to any sentiment files
    if not files:
        files = glob.glob(str(SENTIMENT_DIR / '*.csv'))
    
    # Fall back to any CSV with 'sentiment' in name
    if not files:
        files = glob.glob(str(Path('data') / '**' / 'sentiment*.csv'), recursive=True)
    
    if not files:
        return None
    
    try:
        latest = max(files, key=lambda x: Path(x).stat().st_mtime)
        df = pd.read_csv(latest)
        
        if 'symbol' in df.columns and 'company_name' not in df.columns:
            df['company_name'] = df['symbol'].apply(
                lambda x: company_cache.get_company_name(x) if pd.notna(x) else 'N/A'
            )
        
        # Apply exclusions if user_id provided
        if user_id is not None and 'symbol' in df.columns:
            try:
                from app.exclusions import ExclusionsManager
                exclusions_mgr = ExclusionsManager()
                excluded_tickers = exclusions_mgr.get_excluded_tickers(user_id)
                
                if excluded_tickers:
                    original_count = len(df)
                    df = df[~df['symbol'].isin(excluded_tickers)]
                    filtered_count = original_count - len(df)
                    if filtered_count > 0:
                        print(f"Filtered out {filtered_count} excluded companies from signals")
            except Exception as e:
                print(f"Could not apply exclusions: {e}")
        
        return df
    except Exception as e:
        print(f"Error loading sentiment data: {e}")
        return None