"""
collectors/government.py
Government APIs collector (BLS, Treasury, Census) - returns clean DataFrames
UPDATED: supports start_date / end_date inputs, defaulting to last 30 days
"""

import pandas as pd
import requests
from datetime import datetime, timedelta
import os
import logging
import argparse
from ticker_list import RECOMMENDED_30_DIVERSE as TICKERS

logger = logging.getLogger(__name__)

def _parse_date_str(d):
    if isinstance(d, datetime):
        return d
    return datetime.strptime(d, "%Y-%m-%d")

class GovernmentCollector:
    def __init__(self, config, start_date=None, end_date=None):
        """
        Initialize with config dict containing api_keys and settings

        Args:
            config: Configuration dict
            start_date (datetime | 'YYYY-MM-DD' | None): Start date for collection. Default: 30 days ago.
            end_date (datetime | 'YYYY-MM-DD' | None): End date for collection. Default: today.
        """
        self.config = config
        self.bls_api_key = config.get('api_keys', {}).get('bls', '')
        self.census_api_key = config.get('api_keys', {}).get('census', '')
        self.data_dir = f"{config.get('data_directory', 'data')}/government"

        # Date window (defaults to last 30 days)
        today = datetime.now()
        self.end_date = _parse_date_str(end_date) if end_date else today
        self.start_date = _parse_date_str(start_date) if start_date else (self.end_date - timedelta(days=30))
        if self.start_date > self.end_date:
            logger.warning("start_date > end_date; swapping them.")
            self.start_date, self.end_date = self.end_date, self.start_date

        logger.info(f"📅 GovernmentCollector window: {self.start_date.strftime('%Y-%m-%d')} → {self.end_date.strftime('%Y-%m-%d')}")

        # BLS series IDs
        self.bls_series = {
            'UNEMPLOYMENT': 'LNS14000000',      # Unemployment Rate (SA)
            'CPI_ALL': 'CUSR0000SA0',           # CPI-U All Items (SA)
            'CPI_CORE': 'CUSR0000SA0L1E',       # CPI Core (Less Food & Energy)
            'LABOR_FORCE': 'LNS11000000',       # Civilian Labor Force
            'EMPLOYMENT': 'LNS12000000',        # Employment Level
            'WAGES': 'CES0500000003'            # Average Hourly Earnings
        }

        os.makedirs(self.data_dir, exist_ok=True)

    def get_bls_data(self, series_ids=None, start_date=None, end_date=None):
        """
        Fetch BLS data within a date window.
        Returns: DataFrame with columns [series_id, series_name, year, period, period_name, value, date]
        """
        if series_ids is None:
            series_ids = list(self.bls_series.values())

        # Use instance window if not provided
        start_dt = _parse_date_str(start_date) if start_date else self.start_date
        end_dt = _parse_date_str(end_date) if end_date else self.end_date

        # BLS data has ~2 month lag, so get last 12 months to ensure data availability
        # Request last 2 years to be safe
        end_year = str(end_dt.year)
        start_year = str(end_dt.year - 1)

        url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
        payload = {
            "seriesid": series_ids,
            "startyear": start_year,
            "endyear": end_year
        }
        if self.bls_api_key:
            payload["registrationkey"] = self.bls_api_key

        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()

            if data.get("status") != "REQUEST_SUCCEEDED":
                logger.warning(f"BLS API status: {data.get('status')}, message: {data.get('message', 'N/A')}")
                return None

            records = []
            for series in data.get("Results", {}).get("series", []):
                series_id = series["seriesID"]
                series_name = self._get_series_name(series_id)

                for item in series["data"]:
                    try:
                        year = int(item["year"])
                        period = item["period"]

                        # Period format is M01-M12 for monthly data
                        if period.startswith('M'):
                            month = int(period[1:])
                            date = pd.Timestamp(year=year, month=month, day=1)
                        else:
                            # If not monthly (e.g., annual), set to Jan 1
                            date = pd.Timestamp(year=year, month=1, day=1)

                        # More lenient date filtering - include data from last 12 months
                        if date <= pd.Timestamp(end_dt):
                            records.append({
                                'series_id': series_id,
                                'series_name': series_name,
                                'year': year,
                                'period': period,
                                'period_name': item.get("periodName", ""),
                                'value': float(item["value"]),
                                'date': date
                            })
                    except (ValueError, KeyError) as e:
                        logger.warning(f"Skipping BLS record: {e}")
                        continue

            if not records:
                logger.warning(f"No BLS records found for years {start_year}-{end_year}")
                return None

            df = pd.DataFrame(records).sort_values('date')
            # Return last 30 days worth if available
            cutoff = pd.Timestamp(start_dt)
            df_filtered = df[df['date'] >= cutoff]
            
            if df_filtered.empty:
                # If no data in exact range, return most recent data
                logger.info(f"No BLS data in exact range, returning {len(df)} most recent records")
                return df.tail(50)  # Return last 50 records
            
            return df_filtered

        except Exception as e:
            logger.error(f"BLS data fetch failed: {str(e)}")
            return None

    def _get_series_name(self, series_id):
        """Get friendly name for BLS series"""
        for name, sid in self.bls_series.items():
            if sid == series_id:
                return name
        return series_id

    def get_treasury_yield_curve(self, date_from=None, date_to=None, page_size=100):
        """
        Fetch Treasury yield curve data within the date window.
        Returns: DataFrame with columns [record_date, avg_interest_rate]
        """
        start_dt = _parse_date_str(date_from) if date_from else self.start_date
        end_dt = _parse_date_str(date_to) if date_to else self.end_date

        base_url = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
        url = f"{base_url}/v2/accounting/od/avg_interest_rates"

        params = {
            "fields": "record_date,avg_interest_rate_amt",
            "filter": f"record_date:gte:{start_dt.strftime('%Y-%m-%d')},record_date:lte:{end_dt.strftime('%Y-%m-%d')}",
            "sort": "-record_date",
            "page_size": page_size
        }

        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            rows = data.get("data", [])
            if not rows:
                logger.warning(f"No Treasury data found in date range")
                return None

            records = []
            for row in rows:
                record = {
                    'record_date': pd.to_datetime(row['record_date']),
                    'avg_interest_rate': self._safe_float(row.get('avg_interest_rate_amt'))
                }
                records.append(record)

            df = pd.DataFrame(records).sort_values('record_date')
            return df

        except requests.exceptions.HTTPError as e:
            logger.error(f"Treasury data HTTP error: {e.response.status_code}")
            return None
        except Exception as e:
            logger.error(f"Treasury data fetch failed: {str(e)}")
            return None

    def get_census_state_population(self):
        """
        Fetch Census state population data (ACS 5-year).
        Returns: DataFrame with columns [state_name, state_fips, population]
        """
        # Use 2022 data (most recent complete ACS 5-year)
        base_url = "https://api.census.gov/data/2022/acs/acs5"
        params = {
            "get": "NAME,B01001_001E",  # Name and total population
            "for": "state:*"
        }

        # Try without key first (works for basic queries)
        try:
            response = requests.get(base_url, params=params, timeout=30)
            response.raise_for_status()
            
            # Check if response is JSON
            content_type = response.headers.get('Content-Type', '')
            if 'json' not in content_type.lower():
                # If no key works, try with the key
                if self.census_api_key and self.census_api_key.strip():
                    logger.info("Trying with API key...")
                    params["key"] = self.census_api_key
                    response = requests.get(base_url, params=params, timeout=30)
                    response.raise_for_status()
                    content_type = response.headers.get('Content-Type', '')
                    
                    if 'json' not in content_type.lower():
                        logger.error(f"Census API returned non-JSON response even with key")
                        logger.info("Census data collection skipped - API key may be invalid")
                        return None
            
            rows = response.json()

            if not rows or len(rows) < 2:
                logger.warning("Census API returned empty or invalid data")
                return None

            headers = rows[0]
            data_rows = rows[1:]

            records = []
            for row in data_rows:
                records.append({
                    'state_name': row[0],
                    'population': int(row[1]) if str(row[1]).isdigit() else None,
                    'state_fips': row[2]
                })

            df = pd.DataFrame(records).sort_values('population', ascending=False)
            logger.info(f"Successfully collected Census data for {len(df)} states")
            return df

        except requests.exceptions.HTTPError as e:
            logger.error(f"Census HTTP error: {e.response.status_code}")
            return None
        except Exception as e:
            logger.error(f"Census data fetch failed: {str(e)}")
            return None

    def _safe_float(self, value):
        """Safely convert to float, return None if invalid"""
        try:
            return float(value) if value not in (None, "", "null") else None
        except (ValueError, TypeError):
            return None

    def collect(self):
        """
        Main collection method called by orchestrator
        Returns: List of DataFrames collected
        """
        logger.info("Starting Government APIs collection")
        all_data = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        print(f"\n📊 Collecting Government Data...")
        print(f"📅 Date range: {self.start_date.strftime('%Y-%m-%d')} to {self.end_date.strftime('%Y-%m-%d')}\n")

        # Collect BLS data within window
        try:
            print("  Fetching BLS data (unemployment, CPI, wages)...")
            bls_df = self.get_bls_data()
            if bls_df is not None and not bls_df.empty:
                filename = f"{self.data_dir}/bls_data_{timestamp}.csv"
                bls_df.to_csv(filename, index=False)
                all_data.append(bls_df)
                date_range = f"{bls_df['date'].min().strftime('%Y-%m-%d')} to {bls_df['date'].max().strftime('%Y-%m-%d')}"
                print(f"  ✅ Collected {len(bls_df)} BLS records ({date_range})")
                logger.info(f"Collected {len(bls_df)} BLS records")
            else:
                print(f"  ⚠️  No BLS data available (data has 2-month lag)")
        except Exception as e:
            print(f"  ❌ BLS collection failed: {str(e)}")
            logger.error(f"BLS collection failed: {str(e)}")

        # Collect Treasury yield curve data within window
        try:
            print("  Fetching Treasury yield data...")
            treasury_df = self.get_treasury_yield_curve()
            if treasury_df is not None and not treasury_df.empty:
                filename = f"{self.data_dir}/treasury_yields_{timestamp}.csv"
                treasury_df.to_csv(filename, index=False)
                all_data.append(treasury_df)
                date_range = f"{treasury_df['record_date'].min().strftime('%Y-%m-%d')} to {treasury_df['record_date'].max().strftime('%Y-%m-%d')}"
                print(f"  ✅ Collected {len(treasury_df)} Treasury yield records ({date_range})")
                logger.info(f"Collected {len(treasury_df)} Treasury yield records")
            else:
                print(f"  ⚠️  No Treasury data in date range")
        except Exception as e:
            print(f"  ❌ Treasury collection failed: {str(e)}")
            logger.error(f"Treasury collection failed: {str(e)}")

        # Collect Census population data (no date filtering)
        try:
            print("  Fetching Census state population data...")
            census_df = self.get_census_state_population()
            if census_df is not None and not census_df.empty:
                filename = f"{self.data_dir}/census_population_{timestamp}.csv"
                census_df.to_csv(filename, index=False)
                all_data.append(census_df)
                print(f"  ✅ Collected {len(census_df)} Census population records")
                logger.info(f"Collected {len(census_df)} Census population records")
            else:
                print(f"  ⚠️  Census data unavailable")
        except Exception as e:
            print(f"  ❌ Census collection failed: {str(e)}")
            logger.error(f"Census collection failed: {str(e)}")

        print(f"\n✅ Government collection complete: {len(all_data)} datasets\n")
        logger.info("Government APIs collection complete")
        return all_data


