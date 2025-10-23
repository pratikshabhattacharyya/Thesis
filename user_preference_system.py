"""
User Preference System - Fixed for folder structure
Implements configurable risk management and trading preferences
Updated to work with: Thesis Code/user_preference_system.py
"""

import json
import logging
import sys
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path

# ============================================================================
# IMPORT BEHAVIORAL TRACKING FROM PIPELINE FOLDER
# ============================================================================
try:
    # Try importing from pipeline folder
    from pipeline.behavioral_tracking import (
        BehavioralTracker,
        ActionType,
        UserAction,
        BehavioralMetrics
    )
except ImportError:
    try:
        # Fallback: try direct import
        from behavioral_tracking import (
            BehavioralTracker,
            ActionType,
            UserAction,
            BehavioralMetrics
        )
    except ImportError:
        print("Warning: behavioral_tracking module not found")
        print("Behavioral tracking will be disabled")
        # Create dummy classes
        class BehavioralTracker:
            def __init__(self, user_id): pass
            def record_action(self, action): pass
            def calculate_metrics(self): return None
            def auto_adjust_profile(self, profile, min_actions): 
                return profile, {'adjusted': False}
        
        class ActionType:
            PORTFOLIO_REVIEWED = "portfolio_reviewed"
            RECOMMENDATION_ACCEPTED = "recommendation_accepted"
            RECOMMENDATION_REJECTED = "recommendation_rejected"
            TRADE_EXECUTED = "trade_executed"
            STOP_LOSS_MODIFIED = "stop_loss_modified"
            CASH_RESERVE_INCREASED = "cash_reserve_increased"
            CASH_RESERVE_DECREASED = "cash_reserve_decreased"
        
        class UserAction:
            def __init__(self, **kwargs): pass
        
        class BehavioralMetrics:
            pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# USER PREFERENCE SYSTEM
# ============================================================================

class RiskLevel(Enum):
    """Risk tolerance levels"""
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    AGGRESSIVE = "aggressive"


class HoldingPeriod(Enum):
    """Available holding periods"""
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"


class MarketCap(Enum):
    """Market capitalization categories"""
    LARGE_CAP = "large_cap"
    MID_CAP = "mid_cap"
    SMALL_CAP = "small_cap"


@dataclass
class RiskManagementSettings:
    """Risk management constraints"""
    max_position_size: float = 0.05
    min_stocks: int = 5
    max_stocks: int = 20
    stop_loss_percentage: float = 0.10
    max_daily_loss: float = 0.02
    cash_reserve_min: float = 0.10
    cash_reserve_max: float = 0.30
    
    def validate(self):
        """Validate risk management settings"""
        errors = []
        
        if not 0.02 <= self.max_position_size <= 0.05:
            errors.append("Position size must be between 2% and 5%")
        
        if not 5 <= self.min_stocks <= self.max_stocks <= 20:
            errors.append("Must hold between 5 and 20 stocks")
        
        if self.stop_loss_percentage < 0.10:
            errors.append("Stop loss must be at least 10%")
        
        if not 0.02 <= self.max_daily_loss <= 0.05:
            errors.append("Daily loss limit must be between 2% and 5%")
        
        if not 0.10 <= self.cash_reserve_min <= self.cash_reserve_max <= 0.30:
            errors.append("Cash reserve must be between 10% and 30%")
        
        return errors


@dataclass
class TimeHorizonSettings:
    """Time-based trading parameters"""
    holding_period: HoldingPeriod = HoldingPeriod.MONTHLY
    rebalancing_frequency: str = "monthly"
    sentiment_lookback_days: int = 3
    price_history_days: int = 90
    
    def validate(self):
        """Validate time horizon settings"""
        errors = []
        
        if not 1 <= self.sentiment_lookback_days <= 7:
            errors.append("Sentiment lookback must be 1-7 days")
        
        if not 30 <= self.price_history_days <= 252:
            errors.append("Price history must be 30-252 days")
        
        if self.rebalancing_frequency not in ["weekly", "monthly"]:
            errors.append("Rebalancing must be weekly or monthly")
        
        return errors


