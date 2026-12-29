"""T5.4 (part 2): fit the dispatcher's ETA correction on a VALIDATION day.

The reactive dispatcher estimates each taxi's time to a pickup with SUMO's router
(`simulation.findRoute`). Those estimates ignore most delays at signals and turns, so real
pickups take longer. This script runs one full service day on a validation-period day
(never a test day) with the correction switched off, then compares, for every dispatch,
the actual time from dispatch to pickup with the predicted ETA. The median ratio per time
bucket becomes `sumo.eta_correction`, which the controller multiplies into its ETAs.

Usage:  python -m src.simulation.fit_eta [--day 2025-03-05] [--fleet 450] [--port 8813]
"""
from __future__ import annotations

import argparse

import pandas as pd

from src.config import TABLES, load_config
from src.data.travel_matrix import BUCKETS
from src.metrics.performance import parse_personinfo
from src.simulation.calibrate_speed import write_config
from src.simulation.sumo_controller import RUNS, RunSpec, run_simulation


def main(day: str, fleet: int, port: int) -> None:
    cfg = load_config()
    assert pd.Timestamp(day) <= pd.Timestamp(cfg["split"]["val_end"]), "must not use a test day"
    spec = RunSpec(day=day, scenario="S2", fleet=fleet, tag="etafit",
                   extra={"no_eta_correction": True})
    m = run_simulation(spec, port)
    run_dir = RUNS / spec.run_id
    dl = pd.read_csv(run_dir / "dispatch_log.csv")
    pi = parse_personinfo(run_dir / "personinfo.xml")
    dl = dl.merge(pi[pi["pickup_s"] >= 0][["person", "pickup_s"]], on="person", how="inner")
    dl["ratio"] = (dl["pickup_s"] - dl["t"]) / dl["eta_s"].clip(lower=1)
    stats = dl.groupby("bucket")["ratio"].describe().round(3)
    stats.to_csv(TABLES / "sumo_eta_correction.csv")
    print(stats.to_string())
    corr = dl.groupby("bucket")["ratio"].median()
    corr = {b: float(corr.get(b, corr.median())) for b in BUCKETS}
    write_config("eta_correction", corr, f"T5.4: dispatcher ETA multiplier per bucket (fit on {day})")
    print("saved  ETA correction to config:", {k: round(v, 3) for k, v in corr.items()})
    print(f"run: service {m['service_rate']:.3f}, wait {m['wait_mean_min']:.2f} min, wall {m['wall_s'] / 60:.1f} min")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default="2025-03-05")
    ap.add_argument("--fleet", type=int, default=450)
    ap.add_argument("--port", type=int, default=8813)
    a = ap.parse_args()
    main(a.day, a.fleet, a.port)
