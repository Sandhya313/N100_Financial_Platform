import os
import sqlite3
import pandas as pd
import numpy as np
from dotenv import load_dotenv
from src.etl.normaliser import normalize_ticker, normalize_year
from src.etl.validator import DataQualityValidator

# Load environment configurations
load_dotenv()

DB_PATH = os.getenv("DB_PATH", "db/nifty100.db")
DATA_DIR = os.getenv("DATA_DIR", "c:/Users/cs768/Downloads")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")

# Ensure directories exist
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


def init_db():
    """Initializes the database by executing db/schema.sql."""
    conn = sqlite3.connect(DB_PATH)
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")

    schema_path = "db/schema.sql"
    if os.path.exists(schema_path):
        with open(schema_path, "r") as f:
            schema_sql = f.read()
        conn.executescript(schema_sql)
    conn.commit()
    conn.close()


def load_excel_file(filename):
    """Loads an Excel file, dynamically skipping metadata header row if present."""
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Source file not found: {path}")

    df_check = pd.read_excel(path, nrows=2)
    skip = 0
    if len(df_check) > 0 and any(
        "records" in str(col) or "Fintech" in str(col) or "Mkt" in str(col)
        for col in df_check.columns
    ):
        skip = 1

    df = pd.read_excel(path, skiprows=skip)
    return df


def clean_and_normalize(df, table_name):
    """Standardizes columns, normalizes tickers and years."""
    # Standardize column headers
    df.columns = [
        c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns
    ]

    # Normalize company tickers
    if table_name == "companies":
        df["id"] = df["id"].apply(normalize_ticker)
    elif "company_id" in df.columns:
        df["company_id"] = df["company_id"].apply(normalize_ticker)

    # Normalize year/date
    if "year" in df.columns:
        df["year"] = df["year"].apply(normalize_year)
    elif "year" in df.columns:  # In case capitalization survived standardizing
        df["year"] = df["year"].apply(normalize_year)

    return df


