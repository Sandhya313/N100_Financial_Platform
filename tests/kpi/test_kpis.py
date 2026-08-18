import pytest
from src.analytics.ratios import (
    calculate_net_profit_margin,
    calculate_operating_profit_margin,
    calculate_return_on_equity,
    calculate_return_on_capital_employed,
    calculate_return_on_assets,
    calculate_debt_to_equity,
    get_high_leverage_flag,
    calculate_interest_coverage_ratio,
    get_icr_warning_flag,
    calculate_net_debt,
    calculate_asset_turnover,
)
from src.analytics.cagr import calculate_cagr
from src.analytics.cashflow_kpis import (
    calculate_free_cash_flow,
    calculate_cfo_quality_score,
    calculate_capex_intensity,
    calculate_fcf_conversion_rate,
    classify_capital_allocation,
)

# --- Profitability Ratios ---


def test_calculate_net_profit_margin():
    assert calculate_net_profit_margin(15.0, 100.0) == 15.0
    assert calculate_net_profit_margin(10.0, 0.0) is None
    assert calculate_net_profit_margin(10.0, -50.0) is None


def test_calculate_operating_profit_margin():
    assert calculate_operating_profit_margin(25.0, 100.0) == 25.0
    assert calculate_operating_profit_margin(20.0, 0) is None


def test_calculate_return_on_equity():
    assert (
        calculate_return_on_equity(10.0, 20.0, 30.0) == 20.0
    )  
    assert calculate_return_on_equity(10.0, 5.0, -10.0) is None 


def test_calculate_return_on_capital_employed():
    assert calculate_return_on_capital_employed(15.0, 5.0, 40.0, 30.0, 30.0) == 20.0
    assert (
        calculate_return_on_capital_employed(15.0, 5.0, 10.0, -20.0, 5.0) is None
    ) 


def test_calculate_return_on_assets():
    assert calculate_return_on_assets(5.0, 100.0) == 5.0
    assert calculate_return_on_assets(5.0, 0.0) is None





def test_calculate_debt_to_equity():
    assert calculate_debt_to_equity(20.0, 40.0, 60.0) == 0.2
    assert (
        calculate_debt_to_equity(0.0, 40.0, 60.0) == 0.0
    ) 
    assert calculate_debt_to_equity(10.0, 5.0, -15.0) is None 


def test_get_high_leverage_flag():
    assert get_high_leverage_flag(6.0, "Energy") is True
    assert (
        get_high_leverage_flag(6.0, "Financials") is False
    )  
    assert get_high_leverage_flag(4.0, "Energy") is False


def test_calculate_interest_coverage_ratio():
    assert calculate_interest_coverage_ratio(15.0, 5.0, 10.0) == 2.0
    assert calculate_interest_coverage_ratio(15.0, 5.0, 0.0) is None


def test_get_icr_warning_flag():
    assert get_icr_warning_flag(1.2) is True
    assert get_icr_warning_flag(1.8) is False
    assert get_icr_warning_flag(None) is False


def test_calculate_net_debt():
    assert calculate_net_debt(100.0, 30.0) == 70.0
    assert calculate_net_debt(None, 30.0) == -30.0


def test_calculate_asset_turnover():
    assert calculate_asset_turnover(200.0, 100.0) == 2.0
    assert calculate_asset_turnover(200.0, 0.0) is None




def test_calculate_cagr():
    val, flag = calculate_cagr(100.0, 144.0, 2)
    assert val == pytest.approx(20.0)
    assert flag is None


    val, flag = calculate_cagr(100.0, -50.0, 5)
    assert val is None
    assert flag == "DECLINE_TO_LOSS"


    val, flag = calculate_cagr(-50.0, 100.0, 5)
    assert val is None
    assert flag == "TURNAROUND"


    val, flag = calculate_cagr(-50.0, -100.0, 5)
    assert val is None
    assert flag == "BOTH_NEGATIVE"

    val, flag = calculate_cagr(0.0, 100.0, 5)
    assert val is None
    assert flag == "ZERO_BASE"
    val, flag = calculate_cagr(None, 100.0, 5)
    assert val is None
    assert flag == "INSUFFICIENT"


def test_calculate_free_cash_flow():
    assert calculate_free_cash_flow(150.0, -100.0) == 50.0
    assert calculate_free_cash_flow(100.0, -150.0) == -50.0 


def test_calculate_cfo_quality_score():
    pairs = [(120.0, 100.0), (110.0, 100.0), (130.0, 100.0)]
    avg, label = calculate_cfo_quality_score(pairs)
    assert avg == 1.2
    assert label == "High Quality"

    pairs_accrual = [(40.0, 100.0), (30.0, 100.0)]
    avg, label = calculate_cfo_quality_score(pairs_accrual)
    assert avg == 0.35
    assert label == "Accrual Risk"


def test_calculate_capex_intensity():
    val, label = calculate_capex_intensity(-50.0, 1000.0)
    assert val == 5.0
    assert label == "Moderate"


def test_calculate_fcf_conversion_rate():
    assert calculate_fcf_conversion_rate(50.0, 100.0) == 50.0
    assert calculate_fcf_conversion_rate(50.0, 0.0) is None


def test_classify_capital_allocation():
    assert (
        classify_capital_allocation(100, -50, -50, "High Quality")
        == "Shareholder Returns"
    )
    assert classify_capital_allocation(100, -50, -50, "Moderate") == "Reinvestor"
    assert classify_capital_allocation(100, 50, -50, "Moderate") == "Liquidating Assets"
    assert classify_capital_allocation(-100, 50, 50, "Moderate") == "Distress Signal"
    assert (
        classify_capital_allocation(-100, -50, 50, "Moderate")
        == "Growth Funded by Debt"
    )
    assert classify_capital_allocation(100, 50, 50, "Moderate") == "Cash Accumulator"
    assert classify_capital_allocation(-100, -50, -50, "Moderate") == "Pre-Revenue"
