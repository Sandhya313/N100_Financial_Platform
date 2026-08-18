import os
import sqlite3
import pandas as pd
import urllib.request
from fastapi import APIRouter, HTTPException

router = APIRouter()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Thread-safe in-memory cache for URL validity
url_validity_cache = {}

def check_url_valid(url: str) -> bool:
    if not url or not (url.startswith("http://") or url.startswith("https://")):
        return False
    if url in url_validity_cache:
        return url_validity_cache[url]
    try:
        # Perform a quick HEAD check with a 2-second timeout
        req = urllib.request.Request(url, method="HEAD")
        req.add_header("User-Agent", "Mozilla/5.0")
        with urllib.request.urlopen(req, timeout=2.0) as response:
            res = response.status in [200, 301, 302]
    except Exception:
        res = False
    url_validity_cache[url] = res
    return res

@router.get("/companies/{ticker}/documents")
def get_company_annual_reports(ticker: str):
    """
    Returns annual report links with an is_url_valid boolean flag for each.
    """
    ticker_clean = ticker.upper().strip()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company '{ticker_clean}' not found")
        
    query = """
    SELECT year, annual_report as report_url
    FROM documents
    WHERE company_id = ?
    ORDER BY year DESC
    """
    df = pd.read_sql(query, conn, params=(ticker_clean,))
    conn.close()
    
    records = df.to_dict(orient="records")
    for rec in records:
        url = rec["report_url"]
        rec["is_url_valid"] = check_url_valid(url) if url else False
        
    return records
