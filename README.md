# Plant OEE & Process Digitalization Dashboard

[![CI](https://github.com/oswa900/oee-plant-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/oswa900/oee-plant-dashboard/actions/workflows/ci.yml)

Interactive manufacturing analytics dashboard to monitor **Overall Equipment Effectiveness (OEE)** across production lines and shifts, identify downtime root causes via Pareto analysis, and track scrap/defect trends.

## Business Problem

In many manufacturing environments, shift production logs are recorded manually or in disconnected spreadsheets, making it difficult to:
- Quantify real equipment utilization (**Availability × Performance × Quality**).
- Identify which downtime root causes drive the majority of lost production time.
- Compare performance consistently across shifts and lines.

## Solution

An end-to-end Python + SQLite + Streamlit pipeline that:
1. **Simulates / Ingests** shift-level production logs (`src/generate_data.py`).
2. **Validates & Stores** operational records in a relational SQLite database (`src/oee_pipeline.py`).
3. **Computes OEE & KPIs** using SQL queries and Pandas.
4. **Visualizes** trends, shift comparisons, downtime Pareto charts, and scrap rates in an interactive Streamlit + Plotly dashboard (`app.py`).

## Tech Stack

- **Python 3.11**
- **Pandas** (ETL & KPI calculation)
- **SQLite** (relational storage & SQL querying)
- **Plotly & Streamlit** (interactive visualization)

## Project Structure

```text
oee-plant-dashboard/
├── app.py                  # Streamlit dashboard
├── requirements.txt        # Python dependencies
├── data/
│   └── production_logs.csv # Generated production dataset
└── src/
    ├── generate_data.py    # Plant data simulator (30 days, 3 lines, 3 shifts)
    └── oee_pipeline.py     # SQLite ingestion & OEE calculation
```

## How to Run

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. (Optional) Regenerate dataset & verify OEE pipeline
python src/generate_data.py
python src/oee_pipeline.py

# 3. Launch dashboard
streamlit run app.py
```

## Testing

```bash
python -m unittest discover -s tests -v
```
