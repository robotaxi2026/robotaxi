"""T2.3: clean raw TLC yellow-taxi trips and restrict them to the Manhattan study area.

Every rule is applied in order, and the number of rows each one removes is logged to
results/tables/cleaning_log.csv (per month and in total).

Notes from exploration (notebooks/01_data_exploration.ipynb):
- 15-22% of rows have passenger_count = NaN. These are trips with payment_type 0
  (unknown / flex fare) and otherwise plausible durations, distances, and fares.
  They are real demand, so NaN and 0 passenger counts are KEPT. Only counts above
  passenger_count_max are dropped.
- A few timestamps fall far outside the file's month (one dates from 2007); rule 1 drops them.

Usage:  python -m src.data.clean_data [--force]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.config import PROCESSED, RAW_TRIPS, RAW_ZONES, TABLES, load_config

RAW_COLUMNS = [
    "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count",
    "trip_distance", "PULocationID", "DOLocationID", "payment_type", "fare_amount",
    "cbd_congestion_fee",
]
OUT_PATH = PROCESSED / "trips_clean.parquet"
LOG_PATH = TABLES / "cleaning_log.csv"


def manhattan_zones(cfg: dict) -> set[int]:
    lookup = pd.read_csv(RAW_ZONES / "taxi_zone_lookup.csv")
    zones = set(lookup.loc[lookup["Borough"] == cfg["data"]["borough"], "LocationID"])
    return zones - set(cfg["data"]["exclude_zones"])


def study_window(cfg: dict) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = pd.Timestamp(cfg["data"]["start_date"])
    end = pd.Period(cfg["data"]["years_months"][-1], "M").end_time.ceil("D")  # exclusive
    return start, end


def build_rules(cfg: dict, zones: set[int]):
    """Ordered (name, description, keep-mask function) list."""
    c = cfg["cleaning"]
    start, end = study_window(cfg)
    rule = cfg["data"]["boundary_rule"]

    def zone_mask(d):
        pu = d["PULocationID"].isin(zones)
        if rule == "internal_only":
            return pu & d["DOLocationID"].isin(zones)
        if rule == "pickup_in_manhattan":
            return pu
        raise ValueError(f"unknown boundary_rule {rule!r}")

    return [
        ("missing_timestamp", "pickup or drop-off time missing",
         lambda d: d["pickup_time"].notna() & d["dropoff_time"].notna()),
        ("outside_study_period", f"pickup outside [{start.date()}, {end.date()})",
         lambda d: (d["pickup_time"] >= start) & (d["pickup_time"] < end)),
        ("outside_study_area", f"zones not in Manhattan study set ({rule})", zone_mask),
        ("duration_out_of_range", f"duration outside [{c['min_duration_min']}, {c['max_duration_min']}] min",
         lambda d: d["trip_duration_min"].between(c["min_duration_min"], c["max_duration_min"])),
        ("distance_out_of_range", f"distance outside [{c['min_distance_mi']}, {c['max_distance_mi']}] mi",
         lambda d: d["trip_distance"].between(c["min_distance_mi"], c["max_distance_mi"])),
        ("speed_too_high", f"average speed > {c['max_speed_mph']} mph",
         lambda d: d["speed_mph"] <= c["max_speed_mph"]),
        ("passenger_count_too_high", f"passenger_count > {c['passenger_count_max']} (NaN/0 kept)",
         lambda d: ~(d["passenger_count"] > c["passenger_count_max"])),
    ]


def clean_month(path, rules) -> tuple[pd.DataFrame, dict]:
    df = pd.read_parquet(path, columns=RAW_COLUMNS)
    df = df.rename(columns={"tpep_pickup_datetime": "pickup_time",
                            "tpep_dropoff_datetime": "dropoff_time"})
    df["trip_duration_min"] = (df["dropoff_time"] - df["pickup_time"]).dt.total_seconds() / 60
    with np.errstate(divide="ignore", invalid="ignore"):
        df["speed_mph"] = df["trip_distance"] / (df["trip_duration_min"] / 60)

    counts = {"raw_rows": len(df)}
    for name, _, keep in rules:
        mask = keep(df)
        counts[name] = int((~mask).sum())
        df = df[mask]
    counts["kept_rows"] = len(df)
    return df, counts


def main(force: bool = False) -> None:
    if OUT_PATH.exists() and not force:
        print(f"skip   {OUT_PATH.name} (exists; use --force to rebuild)")
        return
    cfg = load_config()
    zones = manhattan_zones(cfg)
    rules = build_rules(cfg, zones)

    frames, log = [], {}
    for ym in cfg["data"]["years_months"]:
        df, counts = clean_month(RAW_TRIPS / f"yellow_tripdata_{ym}.parquet", rules)
        frames.append(df)
        log[ym] = counts
        print(f"{ym}: kept {counts['kept_rows']:,} of {counts['raw_rows']:,}")

    trips = pd.concat(frames, ignore_index=True).sort_values("pickup_time", ignore_index=True)
    trips["PULocationID"] = trips["PULocationID"].astype("int16")
    trips["DOLocationID"] = trips["DOLocationID"].astype("int16")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    trips.to_parquet(OUT_PATH, index=False)

    # Cleaning log: one row per rule, one column per month + total.
    names = ["raw_rows"] + [r[0] for r in rules] + ["kept_rows"]
    desc = {"raw_rows": "rows in raw files", "kept_rows": "rows kept",
            **{r[0]: r[1] for r in rules}}
    table = pd.DataFrame(log).reindex(names)
    table["total"] = table.sum(axis=1)
    table["pct_of_raw"] = (100 * table["total"] / table.loc["raw_rows", "total"]).round(2)
    table.insert(0, "description", [desc[n] for n in names])
    TABLES.mkdir(parents=True, exist_ok=True)
    table.rename_axis("rule").to_csv(LOG_PATH)

    print(f"\nsaved  {OUT_PATH} ({len(trips):,} trips, {len(zones)} zones)")
    print(table[["total", "pct_of_raw"]].to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(ap.parse_args().force)
