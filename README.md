# Nifty 100 Financial Analytics Platform

A complete agentic financial data foundation, ratio engine, stock screener, and analytics dashboard for Nifty 100 companies.

---

## Getting Started

### 1. Installation
Install the required dependencies using python virtual environment:
```powershell
# Create venv
python -m venv venv
# Activate venv
venv/Scripts/Activate.ps1
# Install dependencies
pip install -r requirements.txt
```

### 2. Ingest Data & Run Analytics Engines
To initialize the SQLite database, run data cleansing and validations, calculate ratios, compute CAGR growth/cash flow rankings, and output reports, run:
```powershell
python -m src.etl.loader
```
*Outputs generated:*
* Database: `db/nifty100.db`
* Capital allocation patterns: `output/capital_allocation.csv`
* Anomalies log: `output/ratio_edge_cases.log`
* Screener output sheet: `output/screener_output.xlsx`
* Peer comparison sheet: `output/peer_comparison.xlsx`
* Polar radar charts: `reports/radar_charts/*.png`
* Valuation summary sheet: `output/valuation_summary.xlsx`
* Valuation flags sheet: `output/valuation_flags.csv`

### 3. Run Streamlit Dashboard
Launch the interactive web application:
```powershell
streamlit run src/dashboard/app.py
```
The dashboard will open automatically in your browser at [http://localhost:8501](http://localhost:8501).

---

## Dashboard Screen Descriptions

The Streamlit dashboard comprises **8 core screens**:

### 1. Home Dashboard (`pages/01_home.py`)
* **KPI Metrics**: Displays Average ROE, Median P/E, Median D/E, Total Companies, Median Revenue CAGR (5Yr), and count of Debt-Free Companies.
* **Sector Breakdown Chart**: Interactive Plotly donut chart showing company counts across 11 broad sectors.
* **Top Performers Table**: List of top 5 companies by composite quality score.
* **Year Selector**: Sidebar selector to quickly change years (2019-2024).

### 2. Company Profile & Deep Dive (`pages/02_profile.py`)
* **Company Search**: Autocomplete drop-down to search and select companies.
* **Metadata Card**: Show description, sector, sub-sector, and NSE ticker.
* **Financial metrics**: Latest metrics for ROE, ROCE, NPM, D/E, Rev CAGR (5yr), and FCF.
* **Charts**: 10-year interactive bar chart (Revenue vs Net Profit) and dual-axis line chart (ROE vs ROCE).
* **Pros and Cons**: Visual bullet badges displaying strengths (green) and risks (red).

### 3. Stock Screener (`pages/03_screener.py`)
* **Metric Sliders**: 10 sidebar sliders for custom thresholds.
* **Preset Buttons**: 6 auto-fill strategy buttons (Quality Compounder, Value Pick, Growth Accelerator, Dividend Champion, Debt-Free Blue Chip, and Turnaround Watch).
* **Live Datagrid**: Instantly filters companies based on active bounds, displaying tickers, sectors, and scores.
* **CSV Export**: High-quality CSV export of the filtered results.

### 4. Peer Comparison (`pages/04_peers.py`)
* **Radar Plotting**: Plotly Scatterpolar radar chart comparing selected company's 8 metrics vs. the peer group average position.
* **Styled Matrix Table**: Side-by-side grid of the peer group companies, highlighting the benchmark row in gold.

### 5. Historical Trends & YoY Analysis (`pages/05_trends.py`)
* **Overlay**: Multi-metric selector allowing users to overlay up to 3 metrics on a single 10-year line chart.
* **Annotations**: YoY growth rate percentage labels printed on markers.

### 6. Sector Insights (`pages/06_sectors.py`)
* **Bubble Plotting**: Bubble chart plotting X = Sales, Y = ROE, bubble size = Market Cap, and color = Sub-sector.
* **Bar Comparative**: Side-by-side bar chart of all sector medians highlighting the selected sector.

### 7. Capital Allocation Map (`pages/07_capital.py`)
* **Treemap Chart**: Plotly treemap grouping the 92 companies by the 8 cash flow allocation pattern categories (e.g. `Shareholder Returns`, `Reinvestor`).
* **Interactive Grid**: Clicking any pattern lists the companies and their detailed CFO/CFI/CFF metrics.

### 8. Annual Reports & Filings (`pages/08_reports.py`)
* **Links**: Clickable URLs to download annual report PDFs.
* **Broken Link Protection**: Performs cached HTTP URL checks to display a red "Report unavailable" badge for dead URLs.
