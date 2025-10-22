"""
Exporta tablas desde una base SQLite a CSVs (UTF-8, con encabezados), sin ODBC.

Uso:
  python scripts/export_sqlite_to_csv.py --db resources/dumps/peya.db --out resources/csv

Requisitos:
  - Python 3.8+
  - pandas, sqlite3

Comportamiento:
  - Si una tabla no existe, informa y continúa
  - Crea el directorio de salida si no existe
  - Exporta fact_orders.csv, dim_restaurant.csv, dq_check_results.csv
  - Exporta archivo de validación: validation_orders_confirmed_by_country_month.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3
import sys

import pandas as pd


TABLES = ["fact_orders", "dim_restaurant", "dq_check_results"]

VALIDATION_SQL = (
    """
    SELECT country_name,
           country_code,
           substr(order_date,1,4)||substr(order_date,6,2) AS yearmonth,
           SUM(CASE WHEN state_name='CONFIRMED' THEN 1 ELSE 0 END) AS orders_confirmed
    FROM fact_orders
    GROUP BY country_name, country_code, yearmonth
    ORDER BY yearmonth, country_name;
    """
)


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=? LIMIT 1",
        (table,),
    )
    return cur.fetchone() is not None


def export_table(conn: sqlite3.Connection, table: str, out_dir: Path) -> int:
    if not table_exists(conn, table):
        print(f"[WARN] Tabla no encontrada: {table}")
        return -1
    df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
    out_path = out_dir / f"{table}.csv"
    df.to_csv(out_path, index=False, encoding="utf-8")
    print(f"[OK] Exportado {table}: {len(df)} filas → {out_path}")
    return len(df)


def export_validation(conn: sqlite3.Connection, out_dir: Path) -> int:
    try:
        df = pd.read_sql_query(VALIDATION_SQL, conn)
    except Exception as exc:
        print(f"[WARN] No se pudo generar validación: {exc}")
        return -1
    out_path = out_dir / "validation_orders_confirmed_by_country_month.csv"
    df.to_csv(out_path, index=False, encoding="utf-8")
    print(f"[OK] Exportado validación: {len(df)} filas → {out_path}")
    return len(df)


def main() -> int:
    parser = argparse.ArgumentParser(description="Exportar tablas de SQLite a CSVs")
    parser.add_argument("--db", required=True, help="Ruta a la base SQLite")
    parser.add_argument("--out", required=True, help="Directorio de salida para CSVs")
    args = parser.parse_args()

    db_path = Path(args.db)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not db_path.exists():
        print(f"[ERROR] No existe la base: {db_path}")
        return 2

    with sqlite3.connect(db_path) as conn:
        total = 0
        for t in TABLES:
            cnt = export_table(conn, t, out_dir)
            if cnt > 0:
                total += cnt
        export_validation(conn, out_dir)

    print(f"[DONE] Export completado. Filas totales exportadas: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

