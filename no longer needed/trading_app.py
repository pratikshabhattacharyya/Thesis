"""
Sentiment-Based Trading System - Complete Working App
Save as: trading_app.py
Run with: streamlit run trading_app.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import glob
import json
from pathlib import Path
import subprocess
import hashlib
import re
import sqlite3
import yfinance as yf
import os

# Import your existing modules
try:
    from user_preference_system import UserProfile, RiskLevel, recommend_stocks
except ImportError:
    st.error("⚠️ Please ensure user_preference_system.py is in the same directory")

# ============================================================================
# DIRECTORY SETUP
# ============================================================================

def setup_directories():
    """Create necessary directories if they don't exist"""
    directories = [
        'data/cache',
        'data/users',
        'data/preferences/users',
        'data/preferences/recommendations',
        'data/sentiment'
    ]
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)

# Call this at startup
setup_directories()

# ============================================================================
# COMPANY NAME CACHE
# ============================================================================

class CompanyNameCache:
    def __init__(self, cache_file='data/cache/company_names.json'):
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

company_cache = CompanyNameCache()

# ============================================================================
# ROBINHOOD INTEGRATION
# ============================================================================

class RobinhoodIntegration:
    def __init__(self, db_path='data/users/robinhood_tokens.db'):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_database()
    
    def init_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS robinhood_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                account_number TEXT,
                connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1
            )
        ''')
        conn.commit()
        conn.close()
    
    def connect_account(self, user_id, username, password):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO robinhood_accounts 
                (user_id, account_number, is_active)
                VALUES (?, ?, 1)
            ''', (user_id, username))
            conn.commit()
            conn.close()
            return True, "Account connected successfully! (Demo mode)"
        except Exception as e:
            return False, f"Connection failed: {str(e)}"
    
    def get_account_status(self, user_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT account_number, connected_at, is_active
                FROM robinhood_accounts WHERE user_id = ?
            ''', (user_id,))
            result = cursor.fetchone()
            conn.close()
            
            if result:
                return {
                    'connected': True,
                    'account_number': result[0],
                    'connected_at': result[1],
                    'is_active': result[2]
                }
            return {'connected': False}
        except:
            return {'connected': False}
    
    def disconnect_account(self, user_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE robinhood_accounts SET is_active = 0 WHERE user_id = ?
            ''', (user_id,))
            conn.commit()
            conn.close()
            return True
        except:
            return False
    
    def get_portfolio_holdings(self, user_id):
        return [
            {'symbol': 'AAPL', 'shares': 10, 'avg_cost': 150.00, 'current_price': 175.50},
            {'symbol': 'MSFT', 'shares': 5, 'avg_cost': 300.00, 'current_price': 380.25},
        ]

robinhood = RobinhoodIntegration()

# ============================================================================
# AUTHENTICATION MANAGER
# ============================================================================

