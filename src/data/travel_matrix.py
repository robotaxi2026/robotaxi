"""T2.6: zone-to-zone travel-time and distance matrix from observed TLC trips.

For each (origin zone, destination zone, time bucket) the matrix holds the median
observed trip duration and distance. It is used as:
  - the calibration target for SUMO edge speeds (T5.4), and
  - the fast ETA shortlist for dispatch (T5.3, T5.7).

To avoid leaking test-period information into the simulation, only trips up to
split.val_end are used (the simulator runs on test days only).

Cells with fewer than MIN_TRIPS observations are filled in tiers (`source` column):
  observed   median of >= MIN_TRIPS trips in this (pair, bucket)
  pooled     the pair has >= MIN_TRIPS trips across all buckets: pooled pair median
             distance, and pooled median duration x the bucket's typical ratio
             (median over observed pairs of bucket duration / pooled duration)
  geometric  distance = centroid distance x DETOUR_FACTOR (same zone: overall intra-zone
             median); duration = distance / median speed for that bucket and distance band
             (long trips use faster roads, so speed depends on distance)
The accuracy of the geometric tier is checked on observed cells and written to
results/tables/travel_matrix_fallback_validation.csv.

Usage:  python -m src.data.travel_matrix [--force]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.config import PROCESSED, TABLES, load_config
from src.data.clean_data import OUT_PATH as TRIPS_PATH
from src.data.zones import load_zones

OUT_PATH = PROCESSED / "travel_matrix.parquet"
VALIDATION_PATH = TABLES / "travel_matrix_fallback_validation.csv"
MIN_TRIPS = 10
DETOUR_FACTOR = 1.3          # road distance / straight-line distance (Manhattan grid ~1.3)
FEET_PER_MILE = 5280
BUCKETS = ["night", "weekday_am_peak", "weekday_pm_peak", "weekday_offpeak", "weekend"]
DIST_BANDS = [0, 1, 2, 4, 7, np.inf]   # miles


def time_bucket(ts: pd.Series, holidays) -> pd.Series:
    """Assign each timestamp to a travel-time bucket.

    night            00:00-06:00 every day
    weekend          06:00-24:00 Sat/Sun and holidays
    weekday_am_peak  07:00-10:00
    weekday_pm_peak  16:00-20:00
    weekday_offpeak  other weekday hours
    """
    hour = ts.dt.hour
    weekend = (ts.dt.day_of_week >= 5) | ts.dt.normalize().isin(pd.to_datetime(holidays))
    out = np.select(
        [hour < 6, weekend, hour.between(7, 9), hour.between(16, 19)],
        ["night", "weekend", "weekday_am_peak", "weekday_pm_peak"],
        default="weekday_offpeak",
    )
    return pd.Series(pd.Categorical(out, categories=BUCKETS), index=ts.index)


def band(dist_mi) -> pd.Categorical:
    return pd.cut(np.asarray(dist_mi), DIST_BANDS, right=False)


def geometric_estimate(m: pd.DataFrame, zones, intra_median: float,
                       speed_table: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Distance and duration from zone geometry and distance-banded bucket speeds."""
    cent = zones.to_crs(epsg=2263).geometry.centroid            # NY State Plane, feet
    xy = pd.DataFrame({"x": cent.x, "y": cent.y})
    o = xy.loc[m["PULocationID"]].to_numpy()
    d = xy.loc[m["DOLocationID"]].to_numpy()
    dist = np.hypot(*(o - d).T) / FEET_PER_MILE * DETOUR_FACTOR
    same = (m["PULocationID"] == m["DOLocationID"]).to_numpy()
    dist[same] = intra_median
    keys = pd.MultiIndex.from_arrays([m["bucket"].astype(str), band(dist)])
    mph = speed_table.reindex(keys).to_numpy()
    return dist, dist / mph * 60


