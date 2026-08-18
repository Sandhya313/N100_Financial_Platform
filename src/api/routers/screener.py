import os
import sqlite3
import pandas as pd
from fastapi import APIRouter, HTTPException

router = APIRouter()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/screener")
def screen_stocks(
    min_roe: float = None,
    max_de: float = None,
    min_fcf: float = None,
    sector: str = None,
    min_rev_cagr_5yr: float = None,
    min_pat_cagr_5yr: float = None,
    max_pe: float = None
):
    """
    Screener endpoint that filters companies for latest year (2024) metrics.
    Returns HTTP 400 for logically invalid bounds (e.g. negative D/E or P/E bounds).
    """
    if max_de is not None and max_de < 0:
        raise HTTPException(status_code=400, detail="max_de cannot be negative")
    if max_pe is not None and max_pe < 0:
        raise HTTPException(status_code=400, detail="max_pe cannot be negative")

    conn = get_db_connection()
    query = """
    SELECT 
        fr.company_id,
        c.company_name,
        s.broad_sector as sector,
        fr.return_on_equity_pct as roe,
        fr.debt_to_equity as de,
        fr.free_cash_flow_cr as fcf,
        fr.revenue_cagr_5yr,
        fr.pat_cagr_5yr,
        mc.pe_ratio as pe
    FROM financial_ratios fr
    LEFT JOIN companies c ON fr.company_id = c.id
    LEFT JOIN sectors s ON fr.company_id = s.company_id
    LEFT JOIN market_cap mc ON fr.company_id = mc.company_id AND fr.year = mc.year
    WHERE fr.year = 2024
    """
    params = []
    
    if min_roe is not None:
        query += " AND fr.return_on_equity_pct >= ?"
        params.append(min_roe)
    if max_de is not None:
        query += " AND fr.debt_to_equity <= ?"
        params.append(max_de)
    if min_fcf is not None:
        query += " AND fr.free_cash_flow_cr >= ?"
        params.append(min_fcf)
    if sector:
        query += " AND s.broad_sector = ?"
        params.append(sector)
    if min_rev_cagr_5yr is not None:
        query += " AND fr.revenue_cagr_5yr >= ?"
        params.append(min_rev_cagr_5yr)
    if min_pat_cagr_5yr is not None:
        query += " AND fr.pat_cagr_5yr >= ?"
        params.append(min_pat_cagr_5yr)
    if max_pe is not None:
        query += " AND mc.pe_ratio <= ?"
        params.append(max_pe)

    query += " ORDER BY fr.return_on_equity_pct DESC"
    
    df = pd.read_sql(query, conn, params=params)
    conn.close()
    
    # Replace NaN values with None for JSON compliance
    df = df.where(pd.notnull(df), None)
    
    return df.to_dict(orient="records")
