"""Filesystem locations. Override with AGRI_ROOT / AGRI_DATA_DIR (used in Docker and tests)."""
import os
from pathlib import Path

ROOT = Path(os.environ.get("AGRI_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = Path(os.environ.get("AGRI_DATA_DIR", ROOT / "data"))
REFERENCE_DIR = DATA_DIR / "reference"
WEATHER_DIR = DATA_DIR / "weather"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"
MIGRATIONS_DIR = Path(os.environ.get("AGRI_MIGRATIONS_DIR", ROOT / "migrations"))
