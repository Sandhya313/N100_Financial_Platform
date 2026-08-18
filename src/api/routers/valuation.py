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

@router.get("/market-cap/{ticker}")
def get_valuation_multiples_history(ticker: str):
    """
    Returns historical valuation multiples (P/E, P/B, EV/EBITDA, dividend yield) from 2019 to 2024.
    """
    ticker_clean = ticker.upper().strip()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company '{ticker_clean}' not found")
        
    query = """
    SELECT year, pe_ratio as pe, pb_ratio as pb, ev_ebitda, dividend_yield_pct
    FROM market_cap
    WHERE company_id = ? AND year BETWEEN 2019 AND 2024
    ORDER BY year ASC
    """
    df = pd.read_sql(query, conn, params=(ticker_clean,))
    conn.close()
    
    return df.to_dict(orient="records")
