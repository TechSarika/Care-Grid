# CareGrid - Community Health Resource Intelligence

A decision-support tool for NGOs and health centers to analyze community health demands, prioritize high-risk cases, detect anomaly surges, and optimize resource allocation across operational zones.

## Features
- **Overview Dashboard**: High-level KPI monitoring, temporal trends, zone distributions, condition breakdown, interactive GIS scatter map, and real-time alerts.
- **Data & Quality Pipeline**: Dataset validation, automated deduplication, median/mode imputation, IQR outlier capping, summary statistics, and correlation analysis.
- **Priority Classification**: Random Forest model classifying triage urgency (Critical, High, Medium, Low) with explainability feature weights and zone-wise fairness audit.
- **Need Clusters**: K-Means clustering (k=4) with silhouette validation and 2D PCA visualization identifying demographic and clinical vulnerability cohorts.
- **Anomaly Detection**: Isolation Forest on weekly case volume and wait time spikes, recording flags to the alerts database.
- **Resource Allocation**: PuLP Linear Programming optimization for staff, beds, medicine, and camps vs. naive equal-split allocation.
- **Intelligence Reports**: Automated Markdown synthesis with Claude LLM support (Anthropic API with offline fallback) and PDF export.

## Architecture
- `app.py`: Main entry point with sidebar navigation and global filters.
- `pages/`: 7 dedicated analytics and decision-support pages.
- `services/`: Core logic modules (no Streamlit dependencies):
  - `datagen.py`, `preprocess.py`, `db.py`, `priority.py`, `clusters.py`, `anomaly.py`, `allocation.py`, `kpis.py`, `reports.py`
- `data/`: SQLite database `caregrid.db`.
- `models/`: Persisted joblib model artifacts.

## Setup & Running
```bash
pip install -r requirements.txt
streamlit run app.py --server.port 8080 --server.address 0.0.0.0 --server.headless true
```
