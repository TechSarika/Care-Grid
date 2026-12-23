import os
from typing import Dict, Any, List, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "priority_model.joblib")
PRIORITY_CLASSES = ["Critical", "High", "Medium", "Low"]

NUMERIC_FEATURES = ["severity_score", "wait_hours"]
CATEGORICAL_FEATURES = ["age_group", "condition", "request_type", "zone", "gender"]

def build_pipeline() -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
        ]
    )
    clf = RandomForestClassifier(
        n_estimators=100,
        max_depth=12,
        min_samples_split=4,
        random_state=42,
        n_jobs=-1
    )
    return Pipeline(steps=[("preprocessor", preprocessor), ("classifier", clf)])

def train_priority_model(df: pd.DataFrame) -> Dict[str, Any]:
    os.makedirs(MODEL_DIR, exist_ok=True)
    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES].copy()
    y = df["priority_label"].copy()

    stratify_target = y if y.value_counts().min() >= 2 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=stratify_target
    )

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    accuracy = float(accuracy_score(y_test, y_pred))
    weighted_f1 = float(f1_score(y_test, y_pred, average="weighted"))
    cm = confusion_matrix(y_test, y_pred, labels=PRIORITY_CLASSES).tolist()

    # Feature importances
    rf = pipeline.named_steps["classifier"]
    pre = pipeline.named_steps["preprocessor"]
    cat_names = pre.named_transformers_["cat"].get_feature_names_out(CATEGORICAL_FEATURES).tolist()
    all_feature_names = NUMERIC_FEATURES + cat_names
    importances = rf.feature_importances_

    # Aggregate importance by original high-level feature
    high_level_importance: Dict[str, float] = {col: 0.0 for col in NUMERIC_FEATURES + CATEGORICAL_FEATURES}
    for name, imp in zip(all_feature_names, importances):
        for orig in NUMERIC_FEATURES + CATEGORICAL_FEATURES:
            if name == orig or name.startswith(orig + "_"):
                high_level_importance[orig] += float(imp)
                break

    # Sort high-level importance
    sorted_importances = sorted(
        [{"feature": k.replace("_", " ").title(), "importance": round(v, 4)} for k, v in high_level_importance.items()],
        key=lambda x: x["importance"],
        reverse=True
    )

    # Fairness audit: per-zone recall for high-priority needs (Critical + High)
    test_indices = X_test.index
    test_df = df.loc[test_indices].copy()
    test_df["y_true"] = y_test
    test_df["y_pred"] = y_pred

    fairness_by_zone = []
    for zone, group in test_df.groupby("zone"):
        high_risk_true = group["y_true"].isin(["Critical", "High"])
        high_risk_pred = group["y_pred"].isin(["Critical", "High"])
        total_high = int(high_risk_true.sum())
        correct_high = int((high_risk_true & high_risk_pred).sum())
        recall = (correct_high / total_high) if total_high > 0 else 1.0
        overall_acc = float((group["y_true"] == group["y_pred"]).mean())

        fairness_by_zone.append({
            "zone": zone,
            "sample_size": len(group),
            "high_risk_count": total_high,
            "high_risk_recall": round(recall, 3),
            "overall_accuracy": round(overall_acc, 3)
        })

    model_artifacts = {
        "pipeline": pipeline,
        "classes": PRIORITY_CLASSES,
        "metrics": {
            "accuracy": round(accuracy, 4),
            "weighted_f1": round(weighted_f1, 4),
            "confusion_matrix": cm,
            "classes": PRIORITY_CLASSES
        },
        "feature_importances": sorted_importances,
        "fairness_by_zone": sorted(fairness_by_zone, key=lambda x: x["high_risk_recall"])
    }

    joblib.dump(model_artifacts, MODEL_PATH)
    return model_artifacts

def load_priority_model() -> Dict[str, Any]:
    if os.path.exists(MODEL_PATH):
        try:
            return joblib.load(MODEL_PATH)
        except Exception:
            return None
    return None

def explain_case(row: pd.Series) -> str:
    """
    Returns concise top 3 contributing factors for priority assignment.
    """
    factors = []
    sev = float(row.get("severity_score", 5.0))
    if sev >= 8.0:
        factors.append(f"Severe condition score ({sev:.1f}/10)")
    elif sev >= 6.0:
        factors.append(f"Elevated severity ({sev:.1f}/10)")

    age = str(row.get("age_group", ""))
    if age in ["0-5", "65+"]:
        factors.append(f"High-vulnerability demographic ({age})")
    elif age == "51-65":
        factors.append("Mature adult age risk")

    cond = str(row.get("condition", ""))
    if cond in ["Injury", "Maternal Care"]:
        factors.append(f"Time-sensitive acute condition ({cond})")
    elif cond in ["Respiratory", "Child Nutrition"]:
        factors.append(f"Clinical escalation risk ({cond})")

    wait = float(row.get("wait_hours", 2.0))
    if wait >= 6.0:
        factors.append(f"Extended wait time backlog ({wait:.1f}h)")

    if not factors:
        factors.append(f"Standard triage score ({sev:.1f}/10)")
        factors.append(f"Clinical review ({cond})")
        factors.append(f"Routine queue ({wait:.1f}h wait)")

    return " • ".join(factors[:3])
