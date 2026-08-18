import pytest
from src.etl.normaliser import normalize_year, normalize_ticker



@pytest.mark.parametrize(
    "input_val, expected",
    [
        ("Dec 2012", 2012),
        ("Mar-13", 2013),
        ("2019", 2019),
        ("TTM", 2025),
        ("ttm", 2025),
        ("  TTM  ", 2025),
        ("Sep 2024", 2024),
        ("Mar 2023 15", 2023),
        (2019, 2019),
        (2020.0, 2020),
        ("  Dec 2012  ", 2012),
        ("Jun 2013", 2013),
        ("Mar-24", 2024),
        ("Jan 99", 1999),
        ("Feb-85", 1985),
        ("Dec-05", 2005),
        (1995.0, 1995),
        ("2021.0", 2021),
    ],
)
def test_normalize_year_valid(input_val, expected):
    assert normalize_year(input_val) == expected


@pytest.mark.parametrize(
    "invalid_val",
    [
        None,
        float("nan"),
        "",
        "   ",
        "invalid_year_string",
        "20a5",
        "Year 12",
    ],
)
def test_normalize_year_invalid(invalid_val):
    with pytest.raises(ValueError):
        normalize_year(invalid_val)


# --- Tests for normalize_ticker ---


@pytest.mark.parametrize(
    "input_val, expected",
    [
        ("infy", "INFY"),
        ("TCS.NS", "TCS"),
        ("RELIANCE.BO", "RELIANCE"),
        ("WIPRO-EQ", "WIPRO"),
        ("  infy  ", "INFY"),
        ("  TCS.NS  ", "TCS"),
        ("M&M", "M&M"),
        ("L&TFH-EQ", "L&TFH"),
        ("HINDUNILVR.NS", "HINDUNILVR"),
        ("ICICIBANK", "ICICIBANK"),
        ("tcs.ns", "TCS"),
        ("WIPRO.bo", "WIPRO"),
        ("RELIANCE.Ns", "RELIANCE"),
        ("HDFC-BANK", "HDFC-BANK"),
        ("  wipro-eq  ", "WIPRO"),
    ],
)
def test_normalize_ticker_valid(input_val, expected):
    assert normalize_ticker(input_val) == expected


@pytest.mark.parametrize(
    "invalid_val",
    [
        None,
        "",
        "   ",
    ],
)
def test_normalize_ticker_invalid(invalid_val):
    with pytest.raises(ValueError):
        normalize_ticker(invalid_val)
