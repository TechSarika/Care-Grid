import os
from typing import Dict, Any, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
CLUSTER_MODEL_PATH = os.path.join(MODEL_DIR, "cluster_model.joblib")

CLUSTER_FEATURES_NUM = ["severity_score", "wait_hours"]
CLUSTER_FEATURES_CAT = ["condition", "age_group", "request_type"]

def train_clusters(df: pd.DataFrame, k: int = 4) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    os.makedirs(MODEL_DIR, exist_ok=True)
    
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), CLUSTER_FEATURES_NUM),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CLUSTER_FEATURES_CAT),
        ]
    )

    X_encoded = preprocessor.fit_transform(df[CLUSTER_FEATURES_NUM + CLUSTER_FEATURES_CAT])

    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(X_encoded)

    # Silhouette score (sample if large to maintain <3s load time)
    sample_size = min(2000, len(X_encoded))
    sil_score = float(silhouette_score(X_encoded, cluster_labels, sample_size=sample_size, random_state=42))

    # 2D PCA for spatial visualization
    pca = PCA(n_components=2, random_state=42)
    pca_coords = pca.fit_transform(X_encoded)

    df_clustered = df.copy()
    df_clustered["cluster_id"] = cluster_labels
    df_clustered["pca_x"] = np.round(pca_coords[:, 0], 3)
    df_clustered["pca_y"] = np.round(pca_coords[:, 1], 3)

    # Auto-name cluster profiles based on predominant features
    cluster_profiles = {}
    for c_id in range(k):
        sub = df_clustered[df_clustered["cluster_id"] == c_id]
        size = len(sub)
        top_condition = sub["condition"].mode().iloc[0] if len(sub["condition"].dropna()) > 0 else "General"
        top_age = sub["age_group"].mode().iloc[0] if len(sub["age_group"].dropna()) > 0 else "All"
        avg_sev = float(sub["severity_score"].mean()) if "severity_score" in sub.columns else 5.0
        avg_wait = float(sub["wait_hours"].mean()) if "wait_hours" in sub.columns else 3.0

        # Heuristic auto-naming
        if top_condition in ["Maternal Care", "Child Nutrition"] or top_age in ["0-5", "18-35"]:
            name = "Maternal & Pediatric Wellness"
            desc = "Concentrated in early childhood development, prenatal checkups, and pediatric nutrition outreach."
        elif top_condition == "Chronic Disease" or top_age in ["51-65", "65+"]:
            name = "Chronic Disease & Elder Maintenance"
            desc = "Elder cohort needing ongoing pharmaceutical refill and cardiovascular/diabetes monitoring."
        elif top_condition == "Injury" or avg_sev >= 7.0:
            name = "Acute Trauma & Emergency Intervention"
            desc = "Urgent high-acuity cases requiring immediate clinical bed allocation and surgical stabilization."
        else:
            name = "Seasonal Infection & Respiratory Care"
            desc = "Outpatient community cluster with episodic viral outbreaks and diagnostic screening needs."

        cluster_profiles[c_id] = {
            "cluster_id": c_id,
            "name": name,
            "description": desc,
            "size": size,
            "pct": round(size / len(df) * 100, 1),
            "top_condition": top_condition,
            "top_age_group": top_age,
            "avg_severity": round(avg_sev, 1),
            "avg_wait": round(avg_wait, 1)
        }

    # Map profile name back to df
    df_clustered["cluster_name"] = df_clustered["cluster_id"].map(lambda cid: cluster_profiles[cid]["name"])

    artifacts = {
        "kmeans": kmeans,
        "pca": pca,
        "preprocessor": preprocessor,
        "silhouette_score": round(sil_score, 3),
        "cluster_profiles": cluster_profiles,
        "pca_variance_ratio": [round(float(v), 3) for v in pca.explained_variance_ratio_]
    }

    joblib.dump(artifacts, CLUSTER_MODEL_PATH)
    return df_clustered, artifacts

def load_clusters() -> Dict[str, Any]:
    if os.path.exists(CLUSTER_MODEL_PATH):
        try:
            return joblib.load(CLUSTER_MODEL_PATH)
        except Exception:
            return None
    return None
