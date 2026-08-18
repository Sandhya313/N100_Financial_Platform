import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import plotly.express as px
from src.dashboard.utils.db import (
    get_ratios,
    get_market_cap_ratios,
    get_sectors,
    get_companies,
)

# Get configuration year
year = st.session_state.get("selected_year", 2024)

st.title(f"📈 Nifty 100 Home Dashboard — FY {year}")
st.write(
    "Welcome to the Nifty 100 Financial Platform. Select a year in the sidebar to update the insights."
)

# Load Data
ratios_df = get_ratios(year=year)
mcap_df = get_market_cap_ratios(year=year)
sectors_df = get_sectors()
companies_df = get_companies()

# Join ratios, sectors, and market cap ratios
merged_df = pd.merge(ratios_df, sectors_df, on="company_id", how="left")
merged_df = pd.merge(
    merged_df,
    mcap_df[["company_id", "pe_ratio", "pb_ratio", "dividend_yield_pct"]],
    on="company_id",
    how="left",
)

# Calculate KPI stats
total_companies = len(companies_df)

avg_roe = merged_df["return_on_equity_pct"].mean()
median_pe = merged_df["pe_ratio"].median()
median_de = merged_df["debt_to_equity"].median()
median_cagr = merged_df["revenue_cagr_5yr"].median()

# Count debt-free companies
debt_free_count = merged_df[merged_df["debt_to_equity"] <= 0.01]["company_id"].nunique()

# Display summary KPI tiles in 6 columns
col1, col2, col3, col4, col5, col6 = st.columns(6)

with col1:
    st.metric(label="Total Companies", value=total_companies)
with col2:
    st.metric(
        label="Avg ROE (%)", value=f"{avg_roe:.2f}%" if pd.notna(avg_roe) else "N/A"
    )
with col3:
    st.metric(
        label="Median P/E", value=f"{median_pe:.2f}" if pd.notna(median_pe) else "N/A"
    )
with col4:
    st.metric(
        label="Median D/E", value=f"{median_de:.2f}" if pd.notna(median_de) else "N/A"
    )
with col5:
    st.metric(
        label="Median Rev CAGR (5yr)",
        value=f"{median_cagr:.2f}%" if pd.notna(median_cagr) else "N/A",
    )
with col6:
    st.metric(label="Debt-Free Companies", value=debt_free_count)

# Layout division
left_col, right_col = st.columns([1, 1])

with left_col:
    st.subheader("Sector Breakdown")
    # Sector company counts
    sector_counts = sectors_df["broad_sector"].value_counts().reset_index()
    sector_counts.columns = ["Sector", "Company Count"]

    # Donut Chart using Plotly Express
    fig = px.pie(
        sector_counts,
        values="Company Count",
        names="Sector",
        hole=0.4,
        color_discrete_sequence=px.colors.qualitative.Pastel,
    )
    fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=350)
    st.plotly_chart(fig, use_container_width=True)

with right_col:
    st.subheader("Top 5 Companies by Quality Score")
    # Sort and pick top 5
    top_quality = merged_df.sort_values(
        by="composite_quality_score", ascending=False
    ).head(5)

    # Select columns to display
    display_cols = [
        "company_id",
        "broad_sector",
        "composite_quality_score",
        "return_on_equity_pct",
        "debt_to_equity",
    ]
    top_quality_display = top_quality[display_cols].rename(
        columns={
            "company_id": "Ticker",
            "broad_sector": "Sector",
            "composite_quality_score": "Quality Score",
            "return_on_equity_pct": "ROE (%)",
            "debt_to_equity": "D/E",
        }
    )

    st.dataframe(top_quality_display, use_container_width=True, hide_index=True)
