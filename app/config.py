"""
Configuration and Constants
"""

from pathlib import Path

# Directory paths - using absolute path from app module location
BASE_DIR = Path(__file__).parent.parent  # Goes up from app/ to Thesis Code/
DATA_DIR = BASE_DIR / 'data'
CACHE_DIR = DATA_DIR / 'cache'
USERS_DIR = DATA_DIR / 'users'
PREFERENCES_DIR = DATA_DIR / 'preferences'
SENTIMENT_DIR = DATA_DIR / 'sentiment'

# Database paths
USERS_DB = USERS_DIR / 'users.db'
ROBINHOOD_DB = USERS_DIR / 'robinhood_tokens.db'

# Cache settings
CACHE_TTL = 60  # seconds

# Password requirements
PASSWORD_MIN_LENGTH = 8
PASSWORD_SALT = "trading_system_salt_2025"

def setup_directories():
    """Create necessary directories if they don't exist"""
    directories = [
        CACHE_DIR,
        USERS_DIR,
        PREFERENCES_DIR / 'users',
        PREFERENCES_DIR / 'recommendations',
        SENTIMENT_DIR
    ]
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
    
    print(f"✓ Directories setup complete")
    print(f"  Base: {BASE_DIR}")
    print(f"  Data: {DATA_DIR}")