# Standalone usage example
if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description="Government Collector with date window support (defaults to last 30 days)")
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD), default: 30 days ago')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD), default: today')
    parser.add_argument('--config', default='data collection/config.json', help='Path to config file')
    args = parser.parse_args()

    # Parse dates
    start_date = None
    end_date = None

    if args.start_date:
        try:
            start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid start date format: {args.start_date}. Use YYYY-MM-DD")
            raise SystemExit(1)

    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        except ValueError:
            print(f"❌ Invalid end date format: {args.end_date}. Use YYYY-MM-DD")
            raise SystemExit(1)

    # Load config
    try:
        with open(args.config, 'r') as f:
            config_data = json.load(f)
        api_keys = config_data.get('api_keys', {})
        config = {
            'api_keys': {
                'bls': api_keys.get('bls', ''),
                'census': api_keys.get('census', '')
            },
            'data_directory': config_data.get('data_directory', 'data'),
            'tickers': config_data.get('tickers', TICKERS)
        }
    except Exception as e:
        print(f"ERROR loading config: {e}")
        raise SystemExit(1)

    collector = GovernmentCollector(config, start_date=start_date, end_date=end_date)

    print("\nGovernment Collector")
    print("=" * 70)
    print(f"📅 Date range: {collector.start_date.strftime('%Y-%m-%d')} to {collector.end_date.strftime('%Y-%m-%d')}")
    print("=" * 70)

    # Run full collection
    print("\nRunning full collection...")
    all_data = collector.collect()
    print(f"✅ Collected {len(all_data)} datasets")