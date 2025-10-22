"""
Agrega la source de órdenes en una tabla `fact_orders` lista para analytics.

Ejecución:
    python -m src.load_fact_orders
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Dict, Optional

import pandas as pd

from .db_utils import sqlite_connection

COUNTRY_TO_CURRENCY: Dict[str, str] = {
    "AR": "ARS",
    "UY": "UYU",
    "CL": "CLP",
    "BR": "BRL",
    "PY": "PYG",
}


def _extract_orders() -> pd.DataFrame:
    """Extrae atributos a nivel orden desde la tabla source"""
    with sqlite_connection() as conn:
        df = pd.read_sql(
            """
            SELECT
                order_id,
                MIN(order_date) AS order_date,
                MIN(delivered_date) AS delivered_date,
                MIN(country_code) AS country_code,
                MIN(country_name) AS country_name,
                MIN(city) AS city,
                MIN(user_id) AS user_id,
                MIN(state_name) AS state_name,
                MIN(restaurant_name) AS restaurant_name,
                MIN(restaurant_category) AS restaurant_category,
                MIN(restaurant_address) AS restaurant_address,
                COUNT(*) AS order_line_qty,
                MIN(CAST(order_amount_local AS REAL)) AS order_amount_local,
                MIN(CAST(order_tax_amount_local AS REAL)) AS order_tax_amount_local
            FROM orders
            WHERE order_id IS NOT NULL AND TRIM(order_id) <> ''
            GROUP BY order_id
            """,
            conn,
        )
    return df


def _load_dim_restaurant_keys() -> pd.DataFrame:
    """Consigue las claves sustitutas de restaurantes para el lookup"""
    with sqlite_connection() as conn:
        try:
            df = pd.read_sql("SELECT restaurant_key, restaurant_nk FROM dim_restaurant", conn)
        except Exception as exc:
            raise RuntimeError(
                "dim_restaurant not found"
            ) from exc
    return df


def _load_exchange_rates() -> Dict[str, float]:
    """Devuelve la última tasa de cambio por moneda (si es que existe)"""
    with sqlite_connection() as conn:
        try:
            df = pd.read_sql(
                """
                SELECT target_currency, rate
                FROM dim_exchange_rate
                ORDER BY rate_date DESC, ingested_at DESC
                """,
                conn,
            )
        except Exception:
            return {}
    rates: Dict[str, float] = {}
    for row in df.itertuples(index=False):
        if row.target_currency not in rates:
            rates[row.target_currency] = row.rate
    return rates


def _derive_restaurant_key(orders_df: pd.DataFrame, dim_df: pd.DataFrame) -> pd.Series:
    """Mapea la clave natural de órdenes"""
    dim_lookup = dim_df.set_index("restaurant_nk")["restaurant_key"]
    restaurant_nk = (
        orders_df["restaurant_name"].str.lower().fillna("")
        + "|"
        + orders_df["restaurant_address"].fillna("").str.lower()
        + "|"
        + orders_df["city"].str.lower().fillna("")
        + "|"
        + orders_df["country_code"].str.lower().fillna("")
    )
    return restaurant_nk.map(dim_lookup)


def _derive_currency_code(country_code: str) -> str:
    country_code = (country_code or "").upper()
    return COUNTRY_TO_CURRENCY.get(country_code, country_code or "UNK")


def _derive_order_date_id(dt: Optional[pd.Timestamp]) -> Optional[int]:
    if pd.isna(dt):
        return None
    return int(dt.strftime("%Y%m%d"))


def _derive_yearmonth(dt: Optional[pd.Timestamp]) -> Optional[str]:
    if pd.isna(dt):
        return None
    return dt.strftime("%Y%m")


def _derive_delivery_minutes(order_dt: Optional[pd.Timestamp], delivered_dt: Optional[pd.Timestamp]) -> Optional[float]:
    if pd.isna(order_dt) or pd.isna(delivered_dt):
        return None
    delta = delivered_dt - order_dt
    minutes = delta.total_seconds() / 60.0
    return minutes if minutes >= 0 else None


def _derive_usd_amount(local_amount: Optional[float], currency_code: str, rates: Dict[str, float]) -> Optional[float]:
    if local_amount is None or math.isclose(local_amount, 0.0):
        return 0.0
    rate = rates.get(currency_code)
    if not rate or math.isclose(rate, 0.0):
        return None
    return local_amount / rate


def _transform(df: pd.DataFrame, dim_df: pd.DataFrame, rates: Dict[str, float]) -> pd.DataFrame:
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["delivered_date"] = pd.to_datetime(df["delivered_date"], errors="coerce")

    df["restaurant_key"] = _derive_restaurant_key(df, dim_df)

    df["currency_code"] = df["country_code"].apply(_derive_currency_code)

    df["order_date_id"] = df["order_date"].apply(_derive_order_date_id)
    df["delivered_date_id"] = df["delivered_date"].apply(_derive_order_date_id)
    df["order_year"] = df["order_date"].dt.year
    df["order_month"] = df["order_date"].dt.month
    df["order_yearmonth"] = df["order_date"].apply(_derive_yearmonth)

    df["order_amount_local"] = df["order_amount_local"].fillna(0.0)
    df["order_tax_amount_local"] = df["order_tax_amount_local"].fillna(0.0)
    df["order_total_local"] = df["order_amount_local"] + df["order_tax_amount_local"]

    df["delivery_time_minutes"] = df.apply(
        lambda row: _derive_delivery_minutes(row["order_date"], row["delivered_date"]),
        axis=1,
    )

    df["order_amount_usd"] = df.apply(
        lambda row: _derive_usd_amount(row["order_amount_local"], row["currency_code"], rates),
        axis=1,
    )

    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["delivered_date"] = df["delivered_date"].dt.strftime("%Y-%m-%d %H:%M:%S")

    df["state_name"] = df["state_name"].fillna("UNKNOWN")
    df["country_name"] = df["country_name"].fillna("Unknown")
    df["city"] = df["city"].fillna("Unknown")

    return df[
        [
            "order_id",
            "restaurant_key",
            "user_id",
            "currency_code",
            "order_date",
            "delivered_date",
            "order_date_id",
            "delivered_date_id",
            "order_year",
            "order_month",
            "order_yearmonth",
            "country_code",
            "country_name",
            "city",
            "state_name",
            "order_line_qty",
            "order_amount_local",
            "order_tax_amount_local",
            "order_total_local",
            "order_amount_usd",
            "delivery_time_minutes",
        ]
    ]


def _load(df: pd.DataFrame) -> None:
    with sqlite_connection() as conn:
        conn.execute("DROP TABLE IF EXISTS fact_orders")
        conn.execute(
            """
            CREATE TABLE fact_orders (
                order_id TEXT PRIMARY KEY,
                restaurant_key INTEGER,
                user_id TEXT,
                currency_code TEXT NOT NULL,
                order_date TEXT,
                delivered_date TEXT,
                order_date_id INTEGER,
                delivered_date_id INTEGER,
                order_year INTEGER,
                order_month INTEGER,
                order_yearmonth TEXT,
                country_code TEXT,
                country_name TEXT,
                city TEXT,
                state_name TEXT,
                order_line_qty INTEGER,
                order_amount_local REAL,
                order_tax_amount_local REAL,
                order_total_local REAL,
                order_amount_usd REAL,
                delivery_time_minutes REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (restaurant_key) REFERENCES dim_restaurant(restaurant_key)
            )
            """
        )

        insert_sql = """
            INSERT INTO fact_orders (
                order_id,
                restaurant_key,
                user_id,
                currency_code,
                order_date,
                delivered_date,
                order_date_id,
                delivered_date_id,
                order_year,
                order_month,
                order_yearmonth,
                country_code,
                country_name,
                city,
                state_name,
                order_line_qty,
                order_amount_local,
                order_tax_amount_local,
                order_total_local,
                order_amount_usd,
                delivery_time_minutes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        conn.executemany(insert_sql, df.itertuples(index=False, name=None))

        conn.execute("CREATE INDEX idx_fact_orders_yearmonth ON fact_orders(order_yearmonth)")
        conn.execute("CREATE INDEX idx_fact_orders_country ON fact_orders(country_code)")
        conn.execute("CREATE INDEX idx_fact_orders_restaurant ON fact_orders(restaurant_key)")
        conn.execute("CREATE INDEX idx_fact_orders_user ON fact_orders(user_id)")


def main() -> None:
    orders_df = _extract_orders()
    dim_df = _load_dim_restaurant_keys()
    rates = _load_exchange_rates()
    fact_df = _transform(orders_df, dim_df, rates)
    _load(fact_df)


if __name__ == "__main__":
    main()
