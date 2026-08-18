import os
import sqlite3
import pandas as pd
import numpy as np
from fastapi import APIRouter, HTTPException

router = APIRouter()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/peers/{group_name}")
def get_peer_group_ratios(group_name: str):
    """
    Returns all companies in a peer group with percentile ranks for 2024.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM peer_groups WHERE peer_group_name = ?", (group_name,))
    if cursor.fetchone()[0] == 0:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Peer group '{group_name}' not found")
        
    query = "SELECT * FROM peer_percentiles WHERE peer_group_name = ? AND year = 2024"
    df = pd.read_sql(query, conn, params=(group_name,))
    conn.close()
    
    # Replace NaN values with None for JSON compliance
    df = df.where(pd.notnull(df), None)
    
    return df.to_dict(orient="records")

@router.get("/companies/{ticker}/peers/compare")
def get_company_peer_comparison(ticker: str):
    """
    Returns 8-axis radar comparison data for target company, peer group average, and benchmark company.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    ticker_clean = ticker.upper().strip()
    
    # 1. Find peer group name
    cursor.execute("SELECT peer_group_name FROM peer_groups WHERE company_id = ?", (ticker_clean,))
    pg_row = cursor.fetchone()
    if not pg_row:
        conn.close()
        raise HTTPException(status_code=404, detail=f"No peer group mapping found for company {ticker_clean}")
    pg_name = pg_row[0]
    
    # 2. Find benchmark company
    cursor.execute("SELECT company_id FROM peer_groups WHERE peer_group_name = ? AND is_benchmark = 1", (pg_name,))
    bench_row = cursor.fetchone()
    bench_ticker = bench_row[0] if bench_row else None
    
    # 3. Get all companies in peer group
    cursor.execute("SELECT company_id FROM peer_groups WHERE peer_group_name = ?", (pg_name,))
    pg_companies = [r[0] for r in cursor.fetchall()]
    
    # 4. Fetch metrics for 2024
    placeholders = ",".join(["?"] * len(pg_companies))
    query = f"""
    SELECT 
        fr.company_id,
        fr.return_on_equity_pct AS roe,
        (IFNULL(pl.profit_before_tax, 0) + IFNULL(pl.interest, 0)) AS ebit,
        (IFNULL(bs.equity_capital, 0) + IFNULL(bs.reserves, 0) + IFNULL(bs.borrowings, 0)) AS capital_employed,
        fr.net_profit_margin_pct AS npm,
        fr.debt_to_equity AS de,
        fr.free_cash_flow_cr AS fcf,
        fr.pat_cagr_5yr,
        fr.revenue_cagr_5yr,
        fr.composite_quality_score AS comp_score
    FROM financial_ratios fr
    LEFT JOIN profitandloss pl ON fr.company_id = pl.company_id AND fr.year = pl.year
    LEFT JOIN balancesheet bs ON fr.company_id = bs.company_id AND fr.year = bs.year
    WHERE fr.year = 2024 AND fr.company_id IN ({placeholders})
    """
    
    df = pd.read_sql(query, conn, params=pg_companies)
    conn.close()
    
    # Compute ROCE
    df["roce"] = np.where(
        df["capital_employed"] > 0,
        (df["ebit"] / df["capital_employed"]) * 100.0,
        np.nan,
    )
    
    def clean_comp_score(val):
        try:
            return float(val)
        except (ValueError, TypeError):
            return 0.0
            
    df["comp_score"] = df["comp_score"].apply(clean_comp_score)
    df = df.fillna(0)
    
    target_df = df[df["company_id"] == ticker_clean]
    if target_df.empty:
        raise HTTPException(status_code=404, detail=f"Metrics not found for company {ticker_clean}")
    target_vals = target_df.iloc[0].to_dict()
    
    bench_df = df[df["company_id"] == bench_ticker] if bench_ticker else pd.DataFrame()
    bench_vals = bench_df.iloc[0].to_dict() if not bench_df.empty else {
        "roe": 0, "roce": 0, "npm": 0, "de": 0, "fcf": 0, "pat_cagr_5yr": 0, "revenue_cagr_5yr": 0, "comp_score": 0
    }
    
    avg_vals = {
        "roe": float(df["roe"].mean()),
        "roce": float(df["roce"].mean()),
        "npm": float(df["npm"].mean()),
        "de": float(df["de"].mean()),
        "fcf": float(df["fcf"].mean()),
        "pat_cagr_5yr": float(df["pat_cagr_5yr"].mean()),
        "revenue_cagr_5yr": float(df["revenue_cagr_5yr"].mean()),
        "comp_score": float(df["comp_score"].mean())
    }
    
    metrics_order = ["roe", "roce", "npm", "de", "fcf", "pat_cagr_5yr", "revenue_cagr_5yr", "comp_score"]
    
    return {
        "company_id": ticker_clean,
        "peer_group": pg_name,
        "metrics": metrics_order,
        "company_values": [float(target_vals.get(m, 0)) for m in metrics_order],
        "peer_average": [float(avg_vals.get(m, 0)) for m in metrics_order],
        "benchmark_values": [float(bench_vals.get(m, 0)) for m in metrics_order],
        "benchmark_company": bench_ticker
    }
