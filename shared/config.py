"""Configuration module for Autumn microservices."""

import os
from pathlib import Path

# Paths
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "autumn.db"
MIGRATIONS_DIR = ROOT_DIR / "db" / "migrations"

DATA_DIR.mkdir(parents=True, exist_ok=True)

# Service ports
PORTS = {
    "gateway": 8000,
    "orchestrator": 8101,
    "ingestion": 8102,
    "svc_blog": 8103,
    "svc_carousel": 8104,
    "svc_video": 8105,
    "scheduler": 8106,
    "publisher": 8107,
    "svc_images": 8108,
}


def load_env() -> None:
    """Load environment variables from .env file if it exists."""
    env_file = ROOT_DIR / ".env"
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ.setdefault(key.strip(), val.strip())


load_env()
