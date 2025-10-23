"""
Robinhood Integration (Demo Mode)
"""

import sqlite3
from pathlib import Path
from app.config import ROBINHOOD_DB
from app.utils import company_cache

class RobinhoodIntegration:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = ROBINHOOD_DB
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
        """Demo holdings"""
        return [
            {'symbol': 'AAPL', 'shares': 10, 'avg_cost': 150.00, 'current_price': 175.50},
            {'symbol': 'MSFT', 'shares': 5, 'avg_cost': 300.00, 'current_price': 380.25},
        ]
