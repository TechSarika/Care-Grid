import streamlit as st
import pandas as pd
from datetime import datetime
from ui_helpers import (
    apply_caregrid_theme,
    render_sidebar_filters,
    COLOR_PRIMARY,
    COLOR_TERRACOTTA,
    COLOR_OCHRE
)
from services.db import get_cases, get_alerts, get_reports
from services.clusters import load_clusters
from services.allocation import optimize_resource_allocation
from services.reports import generate_report_markdown, export_report_pdf

try:
    st.set_page_config(page_title="Intelligence Reports - CareGrid", layout="wide")
except Exception:
    pass
apply_caregrid_theme()

selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

st.markdown("<h1>Community Health Intelligence Reports</h1>", unsafe_allow_html=True)
st.markdown(
    "<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
    "Executive intelligence synthesis powered by Claude LLM with offline fallback, historical audit logging, and publication-ready PDF exports."
    "</p>",
    unsafe_allow_html=True
)

try:
    cases_df = get_cases(
        zones=selected_zones,
        start_date=str(start_date),
        end_date=str(end_date),
        conditions=selected_conditions
    )
    alerts_df = get_alerts()
    cluster_artifacts = load_clusters()
    profiles = cluster_artifacts.get("cluster_profiles", {}) if cluster_artifacts else {}

    col_btn, col_info = st.columns([1.5, 3.5])

    with col_btn:
        generate_clicked = st.button("Generate Executive Intelligence Brief")

    with col_info:
        st.markdown(
            f"<div style='font-size: 0.8rem; color: #6B7772; padding-top: 8px;'>"
            f"Active dataset: {len(cases_df):,} cases • {len(selected_zones)} zones • Claude Sonnet / Offline Deterministic Engine"
            f"</div>",
            unsafe_allow_html=True
        )

    # State holding active report
    if generate_clicked:
        if cases_df.empty:
            st.warning("Cannot generate report: No cases in selected filter window.")
        else:
            with st.spinner("Synthesizing epidemiological surveillance & LP rebalancing data..."):
                alloc_res = optimize_resource_allocation(cases_df)
                rep_title, rep_body = generate_report_markdown(
                    cases_df=cases_df,
                    alerts_df=alerts_df,
                    cluster_profiles=profiles,
                    allocation_summary=alloc_res
                )
                st.session_state["active_report_title"] = rep_title
                st.session_state["active_report_body"] = rep_body
                st.success("New executive brief generated and saved to database!")

    # Check for report in session or load latest from DB
    current_title = st.session_state.get("active_report_title")
    current_body = st.session_state.get("active_report_body")

    if not current_body:
        recent_reports = get_reports(limit=1)
        if recent_reports:
            current_title = recent_reports[0]["title"]
            current_body = recent_reports[0]["body_md"]

    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)

    c_rep, c_hist = st.columns([3, 1.2])

    with c_rep:
        if current_body:
            # Action Buttons: Download MD and Download PDF
            d1, d2, d3 = st.columns([1, 1, 2])
            with d1:
                st.download_button(
                    label="Download Markdown (.md)",
                    data=current_body,
                    file_name=f"CareGrid_Brief_{datetime.now().strftime('%Y%m%d')}.md",
                    mime="text/markdown"
                )
            with d2:
                pdf_bytes = export_report_pdf(current_title or "CareGrid Brief", current_body)
                st.download_button(
                    label="Download PDF (.pdf)",
                    data=pdf_bytes,
                    file_name=f"CareGrid_Brief_{datetime.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf"
                )

            # Rendered Markdown box
            with st.container(border=True):
                st.markdown(current_body)
        else:
            st.info("No report generated yet. Click 'Generate Executive Intelligence Brief' above.")

    with c_hist:
        st.markdown("<h3>Brief Archive & History</h3>", unsafe_allow_html=True)
        history = get_reports(limit=10)
        if not history:
            st.markdown("<div style='font-size: 0.8rem; color: #6B7772;'>No past reports archived.</div>", unsafe_allow_html=True)
        else:
            for rep in history:
                st.markdown(
                    f"""
                    <div style="background: #FFFFFF; border: 1px solid #E4DED3; border-radius: 6px; padding: 0.75rem 0.9rem; margin-bottom: 0.6rem;">
                        <div style="font-weight: 600; font-size: 0.82rem; color: #1F4E45;">{rep['title']}</div>
                        <div style="font-size: 0.72rem; color: #6B7772; margin-top: 2px;">{rep['created_at']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

except Exception as e:
    st.warning(f"Error loading Intelligence Reports view: {str(e)}")
