"""
Backtesting Engine - Step 5: Model Integration
Implements walk-forward validation, performance metrics, and benchmark comparison
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import yfinance as yf
from dataclasses import dataclass
import json

@dataclass
class BacktestConfig:
    """Configuration for backtesting"""
    initial_capital: float = 10000.0
    transaction_cost_pct: float = 0.001  # 0.1% per trade
    slippage_pct: float = 0.0005  # 0.05% slippage
    benchmark_ticker: str = 'SPY'
    start_date: str = '2020-01-01'
    end_date: str = '2024-12-31'
    
@dataclass
class Trade:
    """Represents a single trade"""
    date: datetime
    ticker: str
    action: str  # 'BUY' or 'SELL'
    shares: int
    price: float
    commission: float
    total_cost: float

@dataclass
class Position:
    """Represents a current position"""
    ticker: str
    shares: int
    avg_price: float
    current_price: float
    value: float
    pnl: float
    pnl_pct: float

class BacktestEngine:
    """
    Backtesting engine with walk-forward validation
    """
    
    def __init__(self, config: BacktestConfig = None):
        self.config = config or BacktestConfig()
        self.trades: List[Trade] = []
        self.positions: Dict[str, Position] = {}
        self.cash = self.config.initial_capital
        self.portfolio_value_history = []
        self.benchmark_history = []
        
    def download_historical_data(self, tickers: List[str], 
                                 start_date: str = None, 
                                 end_date: str = None) -> Dict[str, pd.DataFrame]:
        """
        Download historical price data for backtesting
        
        Args:
            tickers: List of stock tickers
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            
        Returns:
            Dictionary of ticker -> DataFrame with price data
        """
        start = start_date or self.config.start_date
        end = end_date or self.config.end_date
        
        # Filter out invalid tickers
        valid_tickers = [t for t in tickers if isinstance(t, str) and t and t != 'nan']
        
        print(f"Downloading historical data for {len(valid_tickers)} tickers...")
        print(f"Period: {start} to {end}")
        
        data = {}
        for ticker in valid_tickers:
            try:
                df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
                if not df.empty:
                    data[ticker] = df
                    print(f"  ✓ {ticker}: {len(df)} days")
                else:
                    print(f"  ✗ {ticker}: No data")
            except Exception as e:
                print(f"  ✗ {ticker}: Error - {e}")
                
        return data
    
    def calculate_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add technical indicators to price data
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with added technical indicators
        """
        df = df.copy()
        
        # Flatten MultiIndex columns if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        
        # Simple Moving Averages
        close_series = df['Close'].squeeze() if isinstance(df['Close'], pd.DataFrame) else df['Close']
        df['SMA_20'] = close_series.rolling(window=20).mean()
        df['SMA_50'] = close_series.rolling(window=50).mean()
        df['SMA_200'] = close_series.rolling(window=200).mean()
        
        # Exponential Moving Average
        df['EMA_12'] = close_series.ewm(span=12, adjust=False).mean()
        df['EMA_26'] = close_series.ewm(span=26, adjust=False).mean()
        
        # MACD
        ema_12 = df['EMA_12'].squeeze() if isinstance(df['EMA_12'], pd.DataFrame) else df['EMA_12']
        ema_26 = df['EMA_26'].squeeze() if isinstance(df['EMA_26'], pd.DataFrame) else df['EMA_26']
        df['MACD'] = ema_12 - ema_26
        macd_series = df['MACD'].squeeze() if isinstance(df['MACD'], pd.DataFrame) else df['MACD']
        df['MACD_Signal'] = macd_series.ewm(span=9, adjust=False).mean()
        
        # RSI (Relative Strength Index)
        delta = close_series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        # Bollinger Bands
        bb_middle = close_series.rolling(window=20).mean()
        bb_std = close_series.rolling(window=20).std()
        df['BB_Middle'] = bb_middle
        df['BB_Upper'] = bb_middle + (bb_std * 2)
        df['BB_Lower'] = bb_middle - (bb_std * 2)
        
        # Average True Range (for volatility)
        high_series = df['High'].squeeze() if isinstance(df['High'], pd.DataFrame) else df['High']
        low_series = df['Low'].squeeze() if isinstance(df['Low'], pd.DataFrame) else df['Low']
        
        high_low = high_series - low_series
        high_close = np.abs(high_series - close_series.shift())
        low_close = np.abs(low_series - close_series.shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        df['ATR'] = true_range.rolling(window=14).mean()
        
        # Volume indicators
        volume_series = df['Volume'].squeeze() if isinstance(df['Volume'], pd.DataFrame) else df['Volume']
        df['Volume_SMA_20'] = volume_series.rolling(window=20).mean()
        vol_sma = df['Volume_SMA_20'].squeeze() if isinstance(df['Volume_SMA_20'], pd.DataFrame) else df['Volume_SMA_20']
        df['Volume_Ratio'] = volume_series / vol_sma
        
        return df
    
    def calculate_transaction_cost(self, shares: int, price: float) -> float:
        """Calculate transaction costs including commission and slippage"""
        trade_value = shares * price
        commission = trade_value * self.config.transaction_cost_pct
        slippage = trade_value * self.config.slippage_pct
        return commission + slippage
    
    def execute_buy(self, date: datetime, ticker: str, shares: int, price: float):
        """Execute a buy order"""
        cost = self.calculate_transaction_cost(shares, price)
        total_cost = (shares * price) + cost
        
        if total_cost > self.cash:
            print(f"  ⚠️  Insufficient cash for {ticker}: Need ${total_cost:.2f}, Have ${self.cash:.2f}")
            return False
        
        self.cash -= total_cost
        
        # Update or create position
        if ticker in self.positions:
            pos = self.positions[ticker]
            total_shares = pos.shares + shares
            total_cost_basis = (pos.shares * pos.avg_price) + (shares * price)
            pos.shares = total_shares
            pos.avg_price = total_cost_basis / total_shares
        else:
            self.positions[ticker] = Position(
                ticker=ticker,
                shares=shares,
                avg_price=price,
                current_price=price,
                value=shares * price,
                pnl=0.0,
                pnl_pct=0.0
            )
        
        # Record trade
        trade = Trade(
            date=date,
            ticker=ticker,
            action='BUY',
            shares=shares,
            price=price,
            commission=cost,
            total_cost=total_cost
        )
        self.trades.append(trade)
        
        return True
    
    def execute_sell(self, date: datetime, ticker: str, shares: int, price: float):
        """Execute a sell order"""
        if ticker not in self.positions:
            print(f"  ⚠️  No position to sell for {ticker}")
            return False
        
        pos = self.positions[ticker]
        if shares > pos.shares:
            shares = pos.shares  # Sell all available shares
        
        cost = self.calculate_transaction_cost(shares, price)
        proceeds = (shares * price) - cost
        
        self.cash += proceeds
        
        # Update position
        pos.shares -= shares
        if pos.shares == 0:
            del self.positions[ticker]
        
        # Record trade
        trade = Trade(
            date=date,
            ticker=ticker,
            action='SELL',
            shares=shares,
            price=price,
            commission=cost,
            total_cost=proceeds
        )
        self.trades.append(trade)
        
        return True
    
    def update_positions(self, current_prices: Dict[str, float]):
        """Update current positions with latest prices"""
        for ticker, pos in self.positions.items():
            if ticker in current_prices:
                pos.current_price = current_prices[ticker]
                pos.value = pos.shares * pos.current_price
                pos.pnl = (pos.current_price - pos.avg_price) * pos.shares
                pos.pnl_pct = ((pos.current_price / pos.avg_price) - 1) * 100
    
    def get_portfolio_value(self) -> float:
        """Calculate total portfolio value"""
        positions_value = sum(pos.value for pos in self.positions.values())
        return self.cash + positions_value
    
    def walk_forward_validation(self, 
                                train_months: int = 6,
                                test_months: int = 1,
                                total_periods: int = 10) -> pd.DataFrame:
        """
        Implement walk-forward validation
        
        Args:
            train_months: Months to train on
            test_months: Months to test on
            total_periods: Number of periods to test
            
        Returns:
            DataFrame with validation results
        """
        results = []
        start_date = pd.Timestamp(self.config.start_date)
        
        for period in range(total_periods):
            train_start = start_date + pd.DateOffset(months=period * test_months)
            train_end = train_start + pd.DateOffset(months=train_months)
            test_start = train_end
            test_end = test_start + pd.DateOffset(months=test_months)
            
            results.append({
                'period': period + 1,
                'train_start': train_start,
                'train_end': train_end,
                'test_start': test_start,
                'test_end': test_end
            })
            
        return pd.DataFrame(results)
    
    def calculate_performance_metrics(self, 
                                     portfolio_values: pd.Series,
                                     benchmark_values: pd.Series = None) -> Dict:
        """
        Calculate comprehensive performance metrics
        
        Args:
            portfolio_values: Series of portfolio values over time
            benchmark_values: Series of benchmark values (optional)
            
        Returns:
            Dictionary of performance metrics
        """
        returns = portfolio_values.pct_change().dropna()
        
        # Basic metrics
        total_return = (portfolio_values.iloc[-1] / portfolio_values.iloc[0] - 1) * 100
        
        # Annualized return
        days = len(portfolio_values)
        years = days / 252  # Trading days
        annualized_return = ((portfolio_values.iloc[-1] / portfolio_values.iloc[0]) ** (1/years) - 1) * 100
        
        # Volatility (annualized)
        volatility = returns.std() * np.sqrt(252) * 100
        
        # Sharpe Ratio (assuming 0% risk-free rate for simplicity)
        sharpe_ratio = (returns.mean() * 252) / (returns.std() * np.sqrt(252)) if returns.std() > 0 else 0
        
        # Maximum Drawdown
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = drawdown.min() * 100
        
        # Win rate
        winning_days = len(returns[returns > 0])
        total_days = len(returns)
        win_rate = (winning_days / total_days * 100) if total_days > 0 else 0
        
        metrics = {
            'total_return_pct': float(total_return),
            'annualized_return_pct': float(annualized_return),
            'volatility_pct': float(volatility),
            'sharpe_ratio': float(sharpe_ratio),
            'max_drawdown_pct': float(max_drawdown),
            'win_rate_pct': float(win_rate),
            'total_trades': len(self.trades),
            'final_value': float(portfolio_values.iloc[-1]),
            'initial_value': float(portfolio_values.iloc[0])
        }
        
        # Benchmark comparison
        if benchmark_values is not None and len(benchmark_values) > 0:
            # Extract scalar values properly
            bench_final = benchmark_values.iloc[-1]
            bench_initial = benchmark_values.iloc[0]
            
            # Convert to float if Series
            if isinstance(bench_final, pd.Series):
                bench_final = bench_final.iloc[0]
            if isinstance(bench_initial, pd.Series):
                bench_initial = bench_initial.iloc[0]
            
            benchmark_return = (bench_final / bench_initial - 1) * 100
            
            # Extract scalar from total_return if needed
            tr = float(total_return.iloc[0]) if isinstance(total_return, pd.Series) else float(total_return)
            br = float(benchmark_return)
            
            metrics['benchmark_return_pct'] = br
            metrics['excess_return_pct'] = tr - br
            metrics['outperformed'] = tr > br
        
        return metrics
    
    def generate_report(self, save_path: str = None) -> Dict:
        """
        Generate comprehensive backtest report
        
        Args:
            save_path: Optional path to save report JSON
            
        Returns:
            Dictionary with complete backtest results
        """
        if not self.portfolio_value_history:
            return {'error': 'No backtest data available'}
        
        portfolio_series = pd.Series(self.portfolio_value_history)
        benchmark_series = pd.Series(self.benchmark_history) if self.benchmark_history else None
        
        metrics = self.calculate_performance_metrics(portfolio_series, benchmark_series)
        
        report = {
            'config': {
                'initial_capital': self.config.initial_capital,
                'transaction_cost_pct': self.config.transaction_cost_pct,
                'slippage_pct': self.config.slippage_pct,
                'benchmark': self.config.benchmark_ticker,
                'period': f"{self.config.start_date} to {self.config.end_date}"
            },
            'performance': metrics,
            'trades': {
                'total': len(self.trades),
                'buys': len([t for t in self.trades if t.action == 'BUY']),
                'sells': len([t for t in self.trades if t.action == 'SELL']),
                'total_commission': sum(t.commission for t in self.trades)
            },
            'current_positions': {
                ticker: {
                    'shares': pos.shares,
                    'avg_price': pos.avg_price,
                    'current_price': pos.current_price,
                    'value': pos.value,
                    'pnl': pos.pnl,
                    'pnl_pct': pos.pnl_pct
                }
                for ticker, pos in self.positions.items()
            }
        }
        
        if save_path:
            with open(save_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            print(f"\nReport saved to: {save_path}")
        
        return report
    
    def print_summary(self):
        """Print a formatted summary of backtest results"""
        report = self.generate_report()
        
        print("\n" + "="*70)
        print("BACKTEST RESULTS SUMMARY")
        print("="*70)
        
        perf = report['performance']
        print(f"\nPerformance Metrics:")
        print(f"  Total Return:        {perf['total_return_pct']:>8.2f}%")
        print(f"  Annualized Return:   {perf['annualized_return_pct']:>8.2f}%")
        print(f"  Volatility:          {perf['volatility_pct']:>8.2f}%")
        print(f"  Sharpe Ratio:        {perf['sharpe_ratio']:>8.2f}")
        print(f"  Max Drawdown:        {perf['max_drawdown_pct']:>8.2f}%")
        print(f"  Win Rate:            {perf['win_rate_pct']:>8.2f}%")
        
        if 'benchmark_return_pct' in perf:
            print(f"\nBenchmark Comparison:")
            print(f"  Strategy Return:     {perf['total_return_pct']:>8.2f}%")
            print(f"  Benchmark Return:    {perf['benchmark_return_pct']:>8.2f}%")
            print(f"  Excess Return:       {perf['excess_return_pct']:>8.2f}%")
            print(f"  Outperformed:        {'YES' if perf['outperformed'] else 'NO'}")
        
        trades = report['trades']
        print(f"\nTrading Activity:")
        print(f"  Total Trades:        {trades['total']:>8}")
        print(f"  Buys:                {trades['buys']:>8}")
        print(f"  Sells:               {trades['sells']:>8}")
        print(f"  Total Commission:    ${trades['total_commission']:>8.2f}")
        
        print(f"\nPortfolio:")
        print(f"  Initial Value:       ${perf['initial_value']:>12,.2f}")
        print(f"  Final Value:         ${perf['final_value']:>12,.2f}")
        print(f"  Current Cash:        ${self.cash:>12,.2f}")
        print(f"  Active Positions:    {len(self.positions):>8}")
        
        print("="*70)


# Example usage and testing
if __name__ == "__main__":
    print("Backtesting Engine - Step 5: Model Integration")
    print("="*70)
    
    # Initialize backtesting engine
    config = BacktestConfig(
        initial_capital=10000.0,
        start_date='2023-01-01',
        end_date='2024-01-01'
    )
    
    engine = BacktestEngine(config)
    
    # Download historical data
    tickers = ['AAPL', 'MSFT', 'GOOGL', 'AMZN']
    historical_data = engine.download_historical_data(tickers)
    
    # Add technical indicators
    print("\nCalculating technical indicators...")
    for ticker, df in historical_data.items():
        historical_data[ticker] = engine.calculate_technical_indicators(df)
        print(f"  ✓ {ticker}: Added {len(df.columns)} indicators")
    
    # Generate walk-forward validation periods
    print("\nGenerating walk-forward validation periods...")
    validation_periods = engine.walk_forward_validation(
        train_months=6,
        test_months=1,
        total_periods=5
    )
    print(f"  Created {len(validation_periods)} validation periods")
    
    print("\n" + "="*70)
    print("Setup complete! Ready for backtesting.")
    print("="*70)
