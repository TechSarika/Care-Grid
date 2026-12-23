import math
import random
from datetime import datetime, timedelta
from typing import Tuple, List, Dict
import numpy as np
import pandas as pd

RANDOM_SEED = 42

ZONES = [
    "Central Plains",
    "North Hill",
    "Riverfront",
    "East Ridge",
    "Meadowlands",
    "Southport",
    "West End",
    "Harbor Heights"
]

ZONE_COORDS = {
    "Central Plains": (37.7749, -122.4194),
    "North Hill": (37.7980, -122.4150),
    "Riverfront": (37.7850, -122.3900),
    "East Ridge": (37.7600, -122.3850),
    "Meadowlands": (37.7400, -122.4100),
    "Southport": (37.7250, -122.4350),
    "West End": (37.7600, -122.4600),
    "Harbor Heights": (37.8000, -122.4400)
}

AGE_GROUPS = ["0-5", "6-17", "18-35", "36-50", "51-65", "65+"]
GENDERS = ["Female", "Male", "Other"]
CONDITIONS = [
    "Maternal Care",
    "Chronic Disease",
    "Respiratory",
    "Seasonal Infection",
    "Child Nutrition",
    "Injury"
]

REQUEST_TYPES = [
    "Outpatient Consultation",
    "Emergency Triage",
    "Home Visit",
    "Medication Refill",
    "Vaccination / Screening"
]

RESOURCES = [
    "General Staff",
    "Emergency Bed",
    "Specialist Physician",
    "Essential Medicine",
    "Community Outreach Camp"
]

OUTCOMES = ["Resolved", "Admitted", "Referred", "Pending Follow-up", "Transferred"]

def generate_centers() -> pd.DataFrame:
    np.random.seed(RANDOM_SEED)
    centers_data = [
        {"center_id": "C01", "zone": "Central Plains", "name": "Central General Health Clinic", "beds": 85, "staff": 48, "medicine_units": 2400, "camps_capacity": 4},
        {"center_id": "C02", "zone": "North Hill", "name": "North Hill Community Dispensary", "beds": 45, "staff": 25, "medicine_units": 1300, "camps_capacity": 2},
        {"center_id": "C03", "zone": "Riverfront", "name": "Riverfront Urgent Response Center", "beds": 60, "staff": 35, "medicine_units": 1800, "camps_capacity": 3},
        {"center_id": "C04", "zone": "East Ridge", "name": "East Ridge Family Care Post", "beds": 40, "staff": 22, "medicine_units": 1100, "camps_capacity": 2},
        {"center_id": "C05", "zone": "Meadowlands", "name": "Meadowlands Maternal & Child Center", "beds": 55, "staff": 30, "medicine_units": 1600, "camps_capacity": 3},
        {"center_id": "C06", "zone": "Southport", "name": "Southport Civic Health Hub", "beds": 70, "staff": 40, "medicine_units": 2100, "camps_capacity": 4},
        {"center_id": "C07", "zone": "West End", "name": "West End Ambulatory Station", "beds": 35, "staff": 20, "medicine_units": 950, "camps_capacity": 2},
        {"center_id": "C08", "zone": "Harbor Heights", "name": "Harbor Heights Primary Outreach", "beds": 50, "staff": 28, "medicine_units": 1450, "camps_capacity": 3},
    ]
    return pd.DataFrame(centers_data)

def compute_priority_rule(severity: float, age_group: str, condition: str, wait_hours: float) -> str:
    # Rule weights
    base = (severity if not math.isnan(severity) else 5.0) * 8.5
    
    age_risk_map = {
        "0-5": 16.0,
        "65+": 16.0,
        "51-65": 8.0,
        "36-50": 4.0,
        "18-35": 1.0,
        "6-17": 2.0
    }
    age_score = age_risk_map.get(str(age_group), 4.0)

    cond_weight_map = {
        "Injury": 20.0,
        "Maternal Care": 16.0,
        "Respiratory": 14.0,
        "Chronic Disease": 11.0,
        "Child Nutrition": 12.0,
        "Seasonal Infection": 8.0
    }
    cond_score = cond_weight_map.get(str(condition), 10.0)

    w = wait_hours if (not math.isnan(wait_hours) and wait_hours > 0) else 4.0
    wait_score = min(w * 1.6, 20.0)

    total_score = base + age_score + cond_score + wait_score

    if total_score >= 95.0:
        return "Critical"
    elif total_score >= 76.0:
        return "High"
    elif total_score >= 54.0:
        return "Medium"
    else:
        return "Low"

