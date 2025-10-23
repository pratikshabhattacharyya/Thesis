"""
sentiment/sentiment_analyzer.py
Step 3: Sentiment Analysis Engine
Implements FinBERT, VADER, TextBlob, and ensemble methods
"""

import pandas as pd
import numpy as np
from datetime import datetime
import logging
from typing import Dict, List, Tuple

# Sentiment analysis libraries
try:
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    FINBERT_AVAILABLE = True
except ImportError:
    FINBERT_AVAILABLE = False
    logging.warning("transformers not installed. FinBERT will not be available.")

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    VADER_AVAILABLE = True
except ImportError:
    VADER_AVAILABLE = False
    logging.warning("vaderSentiment not installed. VADER will not be available.")

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False
    logging.warning("textblob not installed. TextBlob will not be available.")

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    def __init__(self, use_finbert=True, use_vader=True, use_textblob=True):
        """
        Initialize sentiment analyzers
        
        Args:
            use_finbert: Use FinBERT (requires transformers)
            use_vader: Use VADER (requires vaderSentiment)
            use_textblob: Use TextBlob (requires textblob)
        """
        self.models = {}
        
        # Initialize FinBERT
        if use_finbert and FINBERT_AVAILABLE:
            try:
                logger.info("Loading FinBERT model...")
                self.finbert_tokenizer = AutoTokenizer.from_pretrained(
                    "ProsusAI/finbert"
                )
                self.finbert_model = AutoModelForSequenceClassification.from_pretrained(
                    "ProsusAI/finbert"
                )
                self.models['finbert'] = True
                logger.info("FinBERT loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load FinBERT: {str(e)}")
                self.models['finbert'] = False
        else:
            self.models['finbert'] = False
        
        # Initialize VADER
        if use_vader and VADER_AVAILABLE:
            try:
                self.vader = SentimentIntensityAnalyzer()
                self.models['vader'] = True
                logger.info("VADER loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load VADER: {str(e)}")
                self.models['vader'] = False
        else:
            self.models['vader'] = False
        
        # Initialize TextBlob
        if use_textblob and TEXTBLOB_AVAILABLE:
            self.models['textblob'] = True
            logger.info("TextBlob loaded successfully")
        else:
            self.models['textblob'] = False
        
        # Ensemble weights (will be optimized)
        self.ensemble_weights = {
            'finbert': 0.5,
            'vader': 0.3,
            'textblob': 0.2
        }
    
    def analyze_finbert(self, text: str) -> Dict[str, float]:
        """
        Analyze sentiment using FinBERT
        Returns: {'positive': float, 'negative': float, 'neutral': float, 'compound': float}
        """
        if not self.models.get('finbert'):
            return None
        
        try:
            # Tokenize
            inputs = self.finbert_tokenizer(
                text, 
                return_tensors="pt", 
                truncation=True, 
                max_length=512,
                padding=True
            )
            
            # Get predictions
            with torch.no_grad():
                outputs = self.finbert_model(**inputs)
                predictions = torch.nn.functional.softmax(outputs.logits, dim=-1)
            
            # FinBERT labels: positive, negative, neutral
            scores = predictions[0].tolist()
            
            return {
                'positive': scores[0],
                'negative': scores[1],
                'neutral': scores[2],
                'compound': scores[0] - scores[1]  # Positive - Negative
            }
        except Exception as e:
            logger.error(f"FinBERT analysis failed: {str(e)}")
            return None
    
    def analyze_vader(self, text: str) -> Dict[str, float]:
        """
        Analyze sentiment using VADER
        Returns: {'positive': float, 'negative': float, 'neutral': float, 'compound': float}
        """
        if not self.models.get('vader'):
            return None
        
        try:
            scores = self.vader.polarity_scores(text)
            return {
                'positive': scores['pos'],
                'negative': scores['neg'],
                'neutral': scores['neu'],
                'compound': scores['compound']
            }
        except Exception as e:
            logger.error(f"VADER analysis failed: {str(e)}")
            return None
    
    def analyze_textblob(self, text: str) -> Dict[str, float]:
        """
        Analyze sentiment using TextBlob
        Returns: {'positive': float, 'negative': float, 'neutral': float, 'compound': float}
        """
        if not self.models.get('textblob'):
            return None
        
        try:
            blob = TextBlob(text)
            polarity = blob.sentiment.polarity  # -1 to 1
            subjectivity = blob.sentiment.subjectivity  # 0 to 1
            
            # Convert polarity to positive/negative/neutral
            if polarity > 0.1:
                positive = polarity
                negative = 0
                neutral = 1 - abs(polarity)
            elif polarity < -0.1:
                positive = 0
                negative = abs(polarity)
                neutral = 1 - abs(polarity)
            else:
                positive = 0
                negative = 0
                neutral = 1
            
            return {
                'positive': positive,
                'negative': negative,
                'neutral': neutral,
                'compound': polarity,
                'subjectivity': subjectivity
            }
        except Exception as e:
            logger.error(f"TextBlob analysis failed: {str(e)}")
            return None
    
    def analyze_text(self, text: str) -> Dict[str, any]:
        """
        Analyze text with all available models
        Returns combined results from all models
        """
        if pd.isna(text) or text == '':
            return None
        
        results = {
            'text': text[:100] + '...' if len(text) > 100 else text
        }
        
        # Run each model
        if self.models.get('finbert'):
            finbert_result = self.analyze_finbert(text)
            if finbert_result:
                results['finbert'] = finbert_result
        
        if self.models.get('vader'):
            vader_result = self.analyze_vader(text)
            if vader_result:
                results['vader'] = vader_result
        
        if self.models.get('textblob'):
            textblob_result = self.analyze_textblob(text)
            if textblob_result:
                results['textblob'] = textblob_result
        
        # Calculate ensemble score
        results['ensemble'] = self.calculate_ensemble(results)
        
        return results
    
    def calculate_ensemble(self, results: Dict) -> Dict[str, float]:
        """
        Calculate weighted ensemble of all models
        """
        ensemble = {
            'positive': 0,
            'negative': 0,
            'neutral': 0,
            'compound': 0
        }
        
        total_weight = 0
        
        for model_name, weight in self.ensemble_weights.items():
            if model_name in results and results[model_name]:
                model_scores = results[model_name]
                ensemble['positive'] += model_scores['positive'] * weight
                ensemble['negative'] += model_scores['negative'] * weight
                ensemble['neutral'] += model_scores['neutral'] * weight
                ensemble['compound'] += model_scores['compound'] * weight
                total_weight += weight
        
        # Normalize by total weight
        if total_weight > 0:
            for key in ensemble:
                ensemble[key] /= total_weight
        
        # Add sentiment label
        if ensemble['compound'] > 0.05:
            ensemble['label'] = 'bullish'
        elif ensemble['compound'] < -0.05:
            ensemble['label'] = 'bearish'
        else:
            ensemble['label'] = 'neutral'
        
        return ensemble
    
    def analyze_dataframe(self, df: pd.DataFrame, text_column: str = 'text') -> pd.DataFrame:
        """
        Analyze sentiment for entire DataFrame
        
        Args:
            df: DataFrame with text to analyze
            text_column: Name of column containing text
        
        Returns:
            DataFrame with added sentiment columns
        """
        logger.info(f"Analyzing sentiment for {len(df)} records")
        
        if text_column not in df.columns:
            logger.error(f"Column '{text_column}' not found in DataFrame")
            return df
        
        df = df.copy()
        
        # Analyze each row
        sentiments = []
        for idx, text in enumerate(df[text_column]):
            if idx % 100 == 0:
                logger.info(f"Processing record {idx}/{len(df)}")
            
            result = self.analyze_text(text)
            sentiments.append(result)
        
        # Extract ensemble scores to columns
        df['sentiment_positive'] = [
            s['ensemble']['positive'] if s and 'ensemble' in s else None 
            for s in sentiments
        ]
        df['sentiment_negative'] = [
            s['ensemble']['negative'] if s and 'ensemble' in s else None 
            for s in sentiments
        ]
        df['sentiment_neutral'] = [
            s['ensemble']['neutral'] if s and 'ensemble' in s else None 
            for s in sentiments
        ]
        df['sentiment_compound'] = [
            s['ensemble']['compound'] if s and 'ensemble' in s else None 
            for s in sentiments
        ]
        df['sentiment_label'] = [
            s['ensemble']['label'] if s and 'ensemble' in s else 'neutral' 
            for s in sentiments
        ]
        
        # Store full results
        df['sentiment_full'] = sentiments
        
        logger.info("Sentiment analysis complete")
        
        return df
    
    def aggregate_daily_sentiment(
        self, 
        df: pd.DataFrame, 
        date_column: str = 'created_at',
        ticker_column: str = 'mentioned_tickers'
    ) -> pd.DataFrame:
        """
        Aggregate sentiment by date and ticker
        
        Args:
            df: DataFrame with sentiment scores
            date_column: Column with dates
            ticker_column: Column with ticker symbols (can be list)
        
        Returns:
            DataFrame with daily aggregated sentiment by ticker
        """
        logger.info("Aggregating daily sentiment by ticker")
        
        # Ensure date column is datetime
        df[date_column] = pd.to_datetime(df[date_column])
        df['date'] = df[date_column].dt.date
        
        # Expand tickers (handle lists)
        rows = []
        for _, row in df.iterrows():
            tickers = row.get(ticker_column, [])
            if isinstance(tickers, str):
                tickers = [tickers]
            elif pd.isna(tickers):
                tickers = []
            
            for ticker in tickers:
                rows.append({
                    'date': row['date'],
                    'ticker': ticker,
                    'sentiment_compound': row.get('sentiment_compound', 0),
                    'sentiment_positive': row.get('sentiment_positive', 0),
                    'sentiment_negative': row.get('sentiment_negative', 0),
                    'confidence_score': row.get('confidence_score', 1.0),
                    'market_weight': row.get('market_weight', 1.0)
                })
        
        if not rows:
            logger.warning("No ticker mentions found for aggregation")
            return pd.DataFrame()
        
        expanded_df = pd.DataFrame(rows)
        
        # Aggregate by date and ticker
        aggregated = expanded_df.groupby(['date', 'ticker']).agg({
            'sentiment_compound': [
                ('mean', 'mean'),
                ('std', 'std'),
                ('weighted_mean', lambda x: np.average(
                    x, 
                    weights=expanded_df.loc[x.index, 'confidence_score'] * 
                            expanded_df.loc[x.index, 'market_weight']
                ))
            ],
            'sentiment_positive': 'mean',
            'sentiment_negative': 'mean',
            'confidence_score': 'mean',
            'market_weight': 'mean',
            'ticker': 'count'  # Number of mentions
        }).reset_index()
        
        # Flatten column names
        aggregated.columns = [
            'date', 'ticker', 'sentiment_mean', 'sentiment_std', 
            'sentiment_weighted', 'positive_mean', 'negative_mean',
            'confidence_mean', 'market_weight_mean', 'mention_count'
        ]
        
        # Add sentiment label
        aggregated['sentiment_label'] = aggregated['sentiment_weighted'].apply(
            lambda x: 'bullish' if x > 0.05 else ('bearish' if x < -0.05 else 'neutral')
        )
        
        # Handle low-volume days (< 3 mentions)
        aggregated['low_volume'] = aggregated['mention_count'] < 3
        
        logger.info(f"Aggregated sentiment for {len(aggregated)} ticker-date combinations")
        
        return aggregated


