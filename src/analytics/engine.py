import os
import sqlite3
import pandas as pd
from src.analytics.ratios import (
    calculate_net_profit_margin,
    calculate_operating_profit_margin,
    calculate_return_on_equity,
    calculate_return_on_capital_employed,
    calculate_debt_to_equity,
    get_high_leverage_flag,
    calculate_interest_coverage_ratio,
    get_icr_warning_flag,
    calculate_asset_turnover,
)
from src.analytics.cagr import calculate_cagr
from src.analytics.cashflow_kpis import (
    calculate_free_cash_flow,
    calculate_cfo_quality_score,
    classify_capital_allocation,
)


def run_ratio_engine(db_path, output_dir):
    """
    Orchestrates the Financial Ratio Engine execution.
    Fetches database records, computes ratios, saves CSV/logs, and returns ratios DataFrame.
    """
    os.makedirs(output_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)

    # Load dataframes
    companies_df = pd.read_sql("SELECT * FROM companies", conn)
    sectors_df = pd.read_sql("SELECT * FROM sectors", conn)
    pl_df = pd.read_sql("SELECT * FROM profitandloss", conn)
    bs_df = pd.read_sql("SELECT * FROM balancesheet", conn)
    cf_df = pd.read_sql("SELECT * FROM cashflow", conn)

    conn.close()

    # Map sectors and companies for quick lookups
    sector_map = dict(zip(sectors_df["company_id"], sectors_df["broad_sector"]))
    comp_roce = dict(zip(companies_df["id"], companies_df["roce_percentage"]))
    comp_roe = dict(zip(companies_df["id"], companies_df["roe_percentage"]))
    comp_names = dict(zip(companies_df["id"], companies_df["company_name"]))

    # Helper index dictionaries for rolling lookups
    pl_indexed = pl_df.set_index(["company_id", "year"])
    bs_indexed = bs_df.set_index(["company_id", "year"])
    cf_indexed = cf_df.set_index(["company_id", "year"])

    computed_rows = []
    capital_allocation_rows = []
    edge_cases = []

    # We iterate over all unique (company_id, year) combinations in profitandloss
    all_pairs = sorted(pl_indexed.index.tolist())

    for company_id, year in all_pairs:
        # Get raw data for this year
        pl_row = (
            pl_indexed.loc[(company_id, year)]
            if (company_id, year) in pl_indexed.index
            else None
        )
        bs_row = (
            bs_indexed.loc[(company_id, year)]
            if (company_id, year) in bs_indexed.index
            else None
        )
        cf_row = (
            cf_indexed.loc[(company_id, year)]
            if (company_id, year) in cf_indexed.index
            else None
        )

        sector = sector_map.get(company_id, "Unknown")

        # 1. Profitability & Asset Metrics
        net_profit = pl_row["net_profit"] if pl_row is not None else None
        sales = pl_row["sales"] if pl_row is not None else None
        operating_profit = pl_row["operating_profit"] if pl_row is not None else None
        other_income = pl_row["other_income"] if pl_row is not None else None
        interest = pl_row["interest"] if pl_row is not None else None
        pbt = pl_row["profit_before_tax"] if pl_row is not None else None
        eps = pl_row["eps"] if pl_row is not None else None
        dividend_payout = pl_row["dividend_payout"] if pl_row is not None else None

        equity_capital = bs_row["equity_capital"] if bs_row is not None else None
        reserves = bs_row["reserves"] if bs_row is not None else None
        borrowings = bs_row["borrowings"] if bs_row is not None else None
        total_assets = bs_row["total_assets"] if bs_row is not None else None

        operating_activity = (
            cf_row["operating_activity"] if cf_row is not None else None
        )
        investing_activity = (
            cf_row["investing_activity"] if cf_row is not None else None
        )
        financing_activity = (
            cf_row["financing_activity"] if cf_row is not None else None
        )

        # Calculate Ratios
        npm = calculate_net_profit_margin(net_profit, sales)
        opm = calculate_operating_profit_margin(operating_profit, sales)
        roe = calculate_return_on_equity(net_profit, equity_capital, reserves)
        roce = calculate_return_on_capital_employed(
            pbt, interest, equity_capital, reserves, borrowings
        )

        # Leverage & Efficiency
        de = calculate_debt_to_equity(borrowings, equity_capital, reserves)
        high_lev_flag = get_high_leverage_flag(de, sector)
        icr = calculate_interest_coverage_ratio(
            operating_profit, other_income, interest
        )
        icr_label = "Debt Free" if (interest == 0 or pd.isna(interest)) else None
        icr_warn_flag = get_icr_warning_flag(icr)
        asset_turnover = calculate_asset_turnover(sales, total_assets)

        # Cash Flow & Capital Allocation
        fcf = calculate_free_cash_flow(operating_activity, investing_activity)
        capex = abs(investing_activity) if not pd.isna(investing_activity) else None

        # CFO Quality Score (rolling 5 years: Y-4 to Y)
        cfo_pat_history = []
        for y_hist in range(year - 4, year + 1):
            if (company_id, y_hist) in pl_indexed.index and (
                company_id,
                y_hist,
            ) in cf_indexed.index:
                hist_pl = pl_indexed.loc[(company_id, y_hist)]
                hist_cf = cf_indexed.loc[(company_id, y_hist)]
                cfo_pat_history.append(
                    (hist_cf["operating_activity"], hist_pl["net_profit"])
                )

        cfo_quality_ratio, quality_label = calculate_cfo_quality_score(cfo_pat_history)

        # Capital Allocation pattern
        pattern = classify_capital_allocation(
            operating_activity, investing_activity, financing_activity, quality_label
        )

        # Append Capital Allocation pattern records
        cfo_sign = (
            "+"
            if (operating_activity is not None and operating_activity >= 0)
            else "-" if operating_activity is not None else "N/A"
        )
        cfi_sign = (
            "+"
            if (investing_activity is not None and investing_activity >= 0)
            else "-" if investing_activity is not None else "N/A"
        )
        cff_sign = (
            "+"
            if (financing_activity is not None and financing_activity >= 0)
            else "-" if financing_activity is not None else "N/A"
        )

        capital_allocation_rows.append(
            {
                "company_id": company_id,
                "year": year,
                "cfo_sign": cfo_sign,
                "cfi_sign": cfi_sign,
                "cff_sign": cff_sign,
                "pattern_label": pattern,
            }
        )

        # 2. CAGR Engine calculations (5-year windows)
        # Fetch start values (Year - 5)
        sales_start = (
            pl_indexed.loc[(company_id, year - 5)]["sales"]
            if (company_id, year - 5) in pl_indexed.index
            else None
        )
        pat_start = (
            pl_indexed.loc[(company_id, year - 5)]["net_profit"]
            if (company_id, year - 5) in pl_indexed.index
            else None
        )
        eps_start = (
            pl_indexed.loc[(company_id, year - 5)]["eps"]
            if (company_id, year - 5) in pl_indexed.index
            else None
        )

        rev_cagr, rev_flag = calculate_cagr(sales_start, sales, 5)
        pat_cagr, pat_flag = calculate_cagr(pat_start, net_profit, 5)
        eps_cagr, eps_flag = calculate_cagr(eps_start, eps, 5)

        # Book Value per share mathematical fallback
        # book_value_per_share = Total Equity * EPS / Net Profit
        bvps = None
        if (
            not pd.isna(equity_capital)
            and not pd.isna(reserves)
            and not pd.isna(eps)
            and not pd.isna(net_profit)
            and net_profit != 0
        ):
            bvps = float(equity_capital + reserves) * float(eps) / float(net_profit)

        # Append computed row
        computed_rows.append(
            {
                "company_id": company_id,
                "year": year,
                "net_profit_margin_pct": npm,
                "operating_profit_margin_pct": opm,
                "return_on_equity_pct": roe,
                "debt_to_equity": de,
                "interest_coverage": icr,
                "asset_turnover": asset_turnover,
                "free_cash_flow_cr": fcf,
                "capex_cr": capex,
                "earnings_per_share": eps,
                "book_value_per_share": bvps,
                "dividend_payout_ratio_pct": dividend_payout,
                "total_debt_cr": borrowings,
                "cash_from_operations_cr": operating_activity,
                "revenue_cagr_5yr": rev_cagr,
                "revenue_cagr_5yr_flag": rev_flag,
                "pat_cagr_5yr": pat_cagr,
                "pat_cagr_5yr_flag": pat_flag,
                "eps_cagr_5yr": eps_cagr,
                "eps_cagr_5yr_flag": eps_flag,
                "icr_label": icr_label,
                "high_leverage_flag": 1 if high_lev_flag else 0,
                "icr_warning_flag": 1 if icr_warn_flag else 0,
                "composite_quality_score": quality_label,
            }
        )

        # 3. Anomalies checks (Day 13)
        # Check against pre-computed values for the year 2024
        if year == 2024:
            source_roce = comp_roce.get(company_id)
            if source_roce is not None and roce is not None:
                diff_roce = abs(roce - source_roce)
                if diff_roce > 5.0:
                    category = (
                        "formula discrepancy"
                        if diff_roce < 15.0
                        else "data source issue"
                    )
                    edge_cases.append(
                        f"[ROCE Anomaly] Company: {company_id} ({comp_names.get(company_id, '')}) | "
                        f"Computed ROCE: {roce:.2f}%, Source ROCE: {source_roce:.2f}% | "
                        f"Category: {category} | Diff: {diff_roce:.2f}%"
                    )

            source_roe = comp_roe.get(company_id)
            if source_roe is not None and roe is not None:
                # Handle TCS type source value anomalies (expressed as ratio 0.52 vs 52%)
                if source_roe <= 1.0 and roe > 5.0:
                    edge_cases.append(
                        f"[ROE Anomaly] Company: {company_id} ({comp_names.get(company_id, '')}) | "
                        f"Computed ROE: {roe:.2f}%, Source ROE: {source_roe:.4f} (expressed as ratio) | "
                        f"Category: data source issue | Scale Mismatch"
                    )
                else:
                    diff_roe = abs(roe - source_roe)
                    if diff_roe > 5.0:
                        category = (
                            "formula discrepancy"
                            if diff_roe < 15.0
                            else "data source issue"
                        )
                        edge_cases.append(
                            f"[ROE Anomaly] Company: {company_id} ({comp_names.get(company_id, '')}) | "
                            f"Computed ROE: {roe:.2f}%, Source ROE: {source_roe:.2f}% | "
                            f"Category: {category} | Diff: {diff_roe:.2f}%"
                        )

    # Save Capital Allocation CSV
    cap_alloc_df = pd.DataFrame(capital_allocation_rows)
    cap_alloc_path = os.path.join(output_dir, "capital_allocation.csv")
    cap_alloc_df.to_csv(cap_alloc_path, index=False)
    print(f"Capital allocation patterns saved to {cap_alloc_path}")

    # Save Edge Cases Log
    log_path = os.path.join(output_dir, "ratio_edge_cases.log")
    with open(log_path, "w") as log_f:
        log_f.write("=== Nifty100 Ratio Edge Cases & Anomalies Log ===\n\n")
        if edge_cases:
            for case in edge_cases:
                log_f.write(case + "\n")
        else:
            log_f.write("No major ROCE/ROE anomalies found.\n")
    print(f"Ratio edge cases logged to {log_path} (Total logged: {len(edge_cases)})")

    return pd.DataFrame(computed_rows)