class AuthenticationManager:
    def __init__(self, db_path='data/users/users.db'):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_database()
    
    def init_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                risk_profile TEXT DEFAULT 'moderate',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                education_completed BOOLEAN DEFAULT 0,
                quiz_score INTEGER DEFAULT 0,
                quiz_attempts INTEGER DEFAULT 0,
                quiz_passed_at TIMESTAMP
            )
        ''')
        
        # Add new columns if they don't exist (for existing databases)
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN education_completed BOOLEAN DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN quiz_score INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN quiz_attempts INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN quiz_passed_at TIMESTAMP")
        except sqlite3.OperationalError:
            pass
        
        conn.commit()
        conn.close()
    
    def hash_password(self, password):
        salt = "trading_system_salt_2025"
        return hashlib.sha256((password + salt).encode()).hexdigest()
    
    def validate_email(self, email):
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
    
    def validate_password(self, password):
        if len(password) < 8:
            return False, "Password must be at least 8 characters"
        if not re.search(r'[A-Z]', password):
            return False, "Must contain uppercase letter"
        if not re.search(r'[a-z]', password):
            return False, "Must contain lowercase letter"
        if not re.search(r'[0-9]', password):
            return False, "Must contain number"
        return True, "Valid"
    
    def register_user(self, email, password, full_name, risk_profile='moderate'):
        if not self.validate_email(email):
            return False, "Invalid email format"
        
        is_valid, message = self.validate_password(password)
        if not is_valid:
            return False, message
        
        password_hash = self.hash_password(password)
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (email, password_hash, full_name, risk_profile)
                VALUES (?, ?, ?, ?)
            ''', (email.lower(), password_hash, full_name, risk_profile))
            conn.commit()
            user_id = cursor.lastrowid
            conn.close()
            
            self.create_user_profile(email, risk_profile)
            return True, f"User registered! ID: {user_id}"
        except sqlite3.IntegrityError:
            return False, "Email already exists"
        except Exception as e:
            return False, f"Registration failed: {str(e)}"
    
    def login_user(self, email, password):
        password_hash = self.hash_password(password)
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, email, full_name, risk_profile, created_at, 
                       education_completed, quiz_score, quiz_attempts
                FROM users
                WHERE email = ? AND password_hash = ? AND is_active = 1
            ''', (email.lower(), password_hash))
            
            user = cursor.fetchone()
            
            if user:
                cursor.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', (user[0],))
                conn.commit()
                
                user_data = {
                    'id': user[0],
                    'email': user[1],
                    'full_name': user[2],
                    'risk_profile': user[3],
                    'created_at': user[4],
                    'education_completed': bool(user[5]),
                    'quiz_score': user[6],
                    'quiz_attempts': user[7]
                }
                conn.close()
                return True, user_data
            else:
                conn.close()
                return False, "Invalid email or password"
        except Exception as e:
            return False, f"Login failed: {str(e)}"
    
    def update_quiz_results(self, user_id, score):
        """Update user's quiz score and completion status"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get current attempts
            cursor.execute('SELECT quiz_attempts FROM users WHERE id = ?', (user_id,))
            result = cursor.fetchone()
            attempts = result[0] if result else 0
            
            # Update score and attempts
            cursor.execute('''
                UPDATE users 
                SET quiz_score = ?, 
                    quiz_attempts = ?,
                    education_completed = ?,
                    quiz_passed_at = CASE WHEN ? >= 90 THEN CURRENT_TIMESTAMP ELSE NULL END
                WHERE id = ?
            ''', (score, attempts + 1, 1 if score >= 90 else 0, score, user_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error updating quiz results: {e}")
            return False
    
    def create_user_profile(self, email, risk_profile):
        try:
            risk_mapping = {
                'conservative': RiskLevel.CONSERVATIVE,
                'moderate': RiskLevel.MODERATE,
                'aggressive': RiskLevel.AGGRESSIVE
            }
            
            user_id = email.replace('@', '_').replace('.', '_')
            profile = UserProfile(user_id, risk_mapping.get(risk_profile, RiskLevel.MODERATE))
            
            profile_dir = Path('data/preferences/users')
            profile_dir.mkdir(parents=True, exist_ok=True)
            profile.save_to_file(f"{profile_dir}/{user_id}.json")
        except Exception as e:
            print(f"Error creating user profile: {e}")
    
    def update_risk_profile(self, email, new_risk_profile):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET risk_profile = ? WHERE email = ?', 
                         (new_risk_profile, email.lower()))
            conn.commit()
            conn.close()
            self.create_user_profile(email, new_risk_profile)
            return True
        except:
            return False

auth_manager = AuthenticationManager()

# ============================================================================
# EDUCATIONAL CONTENT - EXPANDED
# ============================================================================

EDUCATIONAL_MODULES = {
    "Module 1: Stock Market Basics": {
        "lessons": [
            {
                "title": "What is a Stock?",
                "content": """
                ### 📊 Understanding Stocks
                
                A **stock** (also called a share or equity) represents partial ownership in a company. 
                When you buy a stock, you're buying a piece of that business.
                
                **Real-World Example:**
                If Apple has 16 billion shares and you own 100 shares, you own 0.00000000625% of Apple.
                
                **Why Do Companies Sell Stocks?**
                - 💰 Raise money for growth
                - 🏗️ Fund new projects
                - 💼 Pay off debts
                - 📈 Expand operations
                
                **How Do You Make Money?**
                
                **1. Capital Gains (Price Appreciation)**
                - Buy at $100, sell at $150 = $50 profit per share
                
                **2. Dividends (Quarterly Payments)**
                - Some companies pay shareholders quarterly
                - Example: $0.50 per share every 3 months
                
                **3. Stock Splits**
                - Company splits shares (1 → 2, value halves per share)
                - You own more shares, same total value
                
                **Types of Stocks:**
                
                **Common Stock** 🗳️
                - Voting rights at shareholder meetings
                - Dividends not guaranteed
                - Most stocks are common
                
                **Preferred Stock** ⭐
                - Fixed dividends
                - No voting rights
                - Priority if company liquidates
                
                **Blue Chip Stocks** 💎
                - Large, established companies
                - Example: Coca-Cola, Microsoft
                - Generally safer, lower returns
                
                **Growth Stocks** 🚀
                - High growth potential
                - Usually no dividends
                - Higher risk, higher reward
                
                **Value Stocks** 💰
                - Trading below "true" value
                - Good fundamentals, low price
                - Slower growth, lower risk
                """
            },
            {
                "title": "How Stock Markets Work",
                "content": """
                ### 🏛️ Stock Market Mechanics
                
                **Stock Exchanges: Where Trading Happens**
                
                **NYSE (New York Stock Exchange)** 🏛️
                - Founded: 1792
                - Location: Wall Street, NYC
                - Largest exchange by market cap
                - Physical trading floor + electronic
                
                **NASDAQ** 💻
                - Founded: 1971
                - Fully electronic exchange
                - Tech-heavy (Apple, Microsoft, Amazon)
                - Known for growth stocks
                
                **Other Major Exchanges:**
                - 🇬🇧 LSE (London Stock Exchange)
                - 🇯🇵 TSE (Tokyo Stock Exchange)
                - 🇨🇳 SSE (Shanghai Stock Exchange)
                
                **How a Trade Works:**
                
                **Step 1: You Place an Order** 📱
                - Open your broker app (like Robinhood)
                - Search for stock (e.g., "AAPL")
                - Choose order type
                - Submit order
                
                **Step 2: Order Routes to Exchange** 🔄
                - Broker sends to exchange
                - Takes milliseconds
                - Multiple exchanges compete
                
                **Step 3: Matching Engine** 🤝
                - Computer matches buyers and sellers
                - Highest buy price meets lowest sell price
                - Trade executes instantly
                
                **Step 4: Settlement** ✅
                - Trade clears in T+2 (2 business days)
                - Money and shares transfer
                - You officially own the stock
                
                **Trading Hours:**
                
                **Regular Session** ⏰
                - 9:30 AM - 4:00 PM ET
                - Monday - Friday
                - Highest volume, best prices
                
                **Pre-Market** 🌅
                - 4:00 AM - 9:30 AM ET
                - Lower volume
                - Can be volatile
                - React to overnight news
                
                **After-Hours** 🌙
                - 4:00 PM - 8:00 PM ET
                - Earnings reports often released
                - Less liquidity
                - Wider bid-ask spreads
                
                **Market Participants:**
                
                **Retail Investors** 👤
                - Individual traders (you!)
                - Smaller trade sizes
                - Use brokers like Robinhood
                
                **Institutional Investors** 🏢
                - Hedge funds, mutual funds
                - Large trade volumes
                - Move markets
                
                **Market Makers** 🎯
                - Provide liquidity
                - Buy and sell continuously
                - Profit from bid-ask spread
                
                **High-Frequency Traders** ⚡
                - Algorithms trading in microseconds
                - Thousands of trades per day
                - Profit from tiny price differences
                """
            },
            {
                "title": "Reading Stock Quotes",
                "content": """
                ### 📈 Understanding Stock Quotes
                
                **Ticker Symbol** 🏷️
                - Unique code for each stock
                - AAPL = Apple
                - MSFT = Microsoft
                - GOOGL = Google/Alphabet
                
                **Current Price** 💵
                - Last trade price
                - Updates in real-time
                - Example: $175.50
                
                **Change** 📊
                - Dollar change from previous close
                - Percentage change
                - Green = up, Red = down
                - Example: +$5.25 (+3.08%)
                
                **Volume** 📦
                - Number of shares traded today
                - High volume = more interest
                - Average volume shows typical activity
                
                **Market Cap** 💎
                - Total company value
                - Price × Total Shares Outstanding
                - Categories:
                  - Large Cap: > $10B
                  - Mid Cap: $2B - $10B
                  - Small Cap: < $2B
                
                **P/E Ratio** 🧮
                - Price-to-Earnings ratio
                - Stock Price ÷ Earnings Per Share
                - High P/E = expensive or high growth
                - Low P/E = cheap or low growth
                - Example: P/E of 25 means you pay $25 for every $1 of earnings
                
                **52-Week High/Low** 📅
                - Highest and lowest prices in past year
                - Shows volatility and trend
                
                **Bid Price** 🟢
                - Highest price buyers willing to pay
                - Example: $175.48
                
                **Ask Price** 🔴
                - Lowest price sellers willing to accept
                - Example: $175.52
                
                **Bid-Ask Spread** ↔️
                - Difference between bid and ask
                - $175.52 - $175.48 = $0.04
                - Smaller spread = more liquid
                
                **Example Stock Quote:**
                ```
                AAPL - Apple Inc.
                $175.50  +5.25 (+3.08%)
                
                Open: $170.25
                High: $176.80
                Low: $169.95
                Volume: 52.3M
                Avg Volume: 48.2M
                
                Market Cap: $2.8T
                P/E Ratio: 28.5
                Dividend Yield: 0.52%
                
                52-Week High: $180.25
                52-Week Low: $125.85
                
                Bid: $175.48 x 500
                Ask: $175.52 x 300
                ```
                """
            }
        ]
    },
    
    "Module 2: Order Types & Trading": {
        "lessons": [
            {
                "title": "Market Orders",
                "content": """
                ### 🚀 Market Orders
                
                A **market order** buys or sells immediately at the current best available price.
                
                **How It Works:**
                - You want to buy AAPL "at market"
                - Current ask price: $175.50
                - Your order executes instantly at $175.50 (or very close)
                
                **Advantages:** ✅
                - **Speed**: Executes immediately
                - **Certainty**: Almost always fills
                - **Simplicity**: Easy for beginners
                
                **Disadvantages:** ❌
                - **Price Uncertainty**: Final price can differ
                - **Slippage**: May get worse price in fast markets
                - **Not Ideal for Volatile Stocks**: Price can move quickly
                
                **When to Use Market Orders:**
                - 📈 Buying blue-chip stocks (low volatility)
                - ⏰ During regular market hours
                - 💰 When speed matters more than price
                - 📊 For liquid stocks (high volume)
                
                **When NOT to Use:**
                - 🌙 After-hours or pre-market
                - 📉 Highly volatile stocks
                - 💎 Low-volume stocks
                - 📰 Right after major news
                
                **Example:**
                You place a market order to buy 10 shares of AAPL:
                - Expected price: $175.50
                - Actual fill: $175.52 (close enough!)
                - Total cost: $1,755.20
                """
            },
            {
                "title": "Limit Orders",
                "content": """
                ### 🎯 Limit Orders
                
                A **limit order** sets the maximum price you'll pay (buy) or minimum you'll accept (sell).
                
                **Buy Limit Order:**
                - AAPL trading at $175
                - You set limit at $173
                - Order only executes if price drops to $173 or below
                
                **Sell Limit Order:**
                - You own AAPL, currently $175
                - You set limit at $180
                - Order only executes if price rises to $180 or above
                
                **Advantages:** ✅
                - **Price Control**: Exact price or better
                - **Patience Rewarded**: Can get better prices
                - **No Surprises**: Know your exact cost
                
                **Disadvantages:** ❌
                - **May Not Fill**: Price might not reach your limit
                - **Partial Fills**: Might only get some shares
                - **Missed Opportunities**: Stock might run away
                
                **Time in Force Options:**
                
                **Day Order** 📅
                - Expires at market close
                - Most common
                
                **GTC (Good 'Til Canceled)** ♾️
                - Active until you cancel
                - Usually 90 days max
                
                **IOC (Immediate or Cancel)** ⚡
                - Fills immediately or cancels
                - Partial fills allowed
                
                **FOK (Fill or Kill)** 💥
                - All shares or nothing
                - Cancels if can't fill completely
                
                **Example Strategy:**
                ```
                AAPL currently at $175
                
                Conservative: Set buy limit at $170
                - Wait for 3% dip
                - More likely to fill
                
                Aggressive: Set buy limit at $174.50
                - Willing to pay near current price
                - More likely to execute
                ```
                """
            },
            {
                "title": "Stop-Loss Orders",
                "content": """
                ### 🛑 Stop-Loss Orders
                
                A **stop-loss** automatically sells your stock if it drops to a certain price, protecting you from major losses.
                
                **How It Works:**
                1. You buy AAPL at $180
                2. Set stop-loss at $162 (10% below)
                3. If price drops to $162, automatically sells
                4. Limits your loss to $18 per share (10%)
                
                **Types of Stop Orders:**
                
                **Stop-Market Order** 🚨
                - Becomes market order when triggered
                - Guarantees execution
                - Doesn't guarantee price
                - May sell below stop price in fast markets
                
                **Stop-Limit Order** 🎚️
                - Becomes limit order when triggered
                - You set stop price AND limit price
                - More control, but may not execute
                
                **Example:**
                ```
                Stock: AAPL @ $180
                Stop Price: $162
                Limit Price: $160
                
                Price drops to $162 → Triggers
                Becomes limit sell at $160
                Only sells if can get $160 or better
                Risk: May not sell if drops too fast
                ```
                
                **Trailing Stop-Loss** 📉➡️📈
                - Moves UP as stock price rises
                - Never moves down
                - Locks in profits automatically
                
                **Example:**
                ```
                Buy AAPL at $180
                Set 10% trailing stop
                
                Price rises to $200
                Stop moves to $180 (10% below $200)
                
                Price rises to $220
                Stop moves to $198 (10% below $220)
                
                Price drops to $198
                Automatically sells, locking in $18 profit!
                ```
                
                **Stop-Loss Strategies by Risk Level:**
                
                **Conservative** 🟢
                - 5-8% stop-loss
                - Tight protection
                - May get stopped out frequently
                - Better for volatile stocks
                
                **Moderate** 🟡
                - 10-15% stop-loss
                - Room for normal fluctuations
                - Most common strategy
                - Balance of protection and flexibility
                
                **Aggressive** 🔴
                - 15-20% stop-loss
                - Loose protection
                - Fewer false stops
                - Higher risk tolerance required
                
                **Common Mistakes:** ⚠️
                
                **Setting Stop Too Tight**
                - Gets triggered by normal volatility
                - Misses eventual recovery
                
                **No Stop-Loss at All**
                - Unlimited downside risk
                - Emotional decision-making
                
                **Moving Stop-Loss Down**
                - "Just a little longer..."
                - Defeats the purpose
                - Recipe for disaster
                """
            }
        ]
    },
    
    "Module 3: Risk Management": {
        "lessons": [
            {
                "title": "Position Sizing Strategy",
                "content": """
                ### 📊 Position Sizing: The Most Important Rule
                
                **The Golden Rule:** Never risk more than you can afford to lose.
                
                **Position Sizing Methods:**
                
                **1. Percentage of Portfolio** 📐
                Most common and recommended method.
                
                **Conservative Portfolio ($10,000):**
                ```
                Stock A: $200 (2%)
                Stock B: $200 (2%)
                Stock C: $300 (3%)
                Stock D: $300 (3%)
                Cash: $9,000 (90%)
                ```
                - Very safe
                - Slow growth
                - Peace of mind
                
                **Moderate Portfolio ($10,000):**
                ```
                Stock A: $400 (4%)
                Stock B: $400 (4%)
                Stock C: $400 (4%)
                Stock D: $300 (3%)
                Stock E: $300 (3%)
                Stock F: $200 (2%)
                Cash: $8,000 (80%)
                ```
                - Balanced risk/reward
                - Diversified
                - Most popular approach
                
                **Aggressive Portfolio ($10,000):**
                ```
                Stock A: $500 (5%)
                Stock B: $500 (5%)
                Stock C: $500 (5%)
                Stock D: $500 (5%)
                Stock E: $400 (4%)
                Stock F: $400 (4%)
                Cash: $7,200 (72%)
                ```
                - Higher risk
                - Higher potential returns
                - Requires experience
                
                **2. Dollar Amount Method** 💵
                Fixed dollar amount per trade.
                
                Example: $500 per stock regardless of portfolio size
                - Simple to understand
                - Easy to implement
                - Doesn't scale with portfolio
                
                **3. Volatility-Based Sizing** 📈
                Adjust position size based on stock volatility.
                
                ```
                Low Volatility (Blue Chips): 5%
                Medium Volatility: 3%
                High Volatility: 1-2%
                ```
                
                **Kelly Criterion** 🧮 (Advanced)
                Mathematical formula for optimal sizing:
                ```
                f = (bp - q) / b
                
                f = fraction of portfolio to invest
                b = odds received on bet
                p = probability of winning
                q = probability of losing (1 - p)
                ```
                
                **Why Position Sizing Matters:**
                
                **Scenario 1: No Position Sizing** ❌
                ```
                Portfolio: $10,000
                Put $5,000 (50%) into one stock
                Stock drops 40%
                Loss: $2,000
                New portfolio: $8,000 (-20%)
                ```
                
                **Scenario 2: Proper Position Sizing** ✅
                ```
                Portfolio: $10,000
                Put $500 (5%) into one stock
                Stock drops 40%
                Loss: $200
                New portfolio: $9,800 (-2%)
                ```
                
                **The Math That Matters:**
                
                If you lose 50% of your portfolio:
                - Need 100% gain to break even
                - $10,000 → $5,000 → need to double
                
                If you lose 10% of your portfolio:
                - Need only 11% gain to break even
                - $10,000 → $9,000 → $9,990
                
                **Position Sizing Rules:**
                
                1. **Never exceed 5% in single stock** 🚫
                2. **Keep 20-30% cash minimum** 💰
                3. **Smaller positions for volatile stocks** 📊
                4. **Diversify across sectors** 🌐
                5. **Adjust based on experience** 📈
                """
            },
            {
                "title": "Diversification",
                "content": """
                ### 🌐 Don't Put All Eggs in One Basket
                
                **Diversification** = Spreading investments across different assets to reduce risk.
                
                **Types of Diversification:**
                
                **1. Stock Diversification** 📊
                Own multiple stocks, not just one.
                
                **Minimum**: 5 stocks
                **Optimal**: 10-20 stocks
                **Too Many**: 30+ stocks (hard to manage)
                
                **2. Sector Diversification** 🏢
                Spread across different industries.
                
                **11 Market Sectors:**
                - 💻 Technology
                - 🏥 Healthcare
                - 🏦 Financials
                - 🛒 Consumer Discretionary
                - 🥫 Consumer Staples
                - ⚡ Energy
                - 🏭 Industrials
                - 📱 Communication Services
                - 🏠 Real Estate
                - ⚛️ Materials
                - 🔌 Utilities
                
                **Example Diversified Portfolio:**
                ```
                Tech (20%): AAPL, MSFT
                Healthcare (15%): JNJ, UNH
                Finance (15%): JPM, V
                Consumer (15%): AMZN, NKE
                Industrial (10%): BA, CAT
                Energy (10%): XOM, CVX
                Other (15%): Various sectors
                ```
                
                **3. Geographic Diversification** 🌍
                Invest across different countries/regions.
                
                - 🇺🇸 US Stocks: 60-70%
                - 🌍 International Developed: 20-30%
                - 🌏 Emerging Markets: 10%
                
                **4. Asset Class Diversification** 💎
                - Stocks (equities)
                - Bonds (fixed income)
                - Real estate (REITs)
                - Commodities (gold, oil)
                - Cash
                
                **Why Diversification Works:**
                
                **Example: No Diversification**
                ```
                All $10,000 in Tech stocks
                Tech sector crashes -30%
                Your portfolio: -30% ($7,000)
                ```
                
                **Example: Diversified**
                ```
                $3,000 in Tech (-30%) = $2,100
                $3,000 in Healthcare (+5%) = $3,150
                $3,000 in Finance (+10%) = $3,300
                $1,000 Cash (0%) = $1,000
                
                Total: $9,550 (-4.5%)
                Much better than -30%!
                ```
                
                **Correlation** 📊
                How stocks move together.
                
                - **Positive Correlation**: Move together (both tech stocks)
                - **Negative Correlation**: Move opposite (gold vs stocks)
                - **No Correlation**: Independent movements
                
                **Goal**: Own stocks with low correlation
                
                **Common Mistakes:** ⚠️
                
                **Over-Diversification** 🚫
                - Owning 50+ stocks
                - Can't track them all
                - Returns approach market average
                - Too diluted
                
                **False Diversification** ⚠️
                - Owning 5 tech stocks isn't diversified
                - All in same sector = same risk
                
                **Home Bias** 🏠
                - Only US stocks
                - Missing international opportunities
                
                **Diversification Formula:**
                ```
                Minimum stocks = 5
                Sweet spot = 10-20
                Maximum = 30
                
                Per sector = Max 30%
                Per stock = Max 5%
                Cash reserve = 20-30%
                ```
                """
            }
        ]
    },
    
    "Module 4: Technical & Fundamental Analysis": {
        "lessons": [
            {
                "title": "Reading Stock Charts",
                "content": """
                ### 📈 Technical Analysis Basics
                
                **Technical Analysis**: Study of past price movements to predict future prices.
                
                **Chart Types:**
                
                **1. Line Chart** 📉
                - Simplest type
                - Connects closing prices
                - Shows overall trend
                - Good for beginners
                
                **2. Candlestick Chart** 🕯️
                - Most popular
                - Shows open, high, low, close
                - Visual patterns
                - More information
                
                **Candlestick Anatomy:**
                ```
                    High
                     |
                 ┌───┐  ← Candle Body
                 │   │  (Open to Close)
                 └───┘
                     |
                    Low
                
                Green/White = Price went up (Bullish)
                Red/Black = Price went down (Bearish)
                ```
                
                **3. Bar Chart** 📊
                - Similar to candlestick
                - Less visual
                - Used by professionals
                
                **Key Chart Patterns:**
                
                **Support Level** 🛡️
                - Price level where stock tends to stop falling
                - Buyers step in
                - "Floor" for the price
                
                **Resistance Level** 🚧
                - Price level where stock tends to stop rising
                - Sellers step in
                - "Ceiling" for the price
                
                **Breakout** 🚀
                - Price breaks through resistance
                - Usually bullish signal
                - Often leads to sharp rise
                
                **Breakdown** 📉
                - Price breaks through support
                - Usually bearish signal
                - Often leads to sharp fall
                
                **Trend Lines** 📐
                - Connect higher lows (uptrend)
                - Connect lower highs (downtrend)
                - Help identify direction
                
                **Moving Averages** 〰️
                
                **Simple Moving Average (SMA)**
                - Average price over X days
                - 50-day and 200-day most common
                
                **Uses:**
                - Above MA = Bullish
                - Below MA = Bearish
                - "Golden Cross" = 50-day crosses above 200-day (Very bullish!)
                - "Death Cross" = 50-day crosses below 200-day (Very bearish!)
                
                **Volume** 📦
                - Number of shares traded
                - High volume = strong conviction
                - Low volume = weak conviction
                
                **Volume Rules:**
                - Price up + Volume up = Strong bullish
                - Price up + Volume down = Weak bullish
                - Price down + Volume up = Strong bearish
                - Price down + Volume down = Weak bearish
                """
            },
            {
                "title": "Fundamental Analysis",
                "content": """
                ### 💼 Company Fundamentals
                
                **Fundamental Analysis**: Evaluating a company's financial health and value.
                
                **Key Financial Metrics:**
                
                **1. Earnings Per Share (EPS)** 💰
                ```
                EPS = Net Income ÷ Shares Outstanding
                
                Higher EPS = More profitable
                Compare to previous quarters
                Look for growth trend
                ```
                
                **2. Price-to-Earnings Ratio (P/E)** 🧮
                ```
                P/E = Stock Price ÷ EPS
                
                Low P/E (< 15) = Potentially undervalued
                High P/E (> 25) = Growth expectations or overvalued
                
                Compare to:
                - Industry average
                - Historical P/E
                - Market P/E
                ```
                
                **3. Revenue Growth** 📈
                ```
                Year-over-year growth
                Quarter-over-quarter growth
                
                Good: 10%+ annual growth
                Great: 20%+ annual growth
                Excellent: 30%+ annual growth
                ```
                
                **4. Profit Margin** 💵
                ```
                Profit Margin = Net Income ÷ Revenue
                
                Shows efficiency
                Higher = Better
                
                Software: 20-30%
                Retail: 2-5%
                Finance: 15-25%
                ```
                
                **5. Debt-to-Equity Ratio** 📊
                ```
                D/E = Total Debt ÷ Shareholder Equity
                
                Low (< 0.5) = Conservative, safe
                Medium (0.5-1.5) = Normal
                High (> 2) = Risky, overleveraged
                ```
                
                **6. Return on Equity (ROE)** 🎯
                ```
                ROE = Net Income ÷ Shareholder Equity
                
                Measures profitability
                15%+ = Good
                20%+ = Excellent
                ```
                
                **Where to Find This Data:**
                - Company earnings reports (10-Q, 10-K)
                - Yahoo Finance
                - SEC EDGAR database
                - Company investor relations page
                """
            }
        ]
    }
}

# Quiz questions database
QUIZ_QUESTIONS = [
    {
        "question": "What does buying a stock represent?",
        "options": [
            "Lending money to a company",
            "Partial ownership in a company",
            "A guaranteed return on investment",
            "A loan that must be repaid"
        ],
        "correct": 1,
        "explanation": "Buying a stock means you own a small piece of the company. You're a shareholder with ownership rights."
    },
    {
        "question": "What is the recommended maximum position size per stock for beginners?",
        "options": [
            "50% of portfolio",
            "25% of portfolio",
            "10% of portfolio",
            "5% or less of portfolio"
        ],
        "correct": 3,
        "explanation": "Never invest more than 5% of your portfolio in a single stock. This limits your risk and ensures diversification."
    },
    {
        "question": "What is a stop-loss order?",
        "options": [
            "An order to buy more shares",
            "An order that automatically sells if price drops to a certain level",
            "An order to hold the stock forever",
            "An order to buy at the highest price"
        ],
        "correct": 1,
        "explanation": "A stop-loss automatically sells your stock if it drops to a certain price, protecting you from major losses."
    },
    {
        "question": "What does P/E ratio measure?",
        "options": [
            "Profit and expenses",
            "Price compared to earnings per share",
            "Portfolio efficiency",
            "Percentage of employees"
        ],
        "correct": 1,
        "explanation": "P/E ratio = Stock Price ÷ Earnings Per Share. It shows how much you're paying for each dollar of earnings."
    },
    {
        "question": "What is diversification?",
        "options": [
            "Buying only tech stocks",
            "Investing all money at once",
            "Spreading investments across different assets to reduce risk",
            "Trading frequently"
        ],
        "correct": 2,
        "explanation": "Diversification means spreading your investments across different stocks and sectors to reduce overall risk."
    },
    {
        "question": "When should you use a market order?",
        "options": [
            "Always, for every trade",
            "During regular market hours for liquid stocks when speed matters",
            "Only after hours",
            "For highly volatile stocks"
        ],
        "correct": 1,
        "explanation": "Market orders are best during regular hours for liquid stocks when you prioritize speed over exact price."
    },
    {
        "question": "What is a good stop-loss percentage for moderate risk tolerance?",
        "options": [
            "1-2%",
            "5-8%",
            "10-15%",
            "30-40%"
        ],
        "correct": 2,
        "explanation": "Moderate traders typically use 10-15% stop-losses, balancing protection with room for normal price fluctuations."
    },
    {
        "question": "What does high trading volume indicate?",
        "options": [
            "The stock is about to crash",
            "Strong interest and conviction in the price movement",
            "The stock is worthless",
            "Nothing important"
        ],
        "correct": 1,
        "explanation": "High volume shows strong interest from traders and typically confirms the strength of a price movement."
    },
    {
        "question": "What is the minimum number of stocks recommended for proper diversification?",
        "options": [
            "1 stock",
            "2-3 stocks",
            "5-10 stocks",
            "50+ stocks"
        ],
        "correct": 2,
        "explanation": "You should own at least 5-10 stocks across different sectors for proper diversification and risk management."
    },
    {
        "question": "What does this app's sentiment analysis do?",
        "options": [
            "Predicts lottery numbers",
            "Uses AI to analyze news and social media to generate trading signals",
            "Guarantees profits",
            "Trades automatically without your permission"
        ],
        "correct": 1,
        "explanation": "This app analyzes news and social media sentiment using AI to generate data-driven trading signals to help inform your decisions."
    },
    {
        "question": "What happens when a stock 'breaks resistance'?",
        "options": [
            "The company goes bankrupt",
            "Price breaks through a previous high, often leading to further gains",
            "Trading stops",
            "The stock splits"
        ],
        "correct": 1,
        "explanation": "Breaking resistance means the price pushed through a previous ceiling, often signaling bullish momentum."
    },
    {
        "question": "What is a trailing stop-loss?",
        "options": [
            "A stop that never changes",
            "A stop that moves up as price rises but never down",
            "A stop that moves down with price",
            "A stop that expires daily"
        ],
        "correct": 1,
        "explanation": "A trailing stop moves up with the stock price to lock in profits, but never moves down, protecting your gains."
    },
    {
        "question": "What does EPS stand for?",
        "options": [
            "Every Profitable Stock",
            "Earnings Per Share",
            "Electronic Payment System",
            "Expected Price Soon"
        ],
        "correct": 1,
        "explanation": "EPS = Earnings Per Share. It shows how much profit the company makes per share of stock."
    },
    {
        "question": "Why is keeping a cash reserve important?",
        "options": [
            "Banks pay high interest",
            "Provides liquidity and opportunity to buy during market dips",
            "Cash always beats stocks",
            "It's not important"
        ],
        "correct": 1,
        "explanation": "Cash reserves provide flexibility to buy during market dips and ensure you're not fully exposed to market volatility."
    },
    {
        "question": "What is the 'bid-ask spread'?",
        "options": [
            "The company's profit margin",
            "The difference between what buyers will pay and sellers will accept",
            "The stock's daily range",
            "The broker's fee"
        ],
        "correct": 1,
        "explanation": "The bid-ask spread is the difference between the highest price a buyer will pay (bid) and lowest price a seller will accept (ask)."
    },
    {
        "question": "If you lose 50% of your portfolio, what % gain do you need to break even?",
        "options": [
            "50%",
            "75%",
            "100%",
            "150%"
        ],
        "correct": 2,
        "explanation": "If you lose 50% ($10k → $5k), you need a 100% gain ($5k → $10k) to break even. This shows why protecting capital is crucial!"
    },
    {
        "question": "What does a 'Golden Cross' indicate?",
        "options": [
            "The company found gold",
            "50-day moving average crosses above 200-day MA (bullish signal)",
            "Two stocks merge",
            "A stock splits"
        ],
        "correct": 1,
        "explanation": "A Golden Cross (50-day MA crossing above 200-day MA) is a strong bullish signal suggesting upward momentum."
    },
    {
        "question": "What is the main advantage of a limit order over a market order?",
        "options": [
            "Executes faster",
            "You control the exact price you'll pay",
            "Always fills",
            "Lower commissions"
        ],
        "correct": 1,
        "explanation": "Limit orders let you set the maximum price you'll pay (or minimum you'll accept), giving you price control."
    },
    {
        "question": "What should you do before making your first trade?",
        "options": [
            "Invest all your money immediately",
            "Research the company and set a stop-loss",
            "Follow random tips from social media",
            "Invest rent money"
        ],
        "correct": 1,
        "explanation": "Always research before trading and set stop-losses to protect yourself. Never invest money you can't afford to lose."
    },
    {
        "question": "What does ROE (Return on Equity) measure?",
        "options": [
            "How much money you made",
            "How efficiently a company uses shareholder equity to generate profit",
            "The CEO's salary",
            "Stock volatility"
        ],
        "correct": 1,
        "explanation": "ROE shows how effectively a company uses shareholder investments to generate profits. Higher ROE is generally better."
    }
]

# ============================================================================
# SESSION MANAGEMENT
# ============================================================================

def init_session_state():
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user' not in st.session_state:
        st.session_state.user = None
    if 'page' not in st.session_state:
        st.session_state.page = 'login'

def logout():
    st.session_state.authenticated = False
    st.session_state.user = None
    st.session_state.page = 'login'
    st.rerun()

# ============================================================================
# PAGE CONFIG
# ============================================================================

st.set_page_config(
    page_title="Trading System",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
    <style>
    .positive { color: #00C853; }
    .negative { color: #FF5252; }
    .neutral { color: #757575; }
    </style>
    """, unsafe_allow_html=True)

init_session_state()

# ============================================================================
# AUTH PAGES
# ============================================================================

def show_login_page():
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.title("🔐 Login")
        st.markdown("---")
        
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            
            col_a, col_b = st.columns(2)
            with col_a:
                submit = st.form_submit_button("Login", use_container_width=True, type="primary")
            with col_b:
                if st.form_submit_button("Register", use_container_width=True):
                    st.session_state.page = 'register'
                    st.rerun()
            
            if submit:
                if email and password:
                    success, result = auth_manager.login_user(email, password)
                    if success:
                        st.session_state.authenticated = True
                        st.session_state.user = result
                        st.success(f"Welcome, {result['full_name']}!")
                        st.rerun()
                    else:
                        st.error(result)
                else:
                    st.error("Fill all fields")

def show_register_page():
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.title("📝 Register")
        st.markdown("---")
        
        with st.form("register_form"):
            full_name = st.text_input("Full Name")
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            confirm = st.text_input("Confirm Password", type="password")
            risk = st.selectbox("Risk Profile", ["conservative", "moderate", "aggressive"], index=1)
            
            st.info("Password: 8+ chars, uppercase, lowercase, number")
            
            col_a, col_b = st.columns(2)
            with col_a:
                submit = st.form_submit_button("Register", use_container_width=True, type="primary")
            with col_b:
                if st.form_submit_button("Back", use_container_width=True):
                    st.session_state.page = 'login'
                    st.rerun()
            
            if submit:
                if not all([full_name, email, password, confirm]):
                    st.error("Fill all fields")
                elif password != confirm:
                    st.error("Passwords don't match")
                else:
                    success, message = auth_manager.register_user(email, password, full_name, risk)
                    if success:
                        st.success(message)
                        st.balloons()
                        st.session_state.page = 'login'
                        st.rerun()
                    else:
                        st.error(message)

if not st.session_state.authenticated:
    if st.session_state.page == 'login':
        show_login_page()
    else:
        show_register_page()
    st.stop()

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

@st.cache_data(ttl=60)
def load_portfolio_data(user_email):
    user_id = user_email.replace('@', '_').replace('.', '_')
    
    # Try user-specific files first
    rec_files = glob.glob(f'data/preferences/users/{user_id}_*.csv')
    
    # Fall back to general recommendations
    if not rec_files:
        rec_files = glob.glob('data/preferences/recommendations/*.csv')
    
    # Fall back to any CSV in data directory
    if not rec_files:
        rec_files = glob.glob('data/**/*.csv', recursive=True)
    
    if not rec_files:
        return None
    
    try:
        latest = max(rec_files, key=lambda x: Path(x).stat().st_mtime)
        df = pd.read_csv(latest)
        
        if 'company_name' not in df.columns and 'ticker' in df.columns:
            df['company_name'] = df['ticker'].apply(company_cache.get_company_name)
        
        return df
    except Exception as e:
        print(f"Error loading portfolio data: {e}")
        return None

@st.cache_data(ttl=60)
def load_sentiment_data():
    # Try to find sentiment files
    files = glob.glob('data/sentiment/news_with_sentiment_*.csv')
    
    # Fall back to any sentiment files
    if not files:
        files = glob.glob('data/sentiment/*.csv')
    
    # Fall back to any CSV with 'sentiment' in name
    if not files:
        files = glob.glob('data/**/sentiment*.csv', recursive=True)
    
    if not files:
        return None
    
    try:
        latest = max(files, key=lambda x: Path(x).stat().st_mtime)
        df = pd.read_csv(latest)
        
        if 'symbol' in df.columns and 'company_name' not in df.columns:
            df['company_name'] = df['symbol'].apply(lambda x: company_cache.get_company_name(x) if pd.notna(x) else 'N/A')
        
        return df
    except Exception as e:
        print(f"Error loading sentiment data: {e}")
        return None

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown(f"### 👤 {st.session_state.user['full_name']}")
    st.caption(f"📧 {st.session_state.user['email']}")
    
    rh_status = robinhood.get_account_status(st.session_state.user['id'])
    if rh_status['connected']:
        st.success("✅ Robinhood")
    
    st.markdown("---")
    
    page = st.radio("Navigation", [
        "📊 Dashboard",
        "🎯 Signals", 
        "📚 Learn",
        "🔗 Robinhood",
        "⚙️ Settings"
    ], label_visibility="collapsed")
    
    st.markdown("---")
    
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    if st.button("🚪 Logout", use_container_width=True):
        logout()

# ============================================================================
# DASHBOARD WITH CERTIFICATION CHECK
# ============================================================================

if page == "📊 Dashboard":
    st.title("📊 Portfolio Dashboard")
    
    # Check if user is certified
    if not st.session_state.user['education_completed']:
        st.error("""
        🔒 **Feature Locked**
        
        Please complete the trading education and pass the certification quiz to access portfolio features.
        
        Go to the **📚 Learn** section to get started!
        """)
        st.stop()
    
    df = load_portfolio_data(st.session_state.user['email'])
    
    if df is None:
        st.warning("No data. Generate recommendations first!")
        
        if st.button("Generate Recommendations", type="primary"):
            user_id = st.session_state.user['email'].replace('@', '_').replace('.', '_')
            
            risk_mapping = {
                'conservative': RiskLevel.CONSERVATIVE,
                'moderate': RiskLevel.MODERATE,
                'aggressive': RiskLevel.AGGRESSIVE
            }
            
            profile = UserProfile(
                user_id,
                risk_mapping.get(st.session_state.user['risk_profile'], RiskLevel.MODERATE)
            )
            
            with st.spinner("Generating recommendations..."):
                try:
                    recommendations = recommend_stocks(profile, track_actions=True)
                    st.success("✅ Recommendations generated!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {str(e)}")
    else:
        # Check if the required columns exist
        if 'recommendation' in df.columns:
            buy_df = df[df['recommendation'] == 'BUY']
        else:
            buy_df = df.head(10)  # Show first 10 as default
        
        # Calculate total allocation safely
        if 'position_size' in df.columns:
            total_alloc = buy_df['position_size'].sum()
        else:
            total_alloc = 0.5  # Default 50% if no position_size column
        
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("💰 Total", "$10,000")
        col2.metric("💵 Cash", f"${10000 * (1-total_alloc):,.0f}")
        col3.metric("📈 Invested", f"${10000 * total_alloc:,.0f}")
        col4.metric("🎯 Positions", len(buy_df))
        
        st.markdown("---")
        st.subheader("Your Positions")
        
        if len(buy_df) > 0:
            # Dynamically determine which columns to display
            display_cols = []
            if 'ticker' in buy_df.columns:
                display_cols.append('ticker')
            if 'company_name' in buy_df.columns:
                display_cols.append('company_name')
            if 'sentiment' in buy_df.columns:
                display_cols.append('sentiment')
            if 'confidence' in buy_df.columns:
                display_cols.append('confidence')
            if 'position_size' in buy_df.columns:
                display_cols.append('position_size')
            if 'mentions' in buy_df.columns:
                display_cols.append('mentions')
            
            if display_cols:
                # Format the dataframe
                format_dict = {}
                if 'sentiment' in display_cols:
                    format_dict['sentiment'] = '{:.3f}'
                if 'confidence' in display_cols:
                    format_dict['confidence'] = '{:.2%}'
                if 'position_size' in display_cols:
                    format_dict['position_size'] = '{:.2%}'
                
                st.dataframe(
                    buy_df[display_cols].style.format(format_dict) if format_dict else buy_df[display_cols],
                    use_container_width=True,
                    height=400
                )
            else:
                st.dataframe(buy_df, use_container_width=True, height=400)

# ============================================================================
# SIGNALS WITH CERTIFICATION CHECK
# ============================================================================

elif page == "🎯 Signals":
    st.title("🎯 Trading Signals")
    
    # Check if user is certified
    if not st.session_state.user['education_completed']:
        st.error("""
        🔒 **Feature Locked**
        
        Please complete the trading education and pass the certification quiz to access trading signals.
        
        Go to the **📚 Learn** section to get started!
        """)
        st.stop()
    
    df = load_sentiment_data()
    
    if df is None:
        st.warning("No sentiment data available. Please run sentiment analysis first.")
    else:
        min_mentions = st.slider("Minimum Mentions", 1, 50, 5)
        
        if 'symbol' in df.columns and 'sentiment_compound' in df.columns:
            signals = df.groupby(['symbol', 'company_name'] if 'company_name' in df.columns else ['symbol']).agg({
                'sentiment_compound': 'mean',
                'confidence_score': 'mean' if 'confidence_score' in df.columns else lambda x: 0.5
            }).reset_index()
            
            mention_counts = df.groupby('symbol').size().reset_index(name='mentions')
            signals = signals.merge(mention_counts, on='symbol')
            signals = signals[signals['mentions'] >= min_mentions]
            
            def get_signal(sentiment):
                if sentiment > 0.2:
                    return 'STRONG BUY'
                elif sentiment > 0.05:
                    return 'BUY'
                elif sentiment < -0.2:
                    return 'STRONG SELL'
                elif sentiment < -0.05:
                    return 'SELL'
                else:
                    return 'HOLD'
            
            signals['signal'] = signals['sentiment_compound'].apply(get_signal)
            
            # Determine which columns to display
            display_cols = ['symbol']
            if 'company_name' in signals.columns:
                display_cols.append('company_name')
            display_cols.extend(['signal', 'sentiment_compound', 'mentions'])
            if 'confidence_score' in signals.columns:
                display_cols.insert(-1, 'confidence_score')
            
            st.dataframe(
                signals[display_cols],
                use_container_width=True,
                height=600
            )
        else:
            st.warning("Required columns (symbol, sentiment_compound) not found in data")
            st.dataframe(df.head(20), use_container_width=True)

# ============================================================================
# LEARN TRADING PAGE WITH CERTIFICATION
# ============================================================================

elif page == "📚 Learn":
    st.title("📚 Stock Trading Education Center")
    
    user = st.session_state.user
    
    # Check certification status
    if not user['education_completed']:
        st.warning("""
        ⚠️ **Education Required**
        
        You must complete the trading education and pass the certification quiz (90%+) to unlock:
        - 📊 Portfolio recommendations
        - 🎯 Live trading signals
        - 🔗 Robinhood integration
        - 📈 Advanced features
        """)
        
        st.info(f"""
        📊 **Your Progress:**
        - Quiz Attempts: {user['quiz_attempts']}
        - Best Score: {user['quiz_score']}%
        - Status: {'✅ Passed' if user['education_completed'] else '❌ Not Certified'}
        """)
    else:
        st.success(f"""
        ✅ **Certified Trader**
        
        Congratulations! You passed with {user['quiz_score']}%
        All features are now unlocked!
        """)
    
    st.markdown("---")
    
    # Educational modules
    tab_names = list(EDUCATIONAL_MODULES.keys()) + ["📝 Certification Quiz"]
    tabs = st.tabs(tab_names)
    
    # Display educational content
    for i, (module_name, module_data) in enumerate(EDUCATIONAL_MODULES.items()):
        with tabs[i]:
            st.header(module_name)
            
            for lesson in module_data['lessons']:
                with st.expander(f"📖 {lesson['title']}", expanded=False):
                    st.markdown(lesson['content'])
    
    # Certification Quiz Tab
    with tabs[-1]:
        st.header("📝 Certification Quiz")
        
        st.markdown("""
        ### Requirements:
        - ✅ Answer all 20 questions
        - ✅ Score 90% or higher (18/20 correct)
        - ✅ Unlock all trading features
        
        **Instructions:**
        - Read each question carefully
        - Select the best answer
        - Submit when complete
        - You can retake if needed
        """)
        
        st.markdown("---")
        
        # Initialize quiz state
        if 'quiz_answers' not in st.session_state:
            st.session_state.quiz_answers = {}
        
        if 'quiz_submitted' not in st.session_state:
            st.session_state.quiz_submitted = False
        
        # If quiz not yet submitted, show the form
        if not st.session_state.quiz_submitted:
            # Display questions in a form
            with st.form("certification_quiz"):
                for i, q in enumerate(QUIZ_QUESTIONS):
                    st.markdown(f"**Question {i+1}:** {q['question']}")
                    answer = st.radio(
                        f"Select your answer:",
                        q['options'],
                        key=f"q_{i}",
                        label_visibility="collapsed"
                    )
                    st.session_state.quiz_answers[i] = answer
                    st.markdown("---")
                
                submitted = st.form_submit_button("📝 Submit Quiz", type="primary", use_container_width=True)
                
                if submitted:
                    # Calculate score
                    correct = 0
                    results = []
                    
                    for i, q in enumerate(QUIZ_QUESTIONS):
                        user_answer = st.session_state.quiz_answers.get(i, "")
                        correct_answer = q['options'][q['correct']]
                        is_correct = user_answer == correct_answer
                        
                        if is_correct:
                            correct += 1
                        
                        results.append({
                            'question': q['question'],
                            'user_answer': user_answer,
                            'correct_answer': correct_answer,
                            'is_correct': is_correct,
                            'explanation': q['explanation']
                        })
                    
                    score = (correct / len(QUIZ_QUESTIONS)) * 100
                    
                    # Update database
                    auth_manager.update_quiz_results(user['id'], score)
                    
                    # Update session state
                    st.session_state.user['quiz_score'] = score
                    st.session_state.user['quiz_attempts'] = user['quiz_attempts'] + 1
                    st.session_state.user['education_completed'] = score >= 90
                    
                    # Store results in session state
                    st.session_state.quiz_results = results
                    st.session_state.quiz_correct = correct
                    st.session_state.quiz_final_score = score
                    
                    # Mark as submitted
                    st.session_state.quiz_submitted = True
                    
                    # Rerun to show results
                    st.rerun()
        
        # If quiz was submitted, show results (OUTSIDE the form)
        else:
            st.markdown("---")
            st.markdown("## 📊 Quiz Results")
            
            score = st.session_state.quiz_final_score
            correct = st.session_state.quiz_correct
            results = st.session_state.quiz_results
            
            if score >= 90:
                st.success(f"""
                ### 🎉 Congratulations! You Passed!
                
                **Score: {score:.0f}%** ({correct}/{len(QUIZ_QUESTIONS)} correct)
                
                You are now a certified trader on our platform!
                All features have been unlocked. 🚀
                """)
                st.balloons()
            else:
                st.error(f"""
                ### 📚 Not Quite There Yet
                
                **Score: {score:.0f}%** ({correct}/{len(QUIZ_QUESTIONS)} correct)
                
                You need 90% to pass (18/20 correct).
                Review the lessons and try again!
                """)
            
            # Show detailed results
            st.markdown("---")
            st.markdown("### Detailed Results:")
            
            for i, result in enumerate(results, 1):
                if result['is_correct']:
                    st.success(f"✅ **Question {i}:** Correct!")
                else:
                    st.error(f"❌ **Question {i}:** Incorrect")
                    st.markdown(f"**Your answer:** {result['user_answer']}")
                    st.markdown(f"**Correct answer:** {result['correct_answer']}")
                
                st.info(f"💡 {result['explanation']}")
                st.markdown("---")
            
            # Reset quiz button - NOW OUTSIDE THE FORM
            if st.button("🔄 Retake Quiz", use_container_width=True):
                st.session_state.quiz_answers = {}
                st.session_state.quiz_submitted = False
                if 'quiz_results' in st.session_state:
                    del st.session_state.quiz_results
                if 'quiz_correct' in st.session_state:
                    del st.session_state.quiz_correct
                if 'quiz_final_score' in st.session_state:
                    del st.session_state.quiz_final_score
                st.rerun()

# ============================================================================
# ROBINHOOD WITH CERTIFICATION CHECK
# ============================================================================

elif page == "🔗 Robinhood":
    st.title("🔗 Robinhood Connection")
    
    # Check if user is certified
    if not st.session_state.user['education_completed']:
        st.error("""
        🔒 **Feature Locked**
        
        Please complete the trading education and pass the certification quiz to connect external accounts.
        
        Go to the **📚 Learn** section to get started!
        """)
        st.stop()
    
    status = robinhood.get_account_status(st.session_state.user['id'])
    
    if not status['connected']:
        st.info("Connect your Robinhood account")
        st.warning("⚠️ Demo mode only - no real connection made")
        
        with st.form("rh_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            
            if st.form_submit_button("Connect", type="primary"):
                if username and password:
                    success, msg = robinhood.connect_account(
                        st.session_state.user['id'], username, password
                    )
                    if success:
                        st.success(msg)
                        st.rerun()
    else:
        st.success("✅ Robinhood Connected")
        
        holdings = robinhood.get_portfolio_holdings(st.session_state.user['id'])
        holdings_df = pd.DataFrame(holdings)
        holdings_df['company_name'] = holdings_df['symbol'].apply(company_cache.get_company_name)
        
        st.dataframe(holdings_df, use_container_width=True)
        
        if st.button("🔌 Disconnect"):
            robinhood.disconnect_account(st.session_state.user['id'])
            st.rerun()

# ============================================================================
# SETTINGS
# ============================================================================

elif page == "⚙️ Settings":
    st.title("⚙️ Settings")
    
    user = st.session_state.user
    
    st.text_input("Name", value=user['full_name'], disabled=True)
    st.text_input("Email", value=user['email'], disabled=True)
    
    # Show certification status
    if user['education_completed']:
        st.success(f"✅ Certified Trader (Score: {user['quiz_score']}%)")
    else:
        st.warning(f"⚠️ Not Certified (Best Score: {user['quiz_score']}%)")
    
    st.markdown("---")
    
    new_risk = st.selectbox(
        "Risk Profile",
        ["conservative", "moderate", "aggressive"],
        index=["conservative", "moderate", "aggressive"].index(user['risk_profile'])
    )
    
    if st.button("💾 Update", type="primary"):
        if auth_manager.update_risk_profile(user['email'], new_risk):
            st.session_state.user['risk_profile'] = new_risk
            st.success("Updated!")
            st.rerun()

st.markdown("---")
st.caption("Sentiment Trading System © 2025")