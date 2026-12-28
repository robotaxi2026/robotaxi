"""T1.3 acceptance: the experiment config loads and is internally consistent."""
from pathlib import Path

import pandas as pd
import yaml

CONFIG = Path(__file__).resolve().parents[1] / "config" / "experiment_config.yaml"


def load():
    return yaml.safe_load(CONFIG.read_text())


def test_config_loads():
    cfg = load()
    for section in ["data", "cleaning", "split", "forecast", "sumo", "simulation",
                    "vehicle_types", "service_targets", "energy"]:
        assert section in cfg, section


def test_split_is_chronological_and_inside_study_period():
    cfg = load()
    start = pd.Timestamp(cfg["data"]["start_date"])
    train_end = pd.Timestamp(cfg["split"]["train_end"])
    val_end = pd.Timestamp(cfg["split"]["val_end"])
    last_month = pd.Period(cfg["data"]["years_months"][-1], "M")
    assert start < train_end < val_end < last_month.end_time
    assert start.strftime("%Y-%m") == cfg["data"]["years_months"][0]


def test_holidays_inside_study_period():
    cfg = load()
    start = pd.Timestamp(cfg["data"]["start_date"])
    for h in cfg["forecast"]["holidays"]:
        assert pd.Timestamp(h) >= start


def test_service_targets_sane():
    t = load()["service_targets"]
    assert 0 < t["service_rate_min"] <= 1
    assert 0 < t["avg_wait_max_min"] <= t["p90_wait_max_min"] <= load()["simulation"]["max_wait_min"]
