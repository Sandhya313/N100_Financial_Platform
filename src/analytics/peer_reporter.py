import sqlite3
import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font


def generate_peer_comparison_report(db_path, output_path, year=2024):
    """
    Generates peer_comparison.xlsx with 11 sheets (one per peer group).
    Each sheet contains the 10 values, 10 percentile ranks, benchmark highlighting,
    and median summary rows.
    """
    conn = sqlite3.connect(db_path)

    # 1. Load peer groups metadata
    # peer_groups has: id, peer_group_name, company_id, is_benchmark
    peer_groups_df = pd.read_sql("SELECT * FROM peer_groups", conn)

    # 2. Query metric values
    query = """
    SELECT 
        fr.company_id,
        c.company_name,
        fr.year,
        fr.return_on_equity_pct AS roe,
        (IFNULL(pl.profit_before_tax, 0) + IFNULL(pl.interest, 0)) AS ebit,
        (IFNULL(bs.equity_capital, 0) + IFNULL(bs.reserves, 0) + IFNULL(bs.borrowings, 0)) AS capital_employed,
        fr.net_profit_margin_pct AS npm,
        fr.debt_to_equity AS de,
        fr.free_cash_flow_cr AS fcf,
        fr.pat_cagr_5yr,
        fr.revenue_cagr_5yr,
        fr.eps_cagr_5yr,
        fr.interest_coverage AS icr,
        fr.asset_turnover
    FROM financial_ratios fr
    LEFT JOIN profitandloss pl ON fr.company_id = pl.company_id AND fr.year = pl.year
    LEFT JOIN balancesheet bs ON fr.company_id = bs.company_id AND fr.year = bs.year
    LEFT JOIN companies c ON fr.company_id = c.id
    WHERE fr.year = ?
    """

    metrics_df = pd.read_sql(query, conn, params=(year,))

    # Calculate roce
    metrics_df["roce"] = np.where(
        metrics_df["capital_employed"] > 0,
        (metrics_df["ebit"] / metrics_df["capital_employed"]) * 100.0,
        np.nan,
    )
    metrics_df = metrics_df.drop(columns=["ebit", "capital_employed"])

    # Load calculated percentiles
    percentiles_df = pd.read_sql(
        "SELECT * FROM peer_percentiles WHERE year = ?", conn, params=(year,)
    )

    conn.close()

    # Structure percentile ranks by company & metric
    # We want to pivot so we have columns like: company_id, roe_rank, roce_rank, etc.
    percentiles_pivot = percentiles_df.pivot(
        index="company_id", columns="metric", values="percentile_rank"
    )
    percentiles_pivot.columns = [f"{col}_pct_rank" for col in percentiles_pivot.columns]

    # Merge values and percentile ranks
    master_df = pd.merge(metrics_df, percentiles_pivot, on="company_id", how="left")

    # List of 10 metrics
    metrics_list = [
        "roe",
        "roce",
        "npm",
        "de",
        "fcf",
        "pat_cagr_5yr",
        "revenue_cagr_5yr",
        "eps_cagr_5yr",
        "icr",
        "asset_turnover",
    ]

    # Build columns list in alternating format: [metric1, metric1_pct_rank, metric2, metric2_pct_rank...]
    data_columns = []
    for m in metrics_list:
        data_columns.append(m)
        data_columns.append(f"{m}_pct_rank")

    all_columns = ["company_id", "company_name"] + data_columns

    # openpyxl fills and styles
    green_fill = PatternFill(
        start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"
    )  # >= 75th
    yellow_fill = PatternFill(
        start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"
    )  # 25th to 75th
    red_fill = PatternFill(
        start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"
    )  # <= 25th
    gold_fill = PatternFill(
        start_color="FFE699", end_color="FFE699", fill_type="solid"
    )  # Benchmark Row
    gray_fill = PatternFill(
        start_color="F2F2F2", end_color="F2F2F2", fill_type="solid"
    )  # Median Row

    font_style = Font(name="Segoe UI", size=10)
    bold_font = Font(name="Segoe UI", size=10, bold=True)
    header_font = Font(name="Segoe UI", size=11, bold=True)

    wb = Workbook()
    wb.remove(wb.active)  # Remove default sheet

    # Iterate over each peer group
    for pg_name, pg_group in peer_groups_df.groupby("peer_group_name"):
        ws = wb.create_sheet(title=pg_name[:30])  # excel limits sheet title to 31 chars

        # Filter master data for companies in this peer group
        companies_in_pg = pg_group["company_id"].unique()
        pg_data = master_df[master_df["company_id"].isin(companies_in_pg)].copy()

        # Map benchmark flag
        benchmark_map = dict(zip(pg_group["company_id"], pg_group["is_benchmark"]))
        pg_data["is_benchmark"] = pg_data["company_id"].map(benchmark_map)

        # Write headers
        ws.append(all_columns)
        for cell in ws[1]:
            cell.font = header_font

        # Write company rows
        for idx, row in pg_data[all_columns].iterrows():
            ws.append(row.replace({np.nan: None}).tolist())

        # Format rows
        for r_idx in range(2, ws.max_row + 1):
            c_id = ws.cell(row=r_idx, column=1).value
            is_bench = (
                str(benchmark_map.get(c_id, 0)) == "1"
                or benchmark_map.get(c_id, 0) is True
            )

            for c_idx in range(1, len(all_columns) + 1):
                cell = ws.cell(row=r_idx, column=c_idx)
                cell.font = font_style

                # Benchmark company row gets gold/amber background
                if is_bench:
                    cell.fill = gold_fill

                col_name = all_columns[c_idx - 1]
                val = cell.value

                # Check if it is a percentile rank column and apply green/yellow/red color-coding
                if col_name.endswith("_pct_rank") and val is not None:
                    # Ranks are from 0.0 to 1.0
                    if val >= 0.75:
                        cell.fill = green_fill
                    elif val <= 0.25:
                        cell.fill = red_fill
                    else:
                        cell.fill = yellow_fill

        # Add Median row at the bottom
        median_row = ["MEDIAN", "Peer Group Median"]
        for m in metrics_list:
            # Calculate median of values
            val_col_median = pg_data[m].median()
            median_row.append(
                float(val_col_median) if pd.notna(val_col_median) else None
            )

            # Median of percentiles (always around 0.5, but let's calculate it directly or put None)
            pct_col_median = pg_data[f"{m}_pct_rank"].median()
            median_row.append(
                float(pct_col_median) if pd.notna(pct_col_median) else None
            )

        ws.append(median_row)

        # Style the median row
        for c_idx in range(1, len(all_columns) + 1):
            cell = ws.cell(row=ws.max_row, column=c_idx)
            cell.font = bold_font
            cell.fill = gray_fill

        # Auto-fit column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = max(max_len + 3, 11)

    wb.save(output_path)
    print(f"Peer comparison report successfully exported to {output_path}")
