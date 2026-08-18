import sqlite3
import pandas as pd
import streamlit as st

DB_PATH = "db/nifty100.db"


@st.cache_data(ttl=600)
def get_companies():
    """Fetch all companies with their ID and Name."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT id, company_name FROM companies ORDER BY id ASC", conn)
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_company_details(ticker):
    """Fetch complete metadata for a single company."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT c.id, c.company_name, s.broad_sector, s.sub_sector, c.about_company
        FROM companies c
        LEFT JOIN sectors s ON c.id = s.company_id
        WHERE c.id = ?;
    """,
        (ticker,),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "id": row[0],
            "name": row[1],
            "sector": row[2],
            "sub_sector": row[3],
            "industry": row[3],
            "about": row[4],
        }
    return None


@st.cache_data(ttl=600)
def get_ratios(ticker=None, year=None):
    """Fetch calculated ratios, optionally filtering by company and year."""
    conn = sqlite3.connect(DB_PATH)
    if ticker and year:
        df = pd.read_sql(
            "SELECT * FROM financial_ratios WHERE company_id = ? AND year = ?",
            conn,
            params=(ticker, year),
        )
    elif ticker:
        df = pd.read_sql(
            "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year ASC",
            conn,
            params=(ticker,),
        )
    elif year:
        df = pd.read_sql(
            "SELECT * FROM financial_ratios WHERE year = ?", conn, params=(year,)
        )
    else:
        df = pd.read_sql(
            "SELECT * FROM financial_ratios ORDER BY company_id, year", conn
        )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_pl(ticker):
    """Fetch P&L statements for a company."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(
        "SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(ticker,),
    )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_bs(ticker):
    """Fetch Balance Sheet statements for a company."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(
        "SELECT * FROM balancesheet WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(ticker,),
    )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_cf(ticker):
    """Fetch Cash Flow statements for a company."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(
        "SELECT * FROM cashflow WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(ticker,),
    )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_sectors():
    """Fetch sector mappings and company counts."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT company_id, broad_sector, sub_sector FROM sectors", conn)
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_peers(group_name=None):
    """Fetch all peer groups or a specific peer group's companies."""
    conn = sqlite3.connect(DB_PATH)
    if group_name:
        df = pd.read_sql(
            "SELECT * FROM peer_groups WHERE peer_group_name = ?",
            conn,
            params=(group_name,),
        )
    else:
        df = pd.read_sql("SELECT * FROM peer_groups ORDER BY peer_group_name", conn)
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_peer_percentiles(ticker=None, group_name=None):
    """Fetch calculated peer percentiles."""
    conn = sqlite3.connect(DB_PATH)
    if ticker and group_name:
        df = pd.read_sql(
            "SELECT * FROM peer_percentiles WHERE company_id = ? AND peer_group_name = ? ORDER BY year ASC",
            conn,
            params=(ticker, group_name),
        )
    elif group_name:
        df = pd.read_sql(
            "SELECT * FROM peer_percentiles WHERE peer_group_name = ? ORDER BY company_id, year",
            conn,
            params=(group_name,),
        )
    else:
        df = pd.read_sql(
            "SELECT * FROM peer_percentiles ORDER BY company_id, year", conn
        )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_prosandcons(ticker):
    """Fetch pros and cons for a company."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT pros, cons FROM prosandcons WHERE company_id = ?", (ticker,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "pros": (
                [p.strip() for p in row[0].split("\n") if p.strip()] if row[0] else []
            ),
            "cons": (
                [c.strip() for c in row[1].split("\n") if c.strip()] if row[1] else []
            ),
        }
    return {"pros": [], "cons": []}


@st.cache_data(ttl=600)
def get_market_cap_ratios(year=None):
    """Fetch market cap multiples (P/E, P/B, Dividend Yield)."""
    conn = sqlite3.connect(DB_PATH)
    if year:
        df = pd.read_sql(
            "SELECT * FROM market_cap WHERE year = ?", conn, params=(year,)
        )
    else:
        df = pd.read_sql("SELECT * FROM market_cap ORDER BY company_id, year", conn)
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_annual_reports(ticker):
    """Fetch annual report PDF links for a company."""
    conn = sqlite3.connect(DB_PATH)
    # The documents table contains company_id, year, annual_report
    df = pd.read_sql(
        "SELECT year, annual_report AS report_url FROM documents WHERE company_id = ? ORDER BY year DESC",
        conn,
        params=(ticker,),
    )
    conn.close()
    return df


@st.cache_data(ttl=600)
def get_pl_for_year(year):
    """Fetch all company P&L records for a specific year."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(
        "SELECT company_id, sales, net_profit FROM profitandloss WHERE year = ?",
        conn,
        params=(year,),
    )
    conn.close()
    return df
