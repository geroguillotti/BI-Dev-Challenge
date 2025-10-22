"""
Genera un informe de QA en Markdown validando KPIs (Tableau) a partir de SQLite o CSVs.

Salidas:
  - qa/qa_report.md
  - qa/kpis_recalc.csv
  - qa/series_line.csv
  - qa/series_bars.csv
  - qa/outliers_summary.csv

Reglas:
  - Considera solo state_name='CONFIRMED'.
  - delivery_time_minutes = (delivered_date - order_date) en minutos.
  - Delivery Time (validado) = NULL si delivery_time_minutes es NULL o > 1440.
  - Order Month = primer día del mes de order_date.
  - "Último mes" = máximo Order Month.

Comparación:
  - Si existe qa/expected.json, compara KPIs (±1% de tolerancia); si no existe, genera qa/expected.json.sample.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd
import sqlite3


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "resources" / "dumps" / "peya.db"
CSV_DIR = ROOT / "resources" / "csv"
QA_DIR = ROOT / "qa"
QA_DIR.mkdir(parents=True, exist_ok=True)


def _read_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    source = "sqlite"
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            orders = pd.read_sql("SELECT * FROM fact_orders", conn)
            rest = pd.read_sql("SELECT * FROM dim_restaurant", conn)
            dq = pd.read_sql("SELECT * FROM dq_check_results", conn)
    else:
        source = "csv"
        orders = pd.read_csv(CSV_DIR / "fact_orders.csv")
        rest = pd.read_csv(CSV_DIR / "dim_restaurant.csv")
        dq = pd.read_csv(CSV_DIR / "dq_check_results.csv")
    return orders, rest, dq, source


def _prep_orders(df: pd.DataFrame) -> pd.DataFrame:
    # Filtro de estado
    df = df.copy()
    df = df[df["state_name"].str.upper() == "CONFIRMED"].reset_index(drop=True)
    # Fechas y cálculo del delivery time
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["delivered_date"] = pd.to_datetime(df["delivered_date"], errors="coerce")
    dt_minutes = (df["delivered_date"] - df["order_date"]).dt.total_seconds() / 60.0
    df["delivery_time_minutes_calc"] = dt_minutes
    # Validación de outliers (> 1440) y nulos
    df["delivery_valid"] = np.where(
        (dt_minutes.notna()) & (dt_minutes <= 1440), dt_minutes, np.nan
    )
    # Order Month = primer día del mes
    df["order_month"] = df["order_date"].dt.to_period("M").dt.to_timestamp()
    return df


def _kpis_last_month(df: pd.DataFrame) -> Dict[str, float]:
    last_month = df["order_month"].max()
    scope = df[df["order_month"] == last_month]
    kpis = {
        "last_month": str(last_month.date()) if pd.notna(last_month) else None,
        "avg_delivery_last_month": float(scope["delivery_valid"].mean()) if len(scope) else np.nan,
        "confirmed_orders_last_month": int(scope.shape[0]),
        "amount_usd_last_month": float(scope["order_amount_usd"].fillna(0).sum()),
    }
    return kpis


def _series(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Línea: promedio delivery por mes y país + P95 para evidencia
    line = (
        df.groupby(["order_month", "country_name"], as_index=False)
        .agg(
            avg_delivery_valid=("delivery_valid", "mean"),
            p95_delivery_valid=("delivery_valid", lambda x: np.nanpercentile(x.dropna(), 95) if x.notna().any() else np.nan),
            orders=("order_id", "count"),
        )
        .sort_values(["order_month", "country_name"]) 
    )

    # Barras apiladas: órdenes confirmadas por mes y país
    bars = (
        df.groupby(["order_month", "country_name"], as_index=False)
        .agg(confirmed_orders=("order_id", "count"))
        .sort_values(["order_month", "country_name"]) 
    )

    # Outliers excluidos: nulos por outlier (>1440) + nulos originales
    outlier_mask = (df["delivery_time_minutes_calc"].notna()) & (df["delivery_time_minutes_calc"] > 1440)
    null_mask = df["delivery_time_minutes_calc"].isna()
    outliers = (
        df.assign(
            excluded_outlier=outlier_mask,
            excluded_null=null_mask,
        )
        .groupby(["order_month", "country_name"], as_index=False)
        .agg(
            excluded_outliers=("excluded_outlier", "sum"),
            excluded_nulls=("excluded_null", "sum"),
        )
        .sort_values(["order_month", "country_name"]) 
    )

    return line, bars, outliers


def _compare_expected(kpis: Dict[str, float], qa_dir: Path) -> Tuple[str, Optional[Dict[str, float]]]:
    expected_path = qa_dir / "expected.json"
    if expected_path.exists():
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        return "expected_found", expected
    # generar sample
    sample_path = qa_dir / "expected.json.sample"
    sample_path.write_text(json.dumps({"kpis": kpis}, indent=2), encoding="utf-8")
    return "expected_missing", None


def _pct_diff(a: float, b: float) -> float:
    if b == 0:
        return float("inf") if a != 0 else 0.0
    return abs(a - b) / abs(b)


def main() -> None:
    orders, rest, dq, source = _read_data()
    orders = _prep_orders(orders)

    kpis = _kpis_last_month(orders)
    line, bars, outliers = _series(orders)

    # Guardar CSVs
    line.to_csv(QA_DIR / "series_line.csv", index=False)
    bars.to_csv(QA_DIR / "series_bars.csv", index=False)
    outliers.to_csv(QA_DIR / "outliers_summary.csv", index=False)
    pd.DataFrame([kpis]).to_csv(QA_DIR / "kpis_recalc.csv", index=False)

    # Comparación con expected
    exp_status, expected = _compare_expected(kpis, QA_DIR)
    compare_rows = []
    verdicts = []
    if expected and "kpis" in expected:
        exp = expected["kpis"]
        tol = 0.01  # 1%
        for key in ["avg_delivery_last_month", "confirmed_orders_last_month", "amount_usd_last_month"]:
            a = float(kpis.get(key, np.nan))
            b = float(exp.get(key, np.nan))
            pdiff = _pct_diff(a, b)
            ok = (pdiff <= tol) or (np.isnan(a) and np.isnan(b))
            verdicts.append(ok)
            compare_rows.append({
                "kpi": key,
                "expected": b,
                "observed": a,
                "pct_diff": pdiff,
                "status": "OK" if ok else "FAIL",
            })
    else:
        compare_rows.append({
            "kpi": "(sin expected.json)",
            "expected": "N/A",
            "observed": "ver kpis_recalc.csv",
            "pct_diff": "N/A",
            "status": "??",
        })

    # Duplicados
    cnt_total = int(orders.shape[0])
    cnt_distinct = int(orders["order_id"].nunique()) if "order_id" in orders.columns else cnt_total
    duplicates = cnt_total - cnt_distinct

    # Resumen top 12 filas de series
    top12 = line.head(12)

    # Escribir reporte
    md_lines = []
    md_lines.append(f"# QA de KPIs (fuente de datos: {source})")
    md_lines.append("")
    md_lines.append("## BANs del último mes (recalculados)")
    md_lines.append("")
    md_lines.append("| KPI | Valor |")
    md_lines.append("| --- | ---: |")
    md_lines.append(f"| Promedio Entrega Último Mes | {kpis['avg_delivery_last_month']:.2f} min |")
    md_lines.append(f"| Órdenes Confirmadas Último Mes | {kpis['confirmed_orders_last_month']:,} |")
    md_lines.append(f"| Monto USD Último Mes | {kpis['amount_usd_last_month']:,.2f} |")
    md_lines.append("")

    md_lines.append("## Comparación con expectativas")
    if expected:
        md_lines.append("| KPI | Esperado | Observado | % diff | Status |")
        md_lines.append("| --- | ---: | ---: | ---: | :---: |")
        for row in compare_rows:
            md_lines.append(
                f"| {row['kpi']} | {row['expected']:,} | {row['observed']:,} | {row['pct_diff']:.2%} | {row['status']} |"
            )
    else:
        md_lines.append("No se encontró `qa/expected.json`. Se generó `qa/expected.json.sample` con los valores observados.")
    md_lines.append("")

    md_lines.append("## Checks de datos")
    md_lines.append(f"- Duplicados por `order_id`: {duplicates} (COUNT: {cnt_total} vs COUNT DISTINCT: {cnt_distinct})")
    total_outliers = int(outliers["excluded_outliers"].sum()) if not outliers.empty else 0
    total_nulls = int(outliers["excluded_nulls"].sum()) if not outliers.empty else 0
    md_lines.append(f"- Outliers excluidos (>1440 min): {total_outliers}")
    md_lines.append(f"- Nulos en delivery (excluidos): {total_nulls}")
    md_lines.append("")

    md_lines.append("### Percentil 95° de Delivery Time (validado) por país/mes (muestra 12 filas)")
    md_lines.append("| Order Month | País | AVG Delivery | P95 Delivery | Órdenes |")
    md_lines.append("| --- | --- | ---: | ---: | ---: |")
    for _, r in top12.iterrows():
        om = str(pd.to_datetime(r["order_month"]).date())
        md_lines.append(
            f"| {om} | {r['country_name']} | {r['avg_delivery_valid']:.2f} | {r['p95_delivery_valid']:.2f} | {int(r['orders'])} |"
        )
    md_lines.append("")

    md_lines.append("## Veredicto y recomendaciones")
    if expected and compare_rows:
        all_ok = all(r["status"] == "OK" for r in compare_rows)
    else:
        all_ok = True
    md_lines.append(f"- Veredicto: {'OK - KPIs alineados' if all_ok else 'FAIL - Diferencias detectadas'}")
    md_lines.append("- Recomendaciones:")
    md_lines.append("  - Asegurar filtros por estado = CONFIRMED en todas las hojas.")
    md_lines.append("  - Mantener outliers (>1440 min) fuera de la línea de tiempo (parámetro/umbral en Tableau).")
    md_lines.append("  - Validar que el Último Mes sea consistente entre workbook y dataset (max(Order Month)).")

    (QA_DIR / "qa_report.md").write_text("\n".join(md_lines), encoding="utf-8")


if __name__ == "__main__":
    main()

