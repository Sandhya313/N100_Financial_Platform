import pandas as pd


def safe_divide(numerator, denominator, return_if_zero_denom=None):
    """Safely divides numerator by denominator, handling NaNs and division by zero."""
    if pd.isna(numerator) or pd.isna(denominator):
        return None
    if denominator == 0:
        return return_if_zero_denom
    return float(numerator) / float(denominator)


def calculate_net_profit_margin(net_profit, sales):
    """NPM = net_profit / sales * 100. Returns None if sales <= 0."""
    if pd.isna(sales) or sales <= 0:
        return None
    val = safe_divide(net_profit, sales)
    return val * 100 if val is not None else None


def calculate_operating_profit_margin(operating_profit, sales):
    """OPM = operating_profit / sales * 100. Returns None if sales <= 0."""
    if pd.isna(sales) or sales <= 0:
        return None
    val = safe_divide(operating_profit, sales)
    return val * 100 if val is not None else None


def calculate_return_on_equity(net_profit, equity_capital, reserves):
    """ROE = net_profit / (equity_capital + reserves) * 100. None if equity + reserves <= 0."""
    if pd.isna(equity_capital) or pd.isna(reserves):
        return None
    equity = equity_capital + reserves
    if equity <= 0:
        return None
    val = safe_divide(net_profit, equity)
    return val * 100 if val is not None else None


def calculate_return_on_capital_employed(
    pbt, interest, equity_capital, reserves, borrowings
):
    """ROCE = EBIT / (equity + reserves + borrowings) * 100. EBIT = PBT + Interest."""
    if pd.isna(equity_capital) or pd.isna(reserves) or pd.isna(borrowings):
        return None

    capital_employed = equity_capital + reserves + borrowings
    if capital_employed <= 0:
        return None

    pbt_val = pbt if not pd.isna(pbt) else 0
    int_val = interest if not pd.isna(interest) else 0
    ebit = pbt_val + int_val

    val = safe_divide(ebit, capital_employed)
    return val * 100 if val is not None else None


def calculate_return_on_assets(net_profit, total_assets):
    """ROA = net_profit / total_assets * 100. None if total_assets <= 0."""
    if pd.isna(total_assets) or total_assets <= 0:
        return None
    val = safe_divide(net_profit, total_assets)
    return val * 100 if val is not None else None


def calculate_debt_to_equity(borrowings, equity_capital, reserves):
    """
    D/E = borrowings / (equity_capital + reserves).
    Returns 0.0 if borrowings == 0 and equity is positive.
    Returns None if equity_capital + reserves <= 0.
    """
    if pd.isna(borrowings) or pd.isna(equity_capital) or pd.isna(reserves):
        return None

    equity = equity_capital + reserves
    if equity <= 0:
        return None

    if borrowings == 0:
        return 0.0

    return safe_divide(borrowings, equity)


def get_high_leverage_flag(de_ratio, sector):
    """If D/E > 5 and company is NOT in Financials sector -> high_leverage_flag = True."""
    if de_ratio is None:
        return False
    # Check if sector is Financials (case-insensitive)
    is_financials = str(sector).strip().lower() == "financials"
    return bool(de_ratio > 5.0 and not is_financials)


def calculate_interest_coverage_ratio(operating_profit, other_income, interest):
    """
    ICR = (operating_profit + other_income) / interest.
    Returns None if interest <= 0 or missing.
    """
    if pd.isna(interest) or interest <= 0:
        return None

    op_val = operating_profit if not pd.isna(operating_profit) else 0
    oi_val = other_income if not pd.isna(other_income) else 0
    ebitda = op_val + oi_val

    return safe_divide(ebitda, interest)


def get_icr_warning_flag(icr_ratio):
    """If ICR < 1.5 -> icr_warning_flag = True."""
    if icr_ratio is None:
        return False
    return bool(icr_ratio < 1.5)


def calculate_net_debt(borrowings, investments):
    """Net Debt = borrowings - investments."""
    b_val = borrowings if not pd.isna(borrowings) else 0
    i_val = investments if not pd.isna(investments) else 0
    return float(b_val - i_val)


def calculate_asset_turnover(sales, total_assets):
    """Asset Turnover = sales / total_assets. None if total_assets <= 0."""
    if pd.isna(total_assets) or total_assets <= 0:
        return None
    return safe_divide(sales, total_assets)
