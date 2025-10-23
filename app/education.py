"""
Educational Content and Quiz System
"""

# Educational modules content
EDUCATIONAL_MODULES = {
    "Module 1: Stock Market Basics": {
        "lessons": [
            {
                "title": "What is a Stock?",
                "content": """
                ### 📊 Understanding Stocks
                
                A **stock** (also called a share or equity) represents partial ownership in a company. 
                When you buy a stock, you're buying a piece of that business.
                
                **Real-World Example:**
                If Apple has 16 billion shares and you own 100 shares, you own 0.00000000625% of Apple.
                
                **Why Do Companies Sell Stocks?**
                - 💰 Raise money for growth
                - 🏗️ Fund new projects
                - 💼 Pay off debts
                - 📈 Expand operations
                
                **How Do You Make Money?**
                
                **1. Capital Gains (Price Appreciation)**
                - Buy at $100, sell at $150 = $50 profit per share
                
                **2. Dividends (Quarterly Payments)**
                - Some companies pay shareholders quarterly
                - Example: $0.50 per share every 3 months
                
                **3. Stock Splits**
                - Company splits shares (1 → 2, value halves per share)
                - You own more shares, same total value
                
                **Types of Stocks:**
                
                **Common Stock** 🗳️
                - Voting rights at shareholder meetings
                - Dividends not guaranteed
                - Most stocks are common
                
                **Preferred Stock** ⭐
                - Fixed dividends
                - No voting rights
                - Priority if company liquidates
                
                **Blue Chip Stocks** 💎
                - Large, established companies
                - Example: Coca-Cola, Microsoft
                - Generally safer, lower returns
                
                **Growth Stocks** 🚀
                - High growth potential
                - Usually no dividends
                - Higher risk, higher reward
                
                **Value Stocks** 💰
                - Trading below "true" value
                - Good fundamentals, low price
                - Slower growth, lower risk
                """
            },
            {
                "title": "How Stock Markets Work",
                "content": """
                ### 🏛️ Stock Market Mechanics
                
                **Stock Exchanges: Where Trading Happens**
                
                **NYSE (New York Stock Exchange)** 🏛️
                - Founded: 1792
                - Location: Wall Street, NYC
                - Largest exchange by market cap
                - Physical trading floor + electronic
                
                **NASDAQ** 💻
                - Founded: 1971
                - Fully electronic exchange
                - Tech-heavy (Apple, Microsoft, Amazon)
                - Known for growth stocks
                
                **Trading Hours:**
                
                **Regular Session** ⏰
                - 9:30 AM - 4:00 PM ET
                - Monday - Friday
                - Highest volume, best prices
                
                **Pre-Market** 🌅
                - 4:00 AM - 9:30 AM ET
                - Lower volume, can be volatile
                
                **After-Hours** 🌙
                - 4:00 PM - 8:00 PM ET
                - Earnings reports often released
                """
            },
            {
                "title": "Reading Stock Quotes",
                "content": """
                ### 📈 Understanding Stock Quotes
                
                **Ticker Symbol** 🏷️
                - Unique code for each stock
                - AAPL = Apple
                - MSFT = Microsoft
                
                **Current Price** 💵
                - Last trade price
                - Updates in real-time
                
                **Market Cap** 💎
                - Total company value
                - Price × Total Shares Outstanding
                
                **P/E Ratio** 🧮
                - Price-to-Earnings ratio
                - Stock Price ÷ Earnings Per Share
                """
            }
        ]
    },
    
    "Module 2: Order Types & Trading": {
        "lessons": [
            {
                "title": "Market Orders",
                "content": """
                ### 🚀 Market Orders
                
                A **market order** buys or sells immediately at the current best available price.
                
                **Advantages:** ✅
                - Speed: Executes immediately
                - Certainty: Almost always fills
                - Simplicity: Easy for beginners
                
                **Disadvantages:** ❌
                - Price Uncertainty
                - Slippage in fast markets
                """
            },
            {
                "title": "Limit Orders",
                "content": """
                ### 🎯 Limit Orders
                
                A **limit order** sets the maximum price you'll pay (buy) or minimum you'll accept (sell).
                
                **Advantages:** ✅
                - Price Control
                - No Surprises
                
                **Disadvantages:** ❌
                - May Not Fill
                - Missed Opportunities
                """
            },
            {
                "title": "Stop-Loss Orders",
                "content": """
                ### 🛑 Stop-Loss Orders
                
                A **stop-loss** automatically sells your stock if it drops to a certain price.
                
                **How It Works:**
                1. You buy AAPL at $180
                2. Set stop-loss at $162 (10% below)
                3. If price drops to $162, automatically sells
                4. Limits your loss to $18 per share
                """
            }
        ]
    },
    
    "Module 3: Risk Management": {
        "lessons": [
            {
                "title": "Position Sizing Strategy",
                "content": """
                ### 📊 Position Sizing
                
                **The Golden Rule:** Never risk more than you can afford to lose.
                
                **Position Sizing Rules:**
                1. Never exceed 5% in single stock 🚫
                2. Keep 20-30% cash minimum 💰
                3. Smaller positions for volatile stocks 📊
                4. Diversify across sectors 🌐
                """
            },
            {
                "title": "Diversification",
                "content": """
                ### 🌐 Don't Put All Eggs in One Basket
                
                **Diversification** = Spreading investments across different assets to reduce risk.
                
                **Diversification Formula:**
                - Minimum stocks = 5
                - Sweet spot = 10-20
                - Maximum = 30
                - Per sector = Max 30%
                - Per stock = Max 5%
                - Cash reserve = 20-30%
                """
            }
        ]
    },
    
    "Module 4: Technical & Fundamental Analysis": {
        "lessons": [
            {
                "title": "Reading Stock Charts",
                "content": """
                ### 📈 Technical Analysis Basics
                
                **Technical Analysis**: Study of past price movements to predict future prices.
                
                **Key Chart Patterns:**
                - Support Level 🛡️: Price floor
                - Resistance Level 🚧: Price ceiling
                - Breakout 🚀: Price breaks resistance
                - Moving Averages 〰️: Trend indicators
                """
            },
            {
                "title": "Fundamental Analysis",
                "content": """
                ### 💼 Company Fundamentals
                
                **Key Financial Metrics:**
                
                **EPS** = Net Income ÷ Shares Outstanding
                **P/E** = Stock Price ÷ EPS
                **ROE** = Net Income ÷ Shareholder Equity
                
                Higher EPS = More profitable
                15%+ ROE = Good company
                """
            }
        ]
    }
}

