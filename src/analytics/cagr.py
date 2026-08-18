import pandas as pd


def calculate_cagr(start_val, end_val, n):
    """
    Computes Compound Annual Growth Rate (CAGR) and handles 6 edge cases:
    - Positive + Positive: computes normally.
    - Positive + Negative: returns None, flag = 'DECLINE_TO_LOSS'
    - Negative + Positive: returns None, flag = 'TURNAROUND'
    - Negative + Negative: returns None, flag = 'BOTH_NEGATIVE'
    - Zero base (start = 0): returns None, flag = 'ZERO_BASE'
    - Insufficient/NaN data: returns None, flag = 'INSUFFICIENT'
    """
    if pd.isna(start_val) or pd.isna(end_val):
        return None, "INSUFFICIENT"

    try:
        start = float(start_val)
        end = float(end_val)
    except (ValueError, TypeError):
        return None, "INSUFFICIENT"

    if start == 0:
        return None, "ZERO_BASE"
    elif start > 0 and end < 0:
        return None, "DECLINE_TO_LOSS"
    elif start < 0 and end >= 0:
        return None, "TURNAROUND"
    elif start < 0 and end < 0:
        return None, "BOTH_NEGATIVE"
    else:
        # Both are positive (or start > 0 and end == 0)
        try:
            cagr_val = ((end / start) ** (1.0 / n) - 1.0) * 100.0
            return float(cagr_val), None
        except Exception:
            return None, "INSUFFICIENT"
