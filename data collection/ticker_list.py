"""
Comprehensive ticker list for diversified portfolio analysis
Organized by sector for better coverage
UPDATED: Added new recommended 30 diverse list matching config.json
"""

# MEGA CAP TECH (>$1T)
MEGA_CAP_TECH = [
    'AAPL',   # Apple - Consumer Electronics
    'MSFT',   # Microsoft - Software/Cloud
    'GOOGL',  # Alphabet - Search/Advertising
    'AMZN',   # Amazon - E-commerce/Cloud
    'NVDA',   # NVIDIA - AI/Semiconductors
    'META',   # Meta - Social Media
]

# TECH & SOFTWARE
TECH_SOFTWARE = [
    'ORCL',   # Oracle - Enterprise Software
    'ADBE',   # Adobe - Creative Software
    'CRM',    # Salesforce - CRM
    'NOW',    # ServiceNow - Enterprise Software
    'SNOW',   # Snowflake - Data Cloud
    'PLTR',   # Palantir - Data Analytics
    'APP',    # AppLovin - Mobile advertising
]

# SEMICONDUCTORS & HARDWARE
SEMICONDUCTORS = [
    'TSM',    # TSMC - Chip Manufacturing
    'AVGO',   # Broadcom - Semiconductors
    'AMD',    # AMD - Processors
    'INTC',   # Intel - Processors
    'QCOM',   # Qualcomm - Mobile Chips
    'ASML',   # ASML - Chip Equipment
]

# AUTOMOTIVE & EV
AUTOMOTIVE = [
    'TSLA',   # Tesla - EVs
    'F',      # Ford - Traditional Auto
    'GM',     # General Motors
    'RIVN',   # Rivian - EV Startup
    'NIO',    # NIO - Chinese EV
]

# FINANCE & BANKING
FINANCIALS = [
    'JPM',    # JP Morgan - Banking
    'BAC',    # Bank of America
    'GS',     # Goldman Sachs - Investment Banking
    'MS',     # Morgan Stanley
    'WFC',    # Wells Fargo
    'V',      # Visa - Payments
    'MA',     # Mastercard - Payments
    'PYPL',   # PayPal - Digital Payments
    'SQ',     # Block (Square) - Fintech
    'AXP',    # American Express - Credit Cards
]

# HEALTHCARE & PHARMA
HEALTHCARE = [
    'UNH',    # UnitedHealth - Insurance
    'JNJ',    # Johnson & Johnson - Pharma
    'PFE',    # Pfizer - Pharma
    'ABBV',   # AbbVie - Biopharma
    'MRK',    # Merck - Pharma
    'TMO',    # Thermo Fisher - Life Sciences
    'LLY',    # Eli Lilly - Pharma/Diabetes drugs
]

# CONSUMER GOODS
CONSUMER = [
    'WMT',    # Walmart - Retail
    'COST',   # Costco - Retail
    'TGT',    # Target - Retail
    'HD',     # Home Depot - Home Improvement
    'NKE',    # Nike - Apparel
    'SBUX',   # Starbucks - Coffee/Food
    'MCD',    # McDonald's - Fast Food
    'PG',     # Procter & Gamble - Consumer Goods
    'KO',     # Coca-Cola - Beverages
    'PEP',    # PepsiCo - Beverages/Snacks
]

# ENTERTAINMENT & MEDIA
MEDIA = [
    'DIS',    # Disney - Entertainment
    'NFLX',   # Netflix - Streaming
    'ROKU',   # Roku - Streaming platform
    'SPOT',   # Spotify - Music Streaming
    'WBD',    # Warner Bros Discovery - Media
]

# ENERGY
ENERGY = [
    'XOM',    # Exxon Mobil - Oil & Gas
    'CVX',    # Chevron - Oil & Gas
    'COP',    # ConocoPhillips - Oil & Gas
    'NEE',    # NextEra Energy - Renewable Energy
]

# AEROSPACE & DEFENSE
AEROSPACE = [
    'BA',     # Boeing - Aerospace
    'LMT',    # Lockheed Martin - Defense
    'RTX',    # Raytheon - Defense
]

# INDUSTRIALS
INDUSTRIALS = [
    'CAT',    # Caterpillar - Heavy Equipment
    'GE',     # General Electric - Conglomerate
    'UPS',    # UPS - Logistics
    'FDX',    # FedEx - Logistics
]

# PROFESSIONAL SERVICES
PROFESSIONAL_SERVICES = [
    'ACN',    # Accenture - Consulting/IT Services
]

# TELECOM
TELECOM = [
    'T',      # AT&T - Telecom
    'VZ',     # Verizon - Telecom
    'TMUS',   # T-Mobile - Telecom
]

