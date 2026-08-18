import pandas as pd


def calculate_free_cash_flow(operating_activity, investing_activity):
    """FCF = operating_activity + investing_activity."""
    if pd.isna(operating_activity) or pd.isna(investing_activity):
        return None
    return float(operating_activity + investing_activity)


def calculate_cfo_quality_score(cfo_pat_pairs):
    """
    CFO Quality Score = CFO / PAT ratio averaged over a rolling window (up to 5 years).
    cfo_pat_pairs is a list of (cfo, pat) tuples.
    Returns: (average_ratio, quality_label)
    - average_ratio > 1.0 -> 'High Quality'
    - 0.5 <= average_ratio <= 1.0 -> 'Moderate'
    - average_ratio < 0.5 -> 'Accrual Risk'
    """
    if not cfo_pat_pairs:
        return None, None

    ratios = []
    for cfo, pat in cfo_pat_pairs:
        if pd.isna(cfo) or pd.isna(pat) or pat == 0:
            continue
        ratios.append(float(cfo) / float(pat))

    if not ratios:
        return None, None

    avg_ratio = sum(ratios) / len(ratios)

    if avg_ratio > 1.0:
        label = "High Quality"
    elif 0.5 <= avg_ratio <= 1.0:
        label = "Moderate"
    else:
        label = "Accrual Risk"

    return avg_ratio, label


def calculate_capex_intensity(investing_activity, sales):
    """
    CapEx Intensity = abs(investing_activity) / sales * 100.
    Classifications:
    - < 3% -> 'Asset Light'
    - 3% to 8% (inclusive) -> 'Moderate'
    - > 8% -> 'Capital Intensive'
    """
    if pd.isna(investing_activity) or pd.isna(sales) or sales <= 0:
        return None, None

    intensity = (abs(investing_activity) / sales) * 100.0

    if intensity < 3.0:
        label = "Asset Light"
    elif 3.0 <= intensity <= 8.0:
        label = "Moderate"
    else:
        label = "Capital Intensive"

    return intensity, label


def calculate_fcf_conversion_rate(fcf, operating_profit):
    """FCF Conversion Rate = FCF / operating_profit * 100. None if operating_profit == 0."""
    if pd.isna(fcf) or pd.isna(operating_profit) or operating_profit == 0:
        return None
    return float(fcf) / float(operating_profit) * 100.0


def classify_capital_allocation(cfo, cfi, cff, quality_label):
    """
    Capital Allocation 8-pattern classifier based on sign of (CFO, CFI, CFF).
    + means >= 0, - means < 0.
    """
    if pd.isna(cfo) or pd.isna(cfi) or pd.isna(cff):
        return "Mixed"

    cfo_sign = "+" if cfo >= 0 else "-"
    cfi_sign = "+" if cfi >= 0 else "-"
    cff_sign = "+" if cff >= 0 else "-"

    signs = (cfo_sign, cfi_sign, cff_sign)

    if signs == ("+", "-", "-"):
        if quality_label == "High Quality":
            return "Shareholder Returns"
        else:
            return "Reinvestor"
    elif signs == ("+", "+", "-"):
        return "Liquidating Assets"
    elif signs == ("-", "+", "+"):
        return "Distress Signal"
    elif signs == ("-", "-", "+"):
        return "Growth Funded by Debt"
    elif signs == ("+", "+", "+"):
        return "Cash Accumulator"
    elif signs == ("-", "-", "-"):
        return "Pre-Revenue"
    elif signs == ("+", "-", "+"):
        return "Mixed"
    else:
        return "Mixed"


