"""
Consigue las últimas tasas de cambio desde Open Exchange Rates y las carga en `dim_exchange_rate`.

Ejecución:
    python -m src.load_exchange_rates
"""

from __future__ import annotations

import datetime as dt
from typing import Dict, Iterable

import requests

from .config import get_exchange_api_key
from .db_utils import sqlite_connection

TARGET_CURRENCIES = ["ARS", "BRL", "CLP", "PYG", "UYU"]


def _fetch_rates(currencies: Iterable[str]) -> Dict[str, float]:
    app_id = get_exchange_api_key()
    try:
        response = requests.get(
            "https://openexchangerates.org/api/latest.json",
            params={"app_id": app_id, "symbols": ",".join(currencies)},
            timeout=30,
        )
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise RuntimeError(
            "Failed"
        ) from exc
    payload = response.json()
    rates = payload.get("rates", {})
    timestamp = payload.get("timestamp")
    as_of = (
        dt.datetime.fromtimestamp(timestamp, tz=dt.timezone.utc).strftime("%Y-%m-%d")
        if timestamp
        else dt.date.today().isoformat()
    )
    return {"as_of": as_of, "rates": rates}


def _persist_rates(rate_payload: Dict[str, float]) -> None:
    rate_date = rate_payload["as_of"]
    rates = rate_payload["rates"]
    ingested_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    with sqlite_connection() as conn:
        conn.execute("DROP TABLE IF EXISTS dim_exchange_rate")
        conn.execute(
            """
            CREATE TABLE dim_exchange_rate (
                rate_date TEXT NOT NULL,
                base_currency TEXT NOT NULL,
                target_currency TEXT NOT NULL,
                rate REAL NOT NULL,
                inverse_rate REAL NOT NULL,
                ingested_at TEXT NOT NULL,
                PRIMARY KEY (rate_date, target_currency)
            )
            """
        )

        insert_sql = """
            INSERT INTO dim_exchange_rate (
                rate_date,
                base_currency,
                target_currency,
                rate,
                inverse_rate,
                ingested_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """
        rows = [
            (
                rate_date,
                "USD",
                currency,
                float(rate),
                1.0 / float(rate) if float(rate) != 0 else 0.0,
                ingested_at,
            )
            for currency, rate in rates.items()
        ]
        conn.executemany(insert_sql, rows)

        conn.execute(
            "CREATE INDEX idx_dim_exchange_rate_currency ON dim_exchange_rate(target_currency)"
        )


def main() -> None:
    payload = _fetch_rates(TARGET_CURRENCIES)
    _persist_rates(payload)


if __name__ == "__main__":
    main()
