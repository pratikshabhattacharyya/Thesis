"""
Sentiment-Based Trading System - Main Application
Run with: streamlit run trading_app.py
"""

import streamlit as st
import pandas as pd
import sys
from pathlib import Path

# Add parent directory to path to import from app folder
sys.path.insert(0, str(Path(__file__).parent))

# Import from app package
from app.config import setup_directories
from app.auth import AuthenticationManager
from app.robinhood_integration import RobinhoodIntegration
from app.data_loader import load_portfolio_data, load_sentiment_data
from app.utils import company_cache
from app.education import EDUCATIONAL_MODULES, QUIZ_QUESTIONS
from app.exclusions import ExclusionsManager, COMMON_INDUSTRIES

# Import user preference system
try:
    from user_preference_system import UserProfile, RiskLevel, recommend_stocks
except ImportError:
    st.error("⚠️ Please ensure user_preference_system.py is in the same directory")
    st.stop()

# Setup
setup_directories()
auth_manager = AuthenticationManager()
robinhood = RobinhoodIntegration()
exclusions_manager = ExclusionsManager()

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
# HELPER FUNCTIONS
# ============================================================================

def display_recommendations(df, signal_type, exclusions_manager, user_id):
    """Display recommendation cards with appropriate actions based on signal type"""
    
    for idx, row in df.iterrows():
        ticker = row['ticker']
        company_name = row.get('company_name', ticker)
        sentiment = row.get('sentiment', row.get('avg_sentiment', 0))
        confidence = row.get('confidence', row.get('avg_confidence', 0.5))
        position_size = row.get('position_size', 0.03)
        mentions = row.get('mentions', row.get('mention_count', 0))
        
        # Determine sentiment display
        if sentiment > 0.2:
            sentiment_color = "🟢"
            sentiment_label = "Very Positive"
        elif sentiment > 0.05:
            sentiment_color = "🟡"
            sentiment_label = "Positive"
        elif sentiment < -0.2:
            sentiment_color = "🔴"
            sentiment_label = "Very Negative"
        elif sentiment < -0.05:
            sentiment_color = "🟠"
            sentiment_label = "Negative"
        else:
            sentiment_color = "⚪"
            sentiment_label = "Neutral"
        
        # Signal-specific styling
        if signal_type == "BUY":
            signal_icon = "🟢"
        elif signal_type == "HOLD":
            signal_icon = "🟡"
        else:  # SELL
            signal_icon = "🔴"
        
        is_confirmed = ticker in st.session_state.confirmed_recommendations
        
        with st.expander(
            f"{signal_icon} **{signal_type}** - {ticker} ({company_name}) {sentiment_color}",
            expanded=False
        ):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f"### {ticker} - {company_name}")
                st.markdown(f"**Recommendation: {signal_icon} {signal_type}**")
                
                # Key metrics
                metric_col1, metric_col2, metric_col3 = st.columns(3)
                
                with metric_col1:
                    st.metric("Sentiment", f"{sentiment:+.3f}", sentiment_label)
                
                with metric_col2:
                    st.metric("Confidence", f"{confidence:.0%}", 
                            "High" if confidence > 0.7 else "Medium" if confidence > 0.5 else "Low")
                
                with metric_col3:
                    if signal_type == "BUY":
                        st.metric("Position Size", f"{position_size:.1%}", f"${10000 * position_size:,.0f}")
                    else:
                        st.metric("Mentions", mentions, "Market Interest")
                
                # Why this signal?
                st.markdown("---")
                st.markdown("#### 💡 Analysis")
                
                reasons = []
                
                if signal_type == "BUY":
                    if sentiment > 0.2:
                        reasons.append("📈 **Very positive sentiment** - Strong bullish signals")
                    elif sentiment > 0.05:
                        reasons.append("📊 **Positive sentiment** - Favorable market perception")
                    
                    if confidence > 0.7:
                        reasons.append(f"✨ **High confidence** ({confidence:.0%})")
                    
                    reasons.append(f"💪 **Investment opportunity** - {position_size:.1%} (${10000 * position_size:,.0f})")
                
                elif signal_type == "HOLD":
                    reasons.append("🔄 **Neutral sentiment** - Balanced market opinions")
                    reasons.append("📊 **Stable conditions** - No strong signals for change")
                    reasons.append("💡 **Maintain position** - Wait for clearer direction")
                
                else:  # SELL
                    if sentiment < -0.2:
                        reasons.append("📉 **Very negative sentiment** - Strong bearish signals")
                    elif sentiment < -0.05:
                        reasons.append("🔻 **Negative sentiment** - Declining confidence")
                    
                    reasons.append("🚨 **Consider reducing exposure** - Protect your capital")
                
                for reason in reasons:
                    st.markdown(f"- {reason}")
            
            with col2:
                st.markdown("### Actions")
                
                # BUY SIGNAL ACTIONS
                if signal_type == "BUY":
                    if not is_confirmed:
                        if st.button("✅ Accept & Add", key=f"accept_{ticker}", type="primary", use_container_width=True):
                            st.session_state.confirmed_recommendations.add(ticker)
                            st.success(f"Added {ticker}!")
                            st.rerun()
                        
                        if st.button("⏭️ Skip", key=f"skip_{ticker}", use_container_width=True):
                            st.info(f"Skipped {ticker}")
                        
                        st.markdown("---")
                        
                        with st.popover("🚫 Exclude"):
                            st.warning(f"**Permanently exclude {ticker}?**")
                            if st.button("Yes, Exclude", key=f"exclude_{ticker}"):
                                exclusions_manager.add_company_exclusion(user_id, ticker, company_name, "Excluded")
                                st.rerun()
                    else:
                        st.success("✅ **Confirmed**")
                        if st.button("↩️ Remove", key=f"remove_{ticker}", use_container_width=True):
                            st.session_state.confirmed_recommendations.remove(ticker)
                            st.rerun()
                
                # HOLD SIGNAL ACTIONS
                elif signal_type == "HOLD":
                    st.info("Monitor this stock")
                    if st.button("📊 Watchlist", key=f"watch_{ticker}", use_container_width=True):
                        st.success(f"Added to watchlist")
                
                # SELL SIGNAL ACTIONS
                else:  # SELL
                    st.warning("Consider selling")
                    if st.button("📉 Mark for Sale", key=f"sell_{ticker}", type="primary", use_container_width=True):
                        st.warning(f"Marked for sale")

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
        "🚫 Exclusions",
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
# DASHBOARD
# ============================================================================