# Quiz questions
QUIZ_QUESTIONS = [
    {
        "question": "What does buying a stock represent?",
        "options": [
            "Lending money to a company",
            "Partial ownership in a company",
            "A guaranteed return on investment",
            "A loan that must be repaid"
        ],
        "correct": 1,
        "explanation": "Buying a stock means you own a small piece of the company. You're a shareholder with ownership rights."
    },
    {
        "question": "What is the recommended maximum position size per stock for beginners?",
        "options": [
            "50% of portfolio",
            "25% of portfolio",
            "10% of portfolio",
            "5% or less of portfolio"
        ],
        "correct": 3,
        "explanation": "Never invest more than 5% of your portfolio in a single stock. This limits your risk and ensures diversification."
    },
    {
        "question": "What is a stop-loss order?",
        "options": [
            "An order to buy more shares",
            "An order that automatically sells if price drops to a certain level",
            "An order to hold the stock forever",
            "An order to buy at the highest price"
        ],
        "correct": 1,
        "explanation": "A stop-loss automatically sells your stock if it drops to a certain price, protecting you from major losses."
    },
    {
        "question": "What does P/E ratio measure?",
        "options": [
            "Profit and expenses",
            "Price compared to earnings per share",
            "Portfolio efficiency",
            "Percentage of employees"
        ],
        "correct": 1,
        "explanation": "P/E ratio = Stock Price ÷ Earnings Per Share. It shows how much you're paying for each dollar of earnings."
    },
    {
        "question": "What is diversification?",
        "options": [
            "Buying only tech stocks",
            "Investing all money at once",
            "Spreading investments across different assets to reduce risk",
            "Trading frequently"
        ],
        "correct": 2,
        "explanation": "Diversification means spreading your investments across different stocks and sectors to reduce overall risk."
    },
    {
        "question": "When should you use a market order?",
        "options": [
            "Always, for every trade",
            "During regular market hours for liquid stocks when speed matters",
            "Only after hours",
            "For highly volatile stocks"
        ],
        "correct": 1,
        "explanation": "Market orders are best during regular hours for liquid stocks when you prioritize speed over exact price."
    },
    {
        "question": "What is a good stop-loss percentage for moderate risk tolerance?",
        "options": [
            "1-2%",
            "5-8%",
            "10-15%",
            "30-40%"
        ],
        "correct": 2,
        "explanation": "Moderate traders typically use 10-15% stop-losses, balancing protection with room for normal price fluctuations."
    },
    {
        "question": "What does high trading volume indicate?",
        "options": [
            "The stock is about to crash",
            "Strong interest and conviction in the price movement",
            "The stock is worthless",
            "Nothing important"
        ],
        "correct": 1,
        "explanation": "High volume shows strong interest from traders and typically confirms the strength of a price movement."
    },
    {
        "question": "What is the minimum number of stocks recommended for proper diversification?",
        "options": [
            "1 stock",
            "2-3 stocks",
            "5-10 stocks",
            "50+ stocks"
        ],
        "correct": 2,
        "explanation": "You should own at least 5-10 stocks across different sectors for proper diversification and risk management."
    },
    {
        "question": "What does this app's sentiment analysis do?",
        "options": [
            "Predicts lottery numbers",
            "Uses AI to analyze news and social media to generate trading signals",
            "Guarantees profits",
            "Trades automatically without your permission"
        ],
        "correct": 1,
        "explanation": "This app analyzes news and social media sentiment using AI to generate data-driven trading signals to help inform your decisions."
    },
    {
        "question": "What happens when a stock 'breaks resistance'?",
        "options": [
            "The company goes bankrupt",
            "Price breaks through a previous high, often leading to further gains",
            "Trading stops",
            "The stock splits"
        ],
        "correct": 1,
        "explanation": "Breaking resistance means the price pushed through a previous ceiling, often signaling bullish momentum."
    },
    {
        "question": "What is a trailing stop-loss?",
        "options": [
            "A stop that never changes",
            "A stop that moves up as price rises but never down",
            "A stop that moves down with price",
            "A stop that expires daily"
        ],
        "correct": 1,
        "explanation": "A trailing stop moves up with the stock price to lock in profits, but never moves down, protecting your gains."
    },
    {
        "question": "What does EPS stand for?",
        "options": [
            "Every Profitable Stock",
            "Earnings Per Share",
            "Electronic Payment System",
            "Expected Price Soon"
        ],
        "correct": 1,
        "explanation": "EPS = Earnings Per Share. It shows how much profit the company makes per share of stock."
    },
    {
        "question": "Why is keeping a cash reserve important?",
        "options": [
            "Banks pay high interest",
            "Provides liquidity and opportunity to buy during market dips",
            "Cash always beats stocks",
            "It's not important"
        ],
        "correct": 1,
        "explanation": "Cash reserves provide flexibility to buy during market dips and ensure you're not fully exposed to market volatility."
    },
    {
        "question": "What is the 'bid-ask spread'?",
        "options": [
            "The company's profit margin",
            "The difference between what buyers will pay and sellers will accept",
            "The stock's daily range",
            "The broker's fee"
        ],
        "correct": 1,
        "explanation": "The bid-ask spread is the difference between the highest price a buyer will pay (bid) and lowest price a seller will accept (ask)."
    },
    {
        "question": "If you lose 50% of your portfolio, what % gain do you need to break even?",
        "options": [
            "50%",
            "75%",
            "100%",
            "150%"
        ],
        "correct": 2,
        "explanation": "If you lose 50% ($10k → $5k), you need a 100% gain ($5k → $10k) to break even. This shows why protecting capital is crucial!"
    },
    {
        "question": "What does a 'Golden Cross' indicate?",
        "options": [
            "The company found gold",
            "50-day moving average crosses above 200-day MA (bullish signal)",
            "Two stocks merge",
            "A stock splits"
        ],
        "correct": 1,
        "explanation": "A Golden Cross (50-day MA crossing above 200-day MA) is a strong bullish signal suggesting upward momentum."
    },
    {
        "question": "What is the main advantage of a limit order over a market order?",
        "options": [
            "Executes faster",
            "You control the exact price you'll pay",
            "Always fills",
            "Lower commissions"
        ],
        "correct": 1,
        "explanation": "Limit orders let you set the maximum price you'll pay (or minimum you'll accept), giving you price control."
    },
    {
        "question": "What should you do before making your first trade?",
        "options": [
            "Invest all your money immediately",
            "Research the company and set a stop-loss",
            "Follow random tips from social media",
            "Invest rent money"
        ],
        "correct": 1,
        "explanation": "Always research before trading and set stop-losses to protect yourself. Never invest money you can't afford to lose."
    },
    {
        "question": "What does ROE (Return on Equity) measure?",
        "options": [
            "How much money you made",
            "How efficiently a company uses shareholder equity to generate profit",
            "The CEO's salary",
            "Stock volatility"
        ],
        "correct": 1,
        "explanation": "ROE shows how effectively a company uses shareholder investments to generate profits. Higher ROE is generally better."
    }
]