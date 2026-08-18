import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from src.dashboard.utils.db import get_companies, get_ratios, get_pl

st.title("📈 Historical Trends & YoY Analysis")
st.write(
    "Overlay up to 3 metrics over a 10-year period and inspect year-over-year growth rates."
)

# 1. Search company
companies_df = get_companies()
company_options = [
    f"{row['id']} - {row['company_name']}" for _, row in companies_df.iterrows()
]
selected_option = st.selectbox("Select Company", company_options)

if selected_option:
    ticker = selected_option.split(" - ")[0]

    # 2. Query data
    ratios_df = get_ratios(ticker=ticker)
    pl_df = get_pl(ticker=ticker)

    # Merge on year
    merged_trend = pd.merge(
        ratios_df, pl_df[["year", "sales", "net_profit"]], on="year", how="outer"
    ).sort_values("year")

    # Map metrics dict
    metric_mapping = {
        "ROE (%)": "return_on_equity_pct",
        "NPM (%)": "net_profit_margin_pct",
        "OPM (%)": "operating_profit_margin_pct",
        "D/E Ratio": "debt_to_equity",
        "Interest Coverage (ICR)": "interest_coverage",
        "FCF (Cr)": "free_cash_flow_cr",
        "Asset Turnover": "asset_turnover",
        "Sales (Cr)": "sales",
        "Net Profit (Cr)": "net_profit",
        "Composite Quality Score": "composite_quality_score",
    }

    # Let user select up to 3 metrics
    selected_metrics = st.multiselect(
        "Select Metrics (Max 3)",
        list(metric_mapping.keys()),
        default=["ROE (%)", "Sales (Cr)"],
    )

    if len(selected_metrics) > 3:
        st.warning("Please select at most 3 metrics to display on the chart.")
        selected_metrics = selected_metrics[:3]

    if selected_metrics:
        fig = go.Figure()

        for idx, m_name in enumerate(selected_metrics):
            m_col = metric_mapping[m_name]

            # Extract historical values
            years = merged_trend["year"].tolist()
            vals = merged_trend[m_col].tolist()

            # Calculate YoY % changes
            yoy_labels = []
            for i in range(len(vals)):
                if (
                    i == 0
                    or pd.isna(vals[i])
                    or pd.isna(vals[i - 1])
                    or vals[i - 1] == 0
                ):
                    yoy_labels.append("")
                else:
                    diff = (vals[i] - vals[i - 1]) / abs(vals[i - 1]) * 100.0
                    yoy_labels.append(f"{'+' if diff >= 0 else ''}{diff:.1f}%")

            # Construct line plot trace with text annotations on each data point
            # Colors
            colors = ["#1b9e77", "#d95f02", "#7570b3"]

            fig.add_trace(
                go.Scatter(
                    x=years,
                    y=vals,
                    mode="lines+markers+text",
                    name=m_name,
                    text=yoy_labels,
                    textposition="top center",
                    line=dict(color=colors[idx % len(colors)], width=2),
                    marker=dict(size=6),
                    textfont=dict(size=8, color=colors[idx % len(colors)]),
                )
            )

        fig.update_layout(
            title=f"10-Year Historical Trends & YoY Growth — {ticker}",
            xaxis=dict(title="Year", tickmode="linear"),
            yaxis=dict(title="Value"),
            height=450,
            margin=dict(t=50, b=20, l=20, r=20),
            legend=dict(x=0.01, y=0.99),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Please select at least one metric to visualize the trend.")