@dataclass
class SentimentParameters:
    """Sentiment analysis preferences"""
    news_weight: float = 0.70
    social_weight: float = 0.30
    min_confidence_threshold: float = 0.60
    min_mention_volume: int = 5
    source_reliability_weights: Dict[str, float] = None
    
    def __post_init__(self):
        if self.source_reliability_weights is None:
            self.source_reliability_weights = {
                "reuters": 1.0,
                "bloomberg": 1.0,
                "wsj": 0.95,
                "newsapi": 0.80,
                "reddit": 0.50,
                "twitter": 0.40
            }
    
    def validate(self):
        """Validate sentiment parameters"""
        errors = []
        
        if not abs(self.news_weight + self.social_weight - 1.0) < 0.01:
            errors.append("News and social weights must sum to 100%")
        
        if not 0.40 <= self.min_confidence_threshold <= 0.9:
            errors.append("Confidence threshold must be 0.40-0.9")
        
        if self.min_mention_volume < 1:
            errors.append("Minimum mentions must be at least 1")
        
        return errors


@dataclass
class MarketFocusSettings:
    """Market and sector preferences"""
    allowed_sectors: List[str] = None
    excluded_sectors: List[str] = None
    market_cap_focus: List[MarketCap] = None
    geographic_focus: List[str] = None
    
    def __post_init__(self):
        if self.allowed_sectors is None:
            self.allowed_sectors = [
                "Technology",
                "Healthcare",
                "Financial Services",
                "Consumer Cyclical",
                "Industrials"
            ]
        
        if self.excluded_sectors is None:
            self.excluded_sectors = []
        
        if self.market_cap_focus is None:
            self.market_cap_focus = [MarketCap.LARGE_CAP]
        
        if self.geographic_focus is None:
            self.geographic_focus = ["US"]
    
    def validate(self):
        """Validate market focus settings"""
        errors = []
        
        overlap = set(self.allowed_sectors) & set(self.excluded_sectors)
        if overlap:
            errors.append(f"Sectors cannot be both allowed and excluded: {overlap}")
        
        return errors


