"""T2.5: aggregate cleaned trips into zone-level demand tables.

Outputs (data/processed/):
  zone_demand_30min.parquet  full zone x 30-min grid (zeros filled), pickups and drop-offs
  zone_hourly_demand.csv     zone x hour pickups
  zone_daily_demand.csv      zone x date pickups
  trip_statistics.csv        per-zone descriptive statistics (Observed)

Usage:  python -m src.data.demand_aggregation [--force]
"""
from __future__ import annotations

import argparse

import pandas as pd

from src.config import PROCESSED, load_config
from src.data.clean_data import OUT_PATH as TRIPS_PATH
from src.data.clean_data import manhattan_zones, study_window

OUT_30MIN = PROCESSED / "zone_demand_30min.parquet"
OUT_HOURLY = PROCESSED / "zone_hourly_demand.csv"
OUT_DAILY = PROCESSED / "zone_daily_demand.csv"
OUT_STATS = PROCESSED / "trip_statistics.csv"

# Peak definitions match the forecasting segments in the protocol.
AM_PEAK = range(7, 10)
PM_PEAK = range(16, 20)


def full_grid_counts(times: pd.Series, zone: pd.Series, zones, windows, name: str) -> pd.Series:
    counts = (pd.DataFrame({"time_window": times, "zone": zone})
              .groupby(["time_window", "zone"]).size())
    idx = pd.MultiIndex.from_product([windows, sorted(zones)], names=["time_window", "zone"])
    return counts.reindex(idx, fill_value=0).rename(name)


def main(force: bool = False) -> None:
    if OUT_30MIN.exists() and not force:
        print(f"skip   {OUT_30MIN.name} (exists)")
        return
    cfg = load_config()
    zones = manhattan_zones(cfg)
    start, end = study_window(cfg)
    freq = f"{cfg['forecast']['window_min']}min"
    windows = pd.date_range(start, end, freq=freq, inclusive="left")

    trips = pd.read_parquet(TRIPS_PATH, columns=[
        "pickup_time", "dropoff_time", "PULocationID", "DOLocationID",
        "trip_distance", "trip_duration_min"])

    # --- 30-min grid --------------------------------------------------------
    pu = full_grid_counts(trips["pickup_time"].dt.floor(freq), trips["PULocationID"],
                          zones, windows, "pickups")
    in_window = (trips["dropoff_time"] >= start) & (trips["dropoff_time"] < end)
    do = full_grid_counts(trips.loc[in_window, "dropoff_time"].dt.floor(freq),
                          trips.loc[in_window, "DOLocationID"], zones, windows, "dropoffs")
    grid = pd.concat([pu, do], axis=1).reset_index()
    grid["zone"] = grid["zone"].astype("int16")
    grid.to_parquet(OUT_30MIN, index=False)
    print(f"saved  {OUT_30MIN.name}: {len(grid):,} rows "
          f"({len(zones)} zones x {len(windows)} windows)")

    # --- hourly and daily ----------------------------------------------------
    hourly = (grid.assign(hour=grid["time_window"].dt.floor("h"))
              .groupby(["hour", "zone"])[["pickups", "dropoffs"]].sum().reset_index())
    hourly.to_csv(OUT_HOURLY, index=False)
    daily = (grid.assign(date=grid["time_window"].dt.date)
             .groupby(["date", "zone"])[["pickups", "dropoffs"]].sum().reset_index())
    daily.to_csv(OUT_DAILY, index=False)

    # --- per-zone statistics -------------------------------------------------
    holidays = pd.to_datetime(cfg["forecast"]["holidays"]).date
    daily["date"] = pd.to_datetime(daily["date"])
    daily["is_weekend"] = (daily["date"].dt.day_of_week >= 5) | daily["date"].dt.date.isin(holidays)
    n_hours = len(windows) * cfg["forecast"]["window_min"] / 60

    hour_of_day = hourly["hour"].dt.hour
    peak = (hourly.assign(period=pd.cut(hour_of_day, [-1, 6, 9, 15, 19, 23],
                                        labels=["night", "am_peak", "midday", "pm_peak", "evening"]))
            .groupby(["zone", "period"], observed=True)["pickups"].mean().unstack())

    stats = pd.DataFrame({
        "total_pickups": grid.groupby("zone")["pickups"].sum(),
        "total_dropoffs": grid.groupby("zone")["dropoffs"].sum(),
    })
    stats["avg_hourly_pickups"] = stats["total_pickups"] / n_hours
    stats["avg_daily_pickups_weekday"] = daily[~daily["is_weekend"]].groupby("zone")["pickups"].mean()
    stats["avg_daily_pickups_weekend"] = daily[daily["is_weekend"]].groupby("zone")["pickups"].mean()
    stats["avg_hourly_pickups_am_peak"] = peak["am_peak"]
    stats["avg_hourly_pickups_pm_peak"] = peak["pm_peak"]
    stats["avg_hourly_pickups_night"] = peak["night"]
    by_pu = trips.groupby("PULocationID")
    stats["avg_trip_duration_min"] = by_pu["trip_duration_min"].mean()
    stats["median_trip_duration_min"] = by_pu["trip_duration_min"].median()
    stats["avg_trip_distance_mi"] = by_pu["trip_distance"].mean()
    stats["median_trip_distance_mi"] = by_pu["trip_distance"].median()

    lookup = pd.read_csv(PROCESSED.parent / "raw" / "zones" / "taxi_zone_lookup.csv",
                         index_col="LocationID")
    stats.insert(0, "zone_name", lookup["Zone"])
    stats = stats.rename_axis("zone").round(3).sort_values("total_pickups", ascending=False)
    stats.to_csv(OUT_STATS)
    print(f"saved  {OUT_HOURLY.name}, {OUT_DAILY.name}, {OUT_STATS.name}")
    print(stats[["zone_name", "total_pickups", "avg_hourly_pickups"]].head(10).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(ap.parse_args().force)