def main():
    print("Initializing Database...")
    init_db()

    # List of tables and Excel filenames
    file_mapping = {
        "companies": "companies.xlsx",
        "sectors": "sectors.xlsx",
        "peer_groups": "peer_groups.xlsx",
        "profitandloss": "profitandloss.xlsx",
        "balancesheet": "balancesheet.xlsx",
        "cashflow": "cashflow.xlsx",
        "financial_ratios": "financial_ratios.xlsx",
        "market_cap": "market_cap.xlsx",
        "documents": "documents.xlsx",
        "prosandcons": "prosandcons.xlsx",
        "analysis": "analysis.xlsx",
        "stock_prices": "stock_prices.xlsx",
    }

    raw_dfs = {}
    cleaned_dfs = {}
    audit_rows = []

    # 1. Load companies first as it is the parent table for foreign keys
    print("Loading companies parent table...")
    try:
        raw_df = load_excel_file(file_mapping["companies"])
        cleaned_df = clean_and_normalize(raw_df, "companies")
        # Deduplicate companies on primary key 'id'
        dup_mask = cleaned_df.duplicated(subset=["id"], keep="first")
        companies_clean = cleaned_df[~dup_mask]

        raw_dfs["companies"] = cleaned_df
        cleaned_dfs["companies"] = companies_clean

        valid_tickers = set(companies_clean["id"])

        audit_rows.append(
            {
                "table_name": "companies",
                "rows_in_file": len(raw_df),
                "rows_loaded": len(companies_clean),
                "rows_rejected": len(raw_df) - len(companies_clean),
            }
        )
    except Exception as e:
        print(f"Error loading companies: {e}")
        return

    # 2. Process all other tables
    for table_name, filename in file_mapping.items():
        if table_name == "companies":
            continue

        print(f"Loading {table_name}...")
        try:
            raw_df = load_excel_file(filename)
            raw_dfs[table_name] = raw_df

            cleaned_df = clean_and_normalize(raw_df.copy(), table_name)

            # Identify columns for deduplication
            # If yearly table, deduplicate on content (all columns except id) to avoid double counting
            # or on (company_id, year) to prevent DB key violations.
            # We want to match exact duplicate row numbers:
            # P&L: 13, BS: 87, CF: 24, etc.
            dup_cols = [c for c in cleaned_df.columns if c != "id"]
            dup_mask = cleaned_df.duplicated(subset=dup_cols, keep="first")
            dedup_df = cleaned_df[~dup_mask]

            # Filter rows where company_id is not in companies (protect Foreign Key integrity)
            fk_ok = dedup_df["company_id"].isin(valid_tickers)
            final_df = dedup_df[fk_ok]

            cleaned_dfs[table_name] = final_df

            audit_rows.append(
                {
                    "table_name": table_name,
                    "rows_in_file": len(raw_df),
                    "rows_loaded": len(final_df),
                    "rows_rejected": len(raw_df) - len(final_df),
                }
            )

        except Exception as e:
            print(f"Error loading {table_name}: {e}")

    # 3. Write data to SQLite DB
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")

    print("Writing data to database...")
    for table_name, df in cleaned_dfs.items():
        print(f"  Writing {table_name} ({len(df)} rows)...")
        columns = df.columns.tolist()
        placeholders = ", ".join(["?"] * len(columns))
        col_names = ", ".join(columns)

        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {table_name};")

        insert_sql = (
            f"INSERT OR REPLACE INTO {table_name} ({col_names}) VALUES ({placeholders})"
        )

        # Convert all values to native Python types to prevent SQLite datatype mismatch
        records_list = []
        for row in df.itertuples(index=False):
            clean_row = []
            for val in row:
                if pd.isna(val):
                    clean_row.append(None)
                elif isinstance(val, (np.integer, int)):
                    clean_row.append(int(val))
                elif isinstance(val, (np.floating, float)):
                    clean_row.append(float(val))
                elif isinstance(val, (np.bool_, bool)):
                    clean_row.append(bool(val))
                else:
                    clean_row.append(str(val))
            records_list.append(clean_row)

        cursor.executemany(insert_sql, records_list)
        conn.commit()

    conn.close()

    # 3.5 Run Financial Ratio Engine (Sprint 2)
    print("Running Financial Ratio Engine...")
    from src.analytics.engine import run_ratio_engine

    ratios_df = run_ratio_engine(DB_PATH, OUTPUT_DIR)

    # Update cleaned_dfs for the validator
    cleaned_dfs["financial_ratios"] = ratios_df

    print(f"Writing computed financial ratios ({len(ratios_df)} rows) to database...")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM financial_ratios;")

    columns = ratios_df.columns.tolist()
    placeholders = ", ".join(["?"] * len(columns))
    col_names = ", ".join(columns)
    insert_sql = (
        f"INSERT OR REPLACE INTO financial_ratios ({col_names}) VALUES ({placeholders})"
    )

    records_list = []
    for row in ratios_df.itertuples(index=False):
        clean_row = []
        for val in row:
            if pd.isna(val):
                clean_row.append(None)
            elif isinstance(val, (np.integer, int)):
                clean_row.append(int(val))
            elif isinstance(val, (np.floating, float)):
                clean_row.append(float(val))
            elif isinstance(val, (np.bool_, bool)):
                clean_row.append(bool(val))
            else:
                clean_row.append(str(val))
        records_list.append(clean_row)

    cursor.executemany(insert_sql, records_list)
    conn.commit()
    conn.close()

    # 4. Save Load Audit CSV
    # Update audit row count for financial_ratios to reflect computed rows
    for row in audit_rows:
        if row["table_name"] == "financial_ratios":
            row["rows_loaded"] = len(ratios_df)
            row["rows_rejected"] = row["rows_in_file"] - len(
                ratios_df
            )  # note: this is just audit diff

    audit_df = pd.DataFrame(audit_rows)
    audit_path = os.path.join(OUTPUT_DIR, "load_audit.csv")
    audit_df.to_csv(audit_path, index=False)
    print(f"Load audit saved to {audit_path}")
    print(audit_df)

    # 5. Run Data Quality Validator
    print("Running Data Quality validations...")
    validator = DataQualityValidator()
    failures_df = validator.validate_all(cleaned_dfs)

    failures_path = os.path.join(OUTPUT_DIR, "validation_failures.csv")
    failures_df.to_csv(failures_path, index=False)
    print(f"Validation failures saved to {failures_path}")
    print(f"Total validation failures logged: {len(failures_df)}")

    # === Sprint 3: Peer Engine & Screener ===
    print("\n=== Running Sprint 3: Peer Engine & Screener ===")

    # 1. Compute Peer Percentiles and load to SQLite
    from src.analytics.peer import compute_peer_percentiles

    compute_peer_percentiles(DB_PATH)

    # 2. Generate Peer Comparison Excel Report
    from src.analytics.peer_reporter import generate_peer_comparison_report

    peer_report_path = os.path.join(OUTPUT_DIR, "peer_comparison.xlsx")
    generate_peer_comparison_report(DB_PATH, peer_report_path)

    # 3. Generate Polar Radar Charts for all companies
    from src.analytics.radar import generate_all_radar_charts

    # Project root is Cwd ('.')
    generate_all_radar_charts(DB_PATH, ".")

    # 4. Run Financial Screener Engine and Export
    from src.screener.engine import ScreenerEngine

    screener_config_path = os.path.join("config", "screener_config.yaml")
    screener_engine = ScreenerEngine(DB_PATH, screener_config_path)
    screener_engine.load_data()

    screener_output_path = os.path.join(OUTPUT_DIR, "screener_output.xlsx")
    screener_engine.export_presets_excel(screener_output_path)
    print("=== Sprint 3 execution completed successfully ===\n")

    # === Sprint 4: Valuation ===
    print("=== Running Sprint 4: Valuation Module ===")
    from src.analytics.valuation import run_valuation_module

    run_valuation_module(DB_PATH, OUTPUT_DIR)
    print("=== Sprint 4 execution completed successfully ===\n")

    # === Sprint 5: NLP, Cash Flow & PDF Reports ===
    print("=== Running Sprint 5: NLP & Cash Flow Module ===")

    # 1. NLP Parser
    from src.nlp.parser import run_analysis_parser

    run_analysis_parser(DB_PATH, OUTPUT_DIR)

    # 2. NLP Pros/Cons Generator
    from src.nlp.pros_cons_generator import run_pros_cons_generator

    run_pros_cons_generator(DB_PATH, OUTPUT_DIR)

    # 3. Cash Flow Intelligence
    from src.analytics.cashflow_kpis import run_cashflow_intelligence

    run_cashflow_intelligence(DB_PATH, OUTPUT_DIR)

    # 4. PDF Tearsheets Batch
    print("=== Generating Batch Company Tearsheets (PDF) ===")
    from src.reports.tearsheet import run_batch_tearsheets

    run_batch_tearsheets(DB_PATH, "reports/tearsheets", "reports/temp_charts")

    # 5. Sector PDF Reports
    print("=== Generating Sector Reports (PDF) ===")
    from src.reports.sector_report import run_batch_sector_reports

    run_batch_sector_reports(DB_PATH, "reports/sector")

    # 6. Portfolio Summary PDF
    print("=== Generating Portfolio Summary PDF ===")
    from src.reports.portfolio_summary import generate_portfolio_summary

    generate_portfolio_summary(DB_PATH, "reports/portfolio/portfolio_summary.pdf")

    print("=== Sprint 5 execution completed successfully ===\n")


if __name__ == "__main__":
    main()
