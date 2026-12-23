import math
from typing import Tuple, Dict, Any, List
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, OneHotEncoder

def clean_and_impute(df_raw: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Cleans raw dataframe:
    - Tracks raw count
    - Removes duplicates
    - Imputes missing values (median for numeric, mode for categorical)
    - Applies IQR outlier capping on wait_hours
    - Parses and formats dates
    - Returns cleaned DataFrame and validation report dict
    """
    rows_in = len(df_raw)
    nulls_in = int(df_raw.isnull().sum().sum())

    # 1. Deduplicate based on case_id or all columns
    df = df_raw.drop_duplicates(subset=["case_id"] if "case_id" in df_raw.columns else None).copy()
    duplicates_removed = rows_in - len(df)

    # 2. Parse dates
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        # Impute missing dates with median date (or today if all dates missing)
        median_date = df["date"].dropna().median()
        if pd.isna(median_date):
            median_date = pd.Timestamp.today().normalize()
        df["date"] = df["date"].fillna(median_date).dt.strftime("%Y-%m-%d")

    # 3. Numeric coercion & imputation
    numeric_cols = ["severity_score", "wait_hours", "lat", "lng"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            median_val = df[col].dropna().median()
            if pd.isna(median_val):
                median_val = 5.0 if col == "severity_score" else (3.0 if col == "wait_hours" else 0.0)
            df[col] = df[col].fillna(round(float(median_val), 2))

    # 4. Categorical imputation (mode)
    cat_cols = ["zone", "age_group", "gender", "condition", "request_type", "resource_requested", "outcome", "priority_label"]
    for col in cat_cols:
        if col in df.columns:
            mode_val = df[col].dropna().mode()
            fill_val = mode_val.iloc[0] if len(mode_val) > 0 else "Unknown"
            df[col] = df[col].fillna(fill_val)

    # 5. IQR outlier capping on wait_hours
    outliers_capped = 0
    if "wait_hours" in df.columns and len(df) > 4:
        q1 = df["wait_hours"].quantile(0.25)
        q3 = df["wait_hours"].quantile(0.75)
        iqr = q3 - q1
        lower_bound = max(0.1, q1 - 1.5 * iqr)
        upper_bound = q3 + 1.5 * iqr

        outlier_mask = (df["wait_hours"] < lower_bound) | (df["wait_hours"] > upper_bound)
        outliers_capped = int(outlier_mask.sum())
        df["wait_hours"] = df["wait_hours"].clip(lower=round(lower_bound, 1), upper=round(upper_bound, 1))

    # 6. Ensure severity_score is clipped between 1.0 and 10.0
    if "severity_score" in df.columns:
        df["severity_score"] = df["severity_score"].clip(1.0, 10.0).round(1)

    nulls_out = int(df.isnull().sum().sum())
    nulls_fixed = nulls_in - nulls_out

    validation_report = {
        "rows_in": rows_in,
        "rows_out": len(df),
        "duplicates_removed": duplicates_removed,
        "nulls_fixed": max(0, nulls_fixed),
        "outliers_capped": outliers_capped,
        "features_checked": len(df.columns),
        "status": "Validated & Cleaned"
    }

    return df, validation_report

def prepare_features(df: pd.DataFrame) -> Tuple[np.ndarray, List[str]]:
    """
    Encodes and scales feature matrix for modeling / clustering.
    Returns (X, feature_names).
    """
    cat_features = ["zone", "age_group", "gender", "condition", "request_type"]
    num_features = ["severity_score", "wait_hours"]

    # One-hot encode categoricals
    encoder = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
    X_cat = encoder.fit_transform(df[cat_features])
    cat_feature_names = encoder.get_feature_names_out(cat_features).tolist()

    # Scale numerics
    scaler = StandardScaler()
    X_num = scaler.fit_transform(df[num_features])
    num_feature_names = num_features

    X = np.hstack([X_num, X_cat])
    feature_names = num_feature_names + cat_feature_names
    return X, feature_names