# CLOUD & CYBERSECURITY
CLOUD_SECURITY = [
    'PANW',   # Palo Alto Networks - Cybersecurity
    'CRWD',   # CrowdStrike - Cybersecurity
    'ZS',     # Zscaler - Cloud Security
    'DDOG',   # Datadog - Cloud Monitoring
]

# E-COMMERCE & DIGITAL
ECOMMERCE = [
    'SHOP',   # Shopify - E-commerce Platform
    'ETSY',   # Etsy - Handmade Marketplace
    'BABA',   # Alibaba - Chinese E-commerce
]

# REAL ESTATE & REITS
REITS = [
    'AMT',    # American Tower - Cell Towers
    'PLD',    # Prologis - Warehouses
    'SPG',    # Simon Property - Malls
]

# CRYPTO & FINTECH
CRYPTO_RELATED = [
    'COIN',   # Coinbase - Crypto Exchange
    'MSTR',   # MicroStrategy - Bitcoin Holder
    'HOOD',   # Robinhood - Trading Platform
]

# LUXURY & SPECIALTY
LUXURY = [
    'LVMUY',  # LVMH - Luxury Goods
    'TIF',    # Tiffany (owned by LVMH)
]

# ============================================
# RECOMMENDED CONFIGURATIONS
# ============================================

# FOR FREE API TIER (Alpha Vantage 500 calls/day, NewsAPI 1000/month)
# Choose 15-20 tickers max
RECOMMENDED_15_DIVERSE = [
    # Tech (5)
    'AAPL', 'MSFT', 'GOOGL', 'NVDA', 'META',
    # Finance (3)
    'JPM', 'V', 'MA',
    # Healthcare (2)
    'UNH', 'JNJ',
    # Consumer (3)
    'WMT', 'COST', 'NKE',
    # Other (2)
    'TSLA', 'DIS',
]

# FOR BROADER ANALYSIS (30 tickers) - MATCHES CONFIG.JSON
# Optimized for growth stocks with strong near-term projections
RECOMMENDED_30_DIVERSE = [
    # Technology & AI (8 stocks)
    'NVDA',   # AI chip leader
    'APP',    # AppLovin - High growth mobile ads
    'NOW',    # ServiceNow - SaaS leader
    'MSFT',   # Microsoft - Azure & AI
    'AMZN',   # Amazon - AWS & E-commerce
    'META',   # Meta - Social media
    'GOOGL',  # Alphabet - Search & AI
    'CRM',    # Salesforce - CRM leader
    
    # Financial Services (6 stocks)
    'GS',     # Goldman Sachs - Investment banking recovery
    'MS',     # Morgan Stanley - Investment banking
    'AXP',    # American Express - Premium credit
    'JPM',    # JPMorgan Chase - Banking leader
    'V',      # Visa - Payment networks
    'PYPL',   # PayPal - Digital payments
    
    # Healthcare & Pharma (4 stocks)
    'LLY',    # Eli Lilly - Diabetes/weight loss drugs
    'UNH',    # UnitedHealth - Healthcare services
    'JNJ',    # Johnson & Johnson - Diversified pharma
    'PFE',    # Pfizer - Pharmaceutical pipeline
    
    # Consumer & Retail (5 stocks)
    'COST',   # Costco - Strong membership model
    'WMT',    # Walmart - Retail leader
    'NKE',    # Nike - Brand strength
    'SBUX',   # Starbucks - Coffee chain
    'MCD',    # McDonald's - Fast food stability
    
    # Entertainment (3 stocks)
    'NFLX',   # Netflix - Streaming leader
    'DIS',    # Disney - Theme parks & streaming
    'ROKU',   # Roku - Streaming platform
    
    # Industrial (2 stocks)
    'BA',     # Boeing - Aerospace recovery
    'CAT',    # Caterpillar - Infrastructure
    
    # Automotive (1 stock)
    'TSLA',   # Tesla - EV leader
    
    # Professional Services (1 stock)
    'ACN',    # Accenture - IT consulting
]