class UserProfile:
    """Complete user preference profile with behavioral tracking"""
    
    def __init__(
        self,
        user_id: str,
        risk_level: RiskLevel = RiskLevel.CONSERVATIVE
    ):
        self.user_id = user_id
        self.risk_level = risk_level
        self.created_at = datetime.now()
        self.last_updated = datetime.now()
        
        # Initialize with defaults based on risk level
        self.risk_management = self._get_default_risk_settings(risk_level)
        self.time_horizon = self._get_default_time_settings(risk_level)
        self.sentiment_params = self._get_default_sentiment_settings(risk_level)
        self.market_focus = MarketFocusSettings()
        
        self.acknowledged_risks = False
        self.completed_education = False
        
        # Initialize behavioral tracker
        self.behavioral_tracker = BehavioralTracker(user_id)
    
    def _get_default_risk_settings(self, risk_level: RiskLevel) -> RiskManagementSettings:
        """Get risk settings based on risk level"""
        if risk_level == RiskLevel.CONSERVATIVE:
            return RiskManagementSettings(
                max_position_size=0.03,
                min_stocks=8,
                max_stocks=15,
                stop_loss_percentage=0.10,
                max_daily_loss=0.02,
                cash_reserve_min=0.20,
                cash_reserve_max=0.30
            )
        elif risk_level == RiskLevel.MODERATE:
            return RiskManagementSettings(
                max_position_size=0.04,
                min_stocks=6,
                max_stocks=15,
                stop_loss_percentage=0.12,
                max_daily_loss=0.03,
                cash_reserve_min=0.15,
                cash_reserve_max=0.25
            )
        else:  # AGGRESSIVE
            return RiskManagementSettings(
                max_position_size=0.05,
                min_stocks=5,
                max_stocks=12,
                stop_loss_percentage=0.15,
                max_daily_loss=0.05,
                cash_reserve_min=0.10,
                cash_reserve_max=0.20
            )
    
    def _get_default_time_settings(self, risk_level: RiskLevel) -> TimeHorizonSettings:
        """Get time settings based on risk level"""
        if risk_level == RiskLevel.CONSERVATIVE:
            return TimeHorizonSettings(
                holding_period=HoldingPeriod.QUARTERLY,
                rebalancing_frequency="monthly",
                sentiment_lookback_days=5,
                price_history_days=180
            )
        elif risk_level == RiskLevel.MODERATE:
            return TimeHorizonSettings(
                holding_period=HoldingPeriod.MONTHLY,
                rebalancing_frequency="monthly",
                sentiment_lookback_days=3,
                price_history_days=90
            )
        else:  # AGGRESSIVE
            return TimeHorizonSettings(
                holding_period=HoldingPeriod.WEEKLY,
                rebalancing_frequency="weekly",
                sentiment_lookback_days=2,
                price_history_days=60
            )
    
    def _get_default_sentiment_settings(self, risk_level: RiskLevel) -> SentimentParameters:
        """Get sentiment settings based on risk level"""
        if risk_level == RiskLevel.CONSERVATIVE:
            return SentimentParameters(
                news_weight=0.80,
                social_weight=0.20,
                min_confidence_threshold=0.50,
                min_mention_volume=10
            )
        elif risk_level == RiskLevel.MODERATE:
            return SentimentParameters(
                news_weight=0.70,
                social_weight=0.30,
                min_confidence_threshold=0.50,
                min_mention_volume=5
            )
        else:  # AGGRESSIVE
            return SentimentParameters(
                news_weight=0.60,
                social_weight=0.40,
                min_confidence_threshold=0.48,
                min_mention_volume=3
            )
    
    def record_action(self, action: UserAction):
        """Record a user action for behavioral tracking"""
        try:
            self.behavioral_tracker.record_action(action)
        except:
            pass  # Silently fail if behavioral tracking not available
    
    def get_behavioral_report(self) -> Dict:
        """Get behavioral analysis report"""
        try:
            return self.behavioral_tracker.get_behavioral_risk_adjustment()
        except:
            return {'adjusted': False}
    
    def auto_adjust_from_behavior(self, min_actions: int = 10):
        """Auto-adjust profile based on behavioral patterns"""
        try:
            updated_profile, changes = self.behavioral_tracker.auto_adjust_profile(self, min_actions)
            
            if changes['adjusted']:
                print("\n" + "="*70)
                print("BEHAVIORAL AUTO-ADJUSTMENT")
                print("="*70)
                print(f"\nBehavioral Risk Score: {changes['behavioral_score']:.1f}/100")
                print(f"Suggested Risk Level: {changes['suggested_level']}")
                print(f"\nAdjustments made:")
                for change in changes['changes']:
                    print(f"  • {change}")
                print("\n" + "="*70)
            
            return updated_profile, changes
        except:
            return self, {'adjusted': False}
    
    def validate_all(self) -> Dict[str, List[str]]:
        """Validate all settings"""
        validation_results = {
            "risk_management": self.risk_management.validate(),
            "time_horizon": self.time_horizon.validate(),
            "sentiment_params": self.sentiment_params.validate(),
            "market_focus": self.market_focus.validate()
        }
        
        return {k: v for k, v in validation_results.items() if v}
    
    def to_dict(self) -> dict:
        """Convert profile to dictionary"""
        return {
            "user_id": self.user_id,
            "risk_level": self.risk_level.value,
            "created_at": self.created_at.isoformat(),
            "last_updated": self.last_updated.isoformat(),
            "risk_management": asdict(self.risk_management),
            "time_horizon": {
                **asdict(self.time_horizon),
                "holding_period": self.time_horizon.holding_period.value
            },
            "sentiment_params": asdict(self.sentiment_params),
            "market_focus": {
                **asdict(self.market_focus),
                "market_cap_focus": [mc.value for mc in self.market_focus.market_cap_focus]
            },
            "acknowledged_risks": self.acknowledged_risks,
            "completed_education": self.completed_education
        }
    
    def save_to_file(self, filepath: str):
        """Save profile to JSON file"""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info(f"Profile saved to {filepath}")

    @classmethod
    def load_from_file(cls, filepath: str):
        """Load profile from JSON file"""
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        profile = cls(
            user_id=data["user_id"],
            risk_level=RiskLevel(data["risk_level"])
        )
        
        profile.created_at = datetime.fromisoformat(data["created_at"])
        profile.last_updated = datetime.fromisoformat(data["last_updated"])
        profile.acknowledged_risks = data["acknowledged_risks"]
        profile.completed_education = data["completed_education"]
        
        for key, value in data["risk_management"].items():
            setattr(profile.risk_management, key, value)
        
        for key, value in data["time_horizon"].items():
            if key == "holding_period":
                value = HoldingPeriod(value)
            setattr(profile.time_horizon, key, value)
        
        for key, value in data["sentiment_params"].items():
            setattr(profile.sentiment_params, key, value)
        
        for key, value in data["market_focus"].items():
            if key == "market_cap_focus":
                value = [MarketCap(mc) for mc in value]
            setattr(profile.market_focus, key, value)
        
        logger.info(f"Profile loaded from {filepath}")
        return profile


# ============================================================================
# STOCK RECOMMENDATION ENGINE - FIXED PATHS
# ============================================================================

