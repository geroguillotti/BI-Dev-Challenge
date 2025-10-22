"""
Construye la tabla `dim_restaurant` a partir de la fuente `orders`.

Ejecución:
    python -m src.load_dim_restaurant
"""

from __future__ import annotations

import pandas as pd

from .db_utils import sqlite_connection


def _extract_restaurant_frame() -> pd.DataFrame:
    """Lee los atributos de restaurantes desde la tabla `orders`."""
    with sqlite_connection() as conn:
        df = pd.read_sql(
            """
            SELECT
                COALESCE(TRIM(restaurant_name), '') AS restaurant_name,
                COALESCE(TRIM(restaurant_category), '') AS restaurant_category,
                COALESCE(TRIM(restaurant_address), '') AS restaurant_address,
                COALESCE(TRIM(city), '') AS city,
                COALESCE(TRIM(country_code), '') AS country_code,
                COALESCE(TRIM(country_name), '') AS country_name
            FROM orders
            WHERE restaurant_name IS NOT NULL
            """,
            conn,
        )
    return df


def _transform(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia atributos, genera clave sustituta y metadatos."""
    # Elimina filas sin atributos requeridos
    df = df.replace({"": None})
    df = df.dropna(subset=["restaurant_name", "country_code", "city"])

    # Clave natural normalizada
    df["restaurant_nk"] = (
        df["restaurant_name"].str.lower()
        + "|"
        + df["restaurant_address"].fillna("").str.lower()
        + "|"
        + df["city"].str.lower()
        + "|"
        + df["country_code"].str.lower()
    )

    df = (
        df.drop_duplicates(subset="restaurant_nk")
        .sort_values(["country_name", "city", "restaurant_name"])
        .reset_index(drop=True)
    )

    df["restaurant_key"] = df.index + 1

    df["is_active"] = 1  

    return df[
        [
            "restaurant_key",
            "restaurant_nk",
            "restaurant_name",
            "restaurant_category",
            "restaurant_address",
            "city",
            "country_code",
            "country_name",
            "is_active",
        ]
    ]


def _load(df: pd.DataFrame) -> None:
    """Persiste la dimensión en SQLite."""
    with sqlite_connection() as conn:
        conn.execute("DROP TABLE IF EXISTS dim_restaurant")
        conn.execute(
            """
            CREATE TABLE dim_restaurant (
                restaurant_key INTEGER PRIMARY KEY,
                restaurant_nk TEXT NOT NULL UNIQUE,
                restaurant_name TEXT NOT NULL,
                restaurant_category TEXT,
                restaurant_address TEXT,
                city TEXT NOT NULL,
                country_code TEXT NOT NULL,
                country_name TEXT NOT NULL,
                is_active INTEGER NOT NULL
            )
            """
        )

        insert_sql = """
            INSERT INTO dim_restaurant (
                restaurant_key,
                restaurant_nk,
                restaurant_name,
                restaurant_category,
                restaurant_address,
                city,
                country_code,
                country_name,
                is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        conn.executemany(insert_sql, df.itertuples(index=False, name=None))

        conn.execute(
            "CREATE UNIQUE INDEX idx_dim_restaurant_nk ON dim_restaurant(restaurant_nk)"
        )
        conn.execute(
            "CREATE INDEX idx_dim_restaurant_country_city ON dim_restaurant(country_code, city)"
        )


def main() -> None:
    raw_df = _extract_restaurant_frame()
    dim_df = _transform(raw_df)
    _load(dim_df)


if __name__ == "__main__":
    main()
