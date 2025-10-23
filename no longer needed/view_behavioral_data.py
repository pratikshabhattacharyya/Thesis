#!/usr/bin/env python3
"""
View Behavioral Tracking Data
Quick script to explore what the system is tracking
"""

import json
from pathlib import Path
from datetime import datetime
import pandas as pd


def view_action_log(user_id: str):
    """View action log for a user"""
    action_file = Path(f"data/behavior/{user_id}_actions.jsonl")
    
    if not action_file.exists():
        print(f"No action log found for {user_id}")
        return
    
    print("\n" + "="*70)
    print(f"ACTION LOG: {user_id}")
    print("="*70)
    
    actions = []
    with open(action_file, 'r') as f:
        for line in f:
            actions.append(json.loads(line))
    
    print(f"\nTotal actions recorded: {len(actions)}")
    
    # Convert to DataFrame for easy viewing
    df = pd.DataFrame(actions)
    
    # Count by action type
    print("\nAction Type Distribution:")
    print("-"*70)
    action_counts = df['action_type'].value_counts()
    for action_type, count in action_counts.items():
        print(f"  {action_type:30s}: {count:3d}")
    
    # Show recent actions
    print("\nRecent Actions (last 10):")
    print("-"*70)
    print(f"{'Timestamp':<20} {'Action':<30} {'Ticker':<8} {'Amount':<10}")
    print("-"*70)
    
    for action in actions[-10:]:
        timestamp = datetime.fromisoformat(action['timestamp']).strftime('%Y-%m-%d %H:%M')
        action_type = action['action_type']
        ticker = action.get('ticker', 'N/A')
        amount = f"{action.get('amount', 0):.2%}" if action.get('amount') else 'N/A'
        print(f"{timestamp:<20} {action_type:<30} {ticker:<8} {amount:<10}")
    
    return df


def view_metrics(user_id: str):
    """View calculated metrics for a user"""
    metrics_file = Path(f"data/behavior/{user_id}_metrics.json")
    
    if not metrics_file.exists():
        print(f"No metrics found for {user_id}")
        return
    
    print("\n" + "="*70)
    print(f"BEHAVIORAL METRICS: {user_id}")
    print("="*70)
    
    with open(metrics_file, 'r') as f:
        metrics = json.load(f)
    
    # Trading Behavior
    print("\n📊 Trading Behavior:")
    print("-"*70)
    print(f"  Total Trades:                 {metrics.get('total_trades', 0)}")
    print(f"  Recommendations Accepted:     {metrics.get('recommendations_accepted_pct', 0):.1f}%")
    print(f"  Recommendations Rejected:     {metrics.get('recommendations_rejected_pct', 0):.1f}%")
    print(f"  Avg Holding Period:           {metrics.get('avg_holding_period_days', 0):.1f} days")
    print(f"  Avg Days Between Trades:      {metrics.get('avg_days_between_trades', 0):.1f} days")
    
    # Risk Behavior
    print("\n⚠️  Risk Behavior:")
    print("-"*70)
    print(f"  Stop Losses Hit:              {metrics.get('stop_losses_hit', 0)}")
    print(f"  Stop Losses Modified:         {metrics.get('stop_losses_modified', 0)}")
    print(f"  Stop Loss Direction:          {metrics.get('stop_loss_modification_direction', 'N/A')}")
    print(f"  Avg Position Size:            {metrics.get('avg_position_size', 0):.2%}")
    print(f"  Max Position Size:            {metrics.get('max_position_size', 0):.2%}")
    
    # Portfolio Management
    print("\n💼 Portfolio Management:")
    print("-"*70)
    print(f"  Cash Reserve Trend:           {metrics.get('cash_reserve_trend', 'N/A')}")
    print(f"  Portfolio Check Frequency:    {metrics.get('portfolio_check_frequency', 0):.2f} times/day")
    
    return metrics


def compare_users():
    """Compare behavioral metrics across all users"""
    behavior_dir = Path("data/behavior")
    metrics_files = list(behavior_dir.glob("*_metrics.json"))
    
    if not metrics_files:
        print("No metrics files found")
        return
    
    print("\n" + "="*70)
    print("BEHAVIORAL COMPARISON ACROSS USERS")
    print("="*70)
    
    data = []
    for metrics_file in metrics_files:
        user_id = metrics_file.stem.replace('_metrics', '')
        with open(metrics_file, 'r') as f:
            metrics = json.load(f)
            metrics['user_id'] = user_id
            data.append(metrics)
    
    df = pd.DataFrame(data)
    
    # Select key columns
    columns = [
        'user_id',
        'total_trades',
        'recommendations_accepted_pct',
        'avg_position_size',
        'max_position_size',
        'stop_loss_modification_direction',
        'cash_reserve_trend'
    ]
    
    # Filter to existing columns
    existing_cols = [col for col in columns if col in df.columns]
    display_df = df[existing_cols]
    
    print("\nKey Metrics Summary:")
    print("-"*70)
    print(display_df.to_string(index=False))
    
    # Calculate risk scores
    print("\n" + "="*70)
    print("RISK SCORE COMPARISON")
    print("="*70)
    
    risk_scores = []
    for _, row in df.iterrows():
        # Simple risk score calculation
        score = 50.0
        
        if row.get('avg_days_between_trades', 30) < 7:
            score += 10
        elif row.get('avg_days_between_trades', 30) > 30:
            score -= 10
        
        if row.get('max_position_size', 0) > 0.05:
            score += 15
        elif row.get('max_position_size', 0) < 0.03:
            score -= 10
        
        if row.get('stop_loss_modification_direction') == "looser":
            score += 10
        elif row.get('stop_loss_modification_direction') == "tighter":
            score -= 10
        
        if row.get('cash_reserve_trend') == "decreasing":
            score += 10
        elif row.get('cash_reserve_trend') == "increasing":
            score -= 10
        
        if row.get('recommendations_accepted_pct', 50) > 80:
            score -= 5
        elif row.get('recommendations_accepted_pct', 50) < 30:
            score += 10
        
        score = max(0, min(100, score))
        risk_scores.append({
            'user_id': row['user_id'],
            'risk_score': score,
            'risk_level': 'CONSERVATIVE' if score < 35 else ('MODERATE' if score < 65 else 'AGGRESSIVE')
        })
    
    risk_df = pd.DataFrame(risk_scores)
    print(risk_df.to_string(index=False))
    
    return df