def generate_cases(n_cases: int = 5000) -> pd.DataFrame:
    np.random.seed(RANDOM_SEED)
    random.seed(RANDOM_SEED)

    start_date = datetime(2025, 1, 1)
    end_date = datetime(2025, 12, 31)
    date_range_days = (end_date - start_date).days

    # 3 injected anomaly spikes: (zone, week_number_1_to_52)
    # Week 11 (approx mid-March): Riverfront
    # Week 27 (approx early July): East Ridge
    # Week 41 (approx mid-October): West End
    spike_weeks = {
        11: "Riverfront",
        27: "East Ridge",
        41: "West End"
    }

    records = []
    zone_weights = [0.17, 0.11, 0.15, 0.12, 0.13, 0.14, 0.08, 0.10]

    for i in range(1, n_cases + 1):
        case_id = f"CG-{2025}-{i:05d}"
        
        # Pick date
        random_day = int(np.random.randint(0, date_range_days + 1))
        case_date = start_date + timedelta(days=random_day)
        month = case_date.month
        week = case_date.isocalendar()[1]

        # Check if this date falls into an anomaly spike week
        if week in spike_weeks and np.random.rand() < 0.45:
            zone = spike_weeks[week]
        else:
            zone = np.random.choice(ZONES, p=zone_weights)

        # Condition selection with zone & seasonal biases
        cond_probs = [0.16, 0.18, 0.16, 0.18, 0.16, 0.16]
        # Seasonality: Respiratory and Seasonal Infection peak in months 1, 2, and 12
        if month in [1, 2, 12]:
            cond_probs[2] += 0.15  # Respiratory
            cond_probs[3] += 0.15  # Seasonal Infection
        elif month in [6, 7]:
            cond_probs[0] += 0.08  # Maternal Care
            cond_probs[4] += 0.08  # Child Nutrition

        # Zone-specific biases
        if zone in ["Meadowlands", "Harbor Heights"]:
            cond_probs[0] += 0.12  # Maternal Care
            cond_probs[4] += 0.10  # Child Nutrition
        elif zone in ["Central Plains", "West End"]:
            cond_probs[1] += 0.18  # Chronic Disease
        elif zone in ["Riverfront", "Southport"]:
            cond_probs[5] += 0.18  # Injury

        # Normalize
        cond_probs = np.array(cond_probs)
        cond_probs = cond_probs / cond_probs.sum()
        condition = str(np.random.choice(CONDITIONS, p=cond_probs))

        # Demographic distribution
        if condition == "Maternal Care":
            gender = "Female"
            age_group = np.random.choice(["18-35", "36-50"], p=[0.75, 0.25])
        elif condition == "Child Nutrition":
            gender = np.random.choice(["Female", "Male"], p=[0.5, 0.5])
            age_group = np.random.choice(["0-5", "6-17"], p=[0.8, 0.2])
        elif condition == "Chronic Disease":
            gender = np.random.choice(GENDERS, p=[0.48, 0.50, 0.02])
            age_group = np.random.choice(["36-50", "51-65", "65+"], p=[0.20, 0.45, 0.35])
        else:
            gender = np.random.choice(GENDERS, p=[0.49, 0.49, 0.02])
            age_group = np.random.choice(AGE_GROUPS, p=[0.12, 0.15, 0.28, 0.20, 0.14, 0.11])

        # Severity score (1-10)
        if condition in ["Injury", "Maternal Care"]:
            sev_mean, sev_std = 6.8, 1.8
        elif condition in ["Respiratory", "Chronic Disease"]:
            sev_mean, sev_std = 5.6, 1.9
        else:
            sev_mean, sev_std = 4.2, 1.7
        severity_score = float(np.clip(np.random.normal(sev_mean, sev_std), 1.0, 10.0))
        severity_score = round(severity_score, 1)

        # Wait hours: realistic log-normal with zone variation
        base_wait = 2.5
        if zone in ["Riverfront", "Southport"]:
            base_wait = 4.5
        # Spike weeks have surging wait times
        if week in spike_weeks and zone == spike_weeks[week]:
            base_wait *= 2.2

        wait_hours = float(np.random.lognormal(mean=np.log(base_wait), sigma=0.55))
        wait_hours = round(wait_hours, 1)

        # Request type & resource
        if condition == "Injury":
            req_type = np.random.choice(["Emergency Triage", "Outpatient Consultation"], p=[0.65, 0.35])
            res_req = np.random.choice(["Emergency Bed", "Specialist Physician", "General Staff"], p=[0.45, 0.35, 0.20])
        elif condition == "Maternal Care":
            req_type = np.random.choice(["Outpatient Consultation", "Emergency Triage", "Home Visit"], p=[0.5, 0.3, 0.2])
            res_req = np.random.choice(["Specialist Physician", "General Staff", "Emergency Bed"], p=[0.5, 0.3, 0.2])
        elif condition == "Child Nutrition":
            req_type = np.random.choice(["Vaccination / Screening", "Outpatient Consultation", "Home Visit"], p=[0.4, 0.35, 0.25])
            res_req = np.random.choice(["Community Outreach Camp", "General Staff", "Essential Medicine"], p=[0.4, 0.35, 0.25])
        elif condition == "Chronic Disease":
            req_type = np.random.choice(["Medication Refill", "Outpatient Consultation"], p=[0.55, 0.45])
            res_req = np.random.choice(["Essential Medicine", "General Staff", "Specialist Physician"], p=[0.5, 0.3, 0.2])
        else:
            req_type = np.random.choice(REQUEST_TYPES)
            res_req = np.random.choice(RESOURCES)

        # Outcome
        if severity_score >= 8.5:
            outcome = np.random.choice(["Admitted", "Transferred", "Resolved"], p=[0.65, 0.25, 0.10])
        elif severity_score >= 6.0:
            outcome = np.random.choice(["Resolved", "Admitted", "Referred", "Pending Follow-up"], p=[0.45, 0.30, 0.15, 0.10])
        else:
            outcome = np.random.choice(["Resolved", "Pending Follow-up", "Referred"], p=[0.75, 0.15, 0.10])

        # Priority label via transparent rule
        priority_label = compute_priority_rule(severity_score, age_group, condition, wait_hours)

        # Add 5% label noise
        if np.random.rand() < 0.05:
            all_labels = ["Critical", "High", "Medium", "Low"]
            all_labels.remove(priority_label)
            priority_label = np.random.choice(all_labels)

        # Coordinates with Gaussian jitter around zone center
        base_lat, base_lng = ZONE_COORDS[zone]
        lat = round(float(base_lat + np.random.normal(0, 0.007)), 5)
        lng = round(float(base_lng + np.random.normal(0, 0.007)), 5)

        records.append({
            "case_id": case_id,
            "date": case_date.strftime("%Y-%m-%d"),
            "zone": zone,
            "age_group": age_group,
            "gender": gender,
            "condition": condition,
            "severity_score": severity_score,
            "request_type": req_type,
            "resource_requested": res_req,
            "wait_hours": wait_hours,
            "outcome": outcome,
            "priority_label": priority_label,
            "cluster_id": 0,  # Assigned post clustering
            "lat": lat,
            "lng": lng
        })

    df = pd.DataFrame(records)

    # Inject 3% missing values randomly in selected columns
    mask_wait = np.random.rand(len(df)) < 0.03
    df.loc[mask_wait, "wait_hours"] = np.nan

    mask_sev = np.random.rand(len(df)) < 0.02
    df.loc[mask_sev, "severity_score"] = np.nan

    mask_cond = np.random.rand(len(df)) < 0.015
    df.loc[mask_cond, "condition"] = np.nan

    mask_gender = np.random.rand(len(df)) < 0.01
    df.loc[mask_gender, "gender"] = np.nan

    # Inject 1% duplicates
    n_dupes = int(len(df) * 0.01)
    dupe_rows = df.sample(n=n_dupes, random_state=RANDOM_SEED).copy()
    # keep same case_id or duplicated rows
    df = pd.concat([df, dupe_rows], ignore_index=True)

    return df
