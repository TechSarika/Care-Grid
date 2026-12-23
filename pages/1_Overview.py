import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from ui_helpers import (
    apply_caregrid_theme,
    render_sidebar_filters,
    render_kpi_card,
    style_plotly_figure,
    render_priority_badge,
    COLOR_PRIMARY,
    COLOR_TERRACOTTA,
    COLOR_OCHRE,
    PALETTE_CHART,
    PRIORITY_COLORS
)
from services.db import get_cases, get_alerts, get_centers
from services.kpis import compute_kpis
from services.bootstrap import run_bootstrap_pipeline

try:
    st.set_page_config(
        page_title="CareGrid - Community Health Intelligence",
        layout="wide",
        initial_sidebar_state="expanded"
    )
except Exception:
    pass

apply_caregrid_theme()

# Ensure bootstrap is completed
@st.cache_resource
def ensure_initialized():
    return run_bootstrap_pipeline()

ensure_initialized()

# Global filters
selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

@st.cache_data
def load_data(zones_tuple, s_date, e_date, conds_tuple):
    df_c = get_cases(
        zones=list(zones_tuple),
        start_date=str(s_date),
        end_date=str(e_date),
        conditions=list(conds_tuple)
    )
    df_alerts = get_alerts(limit=5)
    df_centers = get_centers()
    return df_c, df_alerts, df_centers

