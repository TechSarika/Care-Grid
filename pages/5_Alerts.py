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
    COLOR_OCHRE
)
from services.db import get_alerts, update_alert_status
from services.anomaly import load_anomaly_model, detect_anomalies
from services.db import get_cases

try:
    st.set_page_config(page_title="Anomaly Alerts - CareGrid", layout="wide")
except Exception:
    pass
apply_caregrid_theme()

selected_zones, start_date, end_date, selected_conditions = render_sidebar_filters()

st.markdown("<h1>Surge Anomaly Surveillance & Incident Queue</h1>", unsafe_allow_html=True)
st.markdown(
    "<p style='color: #6B7772; font-size: 0.95rem; margin-top: -0.25rem; margin-bottom: 1.5rem;'>"
    "Isolation Forest surveillance flagging localized case volume spikes and severe triage wait-time deviations."
    "</p>",
    unsafe_allow_html=True
)

try:
    alerts_raw = get_alerts()

    if alerts_raw.empty:
        st.info("No anomalies detected in the current observation cycle.")
    else:
        # Filter alerts by zone and date window
        alerts_df = alerts_raw[alerts_raw["zone"].isin(selected_zones)].copy()
        if "date" in alerts_df.columns:
            alerts_df["date_dt"] = pd.to_datetime(alerts_df["date"])
            alerts_df = alerts_df[
                (alerts_df["date_dt"] >= pd.to_datetime(start_date)) &
                (alerts_df["date_dt"] <= pd.to_datetime(end_date))
            ]

        open_cnt = int((alerts_df["status"] == "Open").sum()) if not alerts_df.empty else 0
        resolved_cnt = int((alerts_df["status"] == "Resolved").sum()) if not alerts_df.empty else 0
        max_score = float(alerts_df["score"].max()) if not alerts_df.empty else 0.0

        # KPI Row
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            render_kpi_card("Active Open Alerts", str(open_cnt), "Pending clinic review", open_cnt == 0)
        with a2:
            render_kpi_card("Resolved Incidents", str(resolved_cnt), "Mitigated & staffed", True)
        with a3:
            render_kpi_card("Peak Anomaly Score", f"{max_score:.3f}", "Isolation Forest deviation", True)
        with a4:
            render_kpi_card("Detection Baseline", "Isolation Forest", "Contamination rate 5%", True)

        st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

        if not alerts_df.empty:
            # 1. Timeline of Anomalies
            st.markdown("<h3>Epidemic Anomaly Incident Timeline</h3>", unsafe_allow_html=True)

            fig_timeline = px.scatter(
                alerts_df,
                x="date",
                y="zone",
                size="score",
                color="metric",
                symbol="status",
                hover_data=["metric", "value", "score", "status"],
                color_discrete_map={
                    "Weekly Case Surge": COLOR_TERRACOTTA,
                    "Severe Wait Time Spike": COLOR_OCHRE
                },
                size_max=22
            )
            fig_timeline = style_plotly_figure(fig_timeline, height=270)
            fig_timeline.update_layout(xaxis_title="Date of Outbreak Detection", yaxis_title="")
            st.plotly_chart(fig_timeline, use_container_width=True)

            st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)

            # 2. Editable Incident Table
            st.markdown("<h3>Operational Incident Management Queue</h3>", unsafe_allow_html=True)
            st.markdown(
                "<p style='font-size: 0.8rem; color: #6B7772; margin-top: -0.5rem;'>"
                "Update alert status below and click 'Save Status Changes' to persist resolution in the SQLite database."
                "</p>",
                unsafe_allow_html=True
            )

            editable_cols = ["id", "date", "zone", "metric", "value", "score", "status"]
            table_to_edit = alerts_df[editable_cols].copy()

            edited_df = st.data_editor(
                table_to_edit,
                use_container_width=True,
                hide_index=True,
                disabled=["id", "date", "zone", "metric", "value", "score"],
                column_config={
                    "id": st.column_config.NumberColumn("ID", width="small"),
                    "date": st.column_config.TextColumn("Trigger Date", width="medium"),
                    "zone": st.column_config.TextColumn("Zone", width="medium"),
                    "metric": st.column_config.TextColumn("Anomaly Metric", width="large"),
                    "value": st.column_config.NumberColumn("Observed Metric Value", format="%.1f"),
                    "score": st.column_config.ProgressColumn("Anomaly Score", min_value=0.0, max_value=1.0, format="%.3f"),
                    "status": st.column_config.SelectboxColumn(
                        "Status",
                        options=["Open", "Resolved"],
                        required=True,
                        width="medium"
                    )
                },
                key="alerts_editor"
            )

            if st.button("Save Status Changes to Database"):
                changes_made = 0
                for _, row in edited_df.iterrows():
                    orig_status = alerts_raw.loc[alerts_raw["id"] == row["id"], "status"].iloc[0]
                    if orig_status != row["status"]:
                        update_alert_status(int(row["id"]), str(row["status"]))
                        changes_made += 1

                if changes_made > 0:
                    st.success(f"Successfully updated {changes_made} incident status record(s) in SQLite.")
                    st.rerun()
                else:
                    st.info("No modifications detected to save.")
        else:
            st.info("No alerts match the selected zone and date filters.")

except Exception as e:
    st.warning(f"Error loading Alerts view: {str(e)}")
