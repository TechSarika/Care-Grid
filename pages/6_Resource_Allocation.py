import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from ui_helpers import (
    apply_caregrid_theme,
    render_sidebar_filters,
    style_plotly_figure,
    render_kpi_card,
    COLOR_PRIMARY,
    COLOR_TERRACOTTA,
    COLOR_OCHRE,
    PALETTE_CHART
)
from services.db import get_cases, get_centers
from services.allocation import optimize_resource_allocation

try:
    st.set_page_config(page_title="Resource Allocation - CareGrid", layout="wide")
except Exception:
    pass
apply_caregrid_theme()

selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

st.markdown("<h1>Optimal Resource Allocation & Capacity Rebalancing</h1>", unsafe_allow_html=True)
st.markdown(
    "<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
    "PuLP Mixed-Integer Linear Program (MILP) maximizing priority-weighted demand coverage against capacity constraints."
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
    centers_df = get_centers()

    if cases_df.empty:
        st.warning("No case data available for current filter selection.")
    else:
        # Default capacity sums
        default_beds = int(centers_df["beds"].sum()) if not centers_df.empty else 440
        default_staff = int(centers_df["staff"].sum()) if not centers_df.empty else 240
        default_medicine = int(centers_df["medicine_units"].sum()) if not centers_df.empty else 12700
        default_camps = int(centers_df["camps_capacity"].sum()) if not centers_df.empty else 23

        # Interactive resource sliders in an editorial container
        st.markdown("<h3>Total Available Health Resources Budget</h3>", unsafe_allow_html=True)
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            tot_beds = st.slider("Inpatient Beds Pool", min_value=150, max_value=800, value=default_beds, step=10)
        with s2:
            tot_staff = st.slider("Clinical Staff Personnel", min_value=100, max_value=500, value=default_staff, step=5)
        with s3:
            tot_med = st.slider("Medicine Units (x100)", min_value=5000, max_value=25000, value=default_medicine, step=500)
        with s4:
            tot_camps = st.slider("Outreach Mobile Camps", min_value=8, max_value=50, value=default_camps, step=1)

        # Run LP optimization
        with st.spinner("Computing optimal mathematical allocation via PuLP..."):
            alloc_result = optimize_resource_allocation(
                cases_df=cases_df,
                total_beds=tot_beds,
                total_staff=tot_staff,
                total_medicine=tot_med,
                total_camps=tot_camps
            )

        alloc_df = alloc_result["allocation_table"]
        opt_cov = alloc_result["optimized_coverage_score"]
        base_cov = alloc_result["baseline_coverage_score"]
        pct_imp = alloc_result["pct_improvement"]

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Comparison KPI Cards
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Optimized Coverage", f"{opt_cov:.1f}%", f"+{pct_imp:.1f}% over baseline", True)
        with k2:
            render_kpi_card("Baseline (Naive Split)", f"{base_cov:.1f}%", "Equal zone division", False)
        with k3:
            render_kpi_card("Efficiency Gain", f"+{pct_imp:.1f}%", "LP objective improvement", True)
        with k4:
            render_kpi_card("Optimization Status", str(alloc_result["status"]), "Optimal integer solution", True)

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        # Resource Selection for Visualization
        c_chart, c_table = st.columns([1.3, 1.2])

        with c_chart:
            st.markdown("<h3>Zone Allocation: Optimal vs Baseline Naive Split</h3>", unsafe_allow_html=True)
            res_choice = st.selectbox(
                "Select Resource Category for Comparison Chart",
                ["Inpatient Beds", "Clinical Staff", "Medicine Units", "Outreach Camps"]
            )
            key_map = {
                "Inpatient Beds": ("opt_beds", "base_beds", "demand_beds"),
                "Clinical Staff": ("opt_staff", "base_staff", "demand_staff"),
                "Medicine Units": ("opt_medicine", "base_medicine", "demand_medicine"),
                "Outreach Camps": ("opt_camps", "base_camps", "demand_camps"),
            }
            opt_key, base_key, dem_key = key_map[res_choice]

            fig_bar = go.Figure()
            fig_bar.add_trace(go.Bar(
                x=alloc_df["zone"],
                y=alloc_df[opt_key],
                name="CareGrid Optimal (LP)",
                marker_color=COLOR_PRIMARY
            ))
            fig_bar.add_trace(go.Bar(
                x=alloc_df["zone"],
                y=alloc_df[base_key],
                name="Naive Equal Split",
                marker_color="#D9A441"
            ))
            fig_bar.add_trace(go.Scatter(
                x=alloc_df["zone"],
                y=alloc_df[dem_key],
                name="Observed Zone Demand",
                mode="lines+markers",
                line=dict(color=COLOR_TERRACOTTA, width=2, dash="dash"),
                marker=dict(size=6)
            ))
            fig_bar = style_plotly_figure(fig_bar, height=340)
            fig_bar.update_layout(barmode="group", xaxis_title="", yaxis_title="Allocated Units")
            st.plotly_chart(fig_bar, use_container_width=True)

        with c_table:
            st.markdown("<h3>Zone Rebalancing Breakdown</h3>", unsafe_allow_html=True)
            display_cols = ["zone", "weighted_score", "opt_beds", "opt_staff", "opt_medicine", "opt_camps"]
            alloc_view = alloc_df[display_cols].copy()
            alloc_view.columns = ["Zone", "Acuity Score", "Beds", "Staff", "Medicine", "Camps"]
            st.dataframe(alloc_view, use_container_width=True, hide_index=True)

            ranked_zones = alloc_df.sort_values(by="weighted_score", ascending=False)["zone"].tolist()
            if len(ranked_zones) >= 2:
                focus_text = f"<b>{ranked_zones[0]}</b> and <b>{ranked_zones[1]}</b>"
            elif len(ranked_zones) == 1:
                focus_text = f"<b>{ranked_zones[0]}</b>"
            else:
                focus_text = "the selected zones"

            st.markdown(
                f"""
                <div style="background: #FFFFFF; border: 1px solid #E4DED3; border-radius: 6px; padding: 0.9rem; margin-top: 10px; font-size: 0.8rem; color: #1E2A28;">
                    <b>Algorithm Decision Insight:</b> The linear program redirected high-acuity allocations towards 
                    {focus_text}, 
                    while preserving safe service floors in lower-volume zones.
                </div>
                """,
                unsafe_allow_html=True
            )

except Exception as e:
    st.warning(f"Error executing Resource Allocation engine: {str(e)}")
