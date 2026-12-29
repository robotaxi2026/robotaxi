"""Phase 4 acceptance checks: features (leakage), split, models, forecasts."""
import numpy as np
import pandas as pd
import pytest

from src.config import PROCESSED, TABLES, load_config
from src.ml.feature_engineering import GRID_PATH, LAGS, OUT_PATH, ROLLS

pytestmark = pytest.mark.skipif(not OUT_PATH.exists(), reason="run python -m src.ml.feature_engineering first")


@pytest.fixture(scope="module")
def feats():
    return pd.read_parquet(OUT_PATH)


@pytest.fixture(scope="module")
def grid():
    return pd.read_parquet(GRID_PATH).set_index(["zone", "time_window"]).sort_index()


# --- T4.1 leakage ------------------------------------------------------------------

def test_leakage_hand_recomputed(feats, grid):
    """For random rows, recompute every lag/rolling feature from raw demand strictly before t."""
    rng = np.random.default_rng(0)
    for i in rng.choice(len(feats), size=50, replace=False):
        row = feats.iloc[i]
        z, t = row["zone"], row["time_window"]
        series = grid.loc[z]
        before = series[series.index < t]            # strictly before the target window
        step = pd.Timedelta(minutes=30)
        for name, k in LAGS.items():
            assert row[name] == series.loc[t - k * step, "pickups"], (name, z, t)
        for name, k in ROLLS.items():
            assert row[name] == pytest.approx(before["pickups"].iloc[-k:].mean()), (name, z, t)
        assert row["dropoffs_lag_1"] == series.loc[t - step, "dropoffs"]
        assert row["pickups"] == series.loc[t, "pickups"]


def test_first_week_dropped(feats, cfg=None):
    cfg = load_config()
    assert feats["time_window"].min() == pd.Timestamp(cfg["data"]["start_date"]) + pd.Timedelta(days=7)
    assert not feats.isna().any().any()


def test_zone_mean_uses_train_only(feats, grid):
    cfg = load_config()
    g = grid.reset_index()
    train = g[g["time_window"] <= pd.Timestamp(cfg["split"]["train_end"]) + pd.Timedelta(hours=23, minutes=30)]
    expected = train.groupby("zone")["pickups"].mean()
    got = feats.groupby("zone")["zone_mean_train"].first()
    pd.testing.assert_series_equal(got.sort_index(), expected.sort_index(), check_names=False)


# --- T4.2 split ----------------------------------------------------------------------

def test_split_chronological_no_shared_dates(feats):
    dates = feats.groupby("split", observed=True)["time_window"].agg(
        lambda s: set(s.dt.date))
    assert not (dates["train"] & dates["val"]) and not (dates["val"] & dates["test"]) \
        and not (dates["train"] & dates["test"])
    span = feats.groupby("split", observed=True)["time_window"].agg(["min", "max"])
    assert span.loc["train", "max"] < span.loc["val", "min"] <= span.loc["val", "max"] < span.loc["test", "min"]


# --- T4.4 / T4.6 outputs ---------------------------------------------------------------

@pytest.mark.skipif(not (TABLES / "model_comparison.csv").exists(), reason="run evaluate_model first")
def test_model_comparison_has_all_models():
    df = pd.read_csv(TABLES / "model_comparison.csv")
    assert {"historical_average", "ridge", "random_forest", "xgboost"} <= set(df["model"])
    assert (df["mae"] > 0).all()


@pytest.mark.skipif(not (PROCESSED / "forecasts_test.parquet").exists(), reason="run export_forecasts first")
def test_forecasts_cover_test_period(feats):
    fc = pd.read_parquet(PROCESSED / "forecasts_test.parquet")
    test = feats[feats["split"] == "test"]
    assert len(fc) == len(test) == test["zone"].nunique() * test["time_window"].nunique()
    assert not fc.isna().any().any()
    assert (fc.filter(like="forecast") >= 0).all().all()
    assert "pickups" not in fc.columns          # the simulator must not see actual demand
