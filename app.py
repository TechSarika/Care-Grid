import streamlit as st
from ui_helpers import apply_caregrid_theme
from services.bootstrap import run_bootstrap_pipeline

# Ensure seed & initialize SQLite & ML models once on first load
@st.cache_resource
def initialize_caregrid():
    return run_bootstrap_pipeline()

try:
    st.set_page_config(
        page_title="CareGrid - Community Health Intelligence",
        layout="wide",
        initial_sidebar_state="expanded"
    )
except Exception:
    pass

apply_caregrid_theme()
initialize_caregrid()

# Streamlit Multi-Page Navigation definition
pages = [
    st.Page("pages/1_Overview.py", title="Overview", default=True),
    st.Page("pages/2_Data_&_Quality.py", title="Data & Quality"),
    st.Page("pages/3_Priority_Cases.py", title="Priority Cases"),
    st.Page("pages/4_Need_Clusters.py", title="Need Clusters"),
    st.Page("pages/5_Alerts.py", title="Alerts"),
    st.Page("pages/6_Resource_Allocation.py", title="Resource Allocation"),
    st.Page("pages/7_Reports.py", title="Reports"),
]

pg = st.navigation(pages)
pg.run()