def detailed_user_report(user_id: str):
    """Generate detailed report for a specific user"""
    print("\n" + "="*70)
    print(f"DETAILED BEHAVIORAL REPORT: {user_id}")
    print("="*70)
    
    # View actions
    action_df = view_action_log(user_id)
    
    # View metrics
    metrics = view_metrics(user_id)
    
    # Recommendations based on behavior
    print("\n" + "="*70)
    print("BEHAVIORAL INSIGHTS & RECOMMENDATIONS")
    print("="*70)
    
    if metrics:
        total_trades = metrics.get('total_trades', 0)
        
        if total_trades < 5:
            print("\n⚠️  Insufficient trading history for reliable analysis")
            print("   Recommendation: Continue trading to build behavioral profile")
        else:
            # Position sizing insights
            avg_pos = metrics.get('avg_position_size', 0)
            max_pos = metrics.get('max_position_size', 0)
            
            if max_pos > 0.05:
                print("\n🔴 High Risk Alert: Position Sizing")
                print(f"   Taking positions larger than 5% ({max_pos:.1%})")
                print("   Recommendation: Consider reducing position sizes")
            elif avg_pos < 0.02:
                print("\n🟢 Conservative Pattern: Position Sizing")
                print(f"   Average position size is only {avg_pos:.1%}")
                print("   Recommendation: Current sizing is very conservative")
            
            # Stop loss insights
            stop_direction = metrics.get('stop_loss_modification_direction')
            stop_hits = metrics.get('stop_losses_hit', 0)
            
            if stop_direction == "looser":
                print("\n🔴 Risk Pattern: Stop Loss Management")
                print("   Frequently loosening stop losses")
                print("   Recommendation: Consider wider initial stops or stick to plan")
            elif stop_hits > 5:
                print("\n⚠️  Multiple Stop Losses Hit")
                print(f"   {stop_hits} stop losses triggered")
                print("   Recommendation: Review trade selection or widen stops")
            
            # Recommendation following
            accepted = metrics.get('recommendations_accepted_pct', 0)
            rejected = metrics.get('recommendations_rejected_pct', 0)
            
            if rejected > 50:
                print("\n⚠️  Low Recommendation Adherence")
                print(f"   Rejecting {rejected:.0f}% of recommendations")
                print("   Recommendation: Consider adjusting confidence thresholds")
            elif accepted > 80:
                print("\n🟢 High System Trust")
                print(f"   Accepting {accepted:.0f}% of recommendations")
                print("   Recommendation: Profile well-aligned with behavior")
            
            # Cash management
            cash_trend = metrics.get('cash_reserve_trend')
            if cash_trend == "decreasing":
                print("\n⚠️  Cash Reserve Trend: Decreasing")
                print("   Consistently reducing cash reserves")
                print("   Recommendation: Ensure adequate liquidity buffer")
            elif cash_trend == "increasing":
                print("\n🟢 Cash Reserve Trend: Increasing")
                print("   Building up cash reserves")
                print("   Recommendation: Consider if waiting for better opportunities")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    import sys
    
    # Check if user specified a user_id
    if len(sys.argv) > 1:
        user_id = sys.argv[1]
        
        # Check if the user exists in behavioral data
        action_file = Path(f"data/behavior/{user_id}_actions.jsonl")
        if not action_file.exists():
            print(f"\n❌ No behavioral data found for: {user_id}")
            print("\nAvailable users:")
            behavior_dir = Path("data/behavior")
            action_files = list(behavior_dir.glob("*_actions.jsonl"))
            for f in action_files:
                print(f"  - {f.stem.replace('_actions', '')}")
            print("\nUsage: python3 view_behavioral_data.py <user_id>")
            sys.exit(1)
        
        detailed_user_report(user_id)
    else:
        # Show all users
        print("\n" + "="*70)
        print("BEHAVIORAL TRACKING SYSTEM - DATA VIEWER")
        print("="*70)
        
        # List all tracked users
        behavior_dir = Path("data/behavior")
        action_files = list(behavior_dir.glob("*_actions.jsonl"))
        
        if not action_files:
            print("\nNo behavioral data found yet.")
            print("Run user_preference_system.py first to generate data.")
        else:
            print(f"\nFound {len(action_files)} users with behavioral data:")
            print("-"*70)
            
            users = [f.stem.replace('_actions', '') for f in action_files]
            for i, user in enumerate(users, 1):
                print(f"  {i}. {user}")
            
            # Show comparison
            compare_users()
            
            print("\n" + "="*70)
            print("To view detailed report for a specific user:")
            print("  python view_behavioral_data.py <user_id>")
            print("\nExample:")
            print("  python view_behavioral_data.py behavioral_test_1")
            print("="*70 + "\n")