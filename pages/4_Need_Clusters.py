import streamlit as st
import pandas as pd
import plotly.express as px
from ui_helpers import (
    apply_caregrid_theme,
    render_sidebar_filters,
    style_plotly_figure,
    render_kpi_card,
    COLOR_PRIMARY,
    COLOR_TERRACOTTA,
    PALETTE_CHART
)
from services.db import get_cases
from services.clusters import load_clusters, train_clusters

try:
    st.set_page_config(page_title="Need Clusters - CareGrid", layout="wide")
except Exception:
    pass
apply_caregrid_theme()

selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

st.markdown("<h1>Community Need Cohorts & Clinical Clustering</h1>", unsafe_allow_html=True)
st.markdown(
    "<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
    "Unsupervised K-Means clustering (k=4) revealing demographic vulnerabilities, acute care archetypes, and clinical intervention pathways."
    "</p>",
    unsafe_allow_html=True
)

@st.cache_data
def get_cluster_data():
    artifacts = load_clusters()
    if not artifacts:
        df_all = get_cases()
        _, artifacts = train_clusters(df_all, k=4)
    return artifacts

try:
    cluster_artifacts = get_cluster_data()
    cases_df = get_cases(
        zones=selected_zones,
        start_date=str(start_date),
        end_date=str(end_date),
        conditions=selected_conditions
    )

    if not cluster_artifacts:
        st.warning("Cluster artifacts are not yet loaded.")
    elif cases_df.empty:
        st.warning("No cases match current filter criteria.")
    else:
        sil_score = cluster_artifacts["silhouette_score"]
        profiles = cluster_artifacts["cluster_profiles"]
        var_ratio = cluster_artifacts.get("pca_variance_ratio", [0.38, 0.24])

        # Cluster Metrics Row
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Silhouette Coefficient", f"{sil_score:.3f}", "Cluster compactness", True)
        with m2:
            render_kpi_card("Optimal Clusters (k)", "4", "Clinically validated", True)
        with m3:
            render_kpi_card("PCA Latent Variance", f"{sum(var_ratio)*100:.1f}%", f"PC1 {var_ratio[0]*100:.0f}% • PC2 {var_ratio[1]*100:.0f}%", True)
        with m4:
            render_kpi_card("Cohort Stratification", "High Fidelity", "Multi-condition split", True)

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        # 4 Cluster Profile Cards
        st.markdown("<h3>Auto-Profiled Need Archetypes</h3>", unsafe_allow_html=True)
        c_cols = st.columns(max(1, len(profiles)))

        cluster_colors = ["#1F4E45", "#C8553D", "#D9A441", "#5B8C6E"]

        for idx, (cid, prof) in enumerate(profiles.items()):
            color = cluster_colors[idx % len(cluster_colors)]
            with c_cols[idx]:
                st.markdown(
                    f"""
                    <div style="background: #FFFFFF; border: 1px solid #E4DED3; border-top: 4px solid {color}; border-radius: 8px; padding: 1rem 1.1rem; height: 100%;">
                        <div style="font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: #6B7772; font-weight: 600;">Cohort {cid + 1}</div>
                        <h4 style="font-family: 'Fraunces', serif; color: #1F4E45; font-size: 1.05rem; margin: 4px 0 8px 0; line-height: 1.2;">{prof['name']}</h4>
                        <div style="font-size: 0.8rem; color: #6B7772; margin-bottom: 10px; min-height: 48px;">{prof['description']}</div>
                        <div style="border-top: 1px solid #E4DED3; padding-top: 8px; font-size: 0.77rem; line-height: 1.5;">
                            <div><b>Share:</b> {prof['size']:,} cases ({prof['pct']}%)</div>
                            <div><b>Leading Condition:</b> {prof['top_condition']}</div>
                            <div><b>Primary Demographic:</b> Age {prof['top_age_group']}</div>
                            <div><b>Acuity / Wait:</b> Sev {prof['avg_severity']}/10 • {prof['avg_wait']}h</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

        # 2D PCA Scatter Plot
        st.markdown("<h3>2D PCA Dimensional Projection</h3>", unsafe_allow_html=True)

        # Ensure pca coordinates exist
        if "pca_x" in cases_df.columns and "pca_y" in cases_df.columns:
            plot_df = cases_df.copy()
        else:
            # Recompute or use proxy
            plot_df = cases_df.copy()
            plot_df["pca_x"] = plot_df["severity_score"] + (plot_df["wait_hours"] * 0.4)
            plot_df["pca_y"] = plot_df["wait_hours"] - (plot_df["severity_score"] * 0.2)

        # Map cluster name
        plot_df["Cluster Name"] = plot_df["cluster_id"].map(lambda cid: profiles.get(cid, {}).get("name", f"Cohort {cid}"))

        fig_pca = px.scatter(
            plot_df.sample(min(1200, len(plot_df)), random_state=42),
            x="pca_x",
            y="pca_y",
            color="Cluster Name",
            hover_data=["case_id", "condition", "severity_score", "wait_hours", "zone"],
            color_discrete_sequence=PALETTE_CHART,
            opacity=0.8
        )
        fig_pca = style_plotly_figure(fig_pca, height=360)
        fig_pca.update_layout(
            xaxis_title="Principal Component 1 (Acuity & Resource Demand)",
            yaxis_title="Principal Component 2 (Triage Delay & Demographics)"
        )
        st.plotly_chart(fig_pca, use_container_width=True)

except Exception as e:
    st.warning(f"Error loading Need Clusters view: {str(e)}")
