from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd
import pulp

PRIORITY_WEIGHTS = {
    "Critical": 4.0,
    "High": 2.5,
    "Medium": 1.5,
    "Low": 1.0
}

def calculate_zone_demands(cases_df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes priority-weighted resource demands for each zone.
    """
    zones = cases_df["zone"].unique().tolist()
    demands = []

    for zone in zones:
        z_df = cases_df[cases_df["zone"] == zone]
        n_cases = len(z_df)
        if n_cases == 0:
            continue

        # Priority score
        weighted_score = sum(z_df["priority_label"].map(PRIORITY_WEIGHTS).fillna(1.0))

        # Bed demand: Acute injury, emergency triage, admissions
        bed_cases = len(z_df[z_df["condition"].isin(["Injury", "Maternal Care"]) | (z_df["severity_score"] >= 7.5)])
        bed_demand = max(10, int(round(bed_cases * 0.45)))

        # Staff demand: General volume + critical triage
        staff_demand = max(8, int(round((n_cases * 0.05) + (weighted_score * 0.015))))

        # Medicine units demand: Chronic disease and infections
        med_cases = len(z_df[z_df["condition"].isin(["Chronic Disease", "Seasonal Infection", "Respiratory"])])
        medicine_demand = max(300, int(round(med_cases * 5.5 + n_cases * 1.5)))

        # Camps demand: Child nutrition, screening, vaccinations
        camp_cases = len(z_df[z_df["condition"].isin(["Child Nutrition", "Maternal Care"])])
        camps_demand = max(1, int(round(camp_cases * 0.018)))

        demands.append({
            "zone": zone,
            "total_cases": n_cases,
            "weighted_priority_score": round(weighted_score, 1),
            "bed_demand": bed_demand,
            "staff_demand": staff_demand,
            "medicine_demand": medicine_demand,
            "camps_demand": camps_demand
        })

    return pd.DataFrame(demands)

def optimize_resource_allocation(
    cases_df: pd.DataFrame,
    total_beds: int = 440,
    total_staff: int = 240,
    total_medicine: int = 12700,
    total_camps: int = 23
) -> Dict[str, Any]:
    """
    Solves PuLP LP to allocate resources to zones, maximizing priority-weighted coverage.
    Compares against naive equal-split allocation.
    """
    demand_df = calculate_zone_demands(cases_df)
    if demand_df.empty:
        return {
            "status": "No Data",
            "allocation_table": pd.DataFrame(),
            "optimized_coverage_score": 0.0,
            "baseline_coverage_score": 0.0,
            "pct_improvement": 0.0,
            "total_limits": {
                "beds": total_beds,
                "staff": total_staff,
                "medicine": total_medicine,
                "camps": total_camps
            },
        }
    zones = demand_df["zone"].tolist()
    n_zones = len(zones)

    resources = ["beds", "staff", "medicine", "camps"]
    total_limits = {
        "beds": total_beds,
        "staff": total_staff,
        "medicine": total_medicine,
        "camps": total_camps
    }
    demand_keys = {
        "beds": "bed_demand",
        "staff": "staff_demand",
        "medicine": "medicine_demand",
        "camps": "camps_demand"
    }
    # Importance weights across resource categories
    res_weights = {"beds": 2.5, "staff": 3.0, "medicine": 1.0, "camps": 1.5}

    prob = pulp.LpProblem("CareGrid_Resource_Allocation", pulp.LpMaximize)

    # Decision variables: allocated amounts
    alloc_vars = {}
    covered_vars = {}

    for z in zones:
        for r in resources:
            alloc_vars[(r, z)] = pulp.LpVariable(f"alloc_{r}_{z}", lowBound=0, cat=pulp.LpInteger)
            covered_vars[(r, z)] = pulp.LpVariable(f"cov_{r}_{z}", lowBound=0, cat=pulp.LpContinuous)

    # Objective: maximize priority-weighted demand coverage
    obj_terms = []
    zone_weight_map = dict(zip(demand_df["zone"], demand_df["weighted_priority_score"]))

    for z in zones:
        z_weight = zone_weight_map.get(z, 100.0)
        for r in resources:
            dem = float(demand_df.loc[demand_df["zone"] == z, demand_keys[r]].iloc[0])
            norm_dem = max(1.0, dem)
            # Normalize covered ratio so medicine (scale 1000) doesn't drown out beds (scale 10)
            weight = (z_weight / 100.0) * res_weights[r] * (1.0 / norm_dem)
            obj_terms.append(weight * covered_vars[(r, z)])

    prob += pulp.lpSum(obj_terms)

    # Resource budget constraints
    for r in resources:
        prob += pulp.lpSum([alloc_vars[(r, z)] for z in zones]) <= total_limits[r], f"Budget_{r}"

    # Minimum threshold per zone (prevent complete abandonment while preserving feasibility)
    base_min_alloc = {"beds": 8, "staff": 5, "medicine": 200, "camps": 1}
    min_alloc = {
        r: min(base_min_alloc[r], total_limits[r] // max(1, n_zones))
        for r in resources
    }
    for z in zones:
        for r in resources:
            prob += alloc_vars[(r, z)] >= min_alloc[r], f"Min_{r}_{z}"
            dem = float(demand_df.loc[demand_df["zone"] == z, demand_keys[r]].iloc[0])
            # Coverage <= allocated and Coverage <= demand
            prob += covered_vars[(r, z)] <= alloc_vars[(r, z)], f"Cov_Alloc_{r}_{z}"
            prob += covered_vars[(r, z)] <= dem, f"Cov_Dem_{r}_{z}"

    # Solve quietly
    solver = pulp.PULP_CBC_CMD(msg=False)
    prob.solve(solver)

    # Parse optimized results
    opt_results = []
    for z in zones:
        dem_row = demand_df[demand_df["zone"] == z].iloc[0]
        row_dict = {
            "zone": z,
            "weighted_score": dem_row["weighted_priority_score"],
            "opt_beds": int(alloc_vars[("beds", z)].varValue or 0),
            "opt_staff": int(alloc_vars[("staff", z)].varValue or 0),
            "opt_medicine": int(alloc_vars[("medicine", z)].varValue or 0),
            "opt_camps": int(alloc_vars[("camps", z)].varValue or 0),
            "demand_beds": int(dem_row["bed_demand"]),
            "demand_staff": int(dem_row["staff_demand"]),
            "demand_medicine": int(dem_row["medicine_demand"]),
            "demand_camps": int(dem_row["camps_demand"]),
        }
        opt_results.append(row_dict)

    res_df = pd.DataFrame(opt_results)

    # Baseline: Naive equal split
    base_beds = total_beds // n_zones
    base_staff = total_staff // n_zones
    base_medicine = total_medicine // n_zones
    base_camps = total_camps // n_zones

    res_df["base_beds"] = base_beds
    res_df["base_staff"] = base_staff
    res_df["base_medicine"] = base_medicine
    res_df["base_camps"] = base_camps

    # Calculate overall demand fulfillment score
    # Optimized vs Baseline satisfaction: sum over zones of min(allocated, demand) / demand
    def score_allocation(df_in: pd.DataFrame, prefix: str) -> float:
        total_score = 0.0
        total_possible = 0.0
        for _, r in df_in.iterrows():
            w = r["weighted_score"]
            for res_name in ["beds", "staff", "medicine", "camps"]:
                dem = max(1.0, float(r[f"demand_{res_name}"]))
                alloc = r[f"{prefix}_{res_name}"]
                cov = min(alloc, dem)
                total_score += (cov / dem) * w * res_weights[res_name]
                total_possible += 1.0 * w * res_weights[res_name]
        return (total_score / total_possible) * 100 if total_possible > 0 else 0.0

    opt_score = score_allocation(res_df, "opt")
    base_score = score_allocation(res_df, "base")
    pct_improvement = ((opt_score - base_score) / base_score * 100) if base_score > 0 else 0.0

    return {
        "status": pulp.LpStatus[prob.status],
        "allocation_table": res_df,
        "optimized_coverage_score": round(opt_score, 1),
        "baseline_coverage_score": round(base_score, 1),
        "pct_improvement": round(pct_improvement, 1),
        "total_limits": total_limits,
    }
