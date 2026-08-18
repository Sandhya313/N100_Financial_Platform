import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import plotly.express as px
from src.dashboard.utils.db import get_companies, get_sectors, get_cf

st.title("🗺️ Capital Allocation Pattern Map")
st.write(
    "Group Nifty 100 companies by their capital allocation sign combinations (CFO, CFI, CFF)."
)

# Get configuration year
year = st.session_state.get("selected_year", 2024)

# Load Capital Allocation CSV generated in Sprint 2
csv_path = "output/capital_allocation.csv"

try:
    cap_alloc_df = pd.read_csv(csv_path)
    cap_alloc_year = cap_alloc_df[cap_alloc_df["year"] == year].copy()

    # Get metadata
    companies_df = get_companies()
    sectors_df = get_sectors()

    # Merge
    merged_df = pd.merge(
        cap_alloc_year, companies_df, left_on="company_id", right_on="id", how="left"
    )
    merged_df = pd.merge(merged_df, sectors_df, on="company_id", how="left")

    # Draw Treemap
    st.subheader(f"Treemap View — FY {year}")

    if not merged_df.empty:
        # Add a dummy constant for count sizing
        merged_df["count"] = 1
        fig = px.treemap(
            merged_df,
            path=["pattern_label", "company_id"],
            values="count",
            color="pattern_label",
            color_discrete_sequence=px.colors.qualitative.Set3,
            hover_name="company_name",
            title="Capital Allocation Patterns (Click tiles to zoom)",
        )
        fig.update_layout(margin=dict(t=30, b=10, l=10, r=10), height=450)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info(f"No capital allocation data available for the year {year}.")

    # Pattern Selector & List
    st.subheader("Explore Companies by Pattern")
    pattern_list = sorted(merged_df["pattern_label"].dropna().unique().tolist())
    selected_pattern = st.selectbox("Select Capital Allocation Pattern", pattern_list)

    if selected_pattern:
        pattern_df = merged_df[merged_df["pattern_label"] == selected_pattern].copy()

        # Display details table
        st.write(f"**Pattern Definition & Description**: {selected_pattern}")

        # Fetch cash flow values on the fly to show signs in detail
        cf_rows = []
        for idx, row in pattern_df.iterrows():
            c_id = row["company_id"]
            cf_data = get_cf(c_id)
            cf_yr = cf_data[cf_data["year"] == year]
            if not cf_yr.empty:
                cf_row = cf_yr.iloc[0]
                cf_rows.append(
                    {
                        "Ticker": c_id,
                        "Company Name": row["company_name"],
                        "Sector": row["broad_sector"],
                        "CFO (Cr)": cf_row["operating_activity"],
                        "CFI (Cr)": cf_row["investing_activity"],
                        "CFF (Cr)": cf_row["financing_activity"],
                        "Net Cash Flow (Cr)": cf_row["net_cash_flow"],
                    }
                )

        if cf_rows:
            cf_display = pd.DataFrame(cf_rows)
            st.dataframe(cf_display, use_container_width=True, hide_index=True)
        else:
            st.dataframe(
                pattern_df[["company_id", "company_name", "broad_sector"]].rename(
                    columns={
                        "company_id": "Ticker",
                        "company_name": "Company Name",
                        "broad_sector": "Sector",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

except FileNotFoundError:
    st.error(
        "Capital allocation pattern CSV not found. Please run the ETL pipeline first to generate 'output/capital_allocation.csv'."
    )
