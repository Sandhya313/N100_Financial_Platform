import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
from src.dashboard.utils.db import (
    get_companies,
    get_company_details,
    get_ratios,
    get_pl,
    get_bs,
    get_cf,
    get_prosandcons,
)

st.title("🏢 Company Profile & Deep Dive")

# Load companies
companies_df = get_companies()
company_options = [
    f"{row['id']} - {row['company_name']}" for _, row in companies_df.iterrows()
]

selected_option = st.selectbox("Search & Select Company", company_options)

if selected_option:
    ticker = selected_option.split(" - ")[0]

    # 1. Fetch details
    details = get_company_details(ticker)

    if details:
        # Display Card
        st.subheader(f"{details['name']} ({details['id']})")
        st.write(
            f"**Sector**: {details['sector']} | **Sub-Sector**: {details['sub_sector']} | **Industry**: {details['industry']}"
        )
        st.info(
            details["about"]
            if details["about"]
            else "No business description available."
        )

        # Load financials
        ratios_df = get_ratios(ticker=ticker)
        pl_df = get_pl(ticker=ticker)
        bs_df = get_bs(ticker=ticker)
        cf_df = get_cf(ticker=ticker)
        pros_cons = get_prosandcons(ticker)

        # Latest year ratios (2024 or latest available)
        latest_ratio = (
            ratios_df.sort_values(by="year", ascending=False).iloc[0]
            if not ratios_df.empty
            else None
        )
        latest_yr = latest_ratio["year"] if latest_ratio is not None else 2024

        # Calculate ROCE for latest year on the fly
        latest_pl = (
            pl_df[pl_df["year"] == latest_yr].iloc[0]
            if not pl_df[pl_df["year"] == latest_yr].empty
            else None
        )
        latest_bs = (
            bs_df[bs_df["year"] == latest_yr].iloc[0]
            if not bs_df[bs_df["year"] == latest_yr].empty
            else None
        )

        latest_roce = np.nan
        if latest_pl is not None and latest_bs is not None:
            pbt = (
                latest_pl["profit_before_tax"]
                if pd.notna(latest_pl["profit_before_tax"])
                else 0
            )
            interest = latest_pl["interest"] if pd.notna(latest_pl["interest"]) else 0
            eq = (
                latest_bs["equity_capital"]
                if pd.notna(latest_bs["equity_capital"])
                else 0
            )
            res = latest_bs["reserves"] if pd.notna(latest_bs["reserves"]) else 0
            borrowings = (
                latest_bs["borrowings"] if pd.notna(latest_bs["borrowings"]) else 0
            )
            ce = eq + res + borrowings
            if ce > 0:
                latest_roce = ((pbt + interest) / ce) * 100.0

        # 6 KPI Tiles
        col1, col2, col3, col4, col5, col6 = st.columns(6)

        with col1:
            st.metric(
                label="ROE (%)",
                value=(
                    f"{latest_ratio['return_on_equity_pct']:.2f}%"
                    if latest_ratio is not None
                    and pd.notna(latest_ratio["return_on_equity_pct"])
                    else "N/A"
                ),
            )
        with col2:
            st.metric(
                label="ROCE (%)",
                value=f"{latest_roce:.2f}%" if pd.notna(latest_roce) else "N/A",
            )
        with col3:
            st.metric(
                label="NPM (%)",
                value=(
                    f"{latest_ratio['net_profit_margin_pct']:.2f}%"
                    if latest_ratio is not None
                    and pd.notna(latest_ratio["net_profit_margin_pct"])
                    else "N/A"
                ),
            )
        with col4:
            st.metric(
                label="D/E",
                value=(
                    f"{latest_ratio['debt_to_equity']:.2f}"
                    if latest_ratio is not None
                    and pd.notna(latest_ratio["debt_to_equity"])
                    else "N/A"
                ),
            )
        with col5:
            st.metric(
                label="Rev CAGR (5yr)",
                value=(
                    f"{latest_ratio['revenue_cagr_5yr']:.2f}%"
                    if latest_ratio is not None
                    and pd.notna(latest_ratio["revenue_cagr_5yr"])
                    else "N/A"
                ),
            )
        with col6:
            st.metric(
                label="FCF (Cr)",
                value=(
                    f"{latest_ratio['free_cash_flow_cr']:.2f}"
                    if latest_ratio is not None
                    and pd.notna(latest_ratio["free_cash_flow_cr"])
                    else "N/A"
                ),
            )

        # Plotly charts
        st.subheader("Financial Performance Trends")
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            # 1. 10-year bar chart for Revenue and Net Profit
            if not pl_df.empty:
                # Merge and select columns
                fig = px.bar(
                    pl_df,
                    x="year",
                    y=["sales", "net_profit"],
                    barmode="group",
                    title="10-Year Revenue & Net Profit Trend (Rs. Cr)",
                    labels={
                        "value": "Amount (Rs. Cr)",
                        "year": "Year",
                        "variable": "Metric",
                    },
                )
                fig.update_layout(height=350, margin=dict(t=40, b=20, l=10, r=10))
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("P&L trend data not available.")

        with chart_col2:
            # 2. ROE and ROCE dual-axis line chart
            # Compute ROCE over historical years
            if not pl_df.empty and not bs_df.empty:
                merged_hist = pd.merge(
                    pl_df[["year", "profit_before_tax", "interest"]],
                    bs_df[["year", "equity_capital", "reserves", "borrowings"]],
                    on="year",
                )
                ebit_hist = merged_hist["profit_before_tax"].fillna(0) + merged_hist[
                    "interest"
                ].fillna(0)
                ce_hist = (
                    merged_hist["equity_capital"].fillna(0)
                    + merged_hist["reserves"].fillna(0)
                    + merged_hist["borrowings"].fillna(0)
                )
                merged_hist["roce_pct"] = np.where(
                    ce_hist > 0, (ebit_hist / ce_hist) * 100.0, np.nan
                )

                # Join with ratios
                trend_df = pd.merge(
                    ratios_df[["year", "return_on_equity_pct"]],
                    merged_hist[["year", "roce_pct"]],
                    on="year",
                    how="outer",
                ).sort_values("year")

                # Draw dual-axis chart
                fig = go.Figure()
                fig.add_trace(
                    go.Scatter(
                        x=trend_df["year"],
                        y=trend_df["return_on_equity_pct"],
                        name="ROE (%)",
                        mode="lines+markers",
                        line=dict(color="#1b9e77", width=2),
                    )
                )
                fig.add_trace(
                    go.Scatter(
                        x=trend_df["year"],
                        y=trend_df["roce_pct"],
                        name="ROCE (%)",
                        mode="lines+markers",
                        line=dict(color="#d95f02", width=2),
                        yaxis="y2",
                    )
                )
                fig.update_layout(
                    title="10-Year ROE & ROCE Trends",
                    xaxis=dict(title="Year"),
                    yaxis=dict(
                        title="ROE (%)",
                        title_font=dict(color="#1b9e77"),
                        tickfont=dict(color="#1b9e77"),
                    ),
                    yaxis2=dict(
                        title="ROCE (%)",
                        title_font=dict(color="#d95f02"),
                        tickfont=dict(color="#d95f02"),
                        anchor="x",
                        overlaying="y",
                        side="right",
                    ),
                    height=350,
                    margin=dict(t=40, b=20, l=10, r=10),
                    legend=dict(x=0.01, y=0.99),
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("ROE / ROCE trend data not available.")

        # Pros and Cons
        st.subheader("Business Pros & Cons")
        pro_col, con_col = st.columns(2)

        with pro_col:
            st.markdown("**Pros** (Strengths & Positives)")
            if pros_cons["pros"]:
                for pro in pros_cons["pros"]:
                    st.markdown(
                        f"<div class='badge-pro'>✔️ {pro}</div>", unsafe_allow_html=True
                    )
            else:
                st.write("No specific pros documented in source analysis.")

        with con_col:
            st.markdown("**Cons** (Risks & Negatives)")
            if pros_cons["cons"]:
                for con in pros_cons["cons"]:
                    st.markdown(
                        f"<div class='badge-con'>❌ {con}</div>", unsafe_allow_html=True
                    )
            else:
                st.write("No specific cons documented in source analysis.")
    else:
        st.error(f"Ticker '{ticker}' not found. Please select another company.")
