import os
import sys

# Add project root to python path to resolve src imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
import requests
import pandas as pd
from src.dashboard.utils.db import get_companies, get_annual_reports

st.title("📋 Annual Reports & BSE Filings")
st.write("Browse and download annual financial reports for Nifty 100 companies.")

# Search Box
companies_df = get_companies()
company_options = [
    f"{row['id']} - {row['company_name']}" for _, row in companies_df.iterrows()
]
selected_option = st.selectbox("Search Company", company_options)


@st.cache_data(ttl=3600)
def check_pdf_link(url):
    """Cached check to see if the PDF link exists and is accessible."""
    if not url or not str(url).startswith("http"):
        return False
    try:
        # Use HEAD request with a timeout of 2 seconds to keep page load fast
        r = requests.head(url, timeout=2.0, allow_redirects=True)
        return r.status_code == 200
    except Exception:
        return False


if selected_option:
    ticker = selected_option.split(" - ")[0]

    # Fetch links
    reports = get_annual_reports(ticker)

    st.subheader(f"Available Filings for {ticker}")

    if not reports.empty:
        for idx, row in reports.iterrows():
            yr = row["year"]
            url = row["report_url"]

            col_year, col_status = st.columns([1, 4])

            with col_year:
                st.write(f"**FY {yr}**")

            with col_status:
                if pd.isna(url) or not str(url).strip():
                    st.markdown(
                        "<span style='color: red; font-weight: bold;'>❌ Filing link not recorded</span>",
                        unsafe_allow_html=True,
                    )
                else:
                    # Check URL existence (cached)
                    is_valid = check_pdf_link(url)

                    if is_valid:
                        st.markdown(
                            f"📥 [Download Annual Report PDF ({yr})]({url})",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            "<span style='color: #721c24; background-color: #f8d7da; padding: 4px 8px; border-radius: 4px; font-size: 0.85em;'>⚠️ Report unavailable (BSE link returned 404 or timed out)</span>",
                            unsafe_allow_html=True,
                        )
            st.divider()
    else:
        st.info("No annual reports found in the documents archive for this company.")
