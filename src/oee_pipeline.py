"""
Pipeline ETL y cálculo de OEE (Overall Equipment Effectiveness).
Carga los registros de producción a SQLite, limpia datos y calcula
Disponibilidad, Rendimiento, Calidad y OEE por turno y línea.
"""

import logging
import sqlite3
from pathlib import Path
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CSV = BASE_DIR / "data" / "production_logs.csv"
DEFAULT_DB = BASE_DIR / "data" / "plant_oee.db"


def load_csv_to_sqlite(csv_path: Path = DEFAULT_CSV, db_path: Path = DEFAULT_DB) -> None:
    """Lee el CSV de producción, valida tipos y lo carga a SQLite."""
    df = pd.read_csv(csv_path)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["date", "shift", "line_id", "planned_time_min", "total_units"])

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        df.to_sql("production_logs", conn, if_exists="replace", index=False)


def compute_oee_metrics(db_path: Path = DEFAULT_DB) -> pd.DataFrame:
    """Consulta SQLite y calcula Disponibilidad, Rendimiento, Calidad y OEE."""
    query = """
    SELECT
        date,
        shift,
        line_id,
        planned_time_min,
        downtime_min,
        downtime_reason,
        ideal_cycle_time_sec,
        total_units,
        defective_units,
        (planned_time_min - downtime_min) AS operating_time_min,
        (total_units - defective_units) AS good_units
    FROM production_logs
    WHERE planned_time_min > 0 AND total_units > 0
    """
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(query, conn)

    df["date"] = pd.to_datetime(df["date"])

    # Componentes de OEE
    df["availability"] = (df["operating_time_min"] / df["planned_time_min"]).clip(0, 1)
    df["performance"] = (
        (df["ideal_cycle_time_sec"] * df["total_units"]) / (df["operating_time_min"] * 60.0)
    ).clip(0, 1)
    df["quality"] = (df["good_units"] / df["total_units"]).clip(0, 1)
    df["oee"] = df["availability"] * df["performance"] * df["quality"]

    return df


def get_downtime_pareto(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa los minutos de paro por causa raíz para análisis Pareto."""
    pareto = (
        df[df["downtime_min"] > 0]
        .groupby("downtime_reason", as_index=False)["downtime_min"]
        .sum()
        .sort_values("downtime_min", ascending=False)
    )
    total_dt = pareto["downtime_min"].sum()
    if total_dt > 0:
        pareto["pct"] = (pareto["downtime_min"] / total_dt) * 100
        pareto["cum_pct"] = pareto["pct"].cumsum()
    else:
        pareto["pct"] = 0.0
        pareto["cum_pct"] = 0.0
    return pareto


def get_reliability_kpis(df: pd.DataFrame) -> dict:
    """Calcula MTBF (Mean Time Between Failures) y MTTR (Mean Time To Repair) en minutos."""
    failures = df[df["downtime_min"] > 0]
    total_operating = float(df["operating_time_min"].sum())
    failure_count = len(failures)
    mtbf = total_operating / failure_count if failure_count > 0 else total_operating
    mttr = float(failures["downtime_min"].mean()) if failure_count > 0 else 0.0
    return {"mtbf_min": round(mtbf, 1), "mttr_min": round(mttr, 1), "failure_events": failure_count}


if __name__ == "__main__":
    load_csv_to_sqlite()
    metrics_df = compute_oee_metrics()
    print(f"Registros procesados: {len(metrics_df)}")
    print(f"OEE Promedio de Planta: {metrics_df['oee'].mean() * 100:.2f}%")
    print(f"  - Disponibilidad: {metrics_df['availability'].mean() * 100:.2f}%")
    print(f"  - Rendimiento:    {metrics_df['performance'].mean() * 100:.2f}%")
    print(f"  - Calidad:        {metrics_df['quality'].mean() * 100:.2f}%")