def run_cashflow_intelligence(db_path, output_dir):
    """
    Computes CFO quality, CapEx intensity, distress flags, deleveraging,
    and tracks year-over-year capital allocation pattern changes.
    Saves outputs to Excel and CSV files.
    """
    import os
    import sqlite3
    import pandas as pd
    import numpy as np
    from src.analytics.cagr import calculate_cagr

    os.makedirs(output_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Load records
    cf = pd.read_sql("SELECT * FROM cashflow ORDER BY company_id, year", conn)
    pl = pd.read_sql("SELECT * FROM profitandloss ORDER BY company_id, year", conn)
    bs = pd.read_sql("SELECT * FROM balancesheet ORDER BY company_id, year", conn)
    ratios = pd.read_sql(
        "SELECT * FROM financial_ratios ORDER BY company_id, year", conn
    )
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    companies = pd.read_sql("SELECT id FROM companies", conn)

    conn.close()

    sector_map = dict(zip(sectors["company_id"], sectors["broad_sector"]))
    company_ids = companies["id"].tolist()

    # Pre-process datasets into maps
    cf_dict = (
        cf.groupby("company_id")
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
    ratios_dict = (
        ratios.groupby("company_id")
        .apply(lambda d: d.set_index("year").to_dict("index"))
        .to_dict()
    )

    y24, y23, y22, y21, y20 = 2024, 2023, 2022, 2021, 2020

    records = []
    distress_alerts = []
    pattern_changes = []

    for c_id in company_ids:
        c_cf = cf_dict.get(c_id, {})
        c_pl = pl_dict.get(c_id, {})
        c_bs = bs_dict.get(c_id, {})
        c_ratios = ratios_dict.get(c_id, {})
        sector = sector_map.get(c_id, "")

        # 1. CFO Quality Score: average of CFO/PAT over 5 years (2020-2024)
        cfo_pat_pairs = []
        for yr in [y24, y23, y22, y21, y20]:
            cfo = c_cf.get(yr, {}).get("operating_activity")
            pat = c_pl.get(yr, {}).get("net_profit")
            if cfo is not None and pat is not None and pd.notna(cfo) and pd.notna(pat):
                cfo_pat_pairs.append((cfo, pat))

        q_score, q_label = calculate_cfo_quality_score(cfo_pat_pairs)

        # 2. CapEx Intensity: abs(investing_activity) / sales * 100 in latest year
        inv_24 = c_cf.get(y24, {}).get("investing_activity")
        sales_24 = c_pl.get(y24, {}).get("sales")
        capex_val, capex_label = calculate_capex_intensity(inv_24, sales_24)

        # 3. Distress Signal: CFO < 0 and CFF > 0 in 2024
        cfo_24 = c_cf.get(y24, {}).get("operating_activity", np.nan)
        cff_24 = c_cf.get(y24, {}).get("financing_activity", np.nan)
        cfi_24 = c_cf.get(y24, {}).get("investing_activity", np.nan)
        net_profit_24 = c_pl.get(y24, {}).get("net_profit", np.nan)

        distress_flag = 0
        if pd.notna(cfo_24) and pd.notna(cff_24):
            if cfo_24 < 0 and cff_24 > 0:
                distress_flag = 1
                distress_alerts.append(
                    {
                        "company_id": c_id,
                        "cfo_value": cfo_24,
                        "cff_value": cff_24,
                        "latest_net_profit": net_profit_24,
                    }
                )

        # 4. Deleveraging: CFF < 0 and borrowings declining YoY (2023 to 2024)
        borr_24 = c_bs.get(y24, {}).get("borrowings")
        borr_23 = c_bs.get(y23, {}).get("borrowings")
        deleveraging_flag = 0
        if cff_24 is not None and pd.notna(cff_24) and cff_24 < 0:
            if (
                borr_24 is not None
                and borr_23 is not None
                and pd.notna(borr_24)
                and pd.notna(borr_23)
            ):
                if borr_24 < borr_23:
                    deleveraging_flag = 1

        # 5. FCF CAGR 5yr: (start=2019, end=2024)
        fcf_19 = c_ratios.get(2019, {}).get("free_cash_flow_cr")
        fcf_24 = c_ratios.get(y24, {}).get("free_cash_flow_cr")
        fcf_cagr = np.nan
        if (
            fcf_19 is not None
            and fcf_24 is not None
            and pd.notna(fcf_19)
            and pd.notna(fcf_24)
        ):
            val, flag = calculate_cagr(fcf_19, fcf_24, 5)
            if val is not None:
                fcf_cagr = val

        # 6. FCF conversion in 2024: fcf / operating_profit * 100
        op_24 = c_pl.get(y24, {}).get("operating_profit")
        fcf_conv = calculate_fcf_conversion_rate(fcf_24, op_24)

        # 7. Capital Allocation Label in 2024
        alloc_label_24 = classify_capital_allocation(cfo_24, cfi_24, cff_24, q_label)

        # 8. Pattern transitions from 2023 to 2024
        cfo_23 = c_cf.get(y23, {}).get("operating_activity", np.nan)
        cfi_23 = c_cf.get(y23, {}).get("investing_activity", np.nan)
        cff_23 = c_cf.get(y23, {}).get("financing_activity", np.nan)
        alloc_label_23 = classify_capital_allocation(cfo_23, cfi_23, cff_23, q_label)

        if (
            alloc_label_23 != "Mixed"
            and alloc_label_24 != "Mixed"
            and alloc_label_23 != alloc_label_24
        ):
            pattern_changes.append(
                {
                    "company_id": c_id,
                    "pattern_2023": alloc_label_23,
                    "pattern_2024": alloc_label_24,
                }
            )

        records.append(
            {
                "company_id": c_id,
                "sector": sector,
                "cfo_quality_score": q_score,
                "cfo_quality_label": q_label,
                "capex_intensity_pct": capex_val,
                "capex_label": capex_label,
                "fcf_cagr_5yr": fcf_cagr,
                "fcf_conversion_pct": fcf_conv,
                "distress_flag": distress_flag,
                "deleveraging_flag": deleveraging_flag,
                "capital_allocation_label": alloc_label_24,
            }
        )

    # Save outputs
    # Excel Report
    intel_df = pd.DataFrame(records)
    excel_path = os.path.join(output_dir, "cashflow_intelligence.xlsx")
    intel_df.to_excel(excel_path, index=False)
    print(f"Cash flow intelligence saved to {excel_path} (Total rows: {len(intel_df)})")

    # Distress Alerts CSV
    distress_df = pd.DataFrame(distress_alerts)
    distress_path = os.path.join(output_dir, "distress_alerts.csv")
    distress_df.to_csv(distress_path, index=False)
    print(
        f"Distress alerts saved to {distress_path} (Total flagged: {len(distress_df)})"
    )

    # Pattern Changes CSV
    changes_df = pd.DataFrame(pattern_changes)
    changes_path = os.path.join(output_dir, "pattern_changes.csv")
    changes_df.to_csv(changes_path, index=False)
    print(
        f"Pattern changes logged to {changes_path} (Total transitions: {len(changes_df)})"
    )
