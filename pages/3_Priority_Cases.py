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
    PRIORITY_COLORS
)
from services.db import get_cases
from services.priority import load_priority_model, train_priority_model, explain_case

try:
    st.set_page_config(page_title="Priority Cases - CareGrid", layout="wide")
except Exception:
    pass
apply_caregrid_theme()

selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

st.markdown("<h1>Patient Triage Priority & Model Governance</h1>", unsafe_allow_html=True)
st.markdown(
    "<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
    "Random Forest urgency classification, feature attribution weights, case-level triage explanations, and algorithmic fairness audits."
    "</p>",
    unsafe_allow_html=True
)

@st.cache_data
def load_priority_artifacts():
    artifacts = load_priority_model()
    if not artifacts:
        df_all = get_cases()
        artifacts = train_priority_model(df_all)
    return artifacts

try:
    artifacts = load_priority_artifacts()
    cases_df = get_cases(
        zones=selected_zones,
        start_date=str(start_date),
        end_date=str(end_date),
        conditions=selected_conditions,
        limit=1000
    )

    if not artifacts:
        st.warning("Priority model artifacts are not initialized yet.")
    elif cases_df.empty:
        st.warning("No cases match the selected filter criteria.")
    else:
        metrics = artifacts["metrics"]

        fairness_rows = artifacts.get("fairness_by_zone", [])
        avg_high_risk_recall = (
            sum(r.get("high_risk_recall", 0.0) for r in fairness_rows) / len(fairness_rows)
            if fairness_rows else 0.0
        )
        # Top Model Metrics Cards
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Classifier Accuracy", f"{metrics['accuracy']*100:.1f}%", "Realistic label noise", True)
        with m2:
            render_kpi_card("Weighted F1 Score", f"{metrics['weighted_f1']*100:.1f}%", "Multi-class balanced", True)
        with m3:
            render_kpi_card("High-Risk Sensitivity", f"{avg_high_risk_recall*100:.1f}%", "Mean zone recall rate", avg_high_risk_recall >= 0.85)
        with m4:
            render_kpi_card("Model Architecture", "Random Forest", "100 Trees • Max Depth 12", True)

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        # Confusion Matrix & Feature Importance
        c_cm, c_feat = st.columns([1, 1.2])

        with c_cm:
            st.markdown("<h3>Confusion Matrix (Held-out Test Set)</h3>", unsafe_allow_html=True)
            cm_data = metrics["confusion_matrix"]
            labels = metrics["classes"]

            fig_cm = px.imshow(
                cm_data,
                labels=dict(x="Predicted Urgency", y="True Urgency", color="Cases"),
                x=labels,
                y=labels,
                text_auto=True,
                color_continuous_scale=[[0, "#F6F3EE"], [0.5, "#D9A441"], [1.0, "#1F4E45"]]
            )
            fig_cm = style_plotly_figure(fig_cm, height=290)
            st.plotly_chart(fig_cm, use_container_width=True)

        with c_feat:
            st.markdown("<h3>Predictive Feature Importances</h3>", unsafe_allow_html=True)
            feat_df = pd.DataFrame(artifacts["feature_importances"])
            fig_feat = px.bar(
                feat_df.sort_values(by="importance", ascending=True),
                x="importance",
                y="feature",
                orientation="h",
                color_discrete_sequence=[COLOR_PRIMARY]
            )
            fig_feat = style_plotly_figure(fig_feat, height=290)
            fig_feat.update_layout(xaxis_title="Relative Weight", yaxis_title="")
            st.plotly_chart(fig_feat, use_container_width=True)

        st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)

        # Fairness Audit by Zone
        st.markdown("<h3>Fairness Audit: High-Risk Recall by Operational Zone</h3>", unsafe_allow_html=True)
        fairness_df = pd.DataFrame(artifacts["fairness_by_zone"])
        
        fig_fair = px.bar(
            fairness_df,
            x="zone",
            y="high_risk_recall",
            color="high_risk_recall",
            color_continuous_scale=[[0.0, "#B3392B"], [0.85, "#D9A441"], [1.0, "#5B8C6E"]],
            range_y=[0.6, 1.05]
        )
        fig_fair.add_hline(y=0.90, line_dash="dot", line_color=COLOR_TERRACOTTA, annotation_text="Target Floor (90%)")
        fig_fair = style_plotly_figure(fig_fair, height=260)
        fig_fair.update_layout(xaxis_title="", yaxis_title="High-Risk Recall", coloraxis_showscale=False)
        st.plotly_chart(fig_fair, use_container_width=True)

        st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)

        # Interactive Sortable Table with Badges & "Why" Explanations
        st.markdown("<h3>Active Priority Caseload (Filtered View)</h3>", unsafe_allow_html=True)

        # Priority filter tab
        priority_filter = st.radio(
            "Filter by Urgency Badge",
            ["All", "Critical", "High", "Medium", "Low"],
            horizontal=True
        )

        display_df = cases_df.copy()
        if priority_filter != "All":
            display_df = display_df[display_df["priority_label"] == priority_filter]

        # Generate "Why" explanation column
        display_df["triage_rationale"] = display_df.apply(explain_case, axis=1)

        table_cols = [
            "case_id", "date", "zone", "priority_label",
            "condition", "age_group", "severity_score",
            "wait_hours", "resource_requested", "triage_rationale"
        ]
        sub_table = display_df[table_cols].head(100).copy()
        sub_table.columns = [
            "Case ID", "Date", "Zone", "Priority",
            "Condition", "Age", "Severity",
            "Wait (h)", "Resource", "Triage Rationale (Why)"
        ]

        st.dataframe(
            sub_table,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Priority": st.column_config.TextColumn(
                    "Priority",
                    help="Random Forest Urgency Label"
                ),
                "Severity": st.column_config.ProgressColumn(
                    "Severity",
                    format="%.1f",
                    min_value=1.0,
                    max_value=10.0
                ),
                "Triage Rationale (Why)": st.column_config.TextColumn(
                    "Triage Rationale (Why)",
                    width="large"
                )
            }
        )

except Exception as e:
    st.warning(f"Error rendering Priority Cases view: {str(e)}")
