import sqlite3
import pandas as pd
import numpy as np


def compute_peer_percentiles(db_path):
    """
    Computes percentile rankings for 10 metrics within each of the 11 peer groups.
    Populates the peer_percentiles table in SQLite database.
    """
    conn = sqlite3.connect(db_path)

    # 1. Load peer groups mapping
    # Columns: id, peer_group_name, company_id, is_benchmark
    try:
        peer_groups_df = pd.read_sql("SELECT * FROM peer_groups", conn)
    except Exception as e:
        print(f"Error loading peer groups: {e}")
        conn.close()
        return

    # Get set of all companies with peer group assigned
    companies_with_peer = set(peer_groups_df["company_id"].unique())

    # 2. Query financial metrics
    # We join financial_ratios, profitandloss, and balancesheet to get all 10 metrics
    query = """
    SELECT 
        fr.company_id,
        fr.year,
        fr.return_on_equity_pct AS roe,
        -- ROCE computation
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
    """

    metrics_df = pd.read_sql(query, conn)

    # Calculate roce
    metrics_df["roce"] = np.where(
        metrics_df["capital_employed"] > 0,
        (metrics_df["ebit"] / metrics_df["capital_employed"]) * 100.0,
        np.nan,
    )

    # Drop ebit and capital_employed as they were intermediate
    metrics_df = metrics_df.drop(columns=["ebit", "capital_employed"])

    # List of metrics to rank
    metrics_to_rank = {
        "roe": "higher",
        "roce": "higher",
        "npm": "higher",
        "de": "lower",
        "fcf": "higher",
        "pat_cagr_5yr": "higher",
        "revenue_cagr_5yr": "higher",
        "eps_cagr_5yr": "higher",
        "icr": "higher",
        "asset_turnover": "higher",
    }

    insert_rows = []

    # Group by peer group name
    for pg_name, pg_group in peer_groups_df.groupby("peer_group_name"):
        pg_company_ids = pg_group["company_id"].unique()

        # Filter metrics for companies in this peer group
        pg_metrics = metrics_df[metrics_df["company_id"].isin(pg_company_ids)].copy()

        # Group by year to compute percentiles per year
        for yr, yr_group in pg_metrics.groupby("year"):
            for metric, direction in metrics_to_rank.items():
                # Extract values for the peer group-year
                series = yr_group.set_index("company_id")[metric].dropna()
                if series.empty:
                    continue

                # Compute PERCENT_RANK (from 0 to 1)
                # In pandas, rank(pct=True) returns ranks normalized between 0 and 1.
                # If direction is lower, higher rank = lower percentile rank
                if direction == "lower":
                    # Invert rank: lower value gets higher percentile rank
                    pct_ranks = 1.0 - series.rank(pct=True, method="min")
                else:
                    # Higher value gets higher percentile rank
                    pct_ranks = series.rank(pct=True, method="min")

                for c_id, rank_val in pct_ranks.items():
                    raw_val = series.loc[c_id]
                    insert_rows.append(
                        {
                            "company_id": c_id,
                            "peer_group_name": pg_name,
                            "metric": metric,
                            "value": float(raw_val) if pd.notna(raw_val) else None,
                            "percentile_rank": (
                                float(rank_val) if pd.notna(rank_val) else None
                            ),
                            "year": int(yr),
                        }
                    )

    # Write to database table peer_percentiles
    cursor = conn.cursor()
    # Create the table if not exists (in case schema.sql wasn't run)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS peer_percentiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id TEXT NOT NULL,
        peer_group_name TEXT NOT NULL,
        metric TEXT NOT NULL,
        value REAL,
        percentile_rank REAL,
        year INTEGER NOT NULL,
        FOREIGN KEY(company_id) REFERENCES companies(id) ON DELETE CASCADE
    );
    """)
    cursor.execute("DELETE FROM peer_percentiles;")

    if insert_rows:
        insert_sql = """
        INSERT INTO peer_percentiles (company_id, peer_group_name, metric, value, percentile_rank, year)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        records = [
            (
                r["company_id"],
                r["peer_group_name"],
                r["metric"],
                r["value"],
                r["percentile_rank"],
                r["year"],
            )
            for r in insert_rows
        ]
        cursor.executemany(insert_sql, records)
        conn.commit()

    print(
        f"Peer percentiles calculated and populated in database ({len(insert_rows)} rows)"
    )

    # 3. Check for companies with no peer group assigned
    all_companies = pd.read_sql("SELECT id FROM companies", conn)["id"].tolist()
    unassigned = [c for c in all_companies if c not in companies_with_peer]
    if unassigned:
        print(f"No peer group assigned for companies: {', '.join(unassigned)}")

    conn.close()
