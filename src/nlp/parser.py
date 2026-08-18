import os
import re
import sqlite3
import pandas as pd
import numpy as np


def run_analysis_parser(db_path, output_dir):
    """
    Parses analysis text growth metrics using regex,
    cross-validates 5yr CAGR figures against financial_ratios,
    and logs failures/divergences.
    """
    os.makedirs(output_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Load analysis records
    analysis_df = pd.read_sql("SELECT * FROM analysis", conn)

    # Load computed ratios for validation (latest year 2024)
    ratios_df = pd.read_sql(
        "SELECT company_id, revenue_cagr_5yr, pat_cagr_5yr FROM financial_ratios WHERE year = 2024",
        conn,
    )
    conn.close()

    parsed_rows = []
    failure_rows = []

    # Regex pattern: (number) Years: (value)%
    pattern = re.compile(r"(\d+)\s*Years?:?\s*([\d.]+)%")

    metric_fields = [
        "compounded_sales_growth",
        "compounded_profit_growth",
        "stock_price_cagr",
        "roe",
    ]

    for _, row in analysis_df.iterrows():
        c_id = row["company_id"]
        for field in metric_fields:
            text = row[field]
            if pd.isna(text) or not str(text).strip():
                continue

            matches = pattern.findall(str(text))
            if not matches:
                # If field has text but no regex matches, record it as a failure
                failure_rows.append(
                    {
                        "company_id": c_id,
                        "metric_type": field,
                        "raw_text": str(text).strip(),
                    }
                )
            else:
                for period, val in matches:
                    parsed_rows.append(
                        {
                            "company_id": c_id,
                            "metric_type": field,
                            "period_years": int(period),
                            "value_pct": float(val),
                        }
                    )

    # Save parsed metrics
    parsed_df = pd.DataFrame(parsed_rows)
    parsed_path = os.path.join(output_dir, "analysis_parsed.csv")
    parsed_df.to_csv(parsed_path, index=False)
    print(f"Parsed metrics saved to {parsed_path} (Total records: {len(parsed_df)})")

    # Save failures
    failures_df = pd.DataFrame(failure_rows)
    failures_path = os.path.join(output_dir, "parse_failures.csv")
    failures_df.to_csv(failures_path, index=False)
    print(
        f"Parse failures logged to {failures_path} (Total failures: {len(failures_df)})"
    )

    # Cross-validation against Ratio Engine
    # Map ratios for validation
    rev_cagr_map = dict(zip(ratios_df["company_id"], ratios_df["revenue_cagr_5yr"]))
    pat_cagr_map = dict(zip(ratios_df["company_id"], ratios_df["pat_cagr_5yr"]))

    divergence_logs = []

    for _, row in parsed_df.iterrows():
        c_id = row["company_id"]
        m_type = row["metric_type"]
        period = row["period_years"]
        parsed_val = row["value_pct"]

        if period == 5:
            if m_type == "compounded_sales_growth":
                comp_val = rev_cagr_map.get(c_id)
                if comp_val is not None and pd.notna(comp_val):
                    diff = abs(parsed_val - comp_val)
                    if diff > 5.0:
                        divergence_logs.append(
                            f"Divergence [Sales Growth] for {c_id}: Parsed = {parsed_val}%, Computed = {comp_val:.2f}% (Diff: {diff:.2f}%)"
                        )
            elif m_type == "compounded_profit_growth":
                comp_val = pat_cagr_map.get(c_id)
                if comp_val is not None and pd.notna(comp_val):
                    diff = abs(parsed_val - comp_val)
                    if diff > 5.0:
                        divergence_logs.append(
                            f"Divergence [Profit Growth] for {c_id}: Parsed = {parsed_val}%, Computed = {comp_val:.2f}% (Diff: {diff:.2f}%)"
                        )

    # Write divergence log
    divergence_path = os.path.join(output_dir, "cagr_divergence.log")
    with open(divergence_path, "w") as f:
        f.write(
            "\n".join(divergence_logs)
            if divergence_logs
            else "No CAGR divergences > 5% detected.\n"
        )
    print(
        f"CAGR cross-validation complete. Divergences written to {divergence_path} (Total flagged: {len(divergence_logs)})"
    )


if __name__ == "__main__":
    run_analysis_parser("db/nifty100.db", "output")
