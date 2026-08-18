import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import numpy as np
from src.dashboard.utils.db import (
    get_ratios,
    get_market_cap_ratios,
    get_sectors,
    get_companies,
)

st.title("🔍 Stock Screener")
st.write(
    "Filter the Nifty 100 universe using metric sliders or apply one of the preset strategies."
)

# Get configuration year
year = st.session_state.get("selected_year", 2024)

# Load data
ratios_df = get_ratios(year=year)
mcap_df = get_market_cap_ratios(year=year)
sectors_df = get_sectors()
companies_df = get_companies()

# Join data
merged_df = pd.merge(ratios_df, sectors_df, on="company_id", how="left")
merged_df = pd.merge(
    merged_df,
    mcap_df[["company_id", "pe_ratio", "pb_ratio", "dividend_yield_pct"]],
    on="company_id",
    how="left",
)
merged_df = pd.merge(
    merged_df, companies_df, left_on="company_id", right_on="id", how="left"
)

# Initialize session state for sliders if not set
if "roe_min" not in st.session_state:
    st.session_state["roe_min"] = 0.0
    st.session_state["de_max"] = 5.0
    st.session_state["fcf_min"] = -100.0
    st.session_state["rev_cagr_min"] = -10.0
    st.session_state["pat_cagr_min"] = -10.0
    st.session_state["opm_min"] = 0.0
    st.session_state["pe_max"] = 100.0
    st.session_state["pb_max"] = 15.0
    st.session_state["div_min"] = 0.0
    st.session_state["icr_min"] = 0.0

# Preset Buttons at top of page
st.subheader("Preset Filters")
p_col1, p_col2, p_col3, p_col4, p_col5, p_col6 = st.columns(6)

with p_col1:
    if st.button("Quality Compounder"):
        st.session_state["roe_min"] = 15.0
        st.session_state["de_max"] = 1.0
        st.session_state["fcf_min"] = 0.0
        st.session_state["rev_cagr_min"] = 10.0
        st.session_state["pe_max"] = 100.0
        st.session_state["pb_max"] = 15.0
        st.session_state["div_min"] = 0.0
        st.session_state["icr_min"] = 0.0
with p_col2:
    if st.button("Value Pick"):
        st.session_state["roe_min"] = 0.0
        st.session_state["de_max"] = 2.0
        st.session_state["pe_max"] = 30.0
        st.session_state["pb_max"] = 5.0
        st.session_state["div_min"] = 1.0
        st.session_state["fcf_min"] = -100.0
        st.session_state["rev_cagr_min"] = -10.0
        st.session_state["icr_min"] = 0.0
with p_col3:
    if st.button("Growth Accelerator"):
        st.session_state["pat_cagr_min"] = 20.0
        st.session_state["rev_cagr_min"] = 15.0
        st.session_state["de_max"] = 2.0
        st.session_state["roe_min"] = 0.0
        st.session_state["pe_max"] = 100.0
        st.session_state["pb_max"] = 15.0
        st.session_state["div_min"] = 0.0
        st.session_state["icr_min"] = 0.0
with p_col4:
    if st.button("Dividend Champion"):
        st.session_state["div_min"] = 2.0
        st.session_state["fcf_min"] = 0.0
        st.session_state["roe_min"] = 0.0
        st.session_state["de_max"] = 5.0
        st.session_state["pe_max"] = 100.0
        st.session_state["pb_max"] = 15.0
        st.session_state["rev_cagr_min"] = -10.0
        st.session_state["icr_min"] = 0.0
with p_col5:
    if st.button("Debt-Free Blue Chip"):
        st.session_state["de_max"] = 0.01
        st.session_state["roe_min"] = 12.0
        st.session_state["fcf_min"] = -100.0
        st.session_state["rev_cagr_min"] = -10.0
        st.session_state["pe_max"] = 100.0
        st.session_state["pb_max"] = 15.0
        st.session_state["div_min"] = 0.0
        st.session_state["icr_min"] = 0.0
with p_col6:
    if st.button("Turnaround Watch"):
        st.session_state["rev_cagr_min"] = 10.0
        st.session_state["fcf_min"] = 0.0
        st.session_state["roe_min"] = 0.0
        st.session_state["de_max"] = 5.0
        st.session_state["pe_max"] = 100.0
        st.session_state["pb_max"] = 15.0
        st.session_state["div_min"] = 0.0
        st.session_state["icr_min"] = 0.0

