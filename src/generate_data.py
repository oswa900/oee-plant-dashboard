"""
Simulador de datos de línea de producción manufacturera.
Genera registros diarios por turno y línea para cálculo de OEE
(Disponibilidad, Rendimiento, Calidad) y análisis de causa raíz de paros.
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

RANDOM_SEED = 42

LINES = {
    "Line_A_Assembly": {"ideal_cycle_sec": 12.0, "base_defect_rate": 0.025},
    "Line_B_CNC": {"ideal_cycle_sec": 18.0, "base_defect_rate": 0.035},
    "Line_C_Packaging": {"ideal_cycle_sec": 8.0, "base_defect_rate": 0.015},
}

SHIFTS = [
    {"name": "Turno 1 - Matutino", "efficiency_factor": 0.94, "downtime_mult": 0.85},
    {"name": "Turno 2 - Vespertino", "efficiency_factor": 0.90, "downtime_mult": 1.00},
    {"name": "Turno 3 - Nocturno", "efficiency_factor": 0.85, "downtime_mult": 1.25},
]

DOWNTIME_REASONS = [
    ("Falla Mecánica", 0.30),
    ("Cambio de Herramienta", 0.25),
    ("Falta de Material", 0.20),
    ("Ajuste de Calidad", 0.15),
    ("Mantenimiento Preventivo", 0.10),
]


def pick_downtime_reason() -> str:
    reasons, weights = zip(*DOWNTIME_REASONS)
    return random.choices(reasons, weights=weights, k=1)[0]


def generate_production_data(days: int = 30, output_path: Path | None = None) -> Path:
    random.seed(RANDOM_SEED)

    if output_path is None:
        output_path = Path(__file__).resolve().parent.parent / "data" / "production_logs.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    start_date = datetime(2026, 10, 1)
    planned_time_min = 480  # Turno estándar de 8 horas

    rows = []
    for day_offset in range(days):
        current_date = (start_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")

        for line_id, line_cfg in LINES.items():
            for shift in SHIFTS:
                # Simular paros no programados/programados
                has_downtime = random.random() < 0.72
                if has_downtime:
                    raw_dt = random.randint(10, 75) * shift["downtime_mult"]
                    downtime_min = min(int(round(raw_dt)), 140)
                    downtime_reason = pick_downtime_reason()
                else:
                    downtime_min = 0
                    downtime_reason = "Sin Paro"

                operating_time_min = planned_time_min - downtime_min
                ideal_cycle_sec = line_cfg["ideal_cycle_sec"]

                # Unidades teóricas posibles en el tiempo operativo
                max_possible_units = (operating_time_min * 60) / ideal_cycle_sec

                # Rendimiento real afectado por eficiencia del turno y variación
                perf_noise = random.uniform(0.92, 1.02)
                total_units = max(1, int(max_possible_units * shift["efficiency_factor"] * perf_noise))

                # Defectos (scrap / retrabajo)
                defect_rate = line_cfg["base_defect_rate"] * random.uniform(0.6, 1.8)
                if downtime_reason == "Ajuste de Calidad":
                    defect_rate *= 1.5
                defective_units = min(total_units, int(round(total_units * defect_rate)))

                rows.append({
                    "date": current_date,
                    "shift": shift["name"],
                    "line_id": line_id,
                    "planned_time_min": planned_time_min,
                    "downtime_min": downtime_min,
                    "downtime_reason": downtime_reason,
                    "ideal_cycle_time_sec": ideal_cycle_sec,
                    "total_units": total_units,
                    "defective_units": defective_units,
                })

    fieldnames = [
        "date",
        "shift",
        "line_id",
        "planned_time_min",
        "downtime_min",
        "downtime_reason",
        "ideal_cycle_time_sec",
        "total_units",
        "defective_units",
    ]

    with open(output_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return output_path


if __name__ == "__main__":
    out = generate_production_data(days=30)
    print(f"Dataset generado exitosamente en: {out}")
