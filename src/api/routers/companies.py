import os
import sqlite3
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/companies")
def list_companies(sector: str = None, market_cap_category: str = None, search: str = None):
    """
    Returns list of all companies with basic details.
    Supports optional filters: sector, market_cap_category, search.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = """
    SELECT 
        c.id,
        c.company_name,
        s.broad_sector,
        s.sub_sector,
        c.roe_percentage as roe_pct,
        c.roce_percentage as roce_pct
    FROM companies c
    LEFT JOIN sectors s ON c.id = s.company_id
    WHERE 1=1
    """
    params = []
    if sector:
        query += " AND s.broad_sector = ?"
        params.append(sector)
    if market_cap_category:
        query += " AND s.market_cap_category = ?"
        params.append(market_cap_category)
    if search:
        query += " AND (c.id LIKE ? OR c.company_name LIKE ?)"
        search_param = f"%{search.strip()}%"
        params.append(search_param)
        params.append(search_param)
        
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]

@router.get("/companies/{ticker}")
def get_company_profile(ticker: str):
    """
    Returns full company profile including metadata, sector data, and latest (2024) KPIs.
    """
    ticker_clean = ticker.strip().upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT c.*, s.broad_sector, s.sub_sector, s.index_weight_pct, s.market_cap_category
    FROM companies c
    LEFT JOIN sectors s ON c.id = s.company_id
    WHERE c.id = ?
    """, (ticker_clean,))
    company_row = cursor.fetchone()
    
    if not company_row:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company with ticker {ticker_clean} not found")
        
    cursor.execute("""
    SELECT * FROM financial_ratios
    WHERE company_id = ? AND year = 2024
    """, (ticker_clean,))
    kpi_row = cursor.fetchone()
    conn.close()
    
    result = dict(company_row)
    result["latest_kpis"] = dict(kpi_row) if kpi_row else None
    return result

@router.get("/companies/{ticker}/pl")
def get_pl_history(ticker: str, from_year: str = None, to_year: str = None):
    """
    Returns Profit and Loss history for a company, optionally filtered by from_year and to_year (YYYY-MM format).
    """
    ticker_clean = ticker.strip().upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check company existence
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company {ticker_clean} not found")
        
    query = "SELECT * FROM profitandloss WHERE company_id = ?"
    params = [ticker_clean]
    
    if from_year:
        try:
            year_val = int(from_year.split("-")[0])
            query += " AND year >= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
    if to_year:
        try:
            year_val = int(to_year.split("-")[0])
            query += " AND year <= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
            
    query += " ORDER BY year ASC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]

@router.get("/companies/{ticker}/bs")
def get_bs_history(ticker: str, from_year: str = None, to_year: str = None):
    """
    Returns Balance Sheet history for a company, optionally filtered by from_year and to_year (YYYY-MM format).
    """
    ticker_clean = ticker.strip().upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company {ticker_clean} not found")
        
    query = "SELECT * FROM balancesheet WHERE company_id = ?"
    params = [ticker_clean]
    
    if from_year:
        try:
            year_val = int(from_year.split("-")[0])
            query += " AND year >= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
    if to_year:
        try:
            year_val = int(to_year.split("-")[0])
            query += " AND year <= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
            
    query += " ORDER BY year ASC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]

@router.get("/companies/{ticker}/cashflow")
def get_cashflow_history(ticker: str, from_year: str = None, to_year: str = None):
    """
    Returns Cash Flow history for a company, optionally filtered by from_year and to_year (YYYY-MM format).
    """
    ticker_clean = ticker.strip().upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company {ticker_clean} not found")
        
    query = "SELECT * FROM cashflow WHERE company_id = ?"
    params = [ticker_clean]
    
    if from_year:
        try:
            year_val = int(from_year.split("-")[0])
            query += " AND year >= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
    if to_year:
        try:
            year_val = int(to_year.split("-")[0])
            query += " AND year <= ?"
            params.append(year_val)
        except (ValueError, IndexError):
            pass
            
    query += " ORDER BY year ASC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]

@router.get("/companies/{ticker}/ratios")
def get_ratios_history(ticker: str, year: int = None):
    """
    Returns computed ratios/KPIs history, or filters by single year if parameter provided.
    """
    ticker_clean = ticker.strip().upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM companies WHERE id = ?", (ticker_clean,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Company {ticker_clean} not found")
        
    if year:
        cursor.execute("SELECT * FROM financial_ratios WHERE company_id = ? AND year = ?", (ticker_clean, year))
        row = cursor.fetchone()
        conn.close()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ratios not found for year {year}")
        return dict(row)
    else:
        cursor.execute("SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year ASC", (ticker_clean,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

@router.get("/companies/{ticker}/tearsheet")
def download_tearsheet_pdf(ticker: str):
    """
    Returns the pre-generated tearsheet PDF as a binary download file.
    """
    ticker_clean = ticker.strip().upper()
    pdf_path = os.path.abspath(f"reports/tearsheets/{ticker_clean}_tearsheet.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail=f"Tearsheet PDF for company {ticker_clean} not found")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"{ticker_clean}_tearsheet.pdf")
