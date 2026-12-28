"""Run the full Phase 2 data pipeline in order (gate G1).

Usage:  python -m src.data.pipeline [--force]
"""
from __future__ import annotations

import argparse

from src.data import clean_data, demand_aggregation, download_data, travel_matrix, zones

STEPS = [
    ("T2.1 download", download_data.main),
    ("T2.3 clean", clean_data.main),
    ("T2.4 zones", zones.main),
    ("T2.5 demand aggregation", demand_aggregation.main),
    ("T2.6 travel matrix", travel_matrix.main),
]


def main(force: bool = False) -> None:
    for name, step in STEPS:
        print(f"\n=== {name} ===")
        # Never force re-download; --force rebuilds derived data only.
        step(force=force and step is not download_data.main)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild all processed outputs")
    main(ap.parse_args().force)
