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

st.title("📊 Sector Analysis & Insights")

# Get configuration year
year = st.session_state.get("selected_year", 2024)

# Load data
ratios_df = get_ratios(year=year)
mcap_df = get_market_cap_ratios(year=year)
sectors_df = get_sectors()
companies_df = get_companies()
from src.dashboard.utils.db import get_pl_for_year

pl_df = get_pl_for_year(year)

# Join
merged_df = pd.merge(ratios_df, sectors_df, on="company_id", how="left")
merged_df = pd.merge(
    merged_df,
    mcap_df[["company_id", "market_cap_crore", "pe_ratio"]],
    on="company_id",
    how="left",
)
merged_df = pd.merge(
    merged_df, companies_df, left_on="company_id", right_on="id", how="left"
)
merged_df = pd.merge(
    merged_df, pl_df[["company_id", "sales", "net_profit"]], on="company_id", how="left"
)

# Dropdown for Sector selection
sectors_list = sorted(merged_df["broad_sector"].dropna().unique().tolist())
selected_sector = st.selectbox("Select Sector", sectors_list)

if selected_sector:
    sector_df = merged_df[merged_df["broad_sector"] == selected_sector].copy()

    # 1. Bubble Chart
    # X = Revenue (sales), Y = ROE, Bubble Size = Market Cap, Colour = Sub-sector
    # Make sure size and sales have no NaNs for bubble plot
    bubble_df = sector_df.dropna(
        subset=["sales", "return_on_equity_pct", "market_cap_crore"]
    ).copy()

    # Clip market cap size to prevent huge bubbles making the chart unreadable
    bubble_df["size_size"] = bubble_df["market_cap_crore"].clip(lower=100)

    st.subheader(f"Revenue vs ROE Position — {selected_sector} Companies")

    if not bubble_df.empty:
        fig = px.scatter(
            bubble_df,
            x="sales",
            y="return_on_equity_pct",
            size="size_size",
            color="sub_sector",
            hover_name="company_name",
            hover_data=["company_id", "market_cap_crore", "pe_ratio"],
            labels={
                "sales": "Sales / Revenue (Rs. Cr)",
                "return_on_equity_pct": "ROE (%)",
                "market_cap_crore": "Market Cap (Rs. Cr)",
                "sub_sector": "Sub-Sector",
            },
            title=f"X = Revenue | Y = ROE | Size = Market Cap (FY {year})",
        )
        fig.update_layout(height=400, margin=dict(t=40, b=20, l=10, r=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info(
            f"No company metrics available to draw bubble chart in sector {selected_sector}."
        )

    # 2. Sector Median KPI Bar Chart below
    st.subheader(f"Median KPIs Comparison — {selected_sector} vs Others")

    # Compute median KPIs for all broad sectors
    median_by_sector = (
        merged_df.groupby("broad_sector")[
            ["return_on_equity_pct", "net_profit_margin_pct", "debt_to_equity"]
        ]
        .median()
        .reset_index()
    )
    median_by_sector.columns = [
        "Sector",
        "Median ROE (%)",
        "Median NPM (%)",
        "Median D/E",
    ]

    # Let user select which metric to compare
    comp_metric = st.selectbox(
        "Compare Metric", ["Median ROE (%)", "Median NPM (%)", "Median D/E"]
    )

    # Highlight the selected sector bar
    # We can add a column for color
    median_by_sector["Highlight"] = median_by_sector["Sector"].apply(
        lambda x: "Selected" if x == selected_sector else "Other"
    )

    fig_bar = px.bar(
        median_by_sector,
        x="Sector",
        y=comp_metric,
        color="Highlight",
        color_discrete_map={"Selected": "#1b9e77", "Other": "#cccccc"},
        labels={comp_metric: comp_metric},
        title=f"All Sector {comp_metric} Medians (Highlighted Selected)",
    )
    fig_bar.update_layout(
        height=320, showlegend=False, margin=dict(t=40, b=20, l=10, r=10)
    )
    st.plotly_chart(fig_bar, use_container_width=True)
