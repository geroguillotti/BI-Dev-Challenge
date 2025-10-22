"""Utils para interactuar con la base de datos"""

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from .config import get_db_path


@contextmanager
def sqlite_connection() -> Iterator[sqlite3.Connection]:
    """Conexión con row_factory para acceso tipo diccionario"""
    conn = sqlite3.connect(get_db_path())
    try:
        conn.row_factory = sqlite3.Row
        yield conn
        conn.commit()
    finally:
        conn.close()