if page == "📊 Dashboard":
    st.title("📊 Portfolio Dashboard")
    
    if not st.session_state.user['education_completed']:
        st.error("""
        🔒 **Feature Locked**
        
        Please complete the trading education and pass the certification quiz to access portfolio features.
        
        Go to the **📚 Learn** section to get started!
        """)
        st.stop()
    
    # Initialize session state
    if 'confirmed_recommendations' not in st.session_state:
        st.session_state.confirmed_recommendations = set()
    
    if 'show_details' not in st.session_state:
        st.session_state.show_details = {}
    
    if 'portfolio_view' not in st.session_state:
        st.session_state.portfolio_view = 'new_recommendations'
    
    df = load_portfolio_data(st.session_state.user['email'], st.session_state.user['id'])
    
    if df is None:
        st.warning("No recommendations available. Generate recommendations to get started!")
        
        st.markdown("---")
        st.subheader("📈 About Recommendations")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            **Our system analyzes:**
            - 📰 Recent news sentiment
            - 💬 Social media discussions
            - 📊 Trading volume and patterns
            - 🎯 Your risk profile
            - 🚫 Your exclusions
            """)
        
        with col2:
            st.markdown("""
            **You'll receive:**
            - BUY: Strong opportunities
            - HOLD: Keep current positions
            - SELL: Consider exiting
            - Detailed reasoning for each
            - Confidence scores
            """)
        
        st.markdown("---")
        
        if st.button("🚀 Generate Recommendations", type="primary", use_container_width=True):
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
            
            with st.spinner("Analyzing market sentiment and generating recommendations..."):
                try:
                    recommendations = recommend_stocks(
                        profile, 
                        track_actions=True, 
                        user_id=st.session_state.user['id']
                    )
                    if recommendations:
                        st.success("✅ Recommendations generated!")
                        st.balloons()
                        st.rerun()
                    else:
                        st.warning("No recommendations generated. Please check sentiment data.")
                except Exception as e:
                    st.error(f"Error generating recommendations: {str(e)}")
                    st.info("💡 Make sure you have run sentiment analysis first.")
    else:
        # View Toggle
        col1, col2, col3 = st.columns([2, 2, 1])
        
        with col1:
            if st.button("🆕 New Recommendations", 
                        type="primary" if st.session_state.portfolio_view == 'new_recommendations' else "secondary",
                        use_container_width=True):
                st.session_state.portfolio_view = 'new_recommendations'
                st.rerun()
        
        with col2:
            if st.button("📊 All Signals", 
                        type="primary" if st.session_state.portfolio_view == 'all_signals' else "secondary",
                        use_container_width=True):
                st.session_state.portfolio_view = 'all_signals'
                st.rerun()
        
        with col3:
            if st.button("🔄", use_container_width=True):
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
                
                with st.spinner("Refreshing..."):
                    try:
                        recommendations = recommend_stocks(
                            profile, 
                            track_actions=True,
                            user_id=st.session_state.user['id']
                        )
                        st.success("✅ Updated!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
        
        st.markdown("---")
        
        # VIEW 1: NEW RECOMMENDATIONS (BUY ONLY)
        if st.session_state.portfolio_view == 'new_recommendations':
            if 'recommendation' in df.columns:
                buy_df = df[df['recommendation'] == 'BUY'].copy()
            else:
                buy_df = df.head(10).copy()
            
            if 'position_size' in df.columns:
                total_alloc = buy_df['position_size'].sum()
                confirmed_alloc = sum(
                    row['position_size'] 
                    for _, row in buy_df.iterrows() 
                    if row['ticker'] in st.session_state.confirmed_recommendations
                )
            else:
                total_alloc = 0.5
                confirmed_alloc = 0
            
            st.markdown("### 💼 New Investment Opportunities")
            
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("💰 Portfolio", "$10,000")
            col2.metric("📈 To Invest", f"${10000 * total_alloc:,.0f}")
            col3.metric("✅ Confirmed", f"${10000 * confirmed_alloc:,.0f}")
            col4.metric("💵 Cash", f"${10000 * (1-confirmed_alloc):,.0f}")
            
            if total_alloc > 0:
                progress = confirmed_alloc / total_alloc
                st.progress(progress)
                st.caption(f"{len(st.session_state.confirmed_recommendations)} of {len(buy_df)} reviewed ({progress*100:.0f}%)")
            
            st.markdown("---")
            
            if len(buy_df) > 0:
                display_recommendations(buy_df, "BUY", exclusions_manager, st.session_state.user['id'])
            else:
                st.info("No new BUY recommendations.")
        
        # VIEW 2: ALL SIGNALS
        else:
            st.markdown("### 📊 All Trading Signals")
            
            buy_df = df[df['recommendation'] == 'BUY'].copy() if 'recommendation' in df.columns else pd.DataFrame()
            hold_df = df[df['recommendation'] == 'HOLD'].copy() if 'recommendation' in df.columns else pd.DataFrame()
            sell_df = df[df['recommendation'] == 'SELL'].copy() if 'recommendation' in df.columns else pd.DataFrame()
            
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("🟢 BUY", len(buy_df))
            col2.metric("🟡 HOLD", len(hold_df))
            col3.metric("🔴 SELL", len(sell_df))
            col4.metric("📊 Total", len(df))
            
            st.markdown("---")
            
            tab1, tab2, tab3 = st.tabs([
                f"🟢 BUY ({len(buy_df)})",
                f"🟡 HOLD ({len(hold_df)})",
                f"🔴 SELL ({len(sell_df)})"
            ])
            
            with tab1:
                if len(buy_df) > 0:
                    st.markdown("#### 📈 Buy Opportunities")
                    display_recommendations(buy_df, "BUY", exclusions_manager, st.session_state.user['id'])
                else:
                    st.info("No BUY signals.")
            
            with tab2:
                if len(hold_df) > 0:
                    st.markdown("#### 🔄 Hold Recommendations")
                    display_recommendations(hold_df, "HOLD", exclusions_manager, st.session_state.user['id'])
                else:
                    st.info("No HOLD signals.")
            
            with tab3:
                if len(sell_df) > 0:
                    st.markdown("#### 📉 Sell Signals")
                    display_recommendations(sell_df, "SELL", exclusions_manager, st.session_state.user['id'])
                else:
                    st.info("No SELL signals.")

# ============================================================================
# SIGNALS
# ============================================================================

elif page == "🎯 Signals":
    st.title("🎯 Trading Signals")
    
    if not st.session_state.user['education_completed']:
        st.error("""
        🔒 **Feature Locked**
        
        Please complete the trading education and pass the certification quiz.
        """)
        st.stop()
    
    df = load_sentiment_data(st.session_state.user['id'])
    
    if df is None:
        st.warning("No sentiment data available.")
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
            
            display_cols = ['symbol']
            if 'company_name' in signals.columns:
                display_cols.append('company_name')
            display_cols.extend(['signal', 'sentiment_compound', 'mentions'])
            if 'confidence_score' in signals.columns:
                display_cols.insert(-1, 'confidence_score')
            
            st.dataframe(signals[display_cols], use_container_width=True, height=600)
        else:
            st.warning("Required columns not found")
            st.dataframe(df.head(20), use_container_width=True)

# ============================================================================
# EXCLUSIONS
# ============================================================================

elif page == "🚫 Exclusions":
    st.title("🚫 Investment Exclusions")
    
    st.markdown("Exclude specific companies or industries from your recommendations.")
    
    user_id = st.session_state.user['id']
    
    excluded_companies = exclusions_manager.get_excluded_companies(user_id)
    excluded_industries = exclusions_manager.get_excluded_industries(user_id)
    
    tab1, tab2 = st.tabs(["🏢 Companies", "🏭 Industries"])
    
    with tab1:
        st.subheader("Exclude Companies")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            with st.form("add_company"):
                ticker = st.text_input("Ticker", placeholder="AAPL, TSLA").upper()
                company_name = st.text_input("Company Name (Optional)")
                reason = st.selectbox("Reason", [
                    "Personal values",
                    "Environmental concerns",
                    "Ethical concerns",
                    "Other"
                ])
                
                if st.form_submit_button("➕ Add", type="primary"):
                    if ticker:
                        if not company_name:
                            company_name = company_cache.get_company_name(ticker)
                        
                        success = exclusions_manager.add_company_exclusion(
                            user_id, ticker, company_name, reason
                        )
                        
                        if success:
                            st.success(f"✅ {ticker} excluded")
                            st.rerun()
        
        with col2:
            st.markdown("### Quick Add")
            for ticker, name in [("META", "Meta"), ("TSLA", "Tesla"), ("XOM", "Exxon")]:
                if st.button(f"🚫 {ticker}", key=f"q_{ticker}", use_container_width=True):
                    exclusions_manager.add_company_exclusion(user_id, ticker, name, "Quick")
                    st.rerun()
        
        st.markdown("---")
        st.markdown("### Your Excluded Companies")
        
        if excluded_companies:
            for exc in excluded_companies:
                col1, col2, col3 = st.columns([2, 4, 1])
                with col1:
                    st.markdown(f"**{exc['ticker']}**")
                with col2:
                    st.caption(exc.get('reason', ''))
                with col3:
                    if st.button("❌", key=f"rm_{exc['ticker']}"):
                        exclusions_manager.remove_company_exclusion(user_id, exc['ticker'])
                        st.rerun()
        else:
            st.info("No companies excluded.")
    
    with tab2:
        st.subheader("Exclude Industries")
        
        with st.form("add_industry"):
            excluded_names = [e['industry'] for e in excluded_industries]
            available = [i for i in COMMON_INDUSTRIES if i not in excluded_names]
            
            industry = st.selectbox("Industry", available if available else ["None"])
            reason = st.selectbox("Reason", ["Personal values", "Environmental", "Other"])
            
            if st.form_submit_button("➕ Add", type="primary"):
                if available:
                    success = exclusions_manager.add_industry_exclusion(user_id, industry, reason)
                    if success:
                        st.success(f"✅ {industry} excluded")
                        st.rerun()
        
        st.markdown("---")
        
        if excluded_industries:
            for exc in excluded_industries:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{exc['industry']}**")
                with col2:
                    if st.button("❌", key=f"rmi_{exc['industry']}"):
                        exclusions_manager.remove_industry_exclusion(user_id, exc['industry'])
                        st.rerun()
        else:
            st.info("No industries excluded.")

# ============================================================================
# LEARN
# ============================================================================

elif page == "📚 Learn":
    st.title("📚 Stock Trading Education")
    
    user = st.session_state.user
    
    if not user['education_completed']:
        st.warning("⚠️ Complete education to unlock features")
    else:
        st.success(f"✅ Certified ({user['quiz_score']}%)")
    
    st.markdown("---")
    
    tab_names = list(EDUCATIONAL_MODULES.keys()) + ["📝 Quiz"]
    tabs = st.tabs(tab_names)
    
    for i, (module_name, module_data) in enumerate(EDUCATIONAL_MODULES.items()):
        with tabs[i]:
            st.header(module_name)
            for lesson in module_data['lessons']:
                with st.expander(f"📖 {lesson['title']}", expanded=False):
                    st.markdown(lesson['content'])
    
    with tabs[-1]:
        st.header("📝 Certification Quiz")
        st.markdown("Score 90%+ to unlock all features")
        
        if 'quiz_answers' not in st.session_state:
            st.session_state.quiz_answers = {}
        
        if 'quiz_submitted' not in st.session_state:
            st.session_state.quiz_submitted = False
        
        if not st.session_state.quiz_submitted:
            with st.form("quiz"):
                for i, q in enumerate(QUIZ_QUESTIONS):
                    st.markdown(f"**Q{i+1}:** {q['question']}")
                    answer = st.radio("", q['options'], key=f"q_{i}", label_visibility="collapsed")
                    st.session_state.quiz_answers[i] = answer
                    st.markdown("---")
                
                if st.form_submit_button("📝 Submit", type="primary", use_container_width=True):
                    correct = sum(
                        1 for i, q in enumerate(QUIZ_QUESTIONS)
                        if st.session_state.quiz_answers.get(i) == q['options'][q['correct']]
                    )
                    
                    score = (correct / len(QUIZ_QUESTIONS)) * 100
                    auth_manager.update_quiz_results(user['id'], score)
                    
                    st.session_state.user['quiz_score'] = score
                    st.session_state.user['education_completed'] = score >= 90
                    st.session_state.quiz_submitted = True
                    st.rerun()
        else:
            score = st.session_state.user['quiz_score']
            
            if score >= 90:
                st.success(f"🎉 Passed! Score: {score:.0f}%")
                st.balloons()
            else:
                st.error(f"📚 Score: {score:.0f}% - Need 90%+ to pass")
            
            if st.button("🔄 Retake Quiz", use_container_width=True):
                st.session_state.quiz_answers = {}
                st.session_state.quiz_submitted = False
                st.rerun()

# ============================================================================
# ROBINHOOD
# ============================================================================

elif page == "🔗 Robinhood":
    st.title("🔗 Robinhood Connection")
    
    if not st.session_state.user['education_completed']:
        st.error("🔒 Complete education to unlock this feature")
        st.stop()
    
    status = robinhood.get_account_status(st.session_state.user['id'])
    
    if not status['connected']:
        st.info("Connect your Robinhood account")
        st.warning("⚠️ Demo mode only")
        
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