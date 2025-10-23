# ============================================================================
# FILE 1: app/exclusions.py (NEW FILE)
# ============================================================================

"""
User Exclusions Management
Allows users to exclude specific companies and industries from recommendations
"""

import sqlite3
from pathlib import Path
from typing import List, Dict
from app.config import USERS_DB

class ExclusionsManager:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = USERS_DB
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_database()
    
    def init_database(self):
        """Initialize exclusions tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Company exclusions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS company_exclusions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                ticker TEXT NOT NULL,
                company_name TEXT,
                reason TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, ticker),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        
        # Industry/Sector exclusions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS industry_exclusions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                industry TEXT NOT NULL,
                reason TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, industry),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_company_exclusion(self, user_id: int, ticker: str, company_name: str = None, reason: str = None) -> bool:
        """Add a company to exclusion list"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO company_exclusions 
                (user_id, ticker, company_name, reason)
                VALUES (?, ?, ?, ?)
            ''', (user_id, ticker.upper(), company_name, reason))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding company exclusion: {e}")
            return False
    
    def add_industry_exclusion(self, user_id: int, industry: str, reason: str = None) -> bool:
        """Add an industry to exclusion list"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO industry_exclusions 
                (user_id, industry, reason)
                VALUES (?, ?, ?)
            ''', (user_id, industry, reason))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding industry exclusion: {e}")
            return False
    
    def remove_company_exclusion(self, user_id: int, ticker: str) -> bool:
        """Remove a company from exclusion list"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                DELETE FROM company_exclusions 
                WHERE user_id = ? AND ticker = ?
            ''', (user_id, ticker.upper()))
            conn.commit()
            conn.close()
            return True
        except:
            return False
    
    def remove_industry_exclusion(self, user_id: int, industry: str) -> bool:
        """Remove an industry from exclusion list"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                DELETE FROM industry_exclusions 
                WHERE user_id = ? AND industry = ?
            ''', (user_id, industry))
            conn.commit()
            conn.close()
            return True
        except:
            return False
    
    def get_excluded_companies(self, user_id: int) -> List[Dict]:
        """Get all excluded companies for a user"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT ticker, company_name, reason, added_at
                FROM company_exclusions
                WHERE user_id = ?
                ORDER BY added_at DESC
            ''', (user_id,))
            results = cursor.fetchall()
            conn.close()
            
            return [
                {
                    'ticker': row[0],
                    'company_name': row[1] or row[0],
                    'reason': row[2],
                    'added_at': row[3]
                }
                for row in results
            ]
        except:
            return []
    
    def get_excluded_industries(self, user_id: int) -> List[Dict]:
        """Get all excluded industries for a user"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT industry, reason, added_at
                FROM industry_exclusions
                WHERE user_id = ?
                ORDER BY added_at DESC
            ''', (user_id,))
            results = cursor.fetchall()
            conn.close()
            
            return [
                {
                    'industry': row[0],
                    'reason': row[1],
                    'added_at': row[2]
                }
                for row in results
            ]
        except:
            return []
    
    def get_excluded_tickers(self, user_id: int) -> List[str]:
        """Get list of excluded ticker symbols"""
        exclusions = self.get_excluded_companies(user_id)
        return [e['ticker'] for e in exclusions]
    
    def get_excluded_industry_names(self, user_id: int) -> List[str]:
        """Get list of excluded industry names"""
        exclusions = self.get_excluded_industries(user_id)
        return [e['industry'] for e in exclusions]
    
    def is_excluded(self, user_id: int, ticker: str, industry: str = None) -> bool:
        """Check if a ticker or industry is excluded"""
        excluded_tickers = self.get_excluded_tickers(user_id)
        if ticker.upper() in excluded_tickers:
            return True
        
        if industry:
            excluded_industries = self.get_excluded_industry_names(user_id)
            if industry in excluded_industries:
                return True
        
        return False


# Common industries list for easy selection
COMMON_INDUSTRIES = [
    "Technology",
    "Healthcare",
    "Financial Services",
    "Consumer Cyclical",
    "Consumer Defensive",
    "Industrials",
    "Energy",
    "Utilities",
    "Real Estate",
    "Basic Materials",
    "Communication Services",
    "Oil & Gas",
    "Biotechnology",
    "Pharmaceuticals",
    "Banking",
    "Insurance",
    "Retail",
    "Automotive",
    "Aerospace & Defense",
    "Tobacco",
    "Alcohol",
    "Gambling",
    "Weapons & Defense",
    "Fossil Fuels",
    "Fast Food"
]


# ============================================================================
# FILE 2: Updated app/data_loader.py - Add exclusions filtering
# ============================================================================

"""
Data Loading Functions - WITH EXCLUSIONS SUPPORT
"""

import pandas as pd
import glob
from pathlib import Path
from app.config import PREFERENCES_DIR, SENTIMENT_DIR
from app.utils import company_cache
from app.exclusions import ExclusionsManager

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
            exclusions_mgr = ExclusionsManager()
            excluded_tickers = exclusions_mgr.get_excluded_tickers(user_id)
            
            if excluded_tickers:
                original_count = len(df)
                df = df[~df['ticker'].isin(excluded_tickers)]
                filtered_count = original_count - len(df)
                if filtered_count > 0:
                    print(f"Filtered out {filtered_count} excluded companies")
        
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
            exclusions_mgr = ExclusionsManager()
            excluded_tickers = exclusions_mgr.get_excluded_tickers(user_id)
            
            if excluded_tickers:
                original_count = len(df)
                df = df[~df['symbol'].isin(excluded_tickers)]
                filtered_count = original_count - len(df)
                if filtered_count > 0:
                    print(f"Filtered out {filtered_count} excluded companies from signals")
        
        return df
    except Exception as e:
        print(f"Error loading sentiment data: {e}")
        return None


# ============================================================================
# FILE 3: Add exclusions page to trading_app.py
# ============================================================================

# ADD THIS TO THE IMPORTS SECTION OF trading_app.py:
"""
from app.exclusions import ExclusionsManager, COMMON_INDUSTRIES
"""

# ADD THIS AFTER CREATING OTHER MANAGERS:
"""
exclusions_manager = ExclusionsManager()
"""

# UPDATE THE SIDEBAR NAVIGATION TO INCLUDE EXCLUSIONS:
"""
page = st.radio("Navigation", [
    "📊 Dashboard",
    "🎯 Signals", 
    "🚫 Exclusions",  # NEW
    "📚 Learn",
    "🔗 Robinhood",
    "⚙️ Settings"
], label_visibility="collapsed")
"""

# ADD THIS NEW PAGE SECTION (AFTER SIGNALS, BEFORE LEARN):
"""
# ============================================================================
# EXCLUSIONS PAGE
# ============================================================================

