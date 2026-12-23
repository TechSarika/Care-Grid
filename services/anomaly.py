import os
from typing import Dict, Any, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from services.db import save_alerts

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
ANOMALY_MODEL_PATH = os.path.join(MODEL_DIR, "anomaly_model.joblib")

def detect_anomalies(df: pd.DataFrame, contamination: float = 0.05) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    os.makedirs(MODEL_DIR, exist_ok=True)
    
    # Ensure date is datetime
    df_temp = df.copy()
    df_temp["date_dt"] = pd.to_datetime(df_temp["date"])
    # Weekly group: Year, Week, Zone
    df_temp["year_week"] = df_temp["date_dt"].dt.strftime("%Y-W%U")
    
    # Weekly aggregation per zone
    weekly = df_temp.groupby(["zone", "year_week"]).agg(
        case_count=("case_id", "count"),
        avg_wait=("wait_hours", "mean"),
        avg_severity=("severity_score", "mean"),
        min_date=("date_dt", "min")
    ).reset_index()

    weekly["date_str"] = weekly["min_date"].dt.strftime("%Y-%m-%d")

    # Features for Isolation Forest
    feature_cols = ["case_count", "avg_wait"]
    X = weekly[feature_cols].values

    iso = IsolationForest(
        contamination=contamination,
        random_state=42,
        n_estimators=100
    )
    preds = iso.fit_predict(X)
    raw_scores = -iso.score_samples(X)  # Higher is more abnormal

    weekly["is_anomaly"] = preds == -1
    weekly["anomaly_score"] = np.round(raw_scores, 3)

    # Filter anomalies and prepare alerts records
    anomaly_rows = weekly[weekly["is_anomaly"]].copy()
    anomaly_rows = anomaly_rows.sort_values(by="anomaly_score", ascending=False)

    alerts_list = []
    for _, row in anomaly_rows.iterrows():
        # Determine dominant anomaly metric
        case_cnt = row["case_count"]
        wait_tm = row["avg_wait"]
        if case_cnt > weekly["case_count"].quantile(0.92):
            metric = "Weekly Case Surge"
            val = float(case_cnt)
        else:
            metric = "Severe Wait Time Spike"
            val = round(float(wait_tm), 1)

        alerts_list.append({
            "date": row["date_str"],
            "zone": row["zone"],
            "metric": metric,
            "value": val,
            "score": round(float(row["anomaly_score"]), 3),
            "status": "Open"
        })

    alerts_df = pd.DataFrame(alerts_list)
    if not alerts_df.empty:
        save_alerts(alerts_df)

    artifacts = {
        "model": iso,
        "n_anomalies_detected": len(alerts_df),
        "weekly_aggregated_df": weekly,
        "contamination": contamination
    }

    joblib.dump(artifacts, ANOMALY_MODEL_PATH)
    return alerts_df, artifacts

def load_anomaly_model() -> Dict[str, Any]:
    if os.path.exists(ANOMALY_MODEL_PATH):
        try:
            return joblib.load(ANOMALY_MODEL_PATH)
        except Exception:
            return None
    return None
