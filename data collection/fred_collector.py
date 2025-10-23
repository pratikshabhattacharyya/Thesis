"""
collectors/fred_collector.py
Federal Reserve Economic Data (FRED) API collector - returns clean DataFrames
UPDATED: supports start_date / end_date with 30-day default window
"""

import pandas as pd
import requests
import time
from datetime import datetime, timedelta
import os
import logging
from ticker_list import RECOMMENDED_15_DIVERSE as TICKERS

logger = logging.getLogger(__name__)

def _as_dt(d):
    if d is None:
        return None
    if isinstance(d, datetime):
        return d
    return datetime.strptime(d, "%Y-%m-%d")

def _as_str(d):
    if d is None:
        return None
    if isinstance(d, datetime):
        return d.strftime("%Y-%m-%d")
    return d  # assume already YYYY-MM-DD

class FREDCollector:
    def __init__(self, config, start_date=None, end_date=None):
        """
        Initialize with config dict containing api_keys and settings

        Args:
            start_date (datetime | 'YYYY-MM-DD' | None): default = 30 days ago
            end_date   (datetime | 'YYYY-MM-DD' | None): default = today
        """
        self.api_key = config.get('api_keys', {}).get('fred', '')
        self.base_url = "https://api.stlouisfed.org/fred"
        self.data_dir = f"{config.get('data_directory', 'data')}/fred"

        # Instance date window (default last 30 days)
        today = datetime.now()
        self.end_date = _as_dt(end_date) or today
        self.start_date = _as_dt(start_date) or (self.end_date - timedelta(days=30))
        if self.start_date > self.end_date:
            logger.warning("start_date > end_date; swapping them.")
            self.start_date, self.end_date = self.end_date, self.start_date

        logger.info(
            f"📅 FREDCollector window: {self.start_date.strftime('%Y-%m-%d')} → {self.end_date.strftime('%Y-%m-%d')}"
        )

        # Key economic indicators
        self.indicators = {
            'GDP': 'GDP',                          # Gross Domestic Product
            'REAL_GDP': 'GDPC1',                   # Real GDP
            'UNEMPLOYMENT': 'UNRATE',              # Unemployment Rate
            'INFLATION': 'CPIAUCSL',               # Consumer Price Index
            'FED_RATE': 'FEDFUNDS',                # Federal Funds Rate
            'MONEY_SUPPLY': 'M2SL',                # M2 Money Supply
            'CONSUMER_SENTIMENT': 'UMCSENT',       # Consumer Sentiment
            'INDUSTRIAL_PRODUCTION': 'INDPRO',     # Industrial Production
            'PAYROLLS': 'PAYEMS',                  # Nonfarm Payrolls
            'RETAIL_SALES': 'RSAFS',               # Retail Sales
            'HOUSING_STARTS': 'HOUST',             # Housing Starts
            'TREASURY_10Y': 'DGS10',               # 10-Year Treasury Rate
            'TREASURY_2Y': 'DGS2',                 # 2-Year Treasury Rate
            'YIELD_CURVE': 'T10Y2Y'                # 10Y-2Y Yield Spread
        }

        os.makedirs(self.data_dir, exist_ok=True)

    def get_series(self, series_id, start_date=None, end_date=None, limit=None):
        """
        Fetch a single FRED series within a date window.
        Returns: DataFrame with columns [date, value, series_id]
        """
        url = f"{self.base_url}/series/observations"

        # Use per-call overrides if provided, else instance window
        sd = _as_str(_as_dt(start_date) or self.start_date)
        ed = _as_str(_as_dt(end_date) or self.end_date)

        params = {
            'series_id': series_id,
            'api_key': self.api_key,
            'file_type': 'json',
            'observation_start': sd,
            'observation_end': ed
        }
        if limit:
            params['limit'] = limit

        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            if 'observations' not in data:
                return None

            records = []
            for obs in data['observations']:
                val = obs.get('value')
                if val is None or val == '.':
                    continue
                try:
                    records.append({
                        'date': pd.to_datetime(obs['date']),
                        'value': float(val),
                        'series_id': series_id
                    })
                except ValueError:
                    continue

            if not records:
                return None

            df = pd.DataFrame(records).sort_values('date')
            return df

        except Exception as e:
            logger.error(f"Failed to fetch {series_id}: {str(e)}")
            return None

    def get_indicator(self, indicator_name, start_date=None, end_date=None):
        """
        Get an economic indicator by name
        Returns: DataFrame with columns [date, value, series_id, indicator_name]
        """
        if indicator_name not in self.indicators:
            logger.warning(f"Unknown indicator: {indicator_name}")
            return None

        series_id = self.indicators[indicator_name]
        df = self.get_series(series_id, start_date=start_date, end_date=end_date)

        if df is not None:
            df['indicator_name'] = indicator_name

        return df

    def get_all_indicators(self, start_date=None, end_date=None):
        """
        Fetch all configured economic indicators within the window (or overrides).
        Returns: DataFrame with columns [date, value, series_id, indicator_name]
        """
        all_data = []
        for name, _sid in self.indicators.items():
            try:
                df = self.get_indicator(name, start_date=start_date, end_date=end_date)
                if df is not None and not df.empty:
                    all_data.append(df)
                    logger.info(f"Fetched {name}: {len(df)} records")
                time.sleep(0.1)  # polite pacing
            except Exception as e:
                logger.error(f"Failed to fetch {name}: {str(e)}")

        if not all_data:
            return None

        combined = pd.concat(all_data, ignore_index=True).sort_values('date')
        return combined

    def get_latest_values(self):
        """
        Get the most recent value for each indicator
        Returns: DataFrame with columns [indicator_name, series_id, date, value, change, pct_change]
        """
        latest_data = []

        for name, series_id in self.indicators.items():
            try:
                # Get last 2 points (no date window here so we truly get latest)
                df = self.get_series(series_id, limit=2)
                if df is not None and len(df) >= 2:
                    latest_value = df.iloc[-1]['value']
                    previous_value = df.iloc[-2]['value']
                    change = latest_value - previous_value
                    pct_change = (change / previous_value * 100) if previous_value != 0 else 0

                    latest_data.append({
                        'indicator_name': name,
                        'series_id': series_id,
                        'date': df.iloc[-1]['date'],
                        'value': latest_value,
                        'previous_value': previous_value,
                        'change': change,
                        'pct_change': pct_change
                    })
                elif df is not None and len(df) == 1:
                    latest_data.append({
                        'indicator_name': name,
                        'series_id': series_id,
                        'date': df.iloc[-1]['date'],
                        'value': df.iloc[-1]['value'],
                        'previous_value': None,
                        'change': 0,
                        'pct_change': 0
                    })

                time.sleep(0.1)
            except Exception as e:
                logger.error(f"Failed to get latest {name}: {str(e)}")

        return pd.DataFrame(latest_data) if latest_data else None

    def collect(self, start_date=None, end_date=None):
        """
        Main collection method called by orchestrator.
        If start/end provided here, overrides instance window for the historical pull.
        Returns: List of DataFrames collected
        """
        logger.info("Starting FRED collection")
        all_data = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Decide window (CLI/orchestrator can override per run)
        sd = _as_dt(start_date) or self.start_date
        ed = _as_dt(end_date) or self.end_date

        try:
            # Historical data for all indicators in window
            df = self.get_all_indicators(start_date=_as_str(sd), end_date=_as_str(ed))
            if df is not None and not df.empty:
                filename = f"{self.data_dir}/economic_indicators_{timestamp}.csv"
                df.to_csv(filename, index=False)
                all_data.append(df)
                logger.info(f"Collected {len(df)} economic indicator records [{sd:%Y-%m-%d} → {ed:%Y-%m-%d}]")

            # Latest snapshots (independent of window)
            latest_df = self.get_latest_values()
            if latest_df is not None and not latest_df.empty:
                filename = f"{self.data_dir}/latest_indicators_{timestamp}.csv"
                latest_df.to_csv(filename, index=False)
                all_data.append(latest_df)
                logger.info(f"Collected latest values for {len(latest_df)} indicators")

        except Exception as e:
            logger.error(f"FRED collection failed: {str(e)}")

        logger.info("FRED collection complete")
        return all_data


