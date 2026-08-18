import time
import os
import sqlite3
from fastapi import APIRouter

router = APIRouter()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")
START_TIME = time.time()
VERSION = "1.0.0"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/health")
def health():
    """
    Returns API health status, database row counts for the 10 tables, server uptime, and version.
    """
    tables = [
        "companies",
        "sectors",
        "peer_groups",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "financial_ratios",
        "market_cap",
        "documents",
        "prosandcons"
    ]
    
    counts = {}
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        for t in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {t}")
                counts[t] = cursor.fetchone()[0]
            except Exception:
                counts[t] = 0
        conn.close()
    except Exception:
        for t in tables:
            counts[t] = 0

    uptime = time.time() - START_TIME
    return {
        "status": "ok",
        "db_row_counts": counts,
        "uptime_seconds": round(uptime, 2),
        "version": VERSION
    }