# Sidebar Sliders
st.sidebar.subheader("Filter Sliders")
st.session_state["roe_min"] = st.sidebar.slider(
    "Min ROE (%)", 0.0, 100.0, float(st.session_state["roe_min"])
)
st.session_state["de_max"] = st.sidebar.slider(
    "Max D/E", 0.0, 10.0, float(st.session_state["de_max"]), step=0.1
)
st.session_state["fcf_min"] = st.sidebar.slider(
    "Min FCF (Cr)", -500.0, 5000.0, float(st.session_state["fcf_min"]), step=50.0
)
st.session_state["rev_cagr_min"] = st.sidebar.slider(
    "Min Rev CAGR 5Yr (%)", -50.0, 100.0, float(st.session_state["rev_cagr_min"])
)
st.session_state["pat_cagr_min"] = st.sidebar.slider(
    "Min PAT CAGR 5Yr (%)", -50.0, 100.0, float(st.session_state["pat_cagr_min"])
)
st.session_state["opm_min"] = st.sidebar.slider(
    "Min OPM (%)", 0.0, 100.0, float(st.session_state["opm_min"])
)
st.session_state["pe_max"] = st.sidebar.slider(
    "Max P/E", 1.0, 200.0, float(st.session_state["pe_max"])
)
st.session_state["pb_max"] = st.sidebar.slider(
    "Max P/B", 0.1, 20.0, float(st.session_state["pb_max"]), step=0.5
)
st.session_state["div_min"] = st.sidebar.slider(
    "Min Dividend Yield (%)", 0.0, 20.0, float(st.session_state["div_min"]), step=0.2
)
st.session_state["icr_min"] = st.sidebar.slider(
    "Min Interest Coverage (ICR)", 0.0, 50.0, float(st.session_state["icr_min"])
)

# Apply Filters
df = merged_df.copy()

# Filter checks
cond_roe = df["return_on_equity_pct"].fillna(-999) >= st.session_state["roe_min"]
# Suppress D/E check for financials
cond_de = (df["debt_to_equity"].fillna(999) <= st.session_state["de_max"]) | (
    df["broad_sector"].str.lower() == "financials"
)
cond_fcf = df["free_cash_flow_cr"].fillna(-999) >= st.session_state["fcf_min"]
cond_rev = df["revenue_cagr_5yr"].fillna(-999) >= st.session_state["rev_cagr_min"]
cond_pat = df["pat_cagr_5yr"].fillna(-999) >= st.session_state["pat_cagr_min"]
cond_opm = df["operating_profit_margin_pct"].fillna(-999) >= st.session_state["opm_min"]
cond_pe = df["pe_ratio"].fillna(999) <= st.session_state["pe_max"]
cond_pb = df["pb_ratio"].fillna(999) <= st.session_state["pb_max"]
cond_div = df["dividend_yield_pct"].fillna(-999) >= st.session_state["div_min"]

# ICR: treat "Debt Free" label as infinite ICR
cond_icr = (df["interest_coverage"].fillna(-999) >= st.session_state["icr_min"]) | (
    df["icr_label"] == "Debt Free"
)

filtered_df = df[
    cond_roe
    & cond_de
    & cond_fcf
    & cond_rev
    & cond_pat
    & cond_opm
    & cond_pe
    & cond_pb
    & cond_div
    & cond_icr
]

# Display Result label
st.subheader(f"Results ({len(filtered_df)} companies match filters)")

# Columns to show
show_cols = [
    "company_id",
    "company_name",
    "broad_sector",
    "composite_quality_score",
    "return_on_equity_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pe_ratio",
    "pb_ratio",
    "dividend_yield_pct",
    "interest_coverage",
]

display_table = (
    filtered_df[show_cols]
    .rename(
        columns={
            "company_id": "Ticker",
            "company_name": "Company Name",
            "broad_sector": "Sector",
            "composite_quality_score": "Quality Score",
            "return_on_equity_pct": "ROE (%)",
            "debt_to_equity": "D/E",
            "free_cash_flow_cr": "FCF (Cr)",
            "revenue_cagr_5yr": "Rev CAGR (%)",
            "pe_ratio": "P/E",
            "pb_ratio": "P/B",
            "dividend_yield_pct": "Div Yield (%)",
            "interest_coverage": "ICR",
        }
    )
    .sort_values(by="Quality Score", ascending=False)
)

st.dataframe(display_table, use_container_width=True, hide_index=True)

# CSV Export Button
csv_data = display_table.to_csv(index=False)
st.download_button(
    label="📥 Download Results as CSV",
    data=csv_data,
    file_name=f"screener_results_{year}.csv",
    mime="text/csv",
)
