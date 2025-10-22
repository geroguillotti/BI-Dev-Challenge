from pathlib import Path
import os

# Root del proyecto
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Ruta a la base SQLite
DEFAULT_DB_PATH = PROJECT_ROOT / "resources" / "dumps" / "peya.db"


def get_db_path() -> Path:
    """Devuelve la ruta de la base SQLite"""
    override = os.getenv("PEYA_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


def get_exchange_api_key() -> str:
    """
    Devuelve la API key de Open Exchange Rates
    """
    return os.getenv("PEYA_OXR_API_KEY", "c696bcedfde34028a664766406743f67")
