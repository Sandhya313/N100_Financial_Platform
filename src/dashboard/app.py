import os
import sys

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st

st.set_page_config(
    page_title="Nifty 100 Financial Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .metric-card {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 8px;
        border-left: 5px solid #007bff;
        margin-bottom: 10px;
    }
    .badge-pro {
        background-color: #d4edda;
        color: #155724;
        padding: 4px 8px;
        border-radius: 4px;
        margin-right: 5px;
        margin-bottom: 5px;
        display: inline-block;
        font-size: 0.85em;
    }
    .badge-con {
        background-color: #f8d7da;
        color: #721c24;
        padding: 4px 8px;
        border-radius: 4px;
        margin-right: 5px;
        margin-bottom: 5px;
        display: inline-block;
        font-size: 0.85em;
    }
</style>
""",
    unsafe_allow_html=True,
)

home_page = st.Page("pages/01_home.py", title="Home Dashboard", icon="🏠")
profile_page = st.Page("pages/02_profile.py", title="Company Profile", icon="🏢")
screener_page = st.Page("pages/03_screener.py", title="Stock Screener", icon="🔍")
peers_page = st.Page("pages/04_peers.py", title="Peer Comparison", icon="👥")
trends_page = st.Page("pages/05_trends.py", title="Historical Trends", icon="📈")
sectors_page = st.Page("pages/06_sectors.py", title="Sector Insights", icon="📊")
capital_page = st.Page("pages/07_capital.py", title="Capital Map", icon="🗺️")
reports_page = st.Page("pages/08_reports.py", title="Annual Reports", icon="📋")

pg = st.navigation(
    [
        home_page,
        profile_page,
        screener_page,
        peers_page,
        trends_page,
        sectors_page,
        capital_page,
        reports_page,
    ]
)

st.sidebar.title("Platform Settings")
year_selected = st.sidebar.selectbox(
    "Analysis Year", [2024, 2023, 2022, 2021, 2020, 2019], index=0
)
st.session_state["selected_year"] = year_selected

pg.run()
