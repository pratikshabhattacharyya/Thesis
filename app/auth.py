"""
Authentication and User Management
"""

import sqlite3
import hashlib
import re
from pathlib import Path
from app.config import USERS_DB, PASSWORD_MIN_LENGTH, PASSWORD_SALT, PREFERENCES_DIR
from user_preference_system import UserProfile, RiskLevel

class AuthenticationManager:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = USERS_DB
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
        
        # Add new columns if they don't exist
        columns_to_add = [
            ("education_completed", "BOOLEAN DEFAULT 0"),
            ("quiz_score", "INTEGER DEFAULT 0"),
            ("quiz_attempts", "INTEGER DEFAULT 0"),
            ("quiz_passed_at", "TIMESTAMP")
        ]
        
        for column_name, column_def in columns_to_add:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {column_name} {column_def}")
            except sqlite3.OperationalError:
                pass  # Column already exists
        
        conn.commit()
        conn.close()
    
    def hash_password(self, password):
        return hashlib.sha256((password + PASSWORD_SALT).encode()).hexdigest()
    
    def validate_email(self, email):
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
    
    def validate_password(self, password):
        if len(password) < PASSWORD_MIN_LENGTH:
            return False, f"Password must be at least {PASSWORD_MIN_LENGTH} characters"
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
            
            cursor.execute('SELECT quiz_attempts FROM users WHERE id = ?', (user_id,))
            result = cursor.fetchone()
            attempts = result[0] if result else 0
            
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
            
            profile_dir = PREFERENCES_DIR / 'users'
            profile_dir.mkdir(parents=True, exist_ok=True)
            profile.save_to_file(profile_dir / f"{user_id}.json")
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