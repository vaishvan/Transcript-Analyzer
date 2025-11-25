import language_tool_python
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from typing import Dict, List
import re


class LanguageAnalyzer:
    """Advanced language analysis for transcripts."""
    
    def __init__(self):
        """Initialize language tools."""
        self.grammar_tool = language_tool_python.LanguageTool('en-US')
        self.sentiment_analyzer = SentimentIntensityAnalyzer()
        
        # Common filler words
        self.filler_words = [
            'um', 'uh', 'like', 'you know', 'i mean', 'sort of', 'kind of',
            'basically', 'actually', 'literally', 'right', 'okay', 'so',
            'well', 'anyway', 'just', 'maybe', 'probably', 'somewhat',
            'hmm', 'ah', 'er', 'uhm', 'umm'
        ]
    
    def analyze_grammar(self, text: str) -> Dict:
        """Analyze grammar and return error rate per 100 words."""
        matches = self.grammar_tool.check(text)
        word_count = len(text.split())
        
        # Calculate errors per 100 words
        errors_per_100 = (len(matches) / word_count * 100) if word_count > 0 else 0
        
        return {
            'total_errors': len(matches),
            'errors_per_100_words': round(errors_per_100, 2),
            'word_count': word_count,
            'error_details': [
                {
                    'message': match.message,
                    'context': match.context,
                    'offset': match.offset
                } for match in matches[:5]  # First 5 errors
            ]
        }
    
    def calculate_ttr(self, text: str) -> Dict:
        """Calculate Type-Token Ratio (vocabulary richness)."""
        words = text.lower().split()
        total_words = len(words)
        distinct_words = len(set(words))
        
        ttr = (distinct_words / total_words) if total_words > 0 else 0
        
        return {
            'ttr': round(ttr, 4),
            'total_words': total_words,
            'distinct_words': distinct_words,
            'vocabulary_richness_percentage': round(ttr * 100, 2)
        }
    
    def calculate_filler_rate(self, text: str) -> Dict:
        """Calculate filler word rate."""
        text_lower = text.lower()
        words = text.split()
        total_words = len(words)
        
        # Count filler words
        filler_count = 0
        fillers_found = []
        
        for filler in self.filler_words:
            # Use word boundaries for accurate matching
            pattern = r'\b' + re.escape(filler) + r'\b'
            matches = re.findall(pattern, text_lower)
            count = len(matches)
            if count > 0:
                filler_count += count
                fillers_found.append({'word': filler, 'count': count})
        
        filler_rate = (filler_count / total_words * 100) if total_words > 0 else 0
        
        return {
            'filler_count': filler_count,
            'total_words': total_words,
            'filler_rate_percentage': round(filler_rate, 2),
            'fillers_found': sorted(fillers_found, key=lambda x: x['count'], reverse=True)[:5]
        }
    
    def analyze_engagement(self, text: str) -> Dict:
        """Analyze positive sentiment using VADER."""
        sentiment_scores = self.sentiment_analyzer.polarity_scores(text)
        
        # Focus on positive score (0 to 1)
        positive_probability = sentiment_scores['pos']
        
        return {
            'positive_probability': round(positive_probability, 4),
            'positive_percentage': round(positive_probability * 100, 2),
            'compound_score': round(sentiment_scores['compound'], 4),
            'sentiment_breakdown': {
                'positive': round(sentiment_scores['pos'], 4),
                'neutral': round(sentiment_scores['neu'], 4),
                'negative': round(sentiment_scores['neg'], 4)
            }
        }
    
    def close(self):
        """Clean up resources."""
        if hasattr(self, 'grammar_tool'):
            self.grammar_tool.close()
