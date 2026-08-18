import pytest
import sqlite3
from src.screener.engine import ScreenerEngine


def create_mock_db(db_file):
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE companies (
        id TEXT PRIMARY KEY,
        company_name TEXT,
        roce_percentage REAL,
        roe_percentage REAL
    );
    """)

    cursor.execute("""
    CREATE TABLE sectors (
        company_id TEXT PRIMARY KEY,
        broad_sector TEXT,
        sub_sector TEXT,
        index_weight_pct REAL,
        market_cap_category TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE profitandloss (
        company_id TEXT,
        year INTEGER,
        sales REAL,
        operating_profit REAL,
        opm_percentage REAL,
        other_income REAL,
        interest REAL,
        profit_before_tax REAL,
        net_profit REAL,
        eps REAL,
        PRIMARY KEY(company_id, year)
    );
    """)

    cursor.execute("""
    CREATE TABLE balancesheet (
        company_id TEXT,
        year INTEGER,
        equity_capital REAL,
        reserves REAL,
        borrowings REAL,
        total_assets REAL,
        PRIMARY KEY(company_id, year)
    );
    """)

    cursor.execute("""
    CREATE TABLE cashflow (
        company_id TEXT,
        year INTEGER,
        operating_activity REAL,
        investing_activity REAL,
        financing_activity REAL,
        PRIMARY KEY(company_id, year)
    );
    """)

    cursor.execute("""
    CREATE TABLE market_cap (
        company_id TEXT,
        year INTEGER,
        market_cap_crore REAL,
        enterprise_value_crore REAL,
        pe_ratio REAL,
        pb_ratio REAL,
        ev_ebitda REAL,
        dividend_yield_pct REAL,
        PRIMARY KEY(company_id, year)
    );
    """)

    cursor.execute("""
    CREATE TABLE financial_ratios (
        company_id TEXT NOT NULL,
        year INTEGER NOT NULL,
        net_profit_margin_pct REAL,
        operating_profit_margin_pct REAL,
        return_on_equity_pct REAL,
        debt_to_equity REAL,
        interest_coverage REAL,
        icr_label TEXT,
        asset_turnover REAL,
        free_cash_flow_cr REAL,
        capex_cr REAL,
        earnings_per_share REAL,
        book_value_per_share REAL,
        dividend_payout_ratio_pct REAL,
        total_debt_cr REAL,
        cash_from_operations_cr REAL,
        revenue_cagr_5yr REAL,
        revenue_cagr_5yr_flag TEXT,
        pat_cagr_5yr REAL,
        pat_cagr_5yr_flag TEXT,
        eps_cagr_5yr REAL,
        eps_cagr_5yr_flag TEXT,
        icr_warning_flag BOOLEAN,
        composite_quality_score REAL,
        PRIMARY KEY(company_id, year)
    );
    """)

    conn.commit()
    conn.close()


def test_screener_engine_composite_score(tmp_path):
    db_file = str(tmp_path / "test_nifty100.db")
    create_mock_db(db_file)

    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute("INSERT INTO companies VALUES ('C1', 'Company 1', 20.0, 15.0);")
    cursor.execute("INSERT INTO companies VALUES ('C2', 'Company 2', 10.0, 8.0);")

    cursor.execute(
        "INSERT INTO sectors VALUES ('C1', 'IT', 'Software', 5.0, 'Large Cap');"
    )
    cursor.execute(
        "INSERT INTO sectors VALUES ('C2', 'IT', 'Software', 2.0, 'Mid Cap');"
    )

    # Insert P&L values (company_id, year, sales, operating_profit, opm_percentage, other_income, interest, profit_before_tax, net_profit, eps)
    cursor.execute(
        "INSERT INTO profitandloss VALUES ('C1', 2024, 1000.0, 200.0, 20.0, 50.0, 10.0, 240.0, 200.0, 20.0);"
    )
    cursor.execute(
        "INSERT INTO profitandloss VALUES ('C1', 2019, 500.0, 100.0, 20.0, 20.0, 8.0, 112.0, 100.0, 10.0);"
    )
    cursor.execute(
        "INSERT INTO profitandloss VALUES ('C2', 2024, 500.0, 80.0, 16.0, 10.0, 5.0, 85.0, 70.0, 14.0);"
    )
    cursor.execute(
        "INSERT INTO profitandloss VALUES ('C2', 2019, 300.0, 40.0, 13.0, 5.0, 4.0, 41.0, 30.0, 6.0);"
    )

    cursor.execute(
        "INSERT INTO balancesheet VALUES ('C1', 2024, 100.0, 900.0, 50.0, 1500.0);"
    )
    cursor.execute(
        "INSERT INTO balancesheet VALUES ('C1', 2019, 100.0, 500.0, 40.0, 800.0);"
    )
    cursor.execute(
        "INSERT INTO balancesheet VALUES ('C2', 2024, 50.0, 350.0, 100.0, 700.0);"
    )
    cursor.execute(
        "INSERT INTO balancesheet VALUES ('C2', 2019, 50.0, 200.0, 80.0, 400.0);"
    )

    cursor.execute("INSERT INTO cashflow VALUES ('C1', 2024, 250.0, -100.0, -50.0);")
    cursor.execute("INSERT INTO cashflow VALUES ('C1', 2019, 120.0, -80.0, -30.0);")
    cursor.execute("INSERT INTO cashflow VALUES ('C2', 2024, 60.0, -40.0, -20.0);")
    cursor.execute("INSERT INTO cashflow VALUES ('C2', 2019, 30.0, -20.0, -10.0);")

    cursor.execute(
        "INSERT INTO market_cap VALUES ('C1', 2024, 5000.0, 4900.0, 25.0, 4.0, 18.0, 1.5);"
    )
    cursor.execute(
        "INSERT INTO market_cap VALUES ('C2', 2024, 2000.0, 2100.0, 15.0, 2.0, 12.0, 2.0);"
    )

    cursor.execute("""
    INSERT INTO financial_ratios (
        company_id, year, net_profit_margin_pct, return_on_equity_pct, debt_to_equity, 
        free_cash_flow_cr, revenue_cagr_5yr, pat_cagr_5yr, cash_from_operations_cr
    ) VALUES ('C1', 2024, 20.0, 20.0, 0.05, 150.0, 14.87, 14.87, 250.0);
    """)
    cursor.execute("""
    INSERT INTO financial_ratios (
        company_id, year, net_profit_margin_pct, return_on_equity_pct, debt_to_equity, 
        free_cash_flow_cr, revenue_cagr_5yr, pat_cagr_5yr, cash_from_operations_cr
    ) VALUES ('C2', 2024, 14.0, 17.5, 0.25, 20.0, 10.76, 18.47, 60.0);
    """)

    conn.commit()
    conn.close()

    # Create configuration YAML
    config_file = str(tmp_path / "screener_config.yaml")
    with open(config_file, "w") as f:
        f.write("""
presets:
  quality_compounder:
    roe_min: 15.0
    de_max: 1.0
    fcf_min: 0.0
    revenue_cagr_5yr_min: 10.0
  value_pick:
    pe_max: 20.0
    pb_max: 3.0
    de_max: 2.0
    dividend_yield_min: 1.0
""")

    engine = ScreenerEngine(db_file, config_file)
    data = engine.load_data()

    assert data is not None
    assert len(data) >= 2

    c1_row = data[data["company_id"] == "C1"].iloc[0]
    # EBIT = PBT(240) + Interest(10) = 250. Capital Employed = Capital(100) + Reserves(900) + Borrowings(50) = 1050
    # ROCE = 250 / 1050 * 100 = 23.81%
    assert c1_row["roce_pct"] == pytest.approx(23.8095, abs=1e-3)
    assert "composite_quality_score" in data.columns


def test_screener_presets(tmp_path):
    db_file = str(tmp_path / "test_nifty100.db")
    create_mock_db(db_file)

    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO companies VALUES ('FIN1', 'Financial Company 1', 12.0, 10.0);"
    )
    cursor.execute(
        "INSERT INTO sectors VALUES ('FIN1', 'Financials', 'Banks', 8.0, 'Large Cap');"
    )
    cursor.execute(
        "INSERT INTO profitandloss VALUES ('FIN1', 2024, 2000.0, 400.0, 20.0, 100.0, 120.0, 380.0, 300.0, 30.0);"
    )
    cursor.execute(
        "INSERT INTO balancesheet VALUES ('FIN1', 2024, 200.0, 800.0, 1500.0, 3000.0);"
    )
    cursor.execute("INSERT INTO cashflow VALUES ('FIN1', 2024, 300.0, -50.0, -10.0);")
    cursor.execute(
        "INSERT INTO market_cap VALUES ('FIN1', 2024, 15000.0, 16000.0, 18.0, 2.5, 15.0, 1.2);"
    )
    cursor.execute("""
    INSERT INTO financial_ratios (
        company_id, year, net_profit_margin_pct, return_on_equity_pct, debt_to_equity, 
        free_cash_flow_cr, revenue_cagr_5yr, pat_cagr_5yr, cash_from_operations_cr, composite_quality_score
    ) VALUES ('FIN1', 2024, 15.0, 30.0, 1.5, 250.0, 12.0, 10.0, 300.0, 75.0);
    """)

    conn.commit()
    conn.close()

    config_file = str(tmp_path / "screener_config.yaml")
    with open(config_file, "w") as f:
        f.write("""
presets:
  quality_compounder:
    roe_min: 10.0
    de_max: 1.0
    fcf_min: 0.0
    revenue_cagr_5yr_min: 5.0
  value_pick:
    pe_max: 20.0
    pb_max: 3.0
    de_max: 1.0
    dividend_yield_min: 1.0
""")

    engine = ScreenerEngine(db_file, config_file)
    engine.load_data()

    res = engine.apply_preset("quality_compounder", year=2024)
    # Financial D/E skip check
    assert len(res) == 1
    assert res.iloc[0]["company_id"] == "FIN1"
