"""
Exporta los resultados de las 4 consultas de negocio a archivos CSV en `outputs/`.

Ejecución:
    python analytics/export_kpis.py
"""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import csv

DB_PATH = Path(__file__).resolve().parents[1] / "resources" / "dumps" / "peya.db"
OUT_DIR = Path(__file__).resolve().parents[1] / "outputs"


QUERIES = {
    "kpi1_orders_by_geo_month": (
        """
        SELECT
            d.country_name,
            d.city,
            f.order_yearmonth AS yearmonth,
            COUNT(*) AS orders_qty,
            ROUND(SUM(f.order_total_local), 2) AS orders_amount_local,
            ROUND(SUM(f.order_amount_usd), 2) AS orders_amount_usd
        FROM fact_orders f
        JOIN dim_restaurant d ON d.restaurant_key = f.restaurant_key
        WHERE f.state_name = 'CONFIRMED'
        GROUP BY d.country_name, d.city, f.order_yearmonth
        ORDER BY d.country_name, d.city, f.order_yearmonth
        """,
        ["country_name", "city", "yearmonth", "orders_qty", "orders_amount_local", "orders_amount_usd"],
    ),
    "kpi2_uy_restaurants_over_1000_apr2021": (
        """
        WITH monthly_totals AS (
            SELECT f.restaurant_key, SUM(f.order_total_local) AS monthly_amount
            FROM fact_orders f
            WHERE f.country_code = 'UY' AND f.order_yearmonth = '202104'
            GROUP BY f.restaurant_key
        )
        SELECT d.restaurant_category AS category, COUNT(DISTINCT d.restaurant_key) AS restaurant_qty
        FROM monthly_totals m
        JOIN dim_restaurant d ON d.restaurant_key = m.restaurant_key
        WHERE m.monthly_amount > 1000
        GROUP BY d.restaurant_category
        ORDER BY restaurant_qty DESC
        """,
        ["category", "restaurant_qty"],
    ),
    "kpi3_users_avg_days_gt20": (
        """
        WITH ordered_events AS (
            SELECT
                user_id,
                order_id,
                order_date,
                LAG(order_date) OVER (PARTITION BY user_id ORDER BY order_date) AS prev_order_date
            FROM fact_orders
            WHERE order_date IS NOT NULL
        ),
        diffs AS (
            SELECT
                user_id,
                order_id,
                JULIANDAY(order_date) - JULIANDAY(prev_order_date) AS days_between
            FROM ordered_events
            WHERE prev_order_date IS NOT NULL
        ),
        user_stats AS (
            SELECT
                user_id,
                COUNT(*) + 1 AS total_orders,
                AVG(days_between) AS avg_days_between_orders
            FROM diffs
            GROUP BY user_id
            HAVING COUNT(*) + 1 >= 5
        )
        SELECT
            user_id,
            total_orders,
            ROUND(avg_days_between_orders, 1) AS avg_days_between_orders
        FROM user_stats
        WHERE avg_days_between_orders > 20
        ORDER BY avg_days_between_orders DESC
        """,
        ["user_id", "total_orders", "avg_days_between_orders"],
    ),
    "kpi4_avg_delivery_time_apr2021": (
        """
        SELECT
            country_name,
            ROUND(AVG(delivery_time_minutes), 1) AS avg_delivery_time
        FROM fact_orders
        WHERE order_yearmonth = '202104' AND delivery_time_minutes IS NOT NULL AND state_name = 'CONFIRMED'
        GROUP BY country_name
        ORDER BY country_name
        """,
        ["country_name", "avg_delivery_time"],
    ),
}


def run_and_export(db_path: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        for name, (sql, headers) in QUERIES.items():
            cur = conn.execute(sql)
            rows = cur.fetchall()
            out_file = out_dir / f"{name}.csv"
            with out_file.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)
            print(f"Exportado: {out_file} ({len(rows)} filas)")


if __name__ == "__main__":
    run_and_export(DB_PATH, OUT_DIR)