# FOR COMPREHENSIVE ANALYSIS (50 tickers)
# Good for thesis - shows sector diversification
RECOMMENDED_50_DIVERSE = (
    MEGA_CAP_TECH +  # 6
    ['ORCL', 'CRM', 'ADBE', 'NOW', 'APP'] +  # Software +5 = 11
    ['AMD', 'INTC', 'QCOM', 'AVGO'] +  # Semiconductors +4 = 15
    ['TSLA', 'F', 'GM'] +  # Auto +3 = 18
    ['JPM', 'BAC', 'GS', 'MS', 'V', 'MA', 'PYPL', 'AXP'] +  # Finance +8 = 26
    ['UNH', 'JNJ', 'PFE', 'LLY', 'ABBV'] +  # Healthcare +5 = 31
    ['WMT', 'COST', 'HD', 'NKE', 'SBUX', 'MCD'] +  # Consumer +6 = 37
    ['DIS', 'NFLX', 'ROKU'] +  # Media +3 = 40
    ['XOM', 'CVX', 'NEE'] +  # Energy +3 = 43
    ['BA', 'LMT'] +  # Aerospace +2 = 45
    ['CAT', 'UPS', 'ACN'] +  # Industrial/Services +3 = 48
    ['PANW', 'CRWD']  # Security +2 = 50
)

# ============================================
# SECTOR ANALYSIS HELPERS
# ============================================

SECTOR_MAPPING = {
    'Technology': ['NVDA', 'APP', 'NOW', 'MSFT', 'AMZN', 'META', 'GOOGL', 'CRM', 'ORCL', 'ADBE'],
    'Finance': ['GS', 'MS', 'AXP', 'JPM', 'V', 'PYPL', 'BAC', 'MA', 'SQ'],
    'Healthcare': ['LLY', 'UNH', 'JNJ', 'PFE', 'ABBV', 'MRK', 'TMO'],
    'Consumer': ['COST', 'WMT', 'NKE', 'SBUX', 'MCD', 'HD', 'TGT', 'PG'],
    'Entertainment': ['NFLX', 'DIS', 'ROKU', 'SPOT'],
    'Industrial': ['BA', 'CAT', 'GE', 'UPS', 'FDX'],
    'Automotive': ['TSLA', 'F', 'GM', 'RIVN'],
    'Energy': ['XOM', 'CVX', 'COP', 'NEE'],
    'Professional Services': ['ACN'],
}

def get_sector_for_ticker(ticker):
    """Get sector for a given ticker symbol"""
    for sector, tickers in SECTOR_MAPPING.items():
        if ticker in tickers:
            return sector
    return 'Other'

def get_sector_distribution(ticker_list):
    """Get distribution of sectors in a ticker list"""
    distribution = {}
    for ticker in ticker_list:
        sector = get_sector_for_ticker(ticker)
        distribution[sector] = distribution.get(sector, 0) + 1
    return distribution

# ============================================
# COMPLETE LIST - ALL TICKERS
# ============================================
ALL_TICKERS = list(set(
    MEGA_CAP_TECH + TECH_SOFTWARE + SEMICONDUCTORS + AUTOMOTIVE +
    FINANCIALS + HEALTHCARE + CONSUMER + MEDIA + ENERGY +
    AEROSPACE + INDUSTRIALS + TELECOM + CLOUD_SECURITY +
    ECOMMERCE + REITS + CRYPTO_RELATED + PROFESSIONAL_SERVICES
))

# ============================================
# VALIDATION & STATISTICS
# ============================================
if __name__ == "__main__":
    print("=" * 70)
    print("TICKER LIST STATISTICS")
    print("=" * 70)
    
    print(f"\n📊 Total unique tickers available: {len(ALL_TICKERS)}")
    
    print(f"\n📋 Recommended Lists:")
    print(f"  - RECOMMENDED_15_DIVERSE: {len(RECOMMENDED_15_DIVERSE)} tickers")
    print(f"  - RECOMMENDED_30_DIVERSE: {len(RECOMMENDED_30_DIVERSE)} tickers")
    print(f"  - RECOMMENDED_50_DIVERSE: {len(RECOMMENDED_50_DIVERSE)} tickers")
    
    print(f"\n🎯 RECOMMENDED_30_DIVERSE Sector Distribution:")
    distribution = get_sector_distribution(RECOMMENDED_30_DIVERSE)
    for sector, count in sorted(distribution.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / len(RECOMMENDED_30_DIVERSE)) * 100
        print(f"  {sector:25s}: {count:2d} ({percentage:5.1f}%)")
    
    print(f"\n✅ List validation:")
    print(f"  - No duplicates in RECOMMENDED_30_DIVERSE: {len(RECOMMENDED_30_DIVERSE) == len(set(RECOMMENDED_30_DIVERSE))}")
    print(f"  - All tickers are uppercase: {all(t.isupper() for t in RECOMMENDED_30_DIVERSE)}")
    print(f"  - All tickers 1-5 chars: {all(1 <= len(t) <= 5 for t in RECOMMENDED_30_DIVERSE)}")
    
    print("\n" + "=" * 70)
    print("RECOMMENDED_30_DIVERSE Tickers (for config.json):")
    print("=" * 70)
    print(RECOMMENDED_30_DIVERSE)