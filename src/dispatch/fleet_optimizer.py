"""T5.8: find F_min, the smallest fleet that meets ALL service targets (protocol §4).

A fleet size is feasible if, averaged over the simulated days,
    service rate >= service_rate_min, mean wait <= avg_wait_max_min, P90 wait <= p90_wait_max_min.
Search: run the coarse grid (config simulation.fleet_sizes) on every day; take the smallest
feasible grid size and the largest infeasible size below it; then narrow the gap by testing
several evenly spaced sizes in between AT ONCE (parallel k-section, multiples of 5) until the
gap is <= TOLERANCE vehicles. Every step runs all its fleet sizes x days in parallel.

Usage:  python -m src.dispatch.fleet_optimizer S2 [S3 ...] [--days pilot|all]
Output: results/tables/fmin.csv (one row per scenario; appended/updated)
"""
from __future__ import annotations

import argparse

import pandas as pd

from src.config import TABLES, load_config

TOLERANCE = 10


def summarize(results: list[dict]) -> dict:
    df = pd.DataFrame(results)
    return {"service_rate": df["service_rate"].mean(), "wait_mean_min": df["wait_mean_min"].mean(),
            "wait_p90_min": df["wait_p90_min"].mean(), "n_days": len(df)}


def feasible(summary: dict, cfg: dict) -> bool:
    t = cfg["service_targets"]
    return (summary["service_rate"] >= t["service_rate_min"] and summary["wait_mean_min"] <= t["avg_wait_max_min"]
            and summary["wait_p90_min"] <= t["p90_wait_max_min"])


def find_fmin(scenario: str, days: list[str], grid: list[int], **spec_kw) -> dict:
    from src.run_experiments import run_batch
    from src.simulation.sumo_controller import RunSpec
    cfg = load_config()

    def evaluate(fleets: list[int]) -> dict[int, dict]:
        specs = [RunSpec(day=d, scenario=scenario, fleet=f, **spec_kw) for f in fleets for d in days]
        res = run_batch(specs)
        out = {}
        for f in fleets:
            rs = [r for r, s in zip(res, specs) if s.fleet == f and "error" not in r]
            if len(rs) < len(days):
                raise RuntimeError(f"{scenario} F={f}: {len(days) - len(rs)} runs failed")
            out[f] = summarize(rs)
            out[f]["feasible"] = feasible(out[f], cfg)
        return out

    evals = evaluate(sorted(grid))
    ok = [f for f in sorted(evals) if evals[f]["feasible"]]
    if not ok:
        raise RuntimeError(f"{scenario}: no grid fleet size is feasible; extend the grid")
    hi = ok[0]
    lower = [f for f in evals if f < hi]
    lo = max(lower) if lower else 0
    workers = cfg["sumo"]["max_parallel"]
    while hi - lo > TOLERANCE:
        k = max(1, workers // len(days))                    # sizes per step that fit in one wave
        pts = sorted({int(round((lo + (hi - lo) * i / (k + 1)) / 5) * 5) for i in range(1, k + 1)} - {lo, hi})
        if not pts:
            break
        evals.update(evaluate(pts))
        feas = [f for f in pts if evals[f]["feasible"]]
        if feas:
            hi = min(feas)
        below = [f for f in pts if f < hi and not evals[f]["feasible"]]
        lo = max([lo, *below])
    row = {"scenario": scenario, "fmin": hi, "largest_infeasible": lo, "days": ",".join(days),
           **{k: round(v, 4) for k, v in evals[hi].items() if k != "feasible"}, "evidence": "Simulated"}
    print(f"{scenario}: F_min = {hi} (largest infeasible {lo}) · service {row['service_rate']:.3f} · "
          f"wait {row['wait_mean_min']:.2f} · p90 {row['wait_p90_min']:.2f}")
    path = TABLES / "fmin.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    if len(old):
        old = old[~((old["scenario"] == scenario) & (old["days"] == row["days"]))]
    pd.concat([old, pd.DataFrame([row])], ignore_index=True).to_csv(path, index=False)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenarios", nargs="+")
    ap.add_argument("--days", choices=["pilot", "all"], default="all")
    a = ap.parse_args()
    cfg = load_config()
    days = [cfg["split"]["pilot_day"]] if a.days == "pilot" else cfg["split"]["sim_days"]
    grid = cfg["simulation"]["fleet_sizes"]
    if not grid:
        raise SystemExit("set simulation.fleet_sizes in the config first (pilot run, T5.6)")
    for sc in a.scenarios:
        find_fmin(sc, days, grid)


if __name__ == "__main__":
    main()
