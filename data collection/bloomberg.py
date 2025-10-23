"""
bloomberg_auto_export.py
Automate Bloomberg web app data exports using Selenium
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time
import os
from datetime import datetime

class BloombergAutoExporter:
    def __init__(self, username=None, password=None):
        """
        Initialize Selenium browser for Bloomberg web automation
        
        Install requirements:
        pip install selenium webdriver-manager
        """
        self.username = username
        self.password = password
        self.export_dir = "data/bloomberg/raw"
        os.makedirs(self.export_dir, exist_ok=True)
        
        # Chrome options
        chrome_options = Options()
        chrome_options.add_argument("--start-maximized")
        
        # Set download directory
        prefs = {
            "download.default_directory": os.path.abspath(self.export_dir),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        # Initialize driver
        self.driver = webdriver.Chrome(options=chrome_options)
        self.wait = WebDriverWait(self.driver, 20)
    
    def login(self):
        """
        Login to Bloomberg
        You'll need to customize this based on Bloomberg's login flow
        """
        print("Opening Bloomberg...")
        self.driver.get("https://bloomberg.com")  # Adjust URL
        
        # Wait for login page
        time.sleep(3)
        
        if self.username and self.password:
            print("Logging in...")
            # Find and fill username
            username_field = self.wait.until(
                EC.presence_of_element_located((By.ID, "PRATIKSHA212"))  # Adjust selector
            )
            username_field.send_keys(self.username)
            
            # Find and fill password
            password_field = self.driver.find_element(By.ID, "761sANBORNsT.")  # Adjust selector
            password_field.send_keys(self.password)
            password_field.send_keys(Keys.RETURN)
            
            print("Waiting for login to complete...")
            time.sleep(5)
        else:
            print("Please log in manually...")
            input("Press Enter after you've logged in...")
    
    def export_news(self, ticker):
        """
        Navigate to news and export for a ticker
        """
        print(f"\nExporting news for {ticker}...")
        
        try:
            # Search for ticker
            search_box = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='search']"))
            )
            search_box.clear()
            search_box.send_keys(f"{ticker} Equity")
            search_box.send_keys(Keys.RETURN)
            time.sleep(2)
            
            # Click on News section
            news_button = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'News')]"))
            )
            news_button.click()
            time.sleep(2)
            
            # Look for Export button
            export_button = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Export')]"))
            )
            export_button.click()
            time.sleep(1)
            
            # Click Excel export option
            excel_option = self.driver.find_element(By.XPATH, "//span[contains(text(), 'Excel')]")
            excel_option.click()
            
            print(f"✓ Export initiated for {ticker}")
            time.sleep(5)  # Wait for download
            
            # Rename downloaded file
            self._rename_latest_download(ticker)
            
            return True
            
        except Exception as e:
            print(f"✗ Error exporting {ticker}: {e}")
            return False
    
    def _rename_latest_download(self, ticker):
        """Rename the latest download to our standard format"""
        downloads = os.listdir(self.export_dir)
        if downloads:
            latest = max([os.path.join(self.export_dir, f) for f in downloads], 
                        key=os.path.getctime)
            
            # Rename to standard format
            date_str = datetime.now().strftime('%Y%m%d')
            new_name = f"{self.export_dir}/news_{ticker}_{date_str}.xlsx"
            
            if os.path.exists(latest):
                os.rename(latest, new_name)
                print(f"✓ Saved as: {new_name}")
    
    def export_all_tickers(self, tickers):
        """Export news for all tickers"""
        print("="*70)
        print("BLOOMBERG AUTO EXPORT")
        print("="*70)
        
        successful = []
        failed = []
        
        for ticker in tickers:
            if self.export_news(ticker):
                successful.append(ticker)
            else:
                failed.append(ticker)
            
            time.sleep(2)  # Be respectful with rate limiting
        
        # Summary
        print("\n" + "="*70)
        print("EXPORT SUMMARY")
        print("="*70)
        print(f"✓ Successful: {len(successful)}")
        print(f"✗ Failed: {len(failed)}")
        if failed:
            print(f"Failed tickers: {', '.join(failed)}")
        print("="*70)
    
    def close(self):
        """Close browser"""
        self.driver.quit()


def main():
    """Run automated export"""
    tickers = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'NVDA', 'META', 'NFLX']
    
    # Initialize exporter
    exporter = BloombergAutoExporter()
    
    try:
        # Login (manually for now)
        exporter.login()
        
        # Export all tickers
        exporter.export_all_tickers(tickers)
        
    finally:
        exporter.close()


if __name__ == "__main__":
    main()