"""T4.1 / T4.2: features for 30-minute zone-level pickup forecasting, and the chronological split.

Target: pickups in zone z during window t.
Features may only use information available at the START of window t, i.e. demand in
windows t-1, t-2, ... All lags and rolling means are computed per zone from a series that
has been shifted by one window first, so the target window is never included.

Features
  calendar   hour, slot (half-hour of day, 0-47), dow, is_weekend, is_holiday
  lags       lag_1, lag_2 (30, 60 min ago), lag_48 (same time yesterday), lag_336 (same time last week)
  rolling    roll_mean_3, roll_mean_6, roll_mean_48 (mean of the previous 3 / 6 / 48 windows)
  extra      dropoffs_lag_1 (drop-offs in the previous window; arrivals often leave again)
             zone_mean_train (zone's mean pickups per window over the TRAIN split only)
  zone       zone id (categorical for XGBoost; one-hot for Ridge)

The first 7 days (until lag_336 exists) are dropped.

Usage:  python -m src.ml.feature_engineering [--force]
"""
from __future__ import annotations

import argparse

import pandas as pd

from src.config import PROCESSED, load_config

GRID_PATH = PROCESSED / "zone_demand_30min.parquet"
OUT_PATH = PROCESSED / "features.parquet"

LAGS = {"lag_1": 1, "lag_2": 2, "lag_48": 48, "lag_336": 336}
ROLLS = {"roll_mean_3": 3, "roll_mean_6": 6, "roll_mean_48": 48}
CALENDAR = ["hour", "slot", "dow", "is_weekend", "is_holiday"]
FEATURES = ["zone", *CALENDAR, *LAGS, *ROLLS, "dropoffs_lag_1", "zone_mean_train"]
TARGET = "pickups"


def split_of(ts: pd.Series, cfg: dict) -> pd.Series:
    """'train' / 'val' / 'test' by date (D8: chronological)."""
    d = ts.dt.normalize()
    train_end = pd.Timestamp(cfg["split"]["train_end"])
    val_end = pd.Timestamp(cfg["split"]["val_end"])
    return pd.Series(pd.Categorical(
        ["train" if x <= train_end else "val" if x <= val_end else "test" for x in d],
        categories=["train", "val", "test"]), index=ts.index)


def build_features(grid: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    df = grid.sort_values(["zone", "time_window"]).reset_index(drop=True)
    t = df["time_window"]
    holidays = pd.to_datetime(cfg["forecast"]["holidays"])

    df["hour"] = t.dt.hour
    df["slot"] = t.dt.hour * 2 + t.dt.minute // 30
    df["dow"] = t.dt.day_of_week
    df["is_holiday"] = t.dt.normalize().isin(holidays).astype(int)
    df["is_weekend"] = ((df["dow"] >= 5) | (df["is_holiday"] == 1)).astype(int)

    g = df.groupby("zone", sort=False)
    past = g[TARGET].shift(1)                      # demand strictly before window t
    for name, k in LAGS.items():
        df[name] = g[TARGET].shift(k)
    for name, k in ROLLS.items():
        df[name] = past.groupby(df["zone"]).rolling(k, min_periods=k).mean().reset_index(level=0, drop=True)
    df["dropoffs_lag_1"] = g["dropoffs"].shift(1)

    df["split"] = split_of(t, cfg)
    train_mean = df[df["split"] == "train"].groupby("zone")[TARGET].mean()
    df["zone_mean_train"] = df["zone"].map(train_mean)

    df = df.dropna(subset=list(LAGS) + list(ROLLS)).reset_index(drop=True)
    for c in [*LAGS, "dropoffs_lag_1"]:
        df[c] = df[c].astype("int32")
    return df[["time_window", "split", *FEATURES, TARGET]]


def load_features() -> pd.DataFrame:
    return pd.read_parquet(OUT_PATH)


def main(force: bool = False) -> None:
    if OUT_PATH.exists() and not force:
        print(f"skip   {OUT_PATH.name} (exists)")
        return
    cfg = load_config()
    feats = build_features(pd.read_parquet(GRID_PATH), cfg)
    feats.to_parquet(OUT_PATH, index=False)
    print(f"saved  {OUT_PATH.name}: {len(feats):,} rows, {len(FEATURES)} features")
    span = feats.groupby("split", observed=True)["time_window"].agg(["min", "max", "size"])
    print(span.to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(ap.parse_args().force)