# Standalone usage
if __name__ == "__main__":
    import warnings
    warnings.filterwarnings('ignore')
    
    print("Initializing Sentiment Analyzer...")
    print("Note: First run will download FinBERT model (~450MB)")
    print()
    
    # Initialize analyzer
    analyzer = SentimentAnalyzer(
        use_finbert=FINBERT_AVAILABLE,
        use_vader=VADER_AVAILABLE,
        use_textblob=TEXTBLOB_AVAILABLE
    )
    
    print(f"\nAvailable models:")
    print(f"  FinBERT: {analyzer.models.get('finbert', False)}")
    print(f"  VADER: {analyzer.models.get('vader', False)}")
    print(f"  TextBlob: {analyzer.models.get('textblob', False)}")
    
    # Test examples
    test_texts = [
        "Apple earnings beat expectations with record iPhone sales!",
        "Microsoft faces headwinds as cloud growth slows significantly.",
        "Tesla announces new factory, stock remains flat.",
    ]
    
    print("\n" + "="*70)
    print("Testing Sentiment Analysis")
    print("="*70)
    
    for text in test_texts:
        print(f"\nText: {text}")
        result = analyzer.analyze_text(text)
        
        if result and 'ensemble' in result:
            ens = result['ensemble']
            print(f"  Sentiment: {ens['label'].upper()}")
            print(f"  Compound: {ens['compound']:.3f}")
            print(f"  Positive: {ens['positive']:.3f}")
            print(f"  Negative: {ens['negative']:.3f}")