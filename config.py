import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = (BASE_DIR / "data") if (BASE_DIR / "data").exists() else BASE_DIR.parent


def get_database_url() -> str:
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql://postgres:123@localhost:5432/green",
    )
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "green-sedhiou-secret-key-2026")
    DATABASE_URL = get_database_url()
    JSON_AS_ASCII = False