# Standalone usage example
if __name__ == "__main__":
    import argparse
    config = {
        'api_keys': {'fred': '4691a5b201b62d4f4461311bdc1c8f73'},
        'data_directory': 'data'
    }

    parser = argparse.ArgumentParser(description="FRED Collector with date-window support (default last 30 days)")
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD), default: 30 days ago')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD), default: today')
    args = parser.parse_args()

    collector = FREDCollector(config, start_date=args.start_date, end_date=args.end_date)

    print("Testing FRED Collector")
    print("=" * 50)
    print(f"📅 Date range: {collector.start_date:%Y-%m-%d} → {collector.end_date:%Y-%m-%d}")

    # Test individual series (uses instance window unless overridden)
    df = collector.get_series('UNRATE', limit=5)
    if df is not None:
        print(f"\nUnemployment Rate: {len(df)} records")
        print(df)

    # Test indicator by name with explicit override
    gdp_df = collector.get_indicator('GDP', start_date='2023-01-01', end_date=_as_str(collector.end_date))
    if gdp_df is not None:
        print(f"\nGDP: {len(gdp_df)} records")
        print(gdp_df.tail())

    # Test latest values
    latest_df = collector.get_latest_values()
    if latest_df is not None:
        print(f"\nLatest Indicators:")
        print(latest_df)

    # Run full collection (uses instance window unless overridden)
    print("\n" + "=" * 50)
    print("Running full collection...")
    all_data = collector.collect()
    print(f"Collected {len(all_data)} datasets")