try:
    cases_df, alerts_df, centers_df = load_data(
        tuple(selected_zones),
        start_date,
        end_date,
        tuple(selected_conditions)
    )

    st.markdown("<h1>Executive Health Intelligence Overview</h1>", unsafe_allow_html=True)
    st.markdown(
        f"<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
        f"Real-time surveillance & resource decision support across {len(selected_zones)} operational zones "
        f"({start_date} to {end_date})</p>",
        unsafe_allow_html=True
    )

    if cases_df.empty:
        st.warning("No case records match the currently selected filters. Please expand your filter criteria in the sidebar.")
    else:
        # Compute KPIs
        kpis = compute_kpis(cases_df, centers_df)

        # 5 KPI cards in one row
        k1, k2, k3, k4, k5 = st.columns(5)
        with k1:
            render_kpi_card("Total Registered Cases", kpis["total_cases"]["value"], kpis["total_cases"]["delta"], kpis["total_cases"]["is_positive"])
        with k2:
            render_kpi_card("Average Triage Wait", kpis["avg_wait"]["value"], kpis["avg_wait"]["delta"], kpis["avg_wait"]["is_positive"])
        with k3:
            render_kpi_card("Clinical Resolution Rate", kpis["resolution_rate"]["value"], kpis["resolution_rate"]["delta"], kpis["resolution_rate"]["is_positive"])
        with k4:
            render_kpi_card("Inpatient Capacity Load", kpis["resource_utilization"]["value"], kpis["resource_utilization"]["delta"], kpis["resource_utilization"]["is_positive"])
        with k5:
            render_kpi_card("Unmet High-Risk Demand", kpis["unmet_demand_pct"]["value"], kpis["unmet_demand_pct"]["delta"], kpis["unmet_demand_pct"]["is_positive"])

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        # Row 1 of Charts: Cases over Time & Cases by Zone
        col_time, col_zone = st.columns([3, 2])

        with col_time:
            st.markdown("<h3>Epidemiological Trajectory (Weekly Intake)</h3>", unsafe_allow_html=True)
            cases_df["date_dt"] = pd.to_datetime(cases_df["date"])
            weekly_trend = cases_df.resample("W-MON", on="date_dt").agg(
                total_cases=("case_id", "count"),
                avg_wait=("wait_hours", "mean"),
                critical_cases=("priority_label", lambda s: (s == "Critical").sum())
            ).reset_index()

            fig_time = go.Figure()
            fig_time.add_trace(go.Scatter(
                x=weekly_trend["date_dt"],
                y=weekly_trend["total_cases"],
                mode="lines+markers",
                name="Total Cases",
                line=dict(color=COLOR_PRIMARY, width=2.5),
                marker=dict(size=4)
            ))
            fig_time.add_trace(go.Scatter(
                x=weekly_trend["date_dt"],
                y=weekly_trend["critical_cases"],
                mode="lines",
                name="Critical Priority",
                line=dict(color=COLOR_TERRACOTTA, width=1.8, dash="dot")
            ))
            fig_time = style_plotly_figure(fig_time, height=310)
            st.plotly_chart(fig_time, use_container_width=True)

        with col_zone:
            st.markdown("<h3>Caseload Distribution by Zone</h3>", unsafe_allow_html=True)
            zone_counts = cases_df["zone"].value_counts().reset_index()
            zone_counts.columns = ["zone", "count"]
            zone_counts = zone_counts.sort_values(by="count", ascending=True)

            fig_zone = px.bar(
                zone_counts,
                x="count",
                y="zone",
                orientation="h",
                color_discrete_sequence=[COLOR_PRIMARY]
            )
            fig_zone = style_plotly_figure(fig_zone, height=310)
            fig_zone.update_layout(xaxis_title="Cases", yaxis_title="")
            st.plotly_chart(fig_zone, use_container_width=True)

        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

        # Row 2 of Charts: Condition Donut, Map of cases, and Alerts Panel
        col_donut, col_map, col_alerts = st.columns([1.2, 1.8, 1.2])

        with col_donut:
            st.markdown("<h3>Clinical Condition Mix</h3>", unsafe_allow_html=True)
            cond_counts = cases_df["condition"].value_counts().reset_index()
            cond_counts.columns = ["condition", "count"]

            fig_donut = px.pie(
                cond_counts,
                names="condition",
                values="count",
                hole=0.55,
                color_discrete_sequence=PALETTE_CHART
            )
            fig_donut = style_plotly_figure(fig_donut, height=320)
            fig_donut.update_traces(textposition="inside", textinfo="percent")
            fig_donut.update_layout(showlegend=True, legend=dict(orientation="v", x=1.02, y=0.5))
            st.plotly_chart(fig_donut, use_container_width=True)

        with col_map:
            st.markdown("<h3>Geographic Triage Density Map</h3>", unsafe_allow_html=True)
            # Group by zone for aggregated markers
            zone_geo = cases_df.groupby("zone").agg(
                lat=("lat", "mean"),
                lng=("lng", "mean"),
                case_count=("case_id", "count"),
                avg_severity=("severity_score", "mean"),
                critical_count=("priority_label", lambda p: (p == "Critical").sum())
            ).reset_index()

            fig_map = px.scatter_map(
                zone_geo,
                lat="lat",
                lon="lng",
                size="case_count",
                color="avg_severity",
                hover_name="zone",
                hover_data={"case_count": True, "critical_count": True, "avg_severity": ":.1f", "lat": False, "lng": False},
                color_continuous_scale=[[0, "#5B8C6E"], [0.5, "#D9A441"], [1.0, "#B3392B"]],
                size_max=32,
                zoom=10.5,
                center=dict(lat=37.765, lon=-122.42),
                map_style="open-street-map"
            )
            fig_map.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=0, r=0, t=10, b=0),
                height=320,
                coloraxis_colorbar=dict(title="Avg Severity", len=0.75, thickness=12)
            )
            st.plotly_chart(fig_map, use_container_width=True)

        with col_alerts:
            st.markdown("<h3>Active Anomaly Feed</h3>", unsafe_allow_html=True)
            if alerts_df.empty:
                st.info("No active anomalies recorded.")
            else:
                for _, alert in alerts_df.iterrows():
                    st.markdown(
                        f"""
                        <div style="background: #FFFFFF; border: 1px solid #E4DED3; border-radius: 6px; padding: 0.6rem 0.8rem; margin-bottom: 0.5rem;">
                            <div style="display: flex; justify-content: space-between; align-items: baseline;">
                                <strong style="color: #1F4E45; font-size: 0.82rem;">{alert['zone']}</strong>
                                <span style="font-size: 0.7rem; color: #6B7772;">{alert['date']}</span>
                            </div>
                            <div style="font-size: 0.78rem; color: #1E2A28; margin-top: 2px;">
                                {alert['metric']}: <b>{alert['value']}</b> (Score {alert['score']})
                            </div>
                            <div style="margin-top: 4px;">
                                <span class="badge-pill {'badge-critical' if alert['status'] == 'Open' else 'badge-low'}">{alert['status']}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

except Exception as e:
    st.warning(f"An unexpected error occurred while loading Overview: {str(e)}")
