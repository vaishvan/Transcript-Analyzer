import pandas as pd
import json
from typing import Dict, List, Any
import os
import re


class RubricConverter:
    """Convert Excel rubric to JSON format for scoring engine."""
    
    def __init__(self, excel_path: str):
        """Initialize with path to Excel rubric."""
        self.excel_path = excel_path
    
    def _extract_keywords(self, keywords_text: str) -> List[str]:
        """Extract keywords from text, handling various formats."""
        if pd.isna(keywords_text) or not keywords_text:
            return []
        
        keywords_text = str(keywords_text).strip()
        if not keywords_text or keywords_text.upper() in ['N/A', 'NA', 'NONE', 'NAN', '-']:
            return []
        
        keywords = []
        
        # Split by common delimiters
        for sep in ['\n', ',', ';', '|', '/', '>>', '●']:
            keywords_text = keywords_text.replace(sep, '||')
        
        for kw in keywords_text.split('||'):
            kw = kw.strip()
            kw = re.sub(r'^[-*>.\s●]+', '', kw)
            kw = kw.strip()
            
            if kw and len(kw) > 1 and kw.upper() not in ['N/A', 'NA', 'NONE', 'NAN', '-']:
                kw = re.sub(r'\([^)]*\)', '', kw).strip()
                if kw:
                    keywords.append(kw.lower())
        
        return keywords  # Keep duplicates for now, remove later
    
    def convert_to_json(self, sheet_name: str = 0) -> Dict[str, Any]:
        """Convert Excel rubric to JSON format with sub-metrics."""
        try:
            df = pd.read_excel(self.excel_path, sheet_name=sheet_name, header=None)
            print(f"\n📊 Excel loaded: {len(df)} rows, {len(df.columns)} columns")
            
            rubric = {
                "rubric_name": "Student Self-Introduction Rubric",
                "total_points": 0,
                "criteria": []
            }
            
            current_criterion = None
            current_metric = None
            criterion_id_counter = 1
            
            # Start from row 0 (no header row, read raw data)
            for idx in range(len(df)):
                row = df.iloc[idx]
                
                # Column 0: Criteria name (merged cells)
                criteria_name = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
                
                # Skip if it's the header row
                if criteria_name.lower() in ['criteria', 'creteria']:
                    print(f"Skipping header row: {criteria_name}")
                    continue
                
                # Column 1: Metric name
                metric_name = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ""
                
                # Column 2: Scoring criteria
                scoring_criteria = str(row.iloc[2]).strip() if len(row) > 2 and pd.notna(row.iloc[2]) else ""
                
                # Column 3: Key Words
                keywords_text = str(row.iloc[3]).strip() if len(row) > 3 and pd.notna(row.iloc[3]) else ""
                
                # Column 4: Score Attributed
                score_attr = str(row.iloc[4]).strip() if len(row) > 4 and pd.notna(row.iloc[4]) else ""
                
                # Column 5: Total score
                total_score = str(row.iloc[5]).strip() if len(row) > 5 and pd.notna(row.iloc[5]) else ""
                
                # New criterion detected (criteria name is present and not empty/nan)
                if criteria_name and criteria_name.lower() not in ['nan', '']:
                    # Save previous criterion if it has data
                    if current_criterion:
                        if current_criterion.get('metrics'):
                            rubric['criteria'].append(current_criterion)
                        elif current_criterion.get('scoring_bands'):
                            # Criterion without metrics but with direct scoring bands
                            rubric['criteria'].append(current_criterion)
                    
                    # Determine if this is speech rate
                    is_speech_rate = 'speech rate' in criteria_name.lower() or 'pace' in criteria_name.lower()
                    
                    # Start new criterion
                    current_criterion = {
                        "criterion_id": f"C{criterion_id_counter}",
                        "name": criteria_name,
                        "weight": 0,
                        "type": "speech_rate" if is_speech_rate else "keyword_based",
                        "metrics": [],
                        "scoring_bands": []  # For criteria without sub-metrics
                    }
                    criterion_id_counter += 1
                    current_metric = None
                    print(f"\n📌 Criterion {criterion_id_counter-1}: {criteria_name} (type: {current_criterion['type']})")
                
                # Check if this criterion has sub-metrics (Content & Structure style)
                # If metric column has content, it's a sub-metric structure
                has_metric = metric_name and metric_name.lower() not in ['nan', 'metric', '']
                
                if has_metric and current_criterion:
                    # This criterion has sub-metrics
                    if not current_metric or metric_name != current_metric.get('name', ''):
                        current_metric = {
                            "name": metric_name,
                            "max_score": 0,
                            "scoring_bands": []
                        }
                        current_criterion['metrics'].append(current_metric)
                        print(f"   ├─ Metric: {metric_name}")
                    
                    # Extract total score for current metric
                    if total_score and total_score.lower() not in ['nan', '']:
                        numbers = re.findall(r'\d+', total_score)
                        if numbers:
                            metric_weight = int(numbers[0])
                            if metric_weight > 0 and current_metric['max_score'] == 0:
                                current_metric['max_score'] = metric_weight
                                current_criterion['weight'] += metric_weight
                                print(f"      📊 Metric max score: {metric_weight}")
                    
                    # Add scoring band to current metric
                    if scoring_criteria and scoring_criteria.lower() not in ['nan', 'scoring criteria', '']:
                        score_points = 0
                        if score_attr and score_attr.lower() not in ['nan', '']:
                            numbers = re.findall(r'\d+', score_attr)
                            if numbers:
                                score_points = int(numbers[0])
                        
                        keywords = self._extract_keywords(keywords_text)
                        
                        band = {
                            "level": scoring_criteria,
                            "keywords": keywords,
                            "score_points": score_points
                        }
                        current_metric['scoring_bands'].append(band)
                        kw_preview = keywords[:2] if keywords else ['no keywords']
                        print(f"      └─ {scoring_criteria}: {score_points} pts → {kw_preview}...")
                
                else:
                    # No metric - direct scoring bands for the criterion
                    if current_criterion:
                        # Extract total score for criterion
                        if total_score and total_score.lower() not in ['nan', ''] and current_criterion['weight'] == 0:
                            numbers = re.findall(r'\d+', total_score)
                            if numbers:
                                current_criterion['weight'] = int(numbers[0])
                                print(f"   📊 Criterion weight: {current_criterion['weight']}")
                        
                        # Add scoring band directly to criterion
                        if scoring_criteria and scoring_criteria.lower() not in ['nan', 'scoring criteria', '']:
                            score_points = 0
                            if score_attr and score_attr.lower() not in ['nan', '']:
                                numbers = re.findall(r'\d+', score_attr)
                                if numbers:
                                    score_points = int(numbers[0])
                            
                            # For speech rate, parse word count ranges
                            if current_criterion.get('type') == 'speech_rate':
                                word_range = self._parse_word_count_range(keywords_text)
                                if word_range:
                                    band = {
                                        "level": scoring_criteria,
                                        "word_count_range": word_range,
                                        "score_points": score_points,
                                        "description": scoring_criteria
                                    }
                                    current_criterion['scoring_bands'].append(band)
                                    print(f"   └─ {scoring_criteria}: {score_points} pts → {word_range['min']}-{word_range['max']} words")
                            else:
                                keywords = self._extract_keywords(keywords_text)
                                band = {
                                    "level": scoring_criteria,
                                    "keywords": keywords,
                                    "score_points": score_points
                                }
                                current_criterion['scoring_bands'].append(band)
                                kw_preview = keywords[:2] if keywords else ['no keywords']
                                print(f"   └─ {scoring_criteria}: {score_points} pts → {kw_preview}...")
            
            # Don't forget to save the last criterion
            if current_criterion:
                if current_criterion.get('metrics') or current_criterion.get('scoring_bands'):
                    rubric['criteria'].append(current_criterion)
            
            # Clean up criteria - remove empty metrics or scoring_bands fields
            for criterion in rubric['criteria']:
                if not criterion.get('metrics'):
                    del criterion['metrics']
                if not criterion.get('scoring_bands'):
                    del criterion['scoring_bands']
            
            # Calculate total rubric points
            for criterion in rubric['criteria']:
                rubric['total_points'] += criterion['weight']
            
            # Validate
            if not rubric['criteria']:
                raise ValueError("No valid criteria found in Excel file")
            
            print(f"\n✅ Converted {len(rubric['criteria'])} criteria, Total: {rubric['total_points']} points")
            for c in rubric['criteria']:
                print(f"   - {c['criterion_id']}: {c['name']} ({c['weight']} pts)")
                if c.get('metrics'):
                    for m in c['metrics']:
                        print(f"      • {m['name']}: {m['max_score']} pts")
                elif c.get('scoring_bands'):
                    print(f"      • {len(c['scoring_bands'])} scoring bands")
            
            return rubric
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            import traceback
            traceback.print_exc()
            raise
    
    def _parse_word_count_range(self, range_text: str) -> Dict[str, int]:
        """Parse word count range like '90-100' or '120-140'."""
        if pd.isna(range_text):
            return None
        
        range_text = str(range_text).strip()
        numbers = re.findall(r'\d+', range_text)
        
        if len(numbers) >= 2:
            return {
                'min': int(numbers[0]),
                'max': int(numbers[1])
            }
        elif len(numbers) == 1:
            return {
                'min': int(numbers[0]),
                'max': int(numbers[0])
            }
        return None

    def save_json(self, output_path: str, sheet_name: str = 0):
        """Convert Excel to JSON and save."""
        rubric_json = self.convert_to_json(sheet_name)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(rubric_json, indent=2, ensure_ascii=False, fp=f)
        
        print(f"💾 Saved to: {output_path}")
        return rubric_json


def convert_rubric_excel_to_json(excel_path: str, output_json_path: str = None):
    """Utility function to convert Excel rubric to JSON."""
    if output_json_path is None:
        base = os.path.splitext(excel_path)[0]
        output_json_path = f"{base}.json"
    
    converter = RubricConverter(excel_path)
    return converter.save_json(output_json_path)
