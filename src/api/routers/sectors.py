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

@router.get("/sectors")
def get_sectors_summary():
    """
    Returns summary statistics for all sectors: company counts and medians for ROE, P/E, and D/E.
    """
    conn = get_db_connection()
    query = """
    SELECT 
        s.broad_sector as sector,
        fr.return_on_equity_pct as roe,
        mc.pe_ratio as pe,
        fr.debt_to_equity as de
    FROM sectors s
    LEFT JOIN financial_ratios fr ON s.company_id = fr.company_id AND fr.year = 2024
    LEFT JOIN market_cap mc ON s.company_id = mc.company_id AND mc.year = 2024
    WHERE s.broad_sector IS NOT NULL AND s.broad_sector != ''
    """
    df = pd.read_sql(query, conn)
    conn.close()
    
    summary = []
    for name, group in df.groupby("sector"):
        summary.append({
            "sector": name,
            "company_count": int(len(group)),
            "median_roe": float(group["roe"].median()) if not pd.isna(group["roe"].median()) else 0.0,
            "median_pe": float(group["pe"].median()) if not pd.isna(group["pe"].median()) else 0.0,
            "median_de": float(group["de"].median()) if not pd.isna(group["de"].median()) else 0.0
        })
    return summary

@router.get("/sectors/{sector}/companies")
def get_sector_companies(sector: str):
    """
    Returns all companies in a broad sector with latest year (2024) KPIs.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM sectors WHERE broad_sector = ?", (sector,))
    if cursor.fetchone()[0] == 0:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Sector '{sector}' not found")
        
    query = """
    SELECT 
        s.company_id,
        c.company_name,
        fr.*
    FROM sectors s
    LEFT JOIN companies c ON s.company_id = c.id
    LEFT JOIN financial_ratios fr ON s.company_id = fr.company_id AND fr.year = 2024
    WHERE s.broad_sector = ?
    """
    df = pd.read_sql(query, conn, params=(sector,))
    conn.close()
    
    # Replace NaN values with None for JSON compliance
    df = df.where(pd.notnull(df), None)
    
    return df.to_dict(orient="records")
