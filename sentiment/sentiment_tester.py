"""
sentiment/sentiment_tester.py
Testing framework for sentiment analysis models
"""

import pandas as pd
import numpy as np
import time
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
import logging

logger = logging.getLogger(__name__)


class SentimentTester:
    def __init__(self, analyzer):
        """
        Initialize tester with a SentimentAnalyzer instance
        
        Args:
            analyzer: SentimentAnalyzer instance
        """
        self.analyzer = analyzer
        self.test_results = {}
    
    def create_test_dataset(self):
        """
        Create manually labeled test dataset
        Financial news examples with known sentiment
        """
        test_data = [
            # Bullish examples
            ("Apple reports record quarterly earnings, beating analyst expectations", "bullish"),
            ("Microsoft cloud revenue surges 40% as Azure gains market share", "bullish"),
            ("Tesla deliveries exceed forecasts, stock jumps 5%", "bullish"),
            ("Amazon announces strong holiday sales, raises guidance", "bullish"),
            ("NVIDIA's AI chip demand continues to soar, orders backlogged", "bullish"),
            
            # Bearish examples
            ("Facebook faces major revenue decline as advertisers pull back", "bearish"),
            ("Tesla recalls thousands of vehicles due to safety concerns", "bearish"),
            ("Microsoft warns of slowing enterprise spending in coming quarters", "bearish"),
            ("Apple iPhone sales disappoint, missing Wall Street estimates", "bearish"),
            ("Amazon to lay off 10,000 employees amid cost-cutting measures", "bearish"),
            
            # Neutral examples
            ("Apple announces quarterly dividend payment on schedule", "neutral"),
            ("Microsoft holds annual developer conference next month", "neutral"),
            ("Tesla updates vehicle software with minor improvements", "neutral"),
            ("Amazon maintains current pricing structure for Prime membership", "neutral"),
            ("Google schedules routine earnings call for next week", "neutral"),
            
            # Mixed/Complex examples
            ("Apple beats earnings but warns of supply chain headwinds", "neutral"),
            ("Tesla delivers strong results despite ongoing production challenges", "bullish"),
            ("Microsoft revenue grows but profit margins compress", "neutral"),
            ("Amazon sales increase yet operating costs rise faster", "bearish"),
            ("NVIDIA announces new chip but delays release date", "neutral"),
        ]
        
        return pd.DataFrame(test_data, columns=['text', 'true_label'])
    
    def evaluate_model(self, model_name: str, test_df: pd.DataFrame) -> dict:
        """
        Evaluate a specific model on test dataset
        
        Args:
            model_name: 'finbert', 'vader', 'textblob', or 'ensemble'
            test_df: Test DataFrame with 'text' and 'true_label' columns
        
        Returns:
            Dictionary with performance metrics
        """
        logger.info(f"Evaluating {model_name} model...")
        
        predictions = []
        processing_times = []
        
        for text in test_df['text']:
            start_time = time.time()
            
            result = self.analyzer.analyze_text(text)
            
            processing_time = time.time() - start_time
            processing_times.append(processing_time)
            
            if result and model_name in result:
                compound = result[model_name]['compound']
                if compound > 0.05:
                    pred = 'bullish'
                elif compound < -0.05:
                    pred = 'bearish'
                else:
                    pred = 'neutral'
            else:
                pred = 'neutral'
            
            predictions.append(pred)
        
        test_df['predicted_label'] = predictions
        
        # Calculate metrics
        accuracy = accuracy_score(test_df['true_label'], test_df['predicted_label'])
        precision, recall, f1, _ = precision_recall_fscore_support(
            test_df['true_label'], 
            test_df['predicted_label'], 
            average='weighted',
            zero_division=0
        )
        
        # Confusion matrix
        cm = confusion_matrix(
            test_df['true_label'], 
            test_df['predicted_label'],
            labels=['bullish', 'neutral', 'bearish']
        )
        
        results = {
            'model': model_name,
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1_score': f1,
            'avg_processing_time': np.mean(processing_times),
            'total_processing_time': np.sum(processing_times),
            'confusion_matrix': cm,
            'predictions': test_df[['text', 'true_label', 'predicted_label']].to_dict('records')
        }
        
        return results
    
    def compare_all_models(self, test_df: pd.DataFrame = None) -> pd.DataFrame:
        """
        Compare all available models
        
        Args:
            test_df: Optional test DataFrame (will create default if None)
        
        Returns:
            DataFrame comparing all models
        """
        if test_df is None:
            test_df = self.create_test_dataset()
        
        print("\n" + "="*70)
        print("SENTIMENT ANALYSIS MODEL COMPARISON")
        print("="*70)
        print(f"\nTest dataset: {len(test_df)} samples")
        print(f"  Bullish: {sum(test_df['true_label'] == 'bullish')}")
        print(f"  Neutral: {sum(test_df['true_label'] == 'neutral')}")
        print(f"  Bearish: {sum(test_df['true_label'] == 'bearish')}")
        
        models_to_test = []
        if self.analyzer.models.get('finbert'):
            models_to_test.append('finbert')
        if self.analyzer.models.get('vader'):
            models_to_test.append('vader')
        if self.analyzer.models.get('textblob'):
            models_to_test.append('textblob')
        models_to_test.append('ensemble')
        
        comparison_results = []
        
        for model_name in models_to_test:
            results = self.evaluate_model(model_name, test_df.copy())
            self.test_results[model_name] = results
            
            comparison_results.append({
                'Model': model_name.upper(),
                'Accuracy': f"{results['accuracy']:.3f}",
                'Precision': f"{results['precision']:.3f}",
                'Recall': f"{results['recall']:.3f}",
                'F1-Score': f"{results['f1_score']:.3f}",
                'Avg Time (s)': f"{results['avg_processing_time']:.4f}",
                'Total Time (s)': f"{results['total_processing_time']:.2f}"
            })
        
        comparison_df = pd.DataFrame(comparison_results)
        
        print("\n" + "="*70)
        print("MODEL PERFORMANCE COMPARISON")
        print("="*70)
        print(comparison_df.to_string(index=False))
        
        # Find best model
        best_accuracy = max(results['Accuracy'] for results in comparison_results)
        best_model = [r['Model'] for r in comparison_results if r['Accuracy'] == best_accuracy][0]
        
        print(f"\n🏆 Best Model: {best_model} (Accuracy: {best_accuracy})")
        
        return comparison_df
    
    def test_text_types(self):
        """
        Test robustness on different text types
        """
        print("\n" + "="*70)
        print("TESTING ROBUSTNESS ON DIFFERENT TEXT TYPES")
        print("="*70)
        
        text_types = {
            'Formal News': [
                "The Federal Reserve announced a 25 basis point interest rate increase.",
                "Microsoft Corporation reported fiscal Q4 earnings per share of $2.95."
            ],
            'Social Media': [
                "$AAPL to the moon! 🚀🚀🚀 Best earnings ever!",
                "Thoughts on $TSLA? Kinda worried about the delivery numbers..."
            ],
            'Technical': [
                "The stock broke through resistance at $150 with high volume.",
                "RSI indicates oversold conditions, potential bounce expected."
            ],
            'Casual': [
                "I think Apple is doing pretty well this quarter.",
                "Not sure about Tesla, seems risky to me."
            ]
        }
        
        for text_type, examples in text_types.items():
            print(f"\n{text_type}:")
            for text in examples:
                result = self.analyzer.analyze_text(text)
                if result and 'ensemble' in result:
                    sentiment = result['ensemble']['label']
                    compound = result['ensemble']['compound']
                    print(f"  Text: {text[:60]}...")
                    print(f"  Sentiment: {sentiment.upper()} (score: {compound:.3f})")
    
    def optimize_ensemble_weights(self, test_df: pd.DataFrame = None):
        """
        Find optimal ensemble weights using grid search
        """
        if test_df is None:
            test_df = self.create_test_dataset()
        
        print("\n" + "="*70)
        print("OPTIMIZING ENSEMBLE WEIGHTS")
        print("="*70)
        
        # Only optimize if we have multiple models
        available_models = sum([
            self.analyzer.models.get('finbert', False),
            self.analyzer.models.get('vader', False),
            self.analyzer.models.get('textblob', False)
        ])
        
        if available_models < 2:
            print("Need at least 2 models for ensemble optimization")
            return
        
        best_accuracy = 0
        best_weights = None
        
        # Grid search over weight combinations
        weight_options = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
        
        for w_finbert in weight_options:
            for w_vader in weight_options:
                for w_textblob in weight_options:
                    if w_finbert + w_vader + w_textblob == 0:
                        continue
                    
                    # Set weights
                    self.analyzer.ensemble_weights = {
                        'finbert': w_finbert,
                        'vader': w_vader,
                        'textblob': w_textblob
                    }
                    
                    # Evaluate
                    results = self.evaluate_model('ensemble', test_df.copy())
                    
                    if results['accuracy'] > best_accuracy:
                        best_accuracy = results['accuracy']
                        best_weights = {
                            'finbert': w_finbert,
                            'vader': w_vader,
                            'textblob': w_textblob
                        }
        
        print(f"\nBest Accuracy: {best_accuracy:.3f}")
        print(f"Optimal Weights:")
        for model, weight in best_weights.items():
            print(f"  {model}: {weight:.1f}")
        
        # Set optimal weights
        self.analyzer.ensemble_weights = best_weights
        
        return best_weights


# Standalone usage
if __name__ == "__main__":
    from sentiment_analyzer import SentimentAnalyzer
    
    print("Initializing Sentiment Analyzer and Tester...")
    
    analyzer = SentimentAnalyzer()
    tester = SentimentTester(analyzer)
    
    # Run comparison
    comparison_df = tester.compare_all_models()
    
    # Test different text types
    tester.test_text_types()
    
    # Optimize ensemble (if multiple models available)
    tester.optimize_ensemble_weights()