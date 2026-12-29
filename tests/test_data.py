"""T2.7: acceptance checks for the Phase 2 data pipeline outputs.

Run the pipeline first:  python -m src.data.pipeline
Tests are skipped if the processed outputs do not exist.
"""
import pandas as pd
import pytest

from src.config import PROCESSED, TABLES, load_config
from src.data.clean_data import manhattan_zones, study_window
from src.data.travel_matrix import BUCKETS

TRIPS = PROCESSED / "trips_clean.parquet"
GRID = PROCESSED / "zone_demand_30min.parquet"
MATRIX = PROCESSED / "travel_matrix.parquet"
ZONES = PROCESSED / "taxi_zones.geojson"

pytestmark = pytest.mark.skipif(not TRIPS.exists(), reason="run python -m src.data.pipeline first")


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def zones(cfg):
    return manhattan_zones(cfg)


@pytest.fixture(scope="module")
def trips():
    return pd.read_parquet(TRIPS)


# --- T2.3 cleaned trips ---------------------------------------------------------

def test_zone_set(zones, cfg):
    assert len(zones) == 65   # 69 Manhattan zones minus 103-105 (islands) and 202 (Roosevelt Island)
    assert not zones & set(cfg["data"]["exclude_zones"])


def test_trips_inside_study_period(trips, cfg):
    start, end = study_window(cfg)
    assert trips["pickup_time"].min() >= start
    assert trips["pickup_time"].max() < end


def test_trips_inside_study_area(trips, zones):
    assert trips["PULocationID"].isin(zones).all()
    assert trips["DOLocationID"].isin(zones).all()  # internal_only


def test_cleaning_thresholds(trips, cfg):
    c = cfg["cleaning"]
    assert trips["trip_duration_min"].between(c["min_duration_min"], c["max_duration_min"]).all()
    assert trips["trip_distance"].between(c["min_distance_mi"], c["max_distance_mi"]).all()
    assert (trips["speed_mph"] <= c["max_speed_mph"]).all()
    assert not (trips["passenger_count"] > c["passenger_count_max"]).any()


def test_missing_passenger_count_kept(trips):
    # payment_type 0 trips have NaN passenger_count but are real demand
    assert trips["passenger_count"].isna().mean() > 0.05


def test_cleaning_log_consistent(trips):
    log = pd.read_csv(TABLES / "cleaning_log.csv", index_col="rule")
    removed = log.drop(index=["raw_rows", "kept_rows"])["total"].sum()
    assert log.loc["raw_rows", "total"] - removed == log.loc["kept_rows", "total"] == len(trips)


# --- T2.4 zones -----------------------------------------------------------------

def test_zone_geojson(zones):
    import geopandas as gpd
    gdf = gpd.read_file(ZONES)
    assert set(gdf["LocationID"]) == zones
    assert gdf.crs.to_epsg() == 4326
    # Manhattan bounding box sanity check
    minx, miny, maxx, maxy = gdf.total_bounds
    assert -74.05 < minx and maxx < -73.90 and 40.68 < miny and maxy < 40.89


# --- T2.5 demand grid -----------------------------------------------------------

def test_demand_grid_complete(cfg, zones):
    grid = pd.read_parquet(GRID)
    start, end = study_window(cfg)
    n_windows = int((end - start) / pd.Timedelta(minutes=cfg["forecast"]["window_min"]))
    assert len(grid) == len(zones) * n_windows
    assert not grid.duplicated(["time_window", "zone"]).any()
    assert (grid[["pickups", "dropoffs"]] >= 0).all().all()


def test_demand_total_matches_trips(trips):
    grid = pd.read_parquet(GRID)
    assert grid["pickups"].sum() == len(trips)


def test_daily_and_hourly_rollups_match(trips):
    hourly = pd.read_csv(PROCESSED / "zone_hourly_demand.csv")
    daily = pd.read_csv(PROCESSED / "zone_daily_demand.csv")
    assert hourly["pickups"].sum() == daily["pickups"].sum() == len(trips)


# --- T2.6 travel matrix ---------------------------------------------------------

def test_travel_matrix_complete(zones):
    m = pd.read_parquet(MATRIX)
    assert len(m) == len(zones) ** 2 * len(BUCKETS)
    assert m[["duration_min", "distance_mi"]].notna().all().all()
    assert (m["duration_min"] > 0).all() and (m["distance_mi"] > 0).all()


def test_travel_matrix_plausible():
    m = pd.read_parquet(MATRIX).set_index(["PULocationID", "DOLocationID", "bucket"])
    # Midtown Center (161) -> Seaport (209), weekday AM peak: roughly 20-30 min
    assert 15 <= m.loc[(161, 209, "weekday_am_peak"), "duration_min"] <= 35
    # Night trips are faster than AM-peak trips for a busy pair (161 -> 236)
    assert m.loc[(161, 236, "night"), "duration_min"] < m.loc[(161, 236, "weekday_am_peak"), "duration_min"]


def test_travel_matrix_excludes_test_period(cfg):
    """Observed cell counts must come only from trips up to val_end (no test leakage)."""
    m = pd.read_parquet(MATRIX)
    trips = pd.read_parquet(TRIPS, columns=["pickup_time"])
    val_end = pd.Timestamp(cfg["split"]["val_end"]) + pd.Timedelta(days=1)
    assert m["n_trips"].sum() <= (trips["pickup_time"] < val_end).sum()
