import re
import math

def normalize_year(val) -> int:
    if val is None:
        raise ValueError("Input value cannot be None")
    
    if isinstance(val, (int, float)):
        if isinstance(val, float) and math.isnan(val):
            raise ValueError("Input value cannot be NaN")
        return int(val)
    
    s = str(val).strip()
    if not s:
        raise ValueError("Input value cannot be empty")
    
    if s.upper() == 'TTM':
        return 2025
    
    match_4digit = re.search(r'\b(19|20)\d{2}\b', s)
    if match_4digit:
        return int(match_4digit.group(0))
    
    match_month_yy = re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[- ](\d{2})\b', s, re.IGNORECASE)
    if match_month_yy:
        yy = int(match_month_yy.group(1))
        return 2000 + yy if yy < 50 else 1900 + yy
    
    try:
        return int(float(s))
    except ValueError:
        pass
    
    raise ValueError(f"Could not normalize year: {val}")

def normalize_ticker(val) -> str:
    """
    Trims whitespace, capitalizes, and cleans exchange suffixes (.NS, .BO, -EQ).
    """
    if val is None:
        raise ValueError("Ticker cannot be None")
    
    s = str(val).strip().upper()
    if not s:
        raise ValueError("Ticker cannot be empty")
    
    # Remove exchange suffixes
    for suffix in ['.NS', '.BO', '-EQ']:
        if s.endswith(suffix):
            s = s[:-len(suffix)]
            
    return s
