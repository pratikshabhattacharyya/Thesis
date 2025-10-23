"""
Utility Functions
"""

import json
from pathlib import Path
import yfinance as yf

class CompanyNameCache:
    def __init__(self, cache_file=None):
        if cache_file is None:
            cache_file = Path(__file__).parent.parent / 'data' / 'cache' / 'company_names.json'
        self.cache_file = Path(cache_file)
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self.cache = self.load_cache()
    
    def load_cache(self):
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def save_cache(self):
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            print(f"Error saving cache: {e}")
    
    def get_company_name(self, ticker):
        if ticker in self.cache:
            return self.cache[ticker]
        
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            company_name = info.get('longName') or info.get('shortName') or ticker
            self.cache[ticker] = company_name
            self.save_cache()
            return company_name
        except:
            self.cache[ticker] = ticker
            self.save_cache()
            return ticker

# Global cache instance - THIS IS IMPORTANT
company_cache = CompanyNameCache()