"""T5.3 cross-check and T5.7 sanity test (pilot day, one fleet size, run in parallel).

cross-check  our reactive dispatcher (S2) vs SUMO's built-in `greedy` dispatcher, same demand,
             fleet, speeds, and cancellation rule. Service rate and mean wait should agree
             within about 5% (relative).
sanity       predictive repositioning with a PERFECT forecast (actual future demand) must be no
             worse than reactive dispatch at the same fleet size. If even perfect knowledge makes
             things worse, the repositioning logic is wrong. Tolerance: service rate may not drop
             by more than 0.5 percentage points and mean wait may not rise by more than 2%.
             The same comparison is also reported for the real XGBoost forecast (S3).

Usage:  python -m src.simulation.validate_dispatch --fleet 300
Output: results/tables/dispatch_validation.csv
"""
from __future__ import annotations

import argparse

import pandas as pd

from src.config import TABLES, load_config
from src.run_experiments import run_batch
from src.simulation.sumo_controller import RunSpec

KEYS = ["service_rate", "wait_mean_min", "wait_p90_min", "empty_ratio", "km_total", "km_reposition",
        "utilization", "n_repositioned", "teleports"]


def main(fleet: int) -> None:
    day = load_config()["split"]["pilot_day"]
    specs = {
        "reactive (ours, S2)": RunSpec(day=day, scenario="S2", fleet=fleet),
        "greedy (SUMO built-in)": RunSpec(day=day, scenario="S2", fleet=fleet, dispatcher="greedy"),
        "predictive, perfect forecast": RunSpec(day=day, scenario="S3", fleet=fleet, forecast="perfect"),
        "predictive, XGBoost forecast (S3)": RunSpec(day=day, scenario="S3", fleet=fleet),
    }
    res = dict(zip(specs, run_batch(list(specs.values()))))
    df = pd.DataFrame({k: {m: v.get(m) for m in KEYS} for k, v in res.items()}).T
    df.index.name = "variant"
    df.insert(0, "fleet", fleet)
    df.insert(1, "day", day)

    ours, greedy = res["reactive (ours, S2)"], res["greedy (SUMO built-in)"]
    perf, xgb = res["predictive, perfect forecast"], res["predictive, XGBoost forecast (S3)"]
    rel = lambda a, b: abs(a - b) / b
    checks = {
        "cross-check service rate within 5%": rel(ours["service_rate"], greedy["service_rate"]) <= 0.05,
        "cross-check mean wait within 5%": rel(ours["wait_mean_min"], greedy["wait_mean_min"]) <= 0.05,
        "sanity: perfect-forecast service not worse (-0.5 pp)": perf["service_rate"] >= ours["service_rate"] - 0.005,
        "sanity: perfect-forecast mean wait not worse (+2%)": perf["wait_mean_min"] <= ours["wait_mean_min"] * 1.02,
    }
    df.round(4).to_csv(TABLES / "dispatch_validation.csv")
    pd.Series(checks, name="pass").to_csv(TABLES / "dispatch_validation_checks.csv")
    print(df.round(3).to_string())
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"  XGBoost predictive vs reactive: service {xgb['service_rate'] - ours['service_rate']:+.4f}, "
          f"wait {xgb['wait_mean_min'] - ours['wait_mean_min']:+.2f} min")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fleet", type=int, required=True)
    main(ap.parse_args().fleet)
