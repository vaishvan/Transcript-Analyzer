import json
import os
from typing import Dict, List, Any
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import language_tool_python
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


class TranscriptScorer:
    """Core scoring engine for transcript evaluation."""
    
    def __init__(self, rubric_path: str, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        """Initialize scorer with rubric (JSON or Excel) and pre-trained model."""
        self.rubric = self._load_rubric(rubric_path)
        self.model = SentenceTransformer(model_name)
        self.criterion_embeddings = self._precompute_embeddings()
        
        # Filler words list
        self.filler_words = [
            'um', 'uh', 'like', 'you know', 'so', 'actually', 'basically',
            'right', 'i mean', 'well', 'kinda', 'sort of', 'okay', 'hmm', 'ah'
        ]
        
        # Initialize language tool for grammar checking
        try:
            # Use remote server to avoid Java dependency issues
            self.language_tool = language_tool_python.LanguageToolPublicAPI('en-US')
            print("Language Tool initialized (using public API)")
        except Exception as e:
            print(f"Language Tool initialization failed: {e}")
            print("   Falling back to basic grammar checking...")
            self.language_tool = None
        
        # Initialize VADER sentiment analyzer
        try:
            self.sentiment_analyzer = SentimentIntensityAnalyzer()
            print("VADER Sentiment Analyzer initialized")
        except Exception as e:
            print(f"VADER initialization failed: {e}")
            self.sentiment_analyzer = None

    def _load_rubric(self, path: str) -> Dict:
        """Load rubric from JSON or Excel file."""
        _, ext = os.path.splitext(path)
        
        if ext.lower() in ['.xlsx', '.xls']:
            from .rubric_converter import RubricConverter
            print(f"Converting Excel rubric: {path}")
            converter = RubricConverter(path)
            return converter.convert_to_json()
        else:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    
    def _precompute_embeddings(self) -> Dict[str, np.ndarray]:
        """Pre-compute embeddings for all criterion descriptions."""
        embeddings = {}
        for criterion in self.rubric['criteria']:
            if criterion.get('type') != 'speech_rate':  # Skip speech rate for embeddings
                text = f"{criterion.get('name', '')} {criterion.get('description', '')}"
                embeddings[criterion['criterion_id']] = self.model.encode(text)
        return embeddings
    
    def _score_speech_rate(self, word_count: int, criterion: Dict) -> Dict[str, Any]:
        """Score based on word count ranges (for speech rate criterion)."""
        best_band = None
        best_score = 0
        
        for band in criterion.get('scoring_bands', []):
            word_range = band.get('word_count_range')
            if word_range:
                # Check if word count falls within this band's range
                if word_range['min'] <= word_count <= word_range['max']:
                    if band['score_points'] > best_score:
                        best_score = band['score_points']
                        best_band = band
        
        # If no exact match, find closest range
        if best_band is None and criterion.get('scoring_bands'):
            closest_band = None
            min_distance = float('inf')
            
            for band in criterion['scoring_bands']:
                word_range = band.get('word_count_range')
                if word_range:
                    # Calculate distance to range
                    if word_count < word_range['min']:
                        distance = word_range['min'] - word_count
                    elif word_count > word_range['max']:
                        distance = word_count - word_range['max']
                    else:
                        distance = 0
                    
                    if distance < min_distance:
                        min_distance = distance
                        closest_band = band
            
            if closest_band:
                # Partial credit based on distance
                max_score = closest_band['score_points']
                penalty = min(min_distance / 20, 0.5)  # Max 50% penalty
                best_score = max_score * (1 - penalty)
                best_band = closest_band
        
        return {
            'score': best_score,
            'max_score': criterion.get('weight', 10),
            'band_matched': best_band,
            'word_count': word_count
        }
    
    def _score_metric_by_bands(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score a single metric using its scoring bands."""
        transcript_lower = transcript.lower()
        
        best_band = None
        best_score = 0
        keywords_found = []
        
        # Go through each scoring band for this metric
        for band in metric.get('scoring_bands', []):
            keywords = band.get('keywords', [])
            
            if keywords:
                # Count matching keywords
                matches = [kw for kw in keywords if kw in transcript_lower]
                match_count = len(matches)
                
                if match_count > 0:
                    # Calculate match percentage
                    match_pct = match_count / len(keywords)
                    
                    # Award points if enough keywords match (at least 1 for now)
                    # Prefer higher scoring bands
                    if band['score_points'] > best_score:
                        best_score = band['score_points']
                        best_band = band
                        keywords_found = matches
                    elif band['score_points'] == best_score and match_count > len(keywords_found):
                        best_band = band
                        keywords_found = matches
            else:
                # No keywords - might be default case like "No Salutation"
                if band.get('level', '').lower() in ['no salutation', 'order not followed']:
                    # This is the default/penalty case - only use if nothing else matches
                    if best_score == 0:
                        best_score = band['score_points']
                        best_band = band
        
        return {
            'score': best_score,
            'keywords_found': keywords_found,
            'band_matched': best_band
        }
    
    def _calculate_grammar_score(self, transcript: str) -> float:
        """Calculate grammar score using Language Tool."""
        if not self.language_tool:
            # Fallback: Use basic heuristics if Language Tool not available
            print("   Using fallback grammar scoring (Language Tool unavailable)")
            words = transcript.split()
            
            # Simple heuristics for grammar quality
            score = 1.0
            
            # Penalize very short sentences
            sentences = transcript.split('.')
            avg_words_per_sentence = len(words) / max(len(sentences), 1)
            if avg_words_per_sentence < 5:
                score -= 0.2
            
            # Check for basic capitalization (first word should be capitalized)
            if transcript and not transcript[0].isupper():
                score -= 0.1
            
            # Check for ending punctuation
            if transcript and transcript[-1] not in ['.', '!', '?']:
                score -= 0.1
            
            return max(0, min(1, score))
        
        try:
            # Get grammar errors
            matches = self.language_tool.check(transcript)
            error_count = len(matches)
            
            # Calculate words
            word_count = len(transcript.split())
            
            # Calculate errors per 100 words
            if word_count > 0:
                errors_per_100 = (error_count / word_count) * 100
            else:
                errors_per_100 = 0
            
            # Grammar Score = 1 - min(errors_per_100 / 10, 1)
            grammar_score = 1 - min(errors_per_100 / 10, 1)
            
            print(f"   Grammar: {error_count} errors, {errors_per_100:.2f} per 100 words, score: {grammar_score:.2f}")
            return max(0, min(1, grammar_score))
            
        except Exception as e:
            print(f"Grammar check failed: {e}")
            # Use fallback scoring
            return 0.7  # Neutral score
    
    def _calculate_ttr(self, transcript: str) -> float:
        """Calculate Type-Token Ratio (TTR) for vocabulary richness."""
        words = transcript.lower().split()
        
        if len(words) == 0:
            return 0.0
        
        distinct_words = len(set(words))
        total_words = len(words)
        
        ttr = distinct_words / total_words
        
        print(f"   TTR: {distinct_words} distinct / {total_words} total = {ttr:.3f}")
        return ttr
    
    def _calculate_filler_word_rate(self, transcript: str) -> tuple[float, int]:
        """Calculate filler word rate as percentage."""
        transcript_lower = transcript.lower()
        words = transcript.split()
        total_words = len(words)
        
        if total_words == 0:
            return 0.0, 0
        
        # Count filler words
        filler_count = 0
        
        # Check for multi-word phrases first (like "you know", "i mean", "sort of")
        for filler in ['you know', 'i mean', 'sort of']:
            filler_count += transcript_lower.count(filler)
        
        # Then check for single words
        for word in words:
            word_clean = word.lower().strip('.,!?;:')
            if word_clean in ['um', 'uh', 'like', 'so', 'actually', 'basically', 'right', 'well', 'kinda', 'okay', 'hmm', 'ah']:
                filler_count += 1
        
        # Calculate rate
        filler_rate = (filler_count / total_words) * 100
        
        print(f"   Filler words: {filler_count} found, {total_words} total words, rate: {filler_rate:.2f}%")
        return filler_rate, filler_count
    
    def _calculate_positive_sentiment(self, transcript: str) -> float:
        """Calculate positive sentiment probability using VADER (0 to 1)."""
        if not self.sentiment_analyzer:
            print("   VADER unavailable, using fallback")
            return 0.5  # Neutral fallback
        
        try:
            # Get sentiment scores
            sentiment_scores = self.sentiment_analyzer.polarity_scores(transcript)
            
            # Extract positive probability (already 0-1 scale)
            positive_prob = sentiment_scores['pos']
            
            print(f"   VADER Sentiment: pos={positive_prob:.3f}, neu={sentiment_scores['neu']:.3f}, neg={sentiment_scores['neg']:.3f}, compound={sentiment_scores['compound']:.3f}")
            
            return positive_prob
            
        except Exception as e:
            print(f"Sentiment analysis failed: {e}")
            return 0.5  # Neutral fallback
    
    def _check_content_presence(self, transcript: str) -> Dict[str, Any]:
        """Check for presence of required content elements (family, origin, ambition, unique fact, strengths)."""
        transcript_lower = transcript.lower()
        
        results = {}
        total_score = 0
        
        # 1. About Family (2 points)
        family_keywords = ['family', 'mother', 'father', 'mom', 'dad', 'parent', 'parents', 'brother', 'sister', 'sibling']
        family_found = any(kw in transcript_lower for kw in family_keywords)
        family_score = 2 if family_found else 0
        total_score += family_score
        results['family'] = {
            'score': family_score,
            'found': family_found,
            'keywords': [kw for kw in family_keywords if kw in transcript_lower]
        }
        print(f"      Family: {'✓' if family_found else '✗'} ({family_score}/2)")
        
        # 2. Origin Location (2 points)
        origin_keywords = ['i am from', 'i come from', 'from', 'born in', 'grew up in', 'live in', 'my home', 'hometown', 'my city', 'my place']
        origin_found = any(kw in transcript_lower for kw in origin_keywords)
        origin_score = 2 if origin_found else 0
        total_score += origin_score
        results['origin'] = {
            'score': origin_score,
            'found': origin_found,
            'keywords': [kw for kw in origin_keywords if kw in transcript_lower]
        }
        print(f"      Origin: {'✓' if origin_found else '✗'} ({origin_score}/2)")
        
        # 3. Ambition/Goal/Dream (2 points)
        ambition_keywords = ['want to', 'dream', 'goal', 'ambition', 'aspire', 'hope to', 'plan to', 'wish to', 'future', 'become', 'achieve']
        ambition_found = any(kw in transcript_lower for kw in ambition_keywords)
        ambition_score = 2 if ambition_found else 0
        total_score += ambition_score
        results['ambition'] = {
            'score': ambition_score,
            'found': ambition_found,
            'keywords': [kw for kw in ambition_keywords if kw in transcript_lower]
        }
        print(f"      Ambition: {'✓' if ambition_found else '✗'} ({ambition_score}/2)")
        
        # 4. Interesting thing/fun fact/something unique (2 points)
        unique_keywords = ['interesting', 'unique', 'special', 'fun fact', 'hobby', 'hobbies', 'interest', 'love', 'enjoy', 'like to', 'passion']
        unique_found = any(kw in transcript_lower for kw in unique_keywords)
        unique_score = 2 if unique_found else 0
        total_score += unique_score
        results['unique'] = {
            'score': unique_score,
            'found': unique_found,
            'keywords': [kw for kw in unique_keywords if kw in transcript_lower]
        }
        print(f"      Unique fact: {'✓' if unique_found else '✗'} ({unique_score}/2)")
        
        # 5. Strengths or Achievements (2 points)
        strength_keywords = ['strength', 'good at', 'skilled', 'achievement', 'accomplish', 'award', 'won', 'proud', 'excel', 'success']
        strength_found = any(kw in transcript_lower for kw in strength_keywords)
        strength_score = 2 if strength_found else 0
        total_score += strength_score
        results['strengths'] = {
            'score': strength_score,
            'found': strength_found,
            'keywords': [kw for kw in strength_keywords if kw in transcript_lower]
        }
        print(f"      Strengths: {'✓' if strength_found else '✗'} ({strength_score}/2)")
        
        print(f"      Content Presence Total: {total_score}/10")
        
        return {
            'total_score': total_score,
            'max_score': 10,
            'details': results
        }
    
    def _score_content_structure(self, transcript: str, criterion: Dict) -> Dict[str, Any]:
        """Score criterion with sub-metrics (including computed metrics)."""
        total_metric_score = 0.0
        metric_results = []
        
        print(f"\n   Scoring criterion: {criterion.get('name', 'Unknown')}")
        
        for metric in criterion.get('metrics', []):
            # Check if this is a special computed metric
            metric_name_lower = metric['name'].lower()
            
            print(f"   Processing metric: {metric['name']}")
            
            if 'grammar' in metric_name_lower and ('error' in metric_name_lower or 'accuracy' in metric_name_lower or 'language tool' in metric_name_lower):
                print(f"   → Using grammar calculation")
                result = self._score_grammar_metric(transcript, metric)
            elif 'vocabulary' in metric_name_lower or 'richness' in metric_name_lower or 'ttr' in metric_name_lower:
                print(f"   → Using TTR calculation")
                result = self._score_vocabulary_metric(transcript, metric)
            elif 'filler' in metric_name_lower or 'python libraries' in metric_name_lower or 'keyword search' in metric_name_lower:
                # Detect filler word metrics by checking for specific keywords in name
                print(f"   → Using filler word calculation")
                result = self._score_filler_word_metric(transcript, metric)
            elif 'sentiment' in metric_name_lower or 'positive' in metric_name_lower or 'tone' in metric_name_lower or 'vader' in metric_name_lower:
                print(f"   → Using sentiment analysis (VADER)")
                result = self._score_sentiment_metric(transcript, metric)
            elif 'keyword presence' in metric_name_lower or 'content presence' in metric_name_lower:
                print(f"   → Using content presence check")
                result = self._score_content_presence_metric(transcript, metric)
            else:
                print(f"   → Using keyword matching")
                result = self._score_metric_by_bands(transcript, metric)
            
            total_metric_score += result['score']
            
            # Use the max_score defined in the metric itself
            metric_max = metric.get('max_score', 0)
            
            print(f"   Metric '{metric['name']}': {result['score']}/{metric_max}")
            
            metric_results.append({
                'name': metric['name'],
                'score': result['score'],
                'max_score': metric_max,
                'keywords_found': result['keywords_found'],
                'band_matched': result['band_matched']
            })
        
        # Sum all metric scores
        final_score = total_metric_score
        criterion_max = criterion.get('weight', 0)
        
        print(f"   Total for criterion: {final_score}/{criterion_max}")
        
        return {
            'score': final_score,
            'max_score': criterion_max,
            'metrics': metric_results
        }
    
    def _score_filler_word_metric(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score filler word rate metric."""
        filler_rate, filler_count = self._calculate_filler_word_rate(transcript)
        
        # Find the appropriate scoring band based on filler rate
        best_band = None
        best_score = 0
        
        print(f"      Filler word rate calculated: {filler_rate:.2f}%")
        print(f"      Available bands: {len(metric.get('scoring_bands', []))}")
        
        # Convert filler_rate to int for range comparisons
        filler_rate_int = int(round(filler_rate))
        
        for band in metric.get('scoring_bands', []):
            level = band.get('level', '').lower()
            score_points = band.get('score_points', 0)
            
            print(f"      Checking band: '{level}' → {score_points} pts")
            
            # Check if this is a formula-only band (no actual ranges)
            if '=' in level or 'formula' in level or 'calculate' in level:
                # This is a formula description, not a range
                # Award points based on inverse of filler rate
                # Lower filler rate = higher score
                max_points = score_points
                
                # Score calculation: full points for 0-3%, decreasing to 0 at 13%+
                if filler_rate_int <= 3:
                    best_score = max_points  # Full points for excellent (0-3%)
                elif filler_rate_int <= 6:
                    best_score = max_points * 0.8  # 80% for good (4-6%)
                elif filler_rate_int <= 9:
                    best_score = max_points * 0.6  # 60% for average (7-9%)
                elif filler_rate_int <= 12:
                    best_score = max_points * 0.4  # 40% for below average (10-12%)
                else:
                    best_score = max_points * 0.2  # 20% for poor (13%+)
                
                best_band = band
                print(f"      Using formula-based scoring: {filler_rate:.1f}% → {best_score:.2f}/{max_points}")
                break
            
            # Parse ranges like "0 to 3", "4 to 6", "7 to 9", "10 to 12", "13 and above"
            try:
                if 'to' in level or '–' in level:
                    # Handle "0 to 3", "4 to 6", etc.
                    import re
                    numbers = re.findall(r'\d+\.?\d*', level)
                    if len(numbers) >= 2:
                        min_val = int(float(numbers[0]))
                        max_val = int(float(numbers[1]))
                        
                        if min_val <= filler_rate_int <= max_val:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      ✓ Matched range! Score: {score_points}")
                elif 'above' in level or '>=' in level or '>' in level:
                    # Extract threshold (e.g., "13 and above")
                    import re
                    numbers = re.findall(r'\d+\.?\d*', level)
                    if numbers:
                        threshold = int(float(numbers[0]))
                        if filler_rate_int >= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      ✓ Matched (above {threshold})! Score: {score_points}")
                elif 'below' in level or '<=' in level or '<' in level:
                    import re
                    numbers = re.findall(r'\d+\.?\d*', level)
                    if numbers:
                        threshold = int(float(numbers[0]))
                        if filler_rate_int <= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      ✓ Matched (below {threshold})! Score: {score_points}")
            except Exception as e:
                print(f"      Parse error: {e}")
        
        # If no band matched, check if there's a default fallback
        if best_band is None and metric.get('scoring_bands'):
            print(f"      No band matched for filler rate {filler_rate:.2f}%")
        
        print(f"      Final filler word score: {best_score}")
        
        return {
            'score': best_score,
            'keywords_found': [f"Filler rate: {filler_rate:.1f}% ({filler_count} words)"],
            'band_matched': best_band
        }
    
    def _score_grammar_metric(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score grammar errors metric using Language Tool."""
        grammar_score = self._calculate_grammar_score(transcript)
        
        # Find the appropriate scoring band based on grammar score
        best_band = None
        best_score = 0
        
        print(f"      Grammar score calculated: {grammar_score:.3f}")
        print(f"      Available bands: {len(metric.get('scoring_bands', []))}")
        
        # Check if this metric uses a formula (only one band with max points)
        if len(metric.get('scoring_bands', [])) == 1:
            # Formula-based scoring: scale grammar_score (0-1) to max points
            band = metric['scoring_bands'][0]
            max_points = band.get('score_points', 10)
            best_score = grammar_score * max_points
            best_band = band
            print(f"      Using formula-based scoring: {grammar_score:.3f} × {max_points} = {best_score:.2f}")
        else:
            # Range-based scoring (fallback)
            for band in metric.get('scoring_bands', []):
                level = band.get('level', '').lower()
                score_points = band.get('score_points', 0)
                
                print(f"      Checking band: {level} → {score_points} pts")
                
                if 'to' in level or '–' in level or '-' in level:
                    level_clean = level.replace('–', '-').replace('to', '-')
                    parts = level_clean.split('-')
                    try:
                        min_val = float(parts[0].strip().replace('<', '').replace('>', ''))
                        max_val = float(parts[1].strip().replace('<', '').replace('>', ''))
                        
                        if min_val <= grammar_score <= max_val:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
                elif '>' in level:
                    try:
                        threshold = float(level.replace('>', '').replace('=', '').strip())
                        if grammar_score >= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      ✓ Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      ✗ Parse error: {e}")
                elif '<' in level:
                    try:
                        threshold = float(level.replace('<', '').replace('=', '').strip())
                        if grammar_score <= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      ✓ Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      ✗ Parse error: {e}")
        
        print(f"      Final grammar score: {best_score:.2f}")
        
        return {
            'score': best_score,
            'keywords_found': [f"Grammar score: {grammar_score:.2f}"],
            'band_matched': best_band
        }
    
    def _score_vocabulary_metric(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score vocabulary richness using TTR."""
        ttr = self._calculate_ttr(transcript)
        
        # Find the appropriate scoring band based on TTR
        best_band = None
        best_score = 0
        
        print(f"      TTR calculated: {ttr:.3f}")
        print(f"      Available bands: {len(metric.get('scoring_bands', []))}")
        
        # Check if this metric uses a formula (only one band with max points)
        if len(metric.get('scoring_bands', [])) == 1:
            # Formula-based scoring: scale TTR (0-1) to max points
            band = metric['scoring_bands'][0]
            max_points = band.get('score_points', 10)
            best_score = ttr * max_points
            best_band = band
            print(f"      Using formula-based scoring: {ttr:.3f} × {max_points} = {best_score:.2f}")
        else:
            # Range-based scoring (fallback)
            for band in metric.get('scoring_bands', []):
                level = band.get('level', '').lower()
                score_points = band.get('score_points', 0)
                
                print(f"      Checking band: {level} → {score_points} pts")
                
                if 'to' in level or '–' in level or '-' in level:
                    level_clean = level.replace('–', '-').replace('to', '-')
                    parts = level_clean.split('-')
                    try:
                        min_val = float(parts[0].strip().replace('<', '').replace('>', ''))
                        max_val = float(parts[1].strip().replace('<', '').replace('>', ''))
                        
                        if min_val <= ttr <= max_val:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
                elif '>' in level:
                    try:
                        threshold = float(level.replace('>', '').replace('=', '').strip())
                        if ttr >= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
                elif '<' in level:
                    try:
                        threshold = float(level.replace('<', '').replace('=', '').strip())
                        if ttr <= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
        
        print(f"      Final vocabulary score: {best_score:.2f}")
        
        return {
            'score': best_score,
            'keywords_found': [f"TTR: {ttr:.3f}"],
            'band_matched': best_band
        }
    
    def _score_sentiment_metric(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score sentiment/positivity using VADER."""
        positive_prob = self._calculate_positive_sentiment(transcript)
        
        # Find the appropriate scoring band based on positive probability
        best_band = None
        best_score = 0
        
        print(f"      Positive sentiment probability: {positive_prob:.3f}")
        print(f"      Available bands: {len(metric.get('scoring_bands', []))}")
        
        # Check if this metric uses a formula (only one band with max points)
        if len(metric.get('scoring_bands', [])) == 1:
            # Formula-based scoring: scale positive_prob (0-1) to max points
            band = metric['scoring_bands'][0]
            max_points = band.get('score_points', 10)
            best_score = positive_prob * max_points
            best_band = band
            print(f"      Using formula-based scoring: {positive_prob:.3f} × {max_points} = {best_score:.2f}")
        else:
            # Range-based scoring (fallback)
            for band in metric.get('scoring_bands', []):
                level = band.get('level', '').lower()
                score_points = band.get('score_points', 0)
                
                print(f"      Checking band: {level} → {score_points} pts")
                
                if 'to' in level or '–' in level or '-' in level:
                    level_clean = level.replace('–', '-').replace('to', '-')
                    parts = level_clean.split('-')
                    try:
                        min_val = float(parts[0].strip().replace('<', '').replace('>', ''))
                        max_val = float(parts[1].strip().replace('<', '').replace('>', ''))
                        
                        if min_val <= positive_prob <= max_val:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
                elif '>' in level:
                    try:
                        threshold = float(level.replace('>', '').replace('=', '').strip())
                        if positive_prob >= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
                elif '<' in level:
                    try:
                        threshold = float(level.replace('<', '').replace('=', '').strip())
                        if positive_prob <= threshold:
                            if score_points > best_score:
                                best_score = score_points
                                best_band = band
                                print(f"      Matched! Score: {score_points}")
                    except Exception as e:
                        print(f"      Parse error: {e}")
        
        print(f"      Final sentiment score: {best_score:.2f}")
        
        return {
            'score': best_score,
            'keywords_found': [f"Positive sentiment: {positive_prob:.3f}"],
            'band_matched': best_band
        }
    
    def _score_content_presence_metric(self, transcript: str, metric: Dict) -> Dict[str, Any]:
        """Score content presence metric (family, origin, ambition, unique, strengths)."""
        presence_result = self._check_content_presence(transcript)
        
        best_score = presence_result['total_score']
        max_score = presence_result['max_score']
        
        # Build keywords_found list from all detected elements
        keywords_found = []
        for element, data in presence_result['details'].items():
            if data['found']:
                keywords_found.append(f"{element.title()}: {', '.join(data['keywords'][:2])}")
        
        print(f"      Final content presence score: {best_score}/{max_score}")
        
        return {
            'score': best_score,
            'keywords_found': keywords_found if keywords_found else ["No required content elements found"],
            'band_matched': None
        }
    
    def _score_criterion_by_bands(self, transcript: str, criterion: Dict) -> Dict[str, Any]:
        """Score using the rubric's scoring bands and keywords."""
        # Check if this criterion has sub-metrics
        if criterion.get('metrics'):
            return self._score_content_structure(transcript, criterion)
        
        # Otherwise use the old keyword-based scoring
        transcript_lower = transcript.lower()
        
        best_band = None
        best_score = 0
        keywords_found = []
        
        for band in criterion.get('scoring_bands', []):
            if 'keywords' not in band:
                continue
            
            matches = [kw for kw in band['keywords'] if kw in transcript_lower]
            match_count = len(matches)
            
            if match_count > 0:
                match_pct = match_count / len(band['keywords'])
                
                if band['score_points'] > best_score or (band['score_points'] == best_score and match_count > len(keywords_found)):
                    best_score = band['score_points']
                    best_band = band
                    keywords_found = matches
        
        if best_band is None and criterion['criterion_id'] in self.criterion_embeddings:
            semantic_score = self._semantic_score(transcript, criterion['criterion_id'])
            max_weight = criterion.get('weight', 10)
            best_score = semantic_score * max_weight * 0.5
            keywords_found = []
        
        return {
            'score': best_score,
            'max_score': criterion.get('weight', 10),
            'keywords_found': keywords_found,
            'band_matched': best_band
        }
    
    def _semantic_score(self, transcript: str, criterion_id: str) -> float:
        """Calculate semantic similarity score (0-1)."""
        if criterion_id not in self.criterion_embeddings:
            return 0.0
        
        transcript_embedding = self.model.encode(transcript)
        criterion_embedding = self.criterion_embeddings[criterion_id]
        
        similarity = cosine_similarity(
            transcript_embedding.reshape(1, -1),
            criterion_embedding.reshape(1, -1)
        )[0][0]
        
        return float((similarity + 1) / 2)
    
    def _generate_feedback(self, result: Dict, criterion: Dict) -> str:
        """Generate actionable feedback."""
        feedback_parts = []
        
        if criterion.get('type') == 'speech_rate':
            word_count = result.get('word_count', 0)
            if result.get('band_matched'):
                word_range = result['band_matched'].get('word_count_range', {})
                if word_count < word_range.get('min', 0):
                    feedback_parts.append(f"Speech is too slow at {word_count} words. Aim for {word_range['min']}-{word_range['max']} words to maintain good pacing.")
                elif word_count > word_range.get('max', 999):
                    feedback_parts.append(f"Speech is too fast at {word_count} words. Slow down to {word_range['min']}-{word_range['max']} words for better clarity.")
                else:
                    feedback_parts.append(f"Good pacing maintained with {word_count} words.")
        elif result.get('metrics'):
            # Handle metrics-based detailed feedback
            for metric in result['metrics']:
                metric_name = metric['name']
                score = metric['score']
                max_score = metric['max_score']
                score_pct = (score / max_score * 100) if max_score > 0 else 0
                keywords_found = metric.get('keywords_found', [])
                
                # Generate specific feedback based on metric type
                if 'salutation' in metric_name.lower():
                    if score >= max_score * 0.8:
                        feedback_parts.append(f"Excellent greeting with appropriate salutation.")
                    elif score >= max_score * 0.4:
                        feedback_parts.append(f"Basic greeting present but could use more formal salutation.")
                    else:
                        feedback_parts.append(f"Missing proper salutation. Start with a greeting like 'Good morning' or 'Hello everyone'.")
                
                elif 'keyword' in metric_name.lower() or 'presence' in metric_name.lower():
                    if keywords_found and len(keywords_found) > 0:
                        # Extract actual found elements
                        found_elements = [kw.split(':')[0] if ':' in kw else kw for kw in keywords_found]
                        feedback_parts.append(f"Good coverage of key details including {', '.join(found_elements[:3])}. {'Consider adding more personal information.' if score < max_score * 0.7 else ''}")
                    else:
                        feedback_parts.append(f"Missing essential information like name, age, class, school, hobbies, and goals. Include these key details.")
                
                elif 'flow' in metric_name.lower():
                    if score >= max_score * 0.8:
                        feedback_parts.append(f"Well-structured introduction following logical order.")
                    elif score >= max_score * 0.5:
                        feedback_parts.append(f"Basic structure present but order could be improved. Follow: Salutation → Name → Details → Closing.")
                    else:
                        feedback_parts.append(f"Introduction lacks proper flow. Organize as: Greeting → Introduction → Key Details → Conclusion.")
                
                elif 'grammar' in metric_name.lower():
                    grammar_info = [kw for kw in keywords_found if 'Grammar score:' in kw]
                    if grammar_info:
                        feedback_parts.append(f"Grammar quality is {grammar_info[0]}. {'Review for errors and improve sentence structure.' if score < max_score * 0.7 else 'Maintain this quality.'}")
                
                elif 'vocabulary' in metric_name.lower() or 'ttr' in metric_name.lower():
                    ttr_info = [kw for kw in keywords_found if 'TTR:' in kw]
                    if ttr_info:
                        feedback_parts.append(f"Vocabulary richness {ttr_info[0]}. {'Use more varied vocabulary.' if score < max_score * 0.6 else 'Good word variety.'}")
                
                elif 'filler' in metric_name.lower():
                    filler_info = [kw for kw in keywords_found if 'Filler rate:' in kw]
                    if filler_info:
                        filler_pct = float(filler_info[0].split(':')[1].split('%')[0].strip())
                        if filler_pct <= 3:
                            feedback_parts.append(f"Excellent clarity with minimal filler words ({filler_pct:.1f}%).")
                        elif filler_pct <= 6:
                            feedback_parts.append(f"Good clarity with {filler_pct:.1f}% filler words. Try to reduce further.")
                        elif filler_pct <= 9:
                            feedback_parts.append(f"Moderate use of filler words ({filler_pct:.1f}%). Practice to eliminate 'um', 'uh', 'like'.")
                        else:
                            feedback_parts.append(f"High filler word usage ({filler_pct:.1f}%). Pause instead of using filler words to sound more confident.")
                
                elif 'sentiment' in metric_name.lower() or 'positive' in metric_name.lower():
                    sentiment_info = [kw for kw in keywords_found if 'sentiment:' in kw.lower()]
                    if sentiment_info:
                        feedback_parts.append(f"Tone analysis: {sentiment_info[0]}. {'Use more positive and enthusiastic language.' if score < max_score * 0.5 else 'Good positive tone maintained.'}")
                
                elif 'content presence' in metric_name.lower():
                    if keywords_found and len(keywords_found) > 3:
                        feedback_parts.append(f"Comprehensive introduction covering multiple aspects: {', '.join([k.split(':')[0] for k in keywords_found[:3]])}.")
                    elif keywords_found:
                        feedback_parts.append(f"Basic information provided. Consider adding: family background, unique facts, and future goals.")
                    else:
                        feedback_parts.append(f"Introduction lacks depth. Include details about family, origin, ambitions, interests, and achievements.")
        else:
            # Criterion without metrics
            if result.get('keywords_found'):
                found_count = len(result['keywords_found'])
                feedback_parts.append(f"Found {found_count} relevant keyword(s). Good coverage of key concepts.")
            else:
                feedback_parts.append(f"Missing key elements for this criterion. Review requirements and include relevant content.")
            
            if result.get('band_matched'):
                all_keywords = result['band_matched'].get('keywords', [])
                missing = [kw for kw in all_keywords if kw not in result.get('keywords_found', [])]
                if missing and len(missing) <= 3:
                    feedback_parts.append(f"Consider including: {', '.join(missing)}.")
        
        # Overall score assessment
        score_pct = (result['score'] / result['max_score']) * 100 if result['max_score'] > 0 else 0
        if score_pct >= 80:
            feedback_parts.append(f"Excellent performance!")
        elif score_pct >= 60:
            feedback_parts.append(f"Good work, minor improvements needed.")
        elif score_pct >= 40:
            feedback_parts.append(f"Needs improvement in several areas.")
        elif score_pct < 40 and not feedback_parts:
            feedback_parts.append(f"Significant improvement required. Review all requirements.")
        
        return " ".join(feedback_parts) if feedback_parts else "No specific feedback available."
    
    def score_transcript(self, transcript: str) -> Dict[str, Any]:
        """Score a transcript against the rubric."""
        total_word_count = len(transcript.split())
        criterion_results = []
        total_score = 0.0
        max_total = 0.0
        
        for criterion in self.rubric['criteria']:
            # Score based on criterion type
            if criterion.get('type') == 'speech_rate':
                result = self._score_speech_rate(total_word_count, criterion)
            else:
                result = self._score_criterion_by_bands(transcript, criterion)
            
            total_score += result['score']
            max_total += result['max_score']
            
            feedback = self._generate_feedback(result, criterion)
            
            # Ensure max_score is not zero to avoid division by zero
            max_score_safe = result['max_score'] if result['max_score'] > 0 else 1
            criterion_pct = (result['score'] / max_score_safe * 100)
            
            criterion_results.append({
                'criterion_id': criterion['criterion_id'],
                'name': criterion.get('name', ''),
                'description': criterion.get('description', ''),
                'type': criterion.get('type', 'keyword_based'),
                'weight': int(result['max_score']),
                'score': round(float(result['score']), 2),
                'percentage': round(float(criterion_pct), 2),
                'keywords_found': result.get('keywords_found', []),
                'feedback': feedback
            })
        
        max_total_safe = max_total if max_total > 0 else 1
        overall_percentage = (total_score / max_total_safe * 100)
        
        return {
            'overall_score': round(float(total_score), 2),
            'max_score': round(float(max_total), 2),
            'percentage': round(float(overall_percentage), 2),
            'total_word_count': int(total_word_count),
            'criteria': criterion_results
        }
