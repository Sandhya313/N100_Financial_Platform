import os
import sqlite3
import pandas as pd
import numpy as np


def run_valuation_module(db_path, output_dir):
    """
    Computes valuation multiples, FCF yield, sector-relative PE benchmarks,
    and caution/discount/fair flags for all 92 companies.
    Exports reports to Excel and CSV.
    """
    conn = sqlite3.connect(db_path)

    # Load database records
    mcap_df = pd.read_sql("SELECT * FROM market_cap", conn)
    ratios_df = pd.read_sql("SELECT * FROM financial_ratios", conn)
    sectors_df = pd.read_sql("SELECT * FROM sectors", conn)
    companies_df = pd.read_sql("SELECT * FROM companies", conn)

    conn.close()

    # Filter data for latest year (2024)
    mcap_latest = mcap_df[mcap_df["year"] == 2024].copy()
    ratios_latest = ratios_df[ratios_df["year"] == 2024].copy()

    # Combine dataframes
    merged = pd.merge(
        companies_df[["id", "company_name"]],
        sectors_df[["company_id", "broad_sector"]],
        left_on="id",
        right_on="company_id",
        how="left",
    )
    merged = pd.merge(
        merged,
        mcap_latest[
            ["company_id", "market_cap_crore", "pe_ratio", "pb_ratio", "ev_ebitda"]
        ],
        on="company_id",
        how="left",
    )
    merged = pd.merge(
        merged,
        ratios_latest[["company_id", "free_cash_flow_cr"]],
        on="company_id",
        how="left",
    )

    # 1. Compute FCF Yield: FCF / Market Cap * 100
    merged["FCF_yield_pct"] = np.where(
        (merged["market_cap_crore"] > 0) & pd.notna(merged["free_cash_flow_cr"]),
        (merged["free_cash_flow_cr"] / merged["market_cap_crore"]) * 100.0,
        np.nan,
    )

    # 2. Compute sector median P/E for broad sectors (2024)
    sector_medians = merged.groupby("broad_sector")["pe_ratio"].median().to_dict()
    merged["sector_median_pe"] = merged["broad_sector"].map(sector_medians)

    # 3. Compute 5-Yr median P/E for each company (years 2020-2024)
    mcap_5yr = mcap_df[(mcap_df["year"] >= 2020) & (mcap_df["year"] <= 2024)]
    pe_5yr_median = mcap_5yr.groupby("company_id")["pe_ratio"].median().to_dict()
    merged["5yr_median_PE"] = merged["company_id"].map(pe_5yr_median)

    # 4. Compute PE vs sector median percentage
    merged["PE_vs_sector_median_pct"] = np.where(
        (merged["sector_median_pe"] > 0) & pd.notna(merged["pe_ratio"]),
        ((merged["pe_ratio"] - merged["sector_median_pe"]) / merged["sector_median_pe"])
        * 100.0,
        np.nan,
    )

    # 5. Apply valuation flags (Caution, Discount, Fair)
    # Caution: PE > sector_median * 1.5
    # Discount: PE < sector_median * 0.7
    # Fair: otherwise
    conditions = [
        merged["pe_ratio"] > (merged["sector_median_pe"] * 1.5),
        merged["pe_ratio"] < (merged["sector_median_pe"] * 0.7),
    ]
    choices = ["Caution", "Discount"]
    merged["flag"] = np.select(conditions, choices, default="Fair")

    # Exclude flags for missing P/E values
    merged.loc[
        pd.isna(merged["pe_ratio"]) | pd.isna(merged["sector_median_pe"]), "flag"
    ] = "Fair"

    # Select final valuation summary columns
    valuation_summary = merged[
        [
            "company_id",
            "company_name",
            "broad_sector",
            "pe_ratio",
            "pb_ratio",
            "ev_ebitda",
            "FCF_yield_pct",
            "5yr_median_PE",
            "PE_vs_sector_median_pct",
            "flag",
        ]
    ].rename(
        columns={
            "broad_sector": "sector",
            "pe_ratio": "P/E",
            "pb_ratio": "P/B",
            "ev_ebitda": "EV/EBITDA",
        }
    )

    # Export summary report to Excel
    os.makedirs(output_dir, exist_ok=True)
    summary_path = os.path.join(output_dir, "valuation_summary.xlsx")
    valuation_summary.to_excel(summary_path, index=False)
    print(
        f"Valuation summary exported to {summary_path} (Total rows: {len(valuation_summary)})"
    )

    # Export valuation caution/discount flags to CSV
    flags_df = valuation_summary[
        valuation_summary["flag"].isin(["Caution", "Discount"])
    ]
    flags_path = os.path.join(output_dir, "valuation_flags.csv")
    flags_df.to_csv(flags_path, index=False)
    print(
        f"Valuation flags exported to {flags_path} (Caution/Discount rows: {len(flags_df)})"
    )
