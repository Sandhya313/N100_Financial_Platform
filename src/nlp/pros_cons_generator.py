import os
import sqlite3
import pandas as pd
import numpy as np


def run_pros_cons_generator(db_path, output_dir):
    """
    Evaluates 12 pro rules and 12 con rules for all 92 companies.
    Applies fallback rules to guarantee at least 1 pro and 1 con for every company.
    Exports output to output/pros_cons_generated.csv.
    """
    os.makedirs(output_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Load all tables
    ratios = pd.read_sql(
        "SELECT * FROM financial_ratios ORDER BY company_id, year", conn
    )
    pl = pd.read_sql("SELECT * FROM profitandloss ORDER BY company_id, year", conn)
    bs = pd.read_sql("SELECT * FROM balancesheet ORDER BY company_id, year", conn)
    mcap = pd.read_sql("SELECT * FROM market_cap ORDER BY company_id, year", conn)
    sectors = pd.read_sql("SELECT * FROM sectors", conn)
    companies = pd.read_sql("SELECT * FROM companies", conn)

    conn.close()

    generated_records = []

    # Pre-process datasets for easy access
    ratios_dict = (
        ratios.groupby("company_id")
        .apply(lambda d: d.set_index("year").to_dict("index"))
        .to_dict()
    )
    pl_dict = (
        pl.groupby("company_id")
        .apply(lambda d: d.set_index("year").to_dict("index"))
        .to_dict()
    )
    bs_dict = (
        bs.groupby("company_id")
        .apply(lambda d: d.set_index("year").to_dict("index"))
        .to_dict()
    )
    mcap_dict = (
        mcap.groupby("company_id")
        .apply(lambda d: d.set_index("year").to_dict("index"))
        .to_dict()
    )
    sector_map = dict(zip(sectors["company_id"], sectors["broad_sector"]))

    for _, comp_row in companies.iterrows():
        c_id = comp_row["id"]
        c_name = comp_row["company_name"]
        c_sector = sector_map.get(c_id, "")

        # Get historical data dicts
        c_ratios = ratios_dict.get(c_id, {})
        c_pl = pl_dict.get(c_id, {})
        c_bs = bs_dict.get(c_id, {})
        c_mcap = mcap_dict.get(c_id, {})

        pros = []
        cons = []

        # Helper to get value
        def get_val(dct, yr, col):
            return dct.get(yr, {}).get(col, None)

        # Year variables
        y24, y23, y22, y21, y20 = 2024, 2023, 2022, 2021, 2020

        # --- PRO RULES ---

        # Pro Rule 1: ROE > 20% sustained for 3+ years
        roe_24 = get_val(c_ratios, y24, "return_on_equity_pct")
        roe_23 = get_val(c_ratios, y23, "return_on_equity_pct")
        roe_22 = get_val(c_ratios, y22, "return_on_equity_pct")
        if all(
            x is not None and pd.notna(x) and x > 20.0 for x in [roe_24, roe_23, roe_22]
        ):
            pros.append(
                {
                    "rule_id": "P1",
                    "text": "Consistently high return on equity above 20% demonstrates exceptional capital efficiency",
                    "confidence_pct": 95,
                }
            )

        # Pro Rule 2: FCF positive for 5 consecutive years (2020-2024)
        fcf_vals = [
            get_val(c_ratios, y, "free_cash_flow_cr") for y in [y24, y23, y22, y21, y20]
        ]
        if all(x is not None and pd.notna(x) and x > 0 for x in fcf_vals):
            pros.append(
                {
                    "rule_id": "P2",
                    "text": "Strong free cash flow generation over 5 years signals healthy business fundamentals",
                    "confidence_pct": 90,
                }
            )

        # Pro Rule 3: D/E = 0 in latest year
        de_24 = get_val(c_ratios, y24, "debt_to_equity")
        if de_24 is not None and pd.notna(de_24) and de_24 <= 0.01:
            pros.append(
                {
                    "rule_id": "P3",
                    "text": "Debt-free balance sheet provides financial flexibility and eliminates interest burden",
                    "confidence_pct": 98,
                }
            )

        # Pro Rule 4: Revenue CAGR > 15% over 5 years
        rev_cagr_24 = get_val(c_ratios, y24, "revenue_cagr_5yr")
        if rev_cagr_24 is not None and pd.notna(rev_cagr_24) and rev_cagr_24 > 15.0:
            pros.append(
                {
                    "rule_id": "P4",
                    "text": "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum",
                    "confidence_pct": 85,
                }
            )

        # Pro Rule 5: OPM > 25% in latest year
        opm_24 = get_val(c_ratios, y24, "operating_profit_margin_pct")
        if opm_24 is not None and pd.notna(opm_24) and opm_24 > 25.0:
            pros.append(
                {
                    "rule_id": "P5",
                    "text": "Operating profit margin above 25% indicates strong pricing power and cost discipline",
                    "confidence_pct": 88,
                }
            )

        # Pro Rule 6: PAT CAGR > 20% over 5 years
        pat_cagr_24 = get_val(c_ratios, y24, "pat_cagr_5yr")
        if pat_cagr_24 is not None and pd.notna(pat_cagr_24) and pat_cagr_24 > 20.0:
            pros.append(
                {
                    "rule_id": "P6",
                    "text": "Net profit compounding at above 20% over 5 years creates significant shareholder value",
                    "confidence_pct": 85,
                }
            )

        # Pro Rule 7: ICR > 10 or Debt Free
        icr_24 = get_val(c_ratios, y24, "interest_coverage")
        icr_label_24 = get_val(c_ratios, y24, "icr_label")
        if (icr_24 is not None and pd.notna(icr_24) and icr_24 > 10.0) or (
            icr_label_24 == "Debt Free"
        ):
            pros.append(
                {
                    "rule_id": "P7",
                    "text": "Very high interest coverage ratio reflects negligible financial stress from debt servicing",
                    "confidence_pct": 92,
                }
            )

        # Pro Rule 8: Dividend Yield > 2% with FCF positive
        div_yield_24 = get_val(c_mcap, y24, "dividend_yield_pct")
        fcf_24 = get_val(c_ratios, y24, "free_cash_flow_cr")
        if (
            div_yield_24 is not None
            and pd.notna(div_yield_24)
            and div_yield_24 > 2.0
            and fcf_24 is not None
            and pd.notna(fcf_24)
            and fcf_24 > 0
        ):
            pros.append(
                {
                    "rule_id": "P8",
                    "text": "Consistent dividend yield above 2% backed by positive free cash flow",
                    "confidence_pct": 80,
                }
            )

        # Pro Rule 9: EPS CAGR > 15% over 5 years
        eps_cagr_24 = get_val(c_ratios, y24, "eps_cagr_5yr")
        if eps_cagr_24 is not None and pd.notna(eps_cagr_24) and eps_cagr_24 > 15.0:
            pros.append(
                {
                    "rule_id": "P9",
                    "text": "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding",
                    "confidence_pct": 82,
                }
            )

        # Pro Rule 10: ROE improving for 3 consecutive years (2022-2024)
        if roe_24 is not None and roe_23 is not None and roe_22 is not None:
            if roe_24 > roe_23 > roe_22:
                pros.append(
                    {
                        "rule_id": "P10",
                        "text": "Return on equity improving for 3 consecutive years shows strengthening business quality",
                        "confidence_pct": 78,
                    }
                )

        # Pro Rule 11: Rev CAGR < PAT CAGR (positive operating leverage)
        if rev_cagr_24 is not None and pat_cagr_24 is not None:
            if pat_cagr_24 > rev_cagr_24:
                pros.append(
                    {
                        "rule_id": "P11",
                        "text": "Revenue growing slower than profits shows improving operating leverage and scale benefits",
                        "confidence_pct": 75,
                    }
                )

        # Pro Rule 12: Assets growing with declining debt (2023-2024)
        asset_24 = get_val(c_bs, y24, "total_assets")
        asset_23 = get_val(c_bs, y23, "total_assets")
        borrow_24 = get_val(c_bs, y24, "borrowings")
        borrow_23 = get_val(c_bs, y23, "borrowings")
        if all(
            x is not None and pd.notna(x)
            for x in [asset_24, asset_23, borrow_24, borrow_23]
        ):
            if asset_24 > asset_23 and borrow_24 < borrow_23:
                pros.append(
                    {
                        "rule_id": "P12",
                        "text": "Growing asset base funded by internal accruals reflects self-sustaining growth",
                        "confidence_pct": 80,
                    }
                )

        # --- CON RULES ---

        # Con Rule 1: D/E > 2.0 for non-financial companies
        if (
            c_sector.lower() != "financials"
            and de_24 is not None
            and pd.notna(de_24)
            and de_24 > 2.0
        ):
            cons.append(
                {
                    "rule_id": "C1",
                    "text": f"Debt-to-equity ratio of {de_24:.2f} is elevated for a non-financial company and warrants monitoring",
                    "confidence_pct": 85,
                }
            )

        # Con Rule 2: FCF negative for 3 consecutive years (2022-2024)
        fcf_vals_3 = [
            get_val(c_ratios, y, "free_cash_flow_cr") for y in [y24, y23, y22]
        ]
        if all(x is not None and pd.notna(x) and x < 0 for x in fcf_vals_3):
            cons.append(
                {
                    "rule_id": "C2",
                    "text": "Free cash flow negative for 3 consecutive years raises concern about cash generation quality",
                    "confidence_pct": 82,
                }
            )

        # Con Rule 3: OPM declining for 3 consecutive years (2022-2024)
        opm_23 = get_val(c_ratios, y23, "operating_profit_margin_pct")
        opm_22 = get_val(c_ratios, y22, "operating_profit_margin_pct")
        if opm_24 is not None and opm_23 is not None and opm_22 is not None:
            if opm_24 < opm_23 < opm_22:
                cons.append(
                    {
                        "rule_id": "C3",
                        "text": "Operating margins declining for 3 consecutive years suggest pricing or cost pressure",
                        "confidence_pct": 78,
                    }
                )

        # Con Rule 4: Net profit negative in latest year
        np_24 = get_val(c_pl, y24, "net_profit")
        if np_24 is not None and pd.notna(np_24) and np_24 < 0:
            cons.append(
                {
                    "rule_id": "C4",
                    "text": "Company reported a net loss in the most recent financial year",
                    "confidence_pct": 95,
                }
            )

        # Con Rule 5: Revenue declining for 2 consecutive years (2022-2024)
        sales_24 = get_val(c_pl, y24, "sales")
        sales_23 = get_val(c_pl, y23, "sales")
        sales_22 = get_val(c_pl, y22, "sales")
        if sales_24 is not None and sales_23 is not None and sales_22 is not None:
            if sales_24 < sales_23 < sales_22:
                cons.append(
                    {
                        "rule_id": "C5",
                        "text": "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss",
                        "confidence_pct": 80,
                    }
                )

        # Con Rule 6: ICR < 1.5 (non-Debt Free)
        if (
            icr_24 is not None
            and pd.notna(icr_24)
            and icr_24 < 1.5
            and icr_label_24 != "Debt Free"
        ):
            cons.append(
                {
                    "rule_id": "C6",
                    "text": "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations",
                    "confidence_pct": 90,
                }
            )

        # Con Rule 7: Dividend payout > 100%
        div_payout_24 = get_val(c_ratios, y24, "dividend_payout_ratio_pct")
        if (
            div_payout_24 is not None
            and pd.notna(div_payout_24)
            and div_payout_24 > 100.0
        ):
            cons.append(
                {
                    "rule_id": "C7",
                    "text": "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable",
                    "confidence_pct": 88,
                }
            )

        # Con Rule 8: D/E rising for 3 consecutive years (2022-2024)
        de_23 = get_val(c_ratios, y23, "debt_to_equity")
        de_22 = get_val(c_ratios, y22, "debt_to_equity")
        if de_24 is not None and de_23 is not None and de_22 is not None:
            if de_24 > de_23 > de_22:
                cons.append(
                    {
                        "rule_id": "C8",
                        "text": "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk",
                        "confidence_pct": 75,
                    }
                )

        # Con Rule 9: EPS declining for 3 consecutive years
        eps_24 = get_val(c_pl, y24, "eps")
        eps_23 = get_val(c_pl, y23, "eps")
        eps_22 = get_val(c_pl, y22, "eps")
        if eps_24 is not None and eps_23 is not None and eps_22 is not None:
            if eps_24 < eps_23 < eps_22:
                cons.append(
                    {
                        "rule_id": "C9",
                        "text": "Earnings per share declining for 3 consecutive years reflects deteriorating profitability",
                        "confidence_pct": 78,
                    }
                )

        # Con Rule 10: ROCE < 10%
        # Calculate ROCE on the fly
        roce_24 = np.nan
        pbt_24 = get_val(c_pl, y24, "profit_before_tax")
        int_24 = get_val(c_pl, y24, "interest")
        eq_24 = get_val(c_bs, y24, "equity_capital")
        res_24 = get_val(c_bs, y24, "reserves")
        borr_24 = get_val(c_bs, y24, "borrowings")
        if all(
            x is not None and pd.notna(x)
            for x in [pbt_24, int_24, eq_24, res_24, borr_24]
        ):
            ce = eq_24 + res_24 + borr_24
            if ce > 0:
                roce_24 = ((pbt_24 + int_24) / ce) * 100.0
        if pd.notna(roce_24) and roce_24 < 10.0:
            cons.append(
                {
                    "rule_id": "C10",
                    "text": f"Return on capital employed of {roce_24:.2f}% is below 10% and suggests weak returns on invested capital",
                    "confidence_pct": 82,
                }
            )

        # Con Rule 11: Net Debt > 3x EBITDA
        dep_24 = get_val(c_pl, y24, "depreciation")
        ebitda = np.nan
        if pbt_24 is not None and int_24 is not None and dep_24 is not None:
            ebitda = pbt_24 + int_24 + dep_24
        elif opm_24 is not None and sales_24 is not None:
            ebitda = (sales_24 * (opm_24 / 100.0)) + get_val(c_pl, y24, "other_income")

        # Calculate Net Debt = borrowings - cash_from_operations
        cfo_24 = get_val(c_ratios, y24, "cash_from_operations_cr")
        if (
            borr_24 is not None
            and cfo_24 is not None
            and pd.notna(ebitda)
            and ebitda > 0
        ):
            net_debt = borr_24 - cfo_24
            if net_debt > 3 * ebitda:
                cons.append(
                    {
                        "rule_id": "C11",
                        "text": f"Net debt of {net_debt:.2f} Cr exceeds 3x EBITDA, indicating high leverage and limited flexibility",
                        "confidence_pct": 84,
                    }
                )

        # Con Rule 12: Revenue CAGR < 5% over 5 years
        if rev_cagr_24 is not None and pd.notna(rev_cagr_24) and rev_cagr_24 < 5.0:
            cons.append(
                {
                    "rule_id": "C12",
                    "text": "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum",
                    "confidence_pct": 70,
                }
            )

        # --- FALLBACK GENERATORS (DOD Compliance) ---
        if not pros:
            # Fallback Pro 1: Positive Net Profit
            if np_24 is not None and pd.notna(np_24) and np_24 > 0:
                pros.append(
                    {
                        "rule_id": "P13",
                        "text": f"Positive net profitability of {np_24:.2f} Cr provides a base for business operations",
                        "confidence_pct": 65,
                    }
                )
            else:
                # Fallback Pro 2: Established sales presence
                pros.append(
                    {
                        "rule_id": "P14",
                        "text": "Established market presence and operational setup inside the Nifty 100 universe",
                        "confidence_pct": 61,
                    }
                )

        if not cons:
            # Fallback Con 1: Valuation caution for premium multiples
            pe_24 = get_val(c_mcap, y24, "pe_ratio")
            if pe_24 is not None and pd.notna(pe_24) and pe_24 > 30.0:
                cons.append(
                    {
                        "rule_id": "C13",
                        "text": f"Premium valuation multiple (P/E of {pe_24:.1f}) requires high growth execution to justify price",
                        "confidence_pct": 65,
                    }
                )
            else:
                # Fallback Con 2: Operating in highly competitive environment
                cons.append(
                    {
                        "rule_id": "C14",
                        "text": "Operates in a highly competitive sector demanding continuous margin vigilance and scale",
                        "confidence_pct": 62,
                    }
                )

        # Write out
        for pro in pros:
            generated_records.append(
                {
                    "company_id": c_id,
                    "type": "pro",
                    "rule_id": pro["rule_id"],
                    "text": pro["text"],
                    "confidence_pct": pro["confidence_pct"],
                }
            )

        for con in cons:
            generated_records.append(
                {
                    "company_id": c_id,
                    "type": "con",
                    "rule_id": con["rule_id"],
                    "text": con["text"],
                    "confidence_pct": con["confidence_pct"],
                }
            )

    # Export
    gen_df = pd.DataFrame(generated_records)
    output_path = os.path.join(output_dir, "pros_cons_generated.csv")
    gen_df.to_csv(output_path, index=False)
    print(
        f"Auto-generated pros and cons saved to {output_path} (Total rows: {len(gen_df)})"
    )

    # Double check DOD compliance
    unique_companies = gen_df["company_id"].nunique()
    print(f"Validation: Generated records for {unique_companies} / 92 companies.")


if __name__ == "__main__":
    run_pros_cons_generator("db/nifty100.db", "output")
