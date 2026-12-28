"""Load config/experiment_config.yaml and expose standard project paths."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "experiment_config.yaml"

RAW = ROOT / "data" / "raw"
RAW_TRIPS = RAW / "taxi_trips"
RAW_ZONES = RAW / "zones"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "tables"
CHARTS = ROOT / "results" / "charts"


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text())