elif page == "🚫 Exclusions":
    st.title("🚫 Investment Exclusions")
    
    st.markdown('''
    Exclude specific companies or entire industries from your recommendations.
    This helps you invest according to your values and preferences.
    ''')
    
    user_id = st.session_state.user['id']
    
    # Get current exclusions
    excluded_companies = exclusions_manager.get_excluded_companies(user_id)
    excluded_industries = exclusions_manager.get_excluded_industries(user_id)
    
    # Tabs for companies and industries
    tab1, tab2 = st.tabs(["🏢 Exclude Companies", "🏭 Exclude Industries"])
    
    # ========================================================================
    # COMPANIES TAB
    # ========================================================================
    with tab1:
        st.subheader("Exclude Specific Companies")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown("### Add Company to Exclusion List")
            
            with st.form("add_company_exclusion"):
                ticker = st.text_input(
                    "Ticker Symbol", 
                    placeholder="e.g., AAPL, TSLA, META",
                    help="Enter the stock ticker symbol"
                ).upper()
                
                company_name = st.text_input(
                    "Company Name (Optional)", 
                    placeholder="e.g., Apple Inc."
                )
                
                reason = st.selectbox(
                    "Reason for Exclusion",
                    [
                        "Personal values",
                        "Environmental concerns",
                        "Ethical concerns",
                        "Political reasons",
                        "Past performance",
                        "Industry concerns",
                        "Other"
                    ]
                )
                
                additional_notes = st.text_area(
                    "Additional Notes (Optional)",
                    placeholder="Any additional details..."
                )
                
                submitted = st.form_submit_button("➕ Add Exclusion", type="primary")
                
                if submitted:
                    if ticker:
                        # Get company name if not provided
                        if not company_name:
                            company_name = company_cache.get_company_name(ticker)
                        
                        # Combine reason and notes
                        full_reason = reason
                        if additional_notes:
                            full_reason += f": {additional_notes}"
                        
                        success = exclusions_manager.add_company_exclusion(
                            user_id, ticker, company_name, full_reason
                        )
                        
                        if success:
                            st.success(f"✅ {ticker} ({company_name}) added to exclusions")
                            st.rerun()
                        else:
                            st.error("Failed to add exclusion")
                    else:
                        st.error("Please enter a ticker symbol")
        
        with col2:
            st.markdown("### Quick Add")
            st.markdown("Common companies to exclude:")
            
            quick_add_companies = [
                ("META", "Meta/Facebook"),
                ("TSLA", "Tesla"),
                ("XOM", "ExxonMobil"),
                ("MO", "Altria (Tobacco)"),
                ("LMT", "Lockheed Martin"),
                ("BA", "Boeing")
            ]
            
            for ticker, name in quick_add_companies:
                if st.button(f"🚫 {ticker}", key=f"quick_{ticker}", use_container_width=True):
                    exclusions_manager.add_company_exclusion(
                        user_id, ticker, name, "Quick exclusion"
                    )
                    st.rerun()
        
        # Display current exclusions
        st.markdown("---")
        st.markdown("### Your Excluded Companies")
        
        if excluded_companies:
            for exclusion in excluded_companies:
                col1, col2, col3, col4 = st.columns([2, 3, 4, 1])
                
                with col1:
                    st.markdown(f"**{exclusion['ticker']}**")
                
                with col2:
                    st.markdown(exclusion['company_name'])
                
                with col3:
                    if exclusion['reason']:
                        st.caption(exclusion['reason'])
                
                with col4:
                    if st.button("❌", key=f"remove_{exclusion['ticker']}", help="Remove exclusion"):
                        exclusions_manager.remove_company_exclusion(user_id, exclusion['ticker'])
                        st.success(f"Removed {exclusion['ticker']} from exclusions")
                        st.rerun()
        else:
            st.info("No companies excluded yet. Add companies above to exclude them from recommendations.")
    
    # ========================================================================
    # INDUSTRIES TAB
    # ========================================================================
    with tab2:
        st.subheader("Exclude Entire Industries")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown("### Add Industry to Exclusion List")
            
            with st.form("add_industry_exclusion"):
                # Get currently excluded industries
                excluded_industry_names = [e['industry'] for e in excluded_industries]
                
                # Filter out already excluded industries
                available_industries = [i for i in COMMON_INDUSTRIES if i not in excluded_industry_names]
                
                industry = st.selectbox(
                    "Select Industry",
                    available_industries,
                    help="Choose an industry to exclude"
                )
                
                reason = st.selectbox(
                    "Reason for Exclusion",
                    [
                        "Personal values",
                        "Environmental concerns",
                        "Ethical concerns",
                        "Political reasons",
                        "Risk concerns",
                        "Other"
                    ]
                )
                
                additional_notes = st.text_area(
                    "Additional Notes (Optional)",
                    placeholder="Any additional details..."
                )
                
                submitted = st.form_submit_button("➕ Add Industry Exclusion", type="primary")
                
                if submitted:
                    # Combine reason and notes
                    full_reason = reason
                    if additional_notes:
                        full_reason += f": {additional_notes}"
                    
                    success = exclusions_manager.add_industry_exclusion(
                        user_id, industry, full_reason
                    )
                    
                    if success:
                        st.success(f"✅ {industry} industry added to exclusions")
                        st.rerun()
                    else:
                        st.error("Failed to add industry exclusion")
        
        with col2:
            st.markdown("### Quick Exclude")
            st.markdown("Common industries to exclude:")
            
            quick_industries = [
                "Tobacco",
                "Alcohol",
                "Gambling",
                "Weapons & Defense",
                "Fossil Fuels",
                "Fast Food"
            ]
            
            excluded_industry_names = [e['industry'] for e in excluded_industries]
            
            for industry in quick_industries:
                if industry not in excluded_industry_names:
                    if st.button(f"🚫 {industry}", key=f"quick_ind_{industry}", use_container_width=True):
                        exclusions_manager.add_industry_exclusion(
                            user_id, industry, "Values-based exclusion"
                        )
                        st.rerun()
        
        # Display current exclusions
        st.markdown("---")
        st.markdown("### Your Excluded Industries")
        
        if excluded_industries:
            for exclusion in excluded_industries:
                col1, col2, col3 = st.columns([3, 5, 1])
                
                with col1:
                    st.markdown(f"**{exclusion['industry']}**")
                
                with col2:
                    if exclusion['reason']:
                        st.caption(exclusion['reason'])
                
                with col3:
                    if st.button("❌", key=f"remove_ind_{exclusion['industry']}", help="Remove exclusion"):
                        exclusions_manager.remove_industry_exclusion(user_id, exclusion['industry'])
                        st.success(f"Removed {exclusion['industry']} from exclusions")
                        st.rerun()
        else:
            st.info("No industries excluded yet. Add industries above to exclude them from recommendations.")
    
    # Summary at bottom
    st.markdown("---")
    st.markdown("### 📊 Exclusion Summary")
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Companies Excluded", len(excluded_companies))
    with col2:
        st.metric("Industries Excluded", len(excluded_industries))
    
    if excluded_companies or excluded_industries:
        st.info("💡 **Note:** Exclusions are applied automatically to all recommendations and signals. Regenerate recommendations to see the updated portfolio.")
"""