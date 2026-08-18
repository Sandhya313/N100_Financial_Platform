import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from src.dashboard.utils.db import (
    get_peers,
    get_ratios,
    get_pl,
    get_bs,
    get_sectors,
    get_companies,
)

st.title("👥 Peer Comparison Dashboard")

# Get configuration year
year = st.session_state.get("selected_year", 2024)

# 1. Fetch peer groups
peer_groups_df = get_peers()
peer_groups_list = sorted(peer_groups_df["peer_group_name"].unique().tolist())

selected_pg = st.selectbox("Select Peer Group", peer_groups_list)

if selected_pg:
    # Get all companies in this peer group
    pg_companies = peer_groups_df[peer_groups_df["peer_group_name"] == selected_pg]
    pg_company_ids = pg_companies["company_id"].unique().tolist()

    # Let user select a target company to highlight/compare
    selected_ticker = st.selectbox("Compare Ticker", sorted(pg_company_ids))

    # Query metrics for all companies in this peer group
    # We will join balancesheet, profitandloss, and financial_ratios
    companies_df = get_companies()
    ratios_df = get_ratios(year=year)
    pl_df = get_pl(
        ""
    )  # Fetch all P&L for year (we will load from ratios and join details)

    # To keep it extremely robust, let's query all ratios for the selected year
    all_ratios = ratios_df[ratios_df["company_id"].isin(pg_company_ids)].copy()
    all_ratios = pd.merge(
        all_ratios, companies_df, left_on="company_id", right_on="id", how="left"
    )

    # Map benchmark flag
    benchmark_map = dict(zip(pg_companies["company_id"], pg_companies["is_benchmark"]))
    all_ratios["Is Benchmark"] = (
        all_ratios["company_id"]
        .map(benchmark_map)
        .map(lambda x: True if str(x) == "1" or x is True else False)
    )

    # Calculate ROCE on the fly for all companies in the peer group for the selected year
    # Connect directly to SQLite to do a fast joined query for the peer group
    import sqlite3

    conn = sqlite3.connect("db/nifty100.db")
    query = """
    SELECT 
        fr.company_id,
        (IFNULL(pl.profit_before_tax, 0) + IFNULL(pl.interest, 0)) AS ebit,
        (IFNULL(bs.equity_capital, 0) + IFNULL(bs.reserves, 0) + IFNULL(bs.borrowings, 0)) AS capital_employed
    FROM financial_ratios fr
    LEFT JOIN profitandloss pl ON fr.company_id = pl.company_id AND fr.year = pl.year
    LEFT JOIN balancesheet bs ON fr.company_id = bs.company_id AND fr.year = bs.year
    WHERE fr.year = ? AND fr.company_id IN ({})
    """.format(",".join(["?"] * len(pg_company_ids)))

    roce_df = pd.read_sql(query, conn, params=[year] + pg_company_ids)
    conn.close()

    roce_df["roce_pct"] = np.where(
        roce_df["capital_employed"] > 0,
        (roce_df["ebit"] / roce_df["capital_employed"]) * 100.0,
        np.nan,
    )
    roce_map = dict(zip(roce_df["company_id"], roce_df["roce_pct"]))

    all_ratios["roce_pct"] = all_ratios["company_id"].map(roce_map)

    # Metrics to display in peer radar & grid
    # Axes: ROE, ROCE, NPM, D/E, FCF, PAT CAGR 5yr, Revenue CAGR 5yr, Composite Score
    axes = [
        "ROE (%)",
        "ROCE (%)",
        "NPM (%)",
        "D/E",
        "FCF (Cr)",
        "PAT CAGR (%)",
        "Rev CAGR (%)",
        "Quality Score",
    ]
    metrics = [
        "return_on_equity_pct",
        "roce_pct",
        "net_profit_margin_pct",
        "debt_to_equity",
        "free_cash_flow_cr",
        "pat_cagr_5yr",
        "revenue_cagr_5yr",
        "composite_quality_score",
    ]

    # Draw Radar Chart (Scatterpolar)
    st.subheader(f"Financial Position Radar — {selected_ticker} vs Peer Avg")

    # Normalize metrics between 0 and 100 for the radar chart representation
    scaled_data = {}
    comp_row = (
        all_ratios[all_ratios["company_id"] == selected_ticker].iloc[0]
        if not all_ratios[all_ratios["company_id"] == selected_ticker].empty
        else None
    )

    company_values = []
    peer_avg_values = []

    for m in metrics:
        vals = pd.to_numeric(all_ratios[m], errors="coerce").dropna()
        if vals.empty:
            company_values.append(0.0)
            peer_avg_values.append(0.0)
            continue

        mn = float(vals.min())
        mx = float(vals.max())

        # Scale company value
        c_val = (
            comp_row[m] if comp_row is not None and pd.notna(comp_row[m]) else np.nan
        )
        if pd.notna(c_val):
            try:
                c_val = float(c_val)
            except (ValueError, TypeError):
                c_val = np.nan
        p_avg = float(vals.mean())

        if mx != mn:
            c_scaled = ((c_val - mn) / (mx - mn)) * 100.0 if pd.notna(c_val) else 0.0
            p_scaled = ((p_avg - mn) / (mx - mn)) * 100.0
        else:
            c_scaled = 100.0 if pd.notna(c_val) else 0.0
            p_scaled = 100.0

        if m == "debt_to_equity":
            # Invert: lower D/E is better
            c_scaled = 100.0 - c_scaled
            p_scaled = 100.0 - p_scaled

        company_values.append(c_scaled)
        peer_avg_values.append(p_scaled)

    # Close loops for radar plots
    company_values += company_values[:1]
    peer_avg_values += peer_avg_values[:1]
    axes_closed = axes + axes[:1]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=company_values,
            theta=axes_closed,
            fill="toself",
            name=f"{selected_ticker} (Percentile Position)",
            line=dict(color="#1b9e77", width=2),
        )
    )
    fig.add_trace(
        go.Scatterpolar(
            r=peer_avg_values,
            theta=axes_closed,
            line=dict(color="#d95f02", width=1.5, dash="dash"),
            name="Peer Group Avg Position",
        )
    )
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=True,
        height=380,
        margin=dict(t=20, b=20, l=10, r=10),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Side-by-side KPI Grid
    st.subheader(f"Peer Group Comparison Table ({selected_pg})")

    # Format and select columns
    grid_cols = [
        "company_id",
        "company_name",
        "composite_quality_score",
        "return_on_equity_pct",
        "roce_pct",
        "net_profit_margin_pct",
        "debt_to_equity",
        "free_cash_flow_cr",
        "interest_coverage",
        "Is Benchmark",
    ]
    grid_df = (
        all_ratios[grid_cols]
        .rename(
            columns={
                "company_id": "Ticker",
                "company_name": "Company Name",
                "composite_quality_score": "Quality Score",
                "return_on_equity_pct": "ROE (%)",
                "roce_pct": "ROCE (%)",
                "net_profit_margin_pct": "NPM (%)",
                "debt_to_equity": "D/E",
                "free_cash_flow_cr": "FCF (Cr)",
                "interest_coverage": "ICR",
            }
        )
        .sort_values(by="Quality Score", ascending=False)
    )

    # Highlight function
    def highlight_benchmark(row):
        if row["Is Benchmark"]:
            return ["background-color: #FFE699; font-weight: bold"] * len(row)
        return [""] * len(row)

    st.dataframe(
        grid_df.style.apply(highlight_benchmark, axis=1),
        use_container_width=True,
        hide_index=True,
    )