def recommend_stocks(profile: UserProfile, sentiment_file: str = None, track_actions: bool = True, user_id: int = None):
    """Generate stock recommendations based on profile and sentiment data"""
    import pandas as pd
    import glob
    import os
    
    print("\n" + "="*70)
    print("STOCK RECOMMENDATION ENGINE")
    print("="*70)
    
    # Get user exclusions if user_id provided
    excluded_tickers = []
    excluded_industries = []
    if user_id is not None:
        try:
            # Import here to avoid circular dependency
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).parent))
            from app.exclusions import ExclusionsManager
            
            exclusions_mgr = ExclusionsManager()
            excluded_tickers = exclusions_mgr.get_excluded_tickers(user_id)
            excluded_industries = exclusions_mgr.get_excluded_industry_names(user_id)
            
            if excluded_tickers:
                print(f"\n🚫 Excluding {len(excluded_tickers)} companies: {', '.join(excluded_tickers[:5])}")
                if len(excluded_tickers) > 5:
                    print(f"    ... and {len(excluded_tickers) - 5} more")
            
            if excluded_industries:
                print(f"🚫 Excluding {len(excluded_industries)} industries: {', '.join(excluded_industries)}")
        except Exception as e:
            print(f"Warning: Could not load exclusions: {e}")
    
    # FIXED: Try multiple locations for sentiment data
    if sentiment_file is None:
        # Try different possible locations
        search_paths = [
            'data/sentiment/news_with_sentiment_*.csv',
            'pipeline/data/sentiment/news_with_sentiment_*.csv',
            'data/sentiment/*.csv',
            'pipeline/data/sentiment/*.csv'
        ]
        
        sentiment_files = []
        for pattern in search_paths:
            files = glob.glob(pattern)
            if files:
                sentiment_files.extend(files)
                break
        
        if not sentiment_files:
            print("\nNo sentiment data found in any of these locations:")
            for pattern in search_paths:
                print(f"  - {pattern}")
            print("\nPlease run sentiment analysis first or specify file location.")
            return []
        
        sentiment_file = max(sentiment_files, key=lambda f: os.path.getsize(f))
    
    print(f"\nLoading sentiment data from: {sentiment_file}")
    df = pd.read_csv(sentiment_file)
    
    print(f"Columns in sentiment file: {df.columns.tolist()}")
    print(f"Number of records: {len(df)}")
    
    if 'symbol' not in df.columns:
        print("\nERROR: No 'symbol' column found in sentiment data!")
        return []
    
    sentiment_col = 'sentiment_compound'
    confidence_col = 'confidence_score'
    
    if sentiment_col not in df.columns:
        print(f"\nERROR: No '{sentiment_col}' column found!")
        return []
    
    if confidence_col not in df.columns:
        print(f"Warning: No '{confidence_col}' column, creating default...")
        df[confidence_col] = 0.65
    
    df = df[df['symbol'].notna()].copy()
    
    print(f"\nFound {len(df)} records with ticker symbols")
    print(f"Unique tickers: {df['symbol'].nunique()}")
    
    ticker_sentiment = df.groupby('symbol').agg({
        sentiment_col: ['mean', 'std', 'count'],
        confidence_col: 'mean'
    }).reset_index()
    
    ticker_sentiment.columns = ['ticker', 'avg_sentiment', 'sentiment_std', 
                                 'mention_count', 'avg_confidence']
    
    print(f"\nTicker summary (top 10):")
    print(ticker_sentiment[['ticker', 'mention_count', 'avg_sentiment', 'avg_confidence']].head(10))
    
    print(f"\nApplying {profile.risk_level.value} profile preferences:")
    print(f"  - Min confidence threshold: {profile.sentiment_params.min_confidence_threshold}")
    print(f"  - Min mention volume: {profile.sentiment_params.min_mention_volume}")
    
    ticker_sentiment_filtered = ticker_sentiment[
        (ticker_sentiment['avg_confidence'] >= profile.sentiment_params.min_confidence_threshold) &
        (ticker_sentiment['mention_count'] >= profile.sentiment_params.min_mention_volume)
    ].copy()
    
    print(f"\nAfter filtering: {len(ticker_sentiment_filtered)} tickers qualify")
    
    if len(ticker_sentiment_filtered) == 0:
        print("\nNo stocks meet the criteria. Try lowering thresholds.")
        print("\nCurrent thresholds:")
        print(f"  Confidence: {profile.sentiment_params.min_confidence_threshold}")
        print(f"  Mentions: {profile.sentiment_params.min_mention_volume}")
        return []
    
    def get_recommendation(sentiment, confidence):
        if sentiment > 0.05 and confidence >= 0.50:
            return 'BUY'
        elif sentiment < -0.05 and confidence >= 0.50:
            return 'SELL'
        else:
            return 'HOLD'
    
    ticker_sentiment_filtered['recommendation'] = ticker_sentiment_filtered.apply(
        lambda row: get_recommendation(row['avg_sentiment'], row['avg_confidence']), 
        axis=1
    )
    
    ticker_sentiment_filtered['position_size'] = ticker_sentiment_filtered.apply(
        lambda row: min(
            profile.risk_management.max_position_size,
            (row['avg_confidence'] * profile.risk_management.max_position_size)
        ),
        axis=1
    )
    
    ticker_sentiment_filtered['score'] = (
        ticker_sentiment_filtered['avg_sentiment'].abs() * 
        ticker_sentiment_filtered['avg_confidence']
    )
    ticker_sentiment_filtered = ticker_sentiment_filtered.sort_values('score', ascending=False)
    
    max_positions = profile.risk_management.max_stocks
    df_recommendations = ticker_sentiment_filtered.head(max_positions)
    
    print("\n" + "="*70)
    print("STOCK RECOMMENDATIONS")
    print("="*70)
    print(f"\nProfile: {profile.user_id} ({profile.risk_level.value})")
    print(f"Max positions: {profile.risk_management.max_stocks}")
    print(f"Position size range: {profile.risk_management.max_position_size*100:.1f}%")
    print(f"Cash reserve: {profile.risk_management.cash_reserve_min*100:.0f}%-{profile.risk_management.cash_reserve_max*100:.0f}%")
    
    print("\n" + "-"*70)
    print(f"{'Ticker':<8} {'Action':<8} {'Sentiment':<12} {'Confidence':<12} {'Pos Size':<10} {'Mentions':<10}")
    print("-"*70)
    
    recommendations = []
    for _, row in df_recommendations.iterrows():
        sentiment_str = f"{row['avg_sentiment']:+.3f}"
        confidence_str = f"{row['avg_confidence']:.2%}"
        position_str = f"{row['position_size']:.2%}"
        mentions = int(row['mention_count'])
        
        print(f"{row['ticker']:<8} {row['recommendation']:<8} {sentiment_str:<12} "
              f"{confidence_str:<12} {position_str:<10} {mentions:<10}")
        
        recommendations.append({
            'ticker': row['ticker'],
            'recommendation': row['recommendation'],
            'sentiment': row['avg_sentiment'],
            'confidence': row['avg_confidence'],
            'position_size': row['position_size'],
            'mentions': mentions
        })
    
    total_allocated = sum(r['position_size'] for r in recommendations 
                          if r['recommendation'] == 'BUY')
    cash_reserve = max(profile.risk_management.cash_reserve_min, 
                       1.0 - total_allocated)
    
    print("\n" + "-"*70)
    print("Portfolio Allocation:")
    print(f"  Invested: {total_allocated:.1%}")
    print(f"  Cash Reserve: {cash_reserve:.1%}")
    print(f"  Number of positions: {len([r for r in recommendations if r['recommendation'] == 'BUY'])}")
    
    print("\n" + "-"*70)
    print("Risk Considerations:")
    print(f"  Stop Loss: {profile.risk_management.stop_loss_percentage:.0%}")
    print(f"  Max Daily Loss: {profile.risk_management.max_daily_loss:.0%}")
    print(f"  Rebalancing: {profile.time_horizon.rebalancing_frequency}")
    print(f"  Holding Period: {profile.time_horizon.holding_period.value}")
    
    print("\n" + "="*70)
    
    # FIXED: Save recommendations to proper location
    rec_df = pd.DataFrame(recommendations)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Try multiple output locations
    output_dirs = [
        Path("data/preferences/recommendations"),
        Path("pipeline/data/preferences/recommendations")
    ]
    
    for output_dir in output_dirs:
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            output_file = output_dir / f"{profile.user_id}_{timestamp}.csv"
            rec_df.to_csv(output_file, index=False)
            print(f"\nRecommendations saved to: {output_file}")
            break
        except:
            continue
    
    # Track that portfolio was reviewed
    if track_actions:
        try:
            profile.record_action(UserAction(
                timestamp=datetime.now(),
                action_type=ActionType.PORTFOLIO_REVIEWED,
                metadata={'num_recommendations': len(recommendations)}
            ))
        except:
            pass  # Silently fail if action tracking not available
    
    return recommendations


# ============================================================================
# MAIN EXECUTION
# ============================================================================

if __name__ == "__main__":
    print("User Preference System - Testing")
    print("="*70)
    
    # Create test profile
    profile = UserProfile("test_user", RiskLevel.MODERATE)
    
    # Try to generate recommendations
    recommendations = recommend_stocks(profile, track_actions=False)
    
    if recommendations:
        print(f"\n✓ Generated {len(recommendations)} recommendations")
    else:
        print("\n⚠ No recommendations generated - check sentiment data")