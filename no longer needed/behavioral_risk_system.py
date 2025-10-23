"""
Behavioral Risk Adjustment System
Tracks user actions and dynamically adjusts risk profile based on actual behavior
"""

import json
import logging
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from pathlib import Path
from enum import Enum
import pandas as pd
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ActionType(Enum):
    """Types of user actions to track"""
    TRADE_EXECUTED = "trade_executed"
    RECOMMENDATION_ACCEPTED = "recommendation_accepted"
    RECOMMENDATION_REJECTED = "recommendation_rejected"
    STOP_LOSS_HIT = "stop_loss_hit"
    STOP_LOSS_MODIFIED = "stop_loss_modified"
    MANUAL_SELL = "manual_sell"
    POSITION_HELD = "position_held"
    REBALANCE_SKIPPED = "rebalance_skipped"
    CASH_RESERVE_INCREASED = "cash_reserve_increased"
    CASH_RESERVE_DECREASED = "cash_reserve_decreased"
    PORTFOLIO_REVIEWED = "portfolio_reviewed"


@dataclass
class UserAction:
    """Record of a single user action"""
    timestamp: datetime
    action_type: ActionType
    ticker: Optional[str] = None
    amount: Optional[float] = None
    reason: Optional[str] = None
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self):
        return {
            'timestamp': self.timestamp.isoformat(),
            'action_type': self.action_type.value,
            'ticker': self.ticker,
            'amount': self.amount,
            'reason': self.reason,
            'metadata': self.metadata
        }


@dataclass
class BehavioralMetrics:
    """Aggregated behavioral metrics"""
    # Trading behavior
    total_trades: int = 0
    recommendations_accepted_pct: float = 0.0
    recommendations_rejected_pct: float = 0.0
    avg_holding_period_days: float = 0.0
    manual_trades_pct: float = 0.0
    
    # Risk behavior
    stop_losses_hit: int = 0
    stop_losses_modified: int = 0
    stop_loss_modification_direction: str = "neutral"  # "tighter", "looser", "neutral"
    early_exits_count: int = 0
    late_exits_count: int = 0
    
    # Portfolio management
    avg_position_size: float = 0.0
    max_position_size: float = 0.0
    avg_num_positions: float = 0.0
    cash_reserve_trend: str = "stable"  # "increasing", "decreasing", "stable"
    rebalance_adherence_pct: float = 0.0
    
    # Time preferences
    avg_days_between_trades: float = 0.0
    most_active_time: str = "unknown"  # "morning", "afternoon", "evening"
    portfolio_check_frequency: float = 0.0  # checks per day
    
    # Sentiment alignment
    follows_sentiment_signals_pct: float = 0.0
    overrides_high_confidence_signals_pct: float = 0.0
    
    def calculate_risk_score(self) -> float:
        """
        Calculate behavioral risk score (0-100)
        Higher = more aggressive behavior
        """
        score = 50.0  # Start neutral
        
        # Trading frequency (more trades = more aggressive)
        if self.avg_days_between_trades < 7:
            score += 10
        elif self.avg_days_between_trades > 30:
            score -= 10
        
        # Position sizing
        if self.max_position_size > 0.05:
            score += 15
        elif self.max_position_size < 0.03:
            score -= 10
        
        # Stop loss behavior
        if self.stop_loss_modification_direction == "looser":
            score += 10
        elif self.stop_loss_modification_direction == "tighter":
            score -= 10
        
        # Risk events
        if self.stop_losses_hit > 5:
            score += 10
        
        # Manual intervention
        if self.manual_trades_pct > 30:
            score += 5
        
        # Cash reserves
        if self.cash_reserve_trend == "decreasing":
            score += 10
        elif self.cash_reserve_trend == "increasing":
            score -= 10
        
        # Holding period
        if self.avg_holding_period_days < 14:
            score += 10
        elif self.avg_holding_period_days > 90:
            score -= 10
        
        # Recommendation following
        if self.recommendations_accepted_pct > 80:
            score -= 5  # Conservative - trusts system
        elif self.recommendations_accepted_pct < 30:
            score += 10  # Aggressive - overrides often
        
        return max(0, min(100, score))


class BehavioralTracker:
    """Tracks and analyzes user behavior"""
    
    def __init__(self, user_id: str, data_dir: str = "data/behavior"):
        self.user_id = user_id
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.actions_file = self.data_dir / f"{user_id}_actions.jsonl"
        self.metrics_file = self.data_dir / f"{user_id}_metrics.json"
        
        self.actions: List[UserAction] = []
        self.metrics = BehavioralMetrics()
        
        self._load_actions()
    
    def _load_actions(self):
        """Load historical actions from file"""
        if self.actions_file.exists():
            with open(self.actions_file, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    action = UserAction(
                        timestamp=datetime.fromisoformat(data['timestamp']),
                        action_type=ActionType(data['action_type']),
                        ticker=data.get('ticker'),
                        amount=data.get('amount'),
                        reason=data.get('reason'),
                        metadata=data.get('metadata', {})
                    )
                    self.actions.append(action)
            logger.info(f"Loaded {len(self.actions)} historical actions for {self.user_id}")
    
    def record_action(self, action: UserAction):
        """Record a new user action"""
        self.actions.append(action)
        
        # Append to JSONL file
        with open(self.actions_file, 'a') as f:
            f.write(json.dumps(action.to_dict()) + '\n')
        
        logger.info(f"Recorded action: {action.action_type.value} for {self.user_id}")
    
    def calculate_metrics(self, lookback_days: int = 90) -> BehavioralMetrics:
        """Calculate behavioral metrics from recent actions"""
        if not self.actions:
            return BehavioralMetrics()
        
        # Filter to recent actions
        cutoff_date = datetime.now() - timedelta(days=lookback_days)
        recent_actions = [a for a in self.actions if a.timestamp >= cutoff_date]
        
        if not recent_actions:
            return BehavioralMetrics()
        
        metrics = BehavioralMetrics()
        
        # Trading behavior
        trades = [a for a in recent_actions if a.action_type == ActionType.TRADE_EXECUTED]
        metrics.total_trades = len(trades)
        
        accepted = len([a for a in recent_actions if a.action_type == ActionType.RECOMMENDATION_ACCEPTED])
        rejected = len([a for a in recent_actions if a.action_type == ActionType.RECOMMENDATION_REJECTED])
        total_recs = accepted + rejected
        
        if total_recs > 0:
            metrics.recommendations_accepted_pct = (accepted / total_recs) * 100
            metrics.recommendations_rejected_pct = (rejected / total_recs) * 100
        
        # Calculate holding periods
        holdings = [a for a in recent_actions if a.action_type == ActionType.POSITION_HELD]
        if holdings:
            # Group by ticker and calculate periods
            ticker_holdings = {}
            for action in holdings:
                if action.ticker:
                    if action.ticker not in ticker_holdings:
                        ticker_holdings[action.ticker] = []
                    ticker_holdings[action.ticker].append(action.timestamp)
            
            holding_periods = []
            for ticker, timestamps in ticker_holdings.items():
                if len(timestamps) >= 2:
                    period = (max(timestamps) - min(timestamps)).days
                    holding_periods.append(period)
            
            if holding_periods:
                metrics.avg_holding_period_days = sum(holding_periods) / len(holding_periods)
        
        # Risk behavior
        metrics.stop_losses_hit = len([a for a in recent_actions if a.action_type == ActionType.STOP_LOSS_HIT])
        
        stop_loss_mods = [a for a in recent_actions if a.action_type == ActionType.STOP_LOSS_MODIFIED]
        metrics.stop_losses_modified = len(stop_loss_mods)
        
        if stop_loss_mods:
            # Determine if stops are generally being loosened or tightened
            looser = sum(1 for a in stop_loss_mods if a.metadata.get('direction') == 'looser')
            tighter = sum(1 for a in stop_loss_mods if a.metadata.get('direction') == 'tighter')
            if looser > tighter:
                metrics.stop_loss_modification_direction = "looser"
            elif tighter > looser:
                metrics.stop_loss_modification_direction = "tighter"
        
        # Portfolio management
        position_sizes = [a.amount for a in trades if a.amount is not None]
        if position_sizes:
            metrics.avg_position_size = sum(position_sizes) / len(position_sizes)
            metrics.max_position_size = max(position_sizes)
        
        # Cash reserve trend
        cash_changes = [a for a in recent_actions if a.action_type in [
            ActionType.CASH_RESERVE_INCREASED, ActionType.CASH_RESERVE_DECREASED
        ]]
        if cash_changes:
            increased = len([a for a in cash_changes if a.action_type == ActionType.CASH_RESERVE_INCREASED])
            decreased = len([a for a in cash_changes if a.action_type == ActionType.CASH_RESERVE_DECREASED])
            if increased > decreased * 1.2:
                metrics.cash_reserve_trend = "increasing"
            elif decreased > increased * 1.2:
                metrics.cash_reserve_trend = "decreasing"
        
        # Time preferences
        if metrics.total_trades > 1:
            time_diffs = []
            sorted_trades = sorted([a for a in trades], key=lambda x: x.timestamp)
            for i in range(1, len(sorted_trades)):
                diff = (sorted_trades[i].timestamp - sorted_trades[i-1].timestamp).days
                if diff > 0:
                    time_diffs.append(diff)
            
            if time_diffs:
                metrics.avg_days_between_trades = sum(time_diffs) / len(time_diffs)
        
        # Portfolio review frequency
        reviews = [a for a in recent_actions if a.action_type == ActionType.PORTFOLIO_REVIEWED]
        if reviews:
            metrics.portfolio_check_frequency = len(reviews) / lookback_days
        
        self.metrics = metrics
        
        # Save metrics
        with open(self.metrics_file, 'w') as f:
            json.dump(asdict(metrics), f, indent=2)
        
        return metrics
    
    def get_behavioral_risk_adjustment(self) -> Dict:
        """
        Determine how to adjust user's risk profile based on behavior
        Returns recommended adjustments
        """
        self.calculate_metrics()
        risk_score = self.metrics.calculate_risk_score()
        
        # Determine suggested risk level based on score
        if risk_score < 35:
            suggested_level = "CONSERVATIVE"
        elif risk_score < 65:
            suggested_level = "MODERATE"
        else:
            suggested_level = "AGGRESSIVE"
        
        adjustments = {
            'behavioral_risk_score': risk_score,
            'suggested_risk_level': suggested_level,
            'confidence': 'high' if self.metrics.total_trades >= 10 else 'low',
            'adjustments': []
        }
        
        # Specific adjustment recommendations
        
        # Position sizing
        if self.metrics.max_position_size > 0.05:
            adjustments['adjustments'].append({
                'parameter': 'max_position_size',
                'current_behavior': f"{self.metrics.max_position_size:.1%}",
                'recommendation': 'decrease',
                'reason': 'User taking larger positions than initially comfortable with'
            })
        
        # Stop loss management
        if self.metrics.stop_loss_modification_direction == "looser":
            adjustments['adjustments'].append({
                'parameter': 'stop_loss_percentage',
                'current_behavior': 'loosening stop losses',
                'recommendation': 'increase',
                'reason': 'User consistently widening stop losses - may need higher initial stops'
            })
        
        # Holding period
        if self.metrics.avg_holding_period_days < 14 and self.metrics.total_trades >= 5:
            adjustments['adjustments'].append({
                'parameter': 'holding_period',
                'current_behavior': f"{self.metrics.avg_holding_period_days:.0f} days",
                'recommendation': 'shorter',
                'reason': 'User trading more frequently than profile suggests'
            })
        
        # Cash reserves
        if self.metrics.cash_reserve_trend == "decreasing":
            adjustments['adjustments'].append({
                'parameter': 'cash_reserve_min',
                'current_behavior': 'consistently decreasing',
                'recommendation': 'decrease',
                'reason': 'User comfortable with lower cash reserves'
            })
        elif self.metrics.cash_reserve_trend == "increasing":
            adjustments['adjustments'].append({
                'parameter': 'cash_reserve_min',
                'current_behavior': 'consistently increasing',
                'recommendation': 'increase',
                'reason': 'User prefers higher cash reserves than profile suggests'
            })
        
        # Recommendation following
        if self.metrics.recommendations_rejected_pct > 50:
            adjustments['adjustments'].append({
                'parameter': 'confidence_threshold',
                'current_behavior': f"{self.metrics.recommendations_rejected_pct:.0f}% rejected",
                'recommendation': 'increase',
                'reason': 'User frequently overrides recommendations - may need higher confidence signals'
            })
        
        return adjustments
    
    def auto_adjust_profile(self, profile, min_actions: int = 10):
        """
        Automatically adjust user profile based on behavioral patterns
        Returns updated profile and change log
        """
        if len(self.actions) < min_actions:
            return profile, {'adjusted': False, 'reason': 'Insufficient action history'}
        
        adjustments = self.get_behavioral_risk_adjustment()
        changes = []
        
        if adjustments['confidence'] == 'low':
            return profile, {'adjusted': False, 'reason': 'Low confidence - need more trades'}
        
        # Apply adjustments conservatively
        for adj in adjustments['adjustments']:
            param = adj['parameter']
            recommendation = adj['recommendation']
            
            if param == 'max_position_size':
                old_val = profile.risk_management.max_position_size
                if recommendation == 'increase' and old_val < 0.05:
                    new_val = min(0.05, old_val * 1.1)
                    profile.risk_management.max_position_size = new_val
                    changes.append(f"max_position_size: {old_val:.2%} → {new_val:.2%}")
                elif recommendation == 'decrease' and old_val > 0.02:
                    new_val = max(0.02, old_val * 0.9)
                    profile.risk_management.max_position_size = new_val
                    changes.append(f"max_position_size: {old_val:.2%} → {new_val:.2%}")
            
            elif param == 'stop_loss_percentage':
                old_val = profile.risk_management.stop_loss_percentage
                if recommendation == 'increase' and old_val < 0.20:
                    new_val = min(0.20, old_val * 1.1)
                    profile.risk_management.stop_loss_percentage = new_val
                    changes.append(f"stop_loss_percentage: {old_val:.1%} → {new_val:.1%}")
            
            elif param == 'cash_reserve_min':
                old_val = profile.risk_management.cash_reserve_min
                if recommendation == 'increase' and old_val < 0.30:
                    new_val = min(0.30, old_val + 0.05)
                    profile.risk_management.cash_reserve_min = new_val
                    changes.append(f"cash_reserve_min: {old_val:.1%} → {new_val:.1%}")
                elif recommendation == 'decrease' and old_val > 0.10:
                    new_val = max(0.10, old_val - 0.05)
                    profile.risk_management.cash_reserve_min = new_val
                    changes.append(f"cash_reserve_min: {old_val:.1%} → {new_val:.1%}")
            
            elif param == 'confidence_threshold':
                old_val = profile.sentiment_params.min_confidence_threshold
                if recommendation == 'increase' and old_val < 0.80:
                    new_val = min(0.80, old_val + 0.05)
                    profile.sentiment_params.min_confidence_threshold = new_val
                    changes.append(f"confidence_threshold: {old_val:.2%} → {new_val:.2%}")
        
        profile.last_updated = datetime.now()
        
        return profile, {
            'adjusted': len(changes) > 0,
            'changes': changes,
            'behavioral_score': adjustments['behavioral_risk_score'],
            'suggested_level': adjustments['suggested_risk_level']
        }


def generate_behavioral_report(user_id: str, lookback_days: int = 90):
    """Generate comprehensive behavioral analysis report"""
    tracker = BehavioralTracker(user_id)
    metrics = tracker.calculate_metrics(lookback_days)
    adjustments = tracker.get_behavioral_risk_adjustment()
    
    print("\n" + "="*70)
    print(f"BEHAVIORAL ANALYSIS REPORT: {user_id}")
    print("="*70)
    
    print(f"\nAnalysis Period: Last {lookback_days} days")
    print(f"Total Actions Recorded: {len(tracker.actions)}")
    
    print("\n" + "-"*70)
    print("TRADING BEHAVIOR")
    print("-"*70)
    print(f"Total Trades:                    {metrics.total_trades}")
    print(f"Recommendations Accepted:        {metrics.recommendations_accepted_pct:.1f}%")
    print(f"Recommendations Rejected:        {metrics.recommendations_rejected_pct:.1f}%")
    print(f"Average Holding Period:          {metrics.avg_holding_period_days:.1f} days")
    print(f"Average Days Between Trades:     {metrics.avg_days_between_trades:.1f} days")
    
    print("\n" + "-"*70)
    print("RISK BEHAVIOR")
    print("-"*70)
    print(f"Stop Losses Hit:                 {metrics.stop_losses_hit}")
    print(f"Stop Losses Modified:            {metrics.stop_losses_modified}")
    print(f"Stop Loss Modification Pattern:  {metrics.stop_loss_modification_direction}")
    print(f"Average Position Size:           {metrics.avg_position_size:.2%}")
    print(f"Maximum Position Size:           {metrics.max_position_size:.2%}")
    
    print("\n" + "-"*70)
    print("PORTFOLIO MANAGEMENT")
    print("-"*70)
    print(f"Cash Reserve Trend:              {metrics.cash_reserve_trend}")
    print(f"Portfolio Check Frequency:       {metrics.portfolio_check_frequency:.2f} times/day")
    
    print("\n" + "-"*70)
    print("BEHAVIORAL RISK ASSESSMENT")
    print("-"*70)
    print(f"Behavioral Risk Score:           {adjustments['behavioral_risk_score']:.1f} / 100")
    print(f"Suggested Risk Level:            {adjustments['suggested_risk_level']}")
    print(f"Confidence in Assessment:        {adjustments['confidence']}")
    
    if adjustments['adjustments']:
        print("\n" + "-"*70)
        print("RECOMMENDED ADJUSTMENTS")
        print("-"*70)
        for i, adj in enumerate(adjustments['adjustments'], 1):
            print(f"\n{i}. {adj['parameter']}")
            print(f"   Current Behavior: {adj['current_behavior']}")
            print(f"   Recommendation: {adj['recommendation']}")
            print(f"   Reason: {adj['reason']}")
    
    print("\n" + "="*70 + "\n")
    
    return metrics, adjustments


# Example usage and testing
if __name__ == "__main__":
    print("Behavioral Risk Adjustment System - Testing")
    print("="*70)
    
    # Create a test user with simulated actions
    user_id = "test_user_001"
    tracker = BehavioralTracker(user_id)
    
    # Simulate some user actions
    print("\nSimulating user actions...")
    
    base_time = datetime.now() - timedelta(days=60)
    
    # User accepts some recommendations
    for i in range(8):
        tracker.record_action(UserAction(
            timestamp=base_time + timedelta(days=i*5),
            action_type=ActionType.RECOMMENDATION_ACCEPTED,
            ticker=f"STOCK{i}",
            amount=0.04
        ))
    
    # User rejects a few
    for i in range(3):
        tracker.record_action(UserAction(
            timestamp=base_time + timedelta(days=i*10 + 2),
            action_type=ActionType.RECOMMENDATION_REJECTED,
            ticker=f"STOCK{i+10}",
            reason="Not confident in signal"
        ))
    
    # User executes trades
    for i in range(10):
        tracker.record_action(UserAction(
            timestamp=base_time + timedelta(days=i*6),
            action_type=ActionType.TRADE_EXECUTED,
            ticker=f"STOCK{i}",
            amount=0.045
        ))
    
    # Some stop losses hit
    for i in range(2):
        tracker.record_action(UserAction(
            timestamp=base_time + timedelta(days=i*15 + 10),
            action_type=ActionType.STOP_LOSS_HIT,
            ticker=f"STOCK{i}",
            metadata={'loss_pct': -0.12}
        ))
    
    # User modifies stop losses (loosening them)
    for i in range(3):
        tracker.record_action(UserAction(
            timestamp=base_time + timedelta(days=i*10 + 5),
            action_type=ActionType.STOP_LOSS_MODIFIED,
            ticker=f"STOCK{i}",
            metadata={'direction': 'looser', 'new_stop': -0.15}
        ))
    
    # Generate report
    metrics, adjustments = generate_behavioral_report(user_id)
    
    print("\nTest complete! Check data/behavior/ for saved files.")