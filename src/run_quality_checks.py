"""
Ejecuta checks de data quality y guarda en `dq_check_results`.

Ejecución:
    python -m src.run_quality_checks
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Callable, Optional

from .db_utils import sqlite_connection


@dataclass
class DataQualityCheck:
    name: str
    description: str
    sql: str
    expected: Optional[float]
    comparator: Callable[[float, Optional[float]], bool]
    severity: str = "ERROR"


def equals(actual: float, expected: Optional[float]) -> bool:
    """Comparador de igualdad"""
    return expected is not None and actual == expected


def less_or_equal(actual: float, expected: Optional[float]) -> bool:
    """Comparador <= de úmbrales"""
    return expected is not None and actual <= expected


def _prepare_results_table() -> None:
    with sqlite_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dq_check_results (
                check_name TEXT PRIMARY KEY,
                check_description TEXT NOT NULL,
                severity TEXT NOT NULL,
                status TEXT NOT NULL,
                observed_value REAL,
                expected_value REAL,
                checked_at TEXT NOT NULL
            )
            """
        )


def _run_check(check: DataQualityCheck) -> None:
    with sqlite_connection() as conn:
        cursor = conn.execute(check.sql)
        row = cursor.fetchone()
        observed = row[0] if row else None
        status = "PASS" if (observed is not None and check.comparator(observed, check.expected)) else "FAIL"
        conn.execute(
            """
            INSERT INTO dq_check_results (
                check_name,
                check_description,
                severity,
                status,
                observed_value,
                expected_value,
                checked_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(check_name) DO UPDATE SET
                check_description=excluded.check_description,
                severity=excluded.severity,
                status=excluded.status,
                observed_value=excluded.observed_value,
                expected_value=excluded.expected_value,
                checked_at=excluded.checked_at
            """,
            (
                check.name,
                check.description,
                check.severity,
                status,
                observed,
                check.expected,
                dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )


CHECKS = [
    DataQualityCheck(
        name="fact_orders_vs_source_count",
        description="Diferencia de distinct orders",
        sql="""
            SELECT
                ABS(
                    (SELECT COUNT(DISTINCT order_id) FROM orders)
                    -
                    (SELECT COUNT(*) FROM fact_orders)
                ) AS delta
        """,
        expected=0,
        comparator=equals,
    ),
    DataQualityCheck(
        name="fact_orders_null_restaurant_key",
        description="Número de filas en la fact table sin restaurant_key",
        sql="SELECT COUNT(*) FROM fact_orders WHERE restaurant_key IS NULL",
        expected=0,
        comparator=equals,
        severity="WARNING",
    ),
    DataQualityCheck(
        name="fact_orders_negative_amounts",
        description="Filas con negativos en amount y tax en fact table",
        sql="""
            SELECT COUNT(*) FROM fact_orders
            WHERE order_amount_local < 0 OR order_tax_amount_local < 0 OR order_total_local < 0
        """,
        expected=0,
        comparator=equals,
    ),
    DataQualityCheck(
        name="fact_orders_missing_usd_conversion",
        description="Cantidad de órdenes mayores a 0 pero sin valor en USD",
        sql="""
            SELECT COUNT(*) FROM fact_orders
            WHERE order_amount_local > 0 AND (order_amount_usd IS NULL OR order_amount_usd = 0)
        """,
        expected=0,
        comparator=equals,
        severity="WARNING",
    ),
    DataQualityCheck(
        name="fact_orders_delivery_time_outliers",
        description="Órdenes con mas de un dia de delivery time",
        sql="""
            SELECT COUNT(*) FROM fact_orders
            WHERE delivery_time_minutes IS NOT NULL AND delivery_time_minutes > 24 * 60
        """,
        expected=0,
        comparator=equals,
        severity="WARNING",
    ),
]


def main() -> None:
    _prepare_results_table()
    for check in CHECKS:
        _run_check(check)


if __name__ == "__main__":
    main()