def main(force: bool = False) -> None:
    if OUT_PATH.exists() and not force:
        print(f"skip   {OUT_PATH.name} (exists)")
        return
    cfg = load_config()
    val_end = pd.Timestamp(cfg["split"]["val_end"]) + pd.Timedelta(days=1)

    trips = pd.read_parquet(TRIPS_PATH, columns=[
        "pickup_time", "PULocationID", "DOLocationID", "trip_distance", "trip_duration_min"])
    trips = trips[trips["pickup_time"] < val_end]
    trips["bucket"] = time_bucket(trips["pickup_time"], cfg["forecast"]["holidays"])
    print(f"using {len(trips):,} trips up to {val_end.date()} (exclusive)")

    keys = ["PULocationID", "DOLocationID", "bucket"]
    obs = (trips.groupby(keys, observed=True)
           .agg(n_trips=("trip_duration_min", "size"),
                duration_min=("trip_duration_min", "median"),
                duration_p25=("trip_duration_min", lambda s: s.quantile(0.25)),
                duration_p75=("trip_duration_min", lambda s: s.quantile(0.75)),
                distance_mi=("trip_distance", "median"))
           .reset_index())
    obs = obs[obs["n_trips"] >= MIN_TRIPS]

    pooled = (trips.groupby(["PULocationID", "DOLocationID"])
              .agg(n_pooled=("trip_duration_min", "size"),
                   pooled_duration=("trip_duration_min", "median"),
                   pooled_distance=("trip_distance", "median"))
              .reset_index())
    pooled = pooled[pooled["n_pooled"] >= MIN_TRIPS]

    # Typical ratio of bucket duration to pooled duration, over observed cells.
    ratio = (obs.merge(pooled, on=["PULocationID", "DOLocationID"])
             .assign(r=lambda x: x["duration_min"] / x["pooled_duration"])
             .groupby("bucket", observed=True)["r"].median())

    # Median speed by bucket and distance band (for the geometric tier).
    t = trips.assign(mph=trips["trip_distance"] / (trips["trip_duration_min"] / 60),
                     band=band(trips["trip_distance"]))
    speed_table = t.groupby([t["bucket"].astype(str), "band"], observed=True)["mph"].median()
    intra_median = trips.loc[trips["PULocationID"] == trips["DOLocationID"], "trip_distance"].median()

    # Full grid of zone pairs x buckets.
    zones = load_zones()
    ids = sorted(zones.index)
    m = pd.MultiIndex.from_product([ids, ids, BUCKETS], names=keys).to_frame(index=False)
    m["bucket"] = pd.Categorical(m["bucket"], categories=BUCKETS)
    m = (m.merge(obs, on=keys, how="left")
          .merge(pooled, on=["PULocationID", "DOLocationID"], how="left"))
    m["n_trips"] = m["n_trips"].fillna(0).astype(int)

    geo_dist, geo_dur = geometric_estimate(m, zones, intra_median, speed_table)
    is_obs = m["duration_min"].notna().to_numpy()
    is_pooled = ~is_obs & m["pooled_duration"].notna().to_numpy()
    is_geo = ~is_obs & ~is_pooled

    m["source"] = np.select([is_obs, is_pooled], ["observed", "pooled"], default="geometric")
    m.loc[is_pooled, "distance_mi"] = m.loc[is_pooled, "pooled_distance"]
    m.loc[is_pooled, "duration_min"] = (m.loc[is_pooled, "pooled_duration"]
                                        * m.loc[is_pooled, "bucket"].map(ratio).astype(float))
    m.loc[is_geo, "distance_mi"] = geo_dist[is_geo]
    m.loc[is_geo, "duration_min"] = geo_dur[is_geo]

    # Validate the geometric tier where the truth is known.
    err_dur = (geo_dur[is_obs] - m.loc[is_obs, "duration_min"]) / m.loc[is_obs, "duration_min"]
    err_dist = (geo_dist[is_obs] - m.loc[is_obs, "distance_mi"]) / m.loc[is_obs, "distance_mi"]
    validation = pd.DataFrame({
        "metric": ["duration", "distance"],
        "median_pct_error": [100 * err_dur.median(), 100 * err_dist.median()],
        "median_abs_pct_error": [100 * err_dur.abs().median(), 100 * err_dist.abs().median()],
        "n_cells": [is_obs.sum()] * 2,
    }).round(1)
    TABLES.mkdir(parents=True, exist_ok=True)
    validation.to_csv(VALIDATION_PATH, index=False)

    m = m.drop(columns=["n_pooled", "pooled_duration", "pooled_distance"])
    m["PULocationID"] = m["PULocationID"].astype("int16")
    m["DOLocationID"] = m["DOLocationID"].astype("int16")
    m.to_parquet(OUT_PATH, index=False)

    print(f"saved  {OUT_PATH.name}: {len(m):,} rows "
          f"({len(ids)} x {len(ids)} zones x {len(BUCKETS)} buckets)")
    print("cells by source:", m["source"].value_counts().to_dict())
    print(f"share of trips in observed cells: "
          f"{m.loc[is_obs, 'n_trips'].sum() / len(trips):.4f}")
    print("geometric-tier accuracy on observed cells:")
    print(validation.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(ap.parse_args().force)
