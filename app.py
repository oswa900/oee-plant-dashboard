"""
Dashboard Interactivo de OEE de Planta (Overall Equipment Effectiveness).
Ejecutar con: python -m streamlit run app.py
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.generate_data import generate_production_data
from src.oee_pipeline import (
    DEFAULT_CSV,
    DEFAULT_DB,
    compute_oee_metrics,
    get_downtime_pareto,
    load_csv_to_sqlite,
)

st.set_page_config(
    page_title="Plant OEE Monitor",
    layout="wide",
    initial_sidebar_state="expanded",
)


def apply_theme(dark_mode: bool) -> dict:
    if dark_mode:
        bg = "#0B0F14"
        surface = "#121820"
        border = "#1F2937"
        text = "#E5E7EB"
        muted = "#9CA3AF"
        template = "plotly_dark"
    else:
        bg = "#F4F6F8"
        surface = "#FFFFFF"
        border = "#E5E7EB"
        text = "#111827"
        muted = "#6B7280"
        template = "plotly_white"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');

        #MainMenu, footer {{visibility: hidden;}}
        header {{background: transparent !important;}}

        .stApp {{
            background-color: {bg};
            color: {text};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        .kpi-card {{
            background-color: {surface};
            border: 1px solid {border};
            border-top: 3px solid #007BC0;
            border-radius: 8px;
            padding: 16px 18px;
        }}
        .kpi-card.alert {{
            border-top-color: #E20015;
        }}
        .kpi-label {{
            color: {muted};
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-bottom: 6px;
        }}
        .kpi-value {{
            color: {text};
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.85rem;
            font-weight: 700;
            line-height: 1.1;
        }}
        .kpi-sub {{
            color: {muted};
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            margin-top: 6px;
        }}
        .section-header {{
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {muted};
            margin: 18px 0 8px 0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    return {"template": template, "surface": surface, "border": border, "text": text, "muted": muted}


def render_kpi(label: str, value: str, sub: str = "", alert: bool = False) -> None:
    cls = "kpi-card alert" if alert else "kpi-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def load_data() -> pd.DataFrame:
    if not DEFAULT_CSV.exists():
        generate_production_data(days=30, output_path=DEFAULT_CSV)
    if not DEFAULT_DB.exists():
        load_csv_to_sqlite(DEFAULT_CSV, DEFAULT_DB)
    return compute_oee_metrics(DEFAULT_DB)


df = load_data()

# --- Sidebar ---
st.sidebar.markdown("**APARIENCIA**")
dark_mode = st.sidebar.toggle("Modo Oscuro", value=True)
theme = apply_theme(dark_mode)

st.sidebar.divider()
st.sidebar.markdown("**FILTROS DE PLANTA**")

min_date = df["date"].min().date()
max_date = df["date"].max().date()
date_range = st.sidebar.date_input(
    "Rango de fechas",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

lines = sorted(df["line_id"].unique())
selected_lines = st.sidebar.multiselect("Líneas", lines, default=lines)

shifts = sorted(df["shift"].unique())
selected_shifts = st.sidebar.multiselect("Turnos", shifts, default=shifts)

if len(date_range) == 2:
    start_d, end_d = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
else:
    start_d, end_d = pd.to_datetime(min_date), pd.to_datetime(max_date)

filtered = df[
    (df["date"] >= start_d)
    & (df["date"] <= end_d)
    & (df["line_id"].isin(selected_lines))
    & (df["shift"].isin(selected_shifts))
].copy()

# --- Header ---
st.markdown("## PLANT OEE MONITOR")
st.caption("Overall Equipment Effectiveness · Disponibilidad, Rendimiento, Calidad y Causa Raíz")

if filtered.empty:
    st.warning("Sin registros para los filtros seleccionados.")
    st.stop()

# --- KPIs ---
WORLD_CLASS_OEE = 85.0
oee_avg = filtered["oee"].mean() * 100
avail_avg = filtered["availability"].mean() * 100
perf_avg = filtered["performance"].mean() * 100
qual_avg = filtered["quality"].mean() * 100
delta_oee = oee_avg - WORLD_CLASS_OEE

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi("OEE Global", f"{oee_avg:.1f}%", f"{delta_oee:+.1f}% vs 85.0% target", alert=(oee_avg < WORLD_CLASS_OEE))
with c2:
    render_kpi("Disponibilidad", f"{avail_avg:.1f}%", f"{int(filtered['downtime_min'].sum()):,} min paro total")
with c3:
    render_kpi("Rendimiento", f"{perf_avg:.1f}%", f"{int(filtered['total_units'].sum()):,} pzas totales")
with c4:
    render_kpi("Calidad", f"{qual_avg:.1f}%", f"{int(filtered['defective_units'].sum()):,} pzas scrap")

# --- Gráficas ---
st.markdown('<div class="section-header">Tendencia y Desempeño por Turno</div>', unsafe_allow_html=True)
col_left, col_right = st.columns((3, 2))

PALETTE = ["#007BC0", "#64748B", "#0EA5E9"]

with col_left:
    daily_line = filtered.groupby(["date", "line_id"], as_index=False)["oee"].mean()
    daily_line["oee_pct"] = daily_line["oee"] * 100
    fig_trend = px.line(
        daily_line,
        x="date",
        y="oee_pct",
        color="line_id",
        template=theme["template"],
        title="OEE Diario por Línea (%)",
        labels={"date": "", "oee_pct": "OEE (%)", "line_id": "Línea"},
        color_discrete_sequence=PALETTE,
    )
    fig_trend.add_hline(y=WORLD_CLASS_OEE, line_dash="dot", line_color="#E20015", annotation_text="Target 85%")
    fig_trend.update_layout(
        yaxis_range=[45, 100],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_trend, use_container_width=True)

with col_right:
    shift_agg = filtered.groupby("shift", as_index=False)[
        ["availability", "performance", "quality", "oee"]
    ].mean()
    shift_melted = shift_agg.melt(
        id_vars="shift",
        value_vars=["availability", "performance", "quality", "oee"],
        var_name="Métrica",
        value_name="Valor",
    )
    shift_melted["Valor"] = shift_melted["Valor"] * 100
    fig_shift = px.bar(
        shift_melted,
        x="shift",
        y="Valor",
        color="Métrica",
        barmode="group",
        template=theme["template"],
        title="Comparativa por Turno (%)",
        labels={"shift": "", "Valor": "%"},
        color_discrete_sequence=["#94A3B8", "#475569", "#0EA5E9", "#007BC0"],
    )
    fig_shift.update_layout(
        yaxis_range=[0, 105],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=40, b=10),
    )
    st.plotly_chart(fig_shift, use_container_width=True)

st.markdown('<div class="section-header">Análisis de Paros y Calidad</div>', unsafe_allow_html=True)
col_b1, col_b2 = st.columns(2)

with col_b1:
    pareto_df = get_downtime_pareto(filtered)
    fig_pareto = go.Figure()
    fig_pareto.add_trace(
        go.Bar(
            x=pareto_df["downtime_reason"],
            y=pareto_df["downtime_min"],
            name="Minutos de Paro",
            marker_color="#007BC0",
        )
    )
    fig_pareto.add_trace(
        go.Scatter(
            x=pareto_df["downtime_reason"],
            y=pareto_df["cum_pct"],
            name="% Acumulado",
            yaxis="y2",
            mode="lines+markers",
            line=dict(color="#E20015", width=2),
        )
    )
    fig_pareto.update_layout(
        template=theme["template"],
        title="Pareto de Causas Raíz de Paros",
        yaxis=dict(title="Minutos"),
        yaxis2=dict(title="% Acumulado", overlaying="y", side="right", range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=45, b=10),
    )
    st.plotly_chart(fig_pareto, use_container_width=True)

with col_b2:
    daily_defects = filtered.groupby(["date", "line_id"], as_index=False)[
        ["total_units", "defective_units"]
    ].sum()
    daily_defects["defect_rate_pct"] = (
        daily_defects["defective_units"] / daily_defects["total_units"]
    ) * 100
    fig_def = px.line(
        daily_defects,
        x="date",
        y="defect_rate_pct",
        color="line_id",
        template=theme["template"],
        title="Tasa de Scrap por Línea (%)",
        labels={"date": "", "defect_rate_pct": "Scrap (%)", "line_id": "Línea"},
        color_discrete_sequence=PALETTE,
    )
    fig_def.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=45, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_def, use_container_width=True)

with st.expander("Registros detallados de producción"):
    display_cols = [
        "date", "line_id", "shift", "planned_time_min", "downtime_min",
        "downtime_reason", "total_units", "defective_units", "oee",
    ]
    st.dataframe(
        filtered[display_cols].sort_values(["date", "line_id"], ascending=[False, True]),
        use_container_width=True,
    )
    st.download_button(
        "Descargar reporte filtrado (CSV)",
        data=filtered[display_cols].to_csv(index=False).encode("utf-8"),
        file_name="oee_filtered_report.csv",
        mime="text/csv",
    )
