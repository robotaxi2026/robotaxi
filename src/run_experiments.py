"""T5.11: run batches of simulations in parallel (one SUMO server + TraCI port per worker).

    from src.run_experiments import run_batch
    results = run_batch([RunSpec(...), ...])

- Each worker process takes one TraCI port from the pool (base_port, base_port+1, ...) for its
  whole life, so two runs never share a port.
- Runs whose results JSON already exists are skipped (unless force=True), so an interrupted
  batch can simply be restarted.
- Failures are logged to results/experiments/failures.csv and do not stop the batch.

CLI:
  python -m src.run_experiments pilot              # T5.6 pilot (S2, pilot day, fleet grid)
  python -m src.run_experiments smoke4             # T5.11 acceptance: 4 short runs in parallel
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd

from src.config import load_config
from src.simulation.sumo_controller import EXPERIMENTS, RunSpec, run_simulation

_PORT = None


def _init_worker(port_queue):
    global _PORT
    _PORT = port_queue.get()


def _run_one(spec: RunSpec):
    try:
        return run_simulation(spec, _PORT, verbose=False)
    except Exception as exc:   # noqa: BLE001 - log every failure, keep the batch going
        return {"run_id": spec.run_id, "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()}


def load_result(spec: RunSpec) -> dict | None:
    p = EXPERIMENTS / f"{spec.run_id}.json"
    return json.loads(p.read_text()) if p.exists() else None


def run_batch(specs: list[RunSpec], max_parallel: int | None = None, force: bool = False) -> list[dict]:
    cfg = load_config()
    max_parallel = max_parallel or cfg["sumo"]["max_parallel"]
    results, todo = {}, []
    for s in specs:
        r = None if force else load_result(s)
        if r is not None:
            results[s.run_id] = r
        else:
            todo.append(s)
    print(f"batch: {len(specs)} runs, {len(results)} cached, {len(todo)} to run on {max_parallel} workers")
    if todo:
        ctx = mp.get_context("spawn")
        q = ctx.Manager().Queue()
        for i in range(min(max_parallel, len(todo))):
            q.put(cfg["sumo"]["base_port"] + i)
        t0 = time.time()
        failures = []
        with ProcessPoolExecutor(max_workers=min(max_parallel, len(todo)), mp_context=ctx,
                                 initializer=_init_worker, initargs=(q,)) as ex:
            futs = {ex.submit(_run_one, s): s for s in todo}
            for i, f in enumerate(as_completed(futs), 1):
                r = f.result()
                results[r["run_id"]] = r
                if "error" in r:
                    failures.append({"run_id": r["run_id"], "error": r["error"], "traceback": r["traceback"]})
                    print(f"  [{i}/{len(todo)}] FAILED {r['run_id']}: {r['error']}")
                else:
                    print(f"  [{i}/{len(todo)}] {r['run_id']}: service {r['service_rate']:.3f}, "
                          f"wait {r['wait_mean_min']:.2f} min, p90 {r['wait_p90_min']:.2f}, "
                          f"{r['wall_s'] / 60:.1f} min  (elapsed {(time.time() - t0) / 60:.1f} min)", flush=True)
        if failures:
            fp = EXPERIMENTS / "failures.csv"
            pd.DataFrame(failures).to_csv(fp, mode="a", header=not fp.exists(), index=False)
    return [results[s.run_id] for s in specs]


def pilot_specs() -> list[RunSpec]:
    day = load_config()["split"]["pilot_day"]
    return [RunSpec(day=day, scenario="S2", fleet=f) for f in range(100, 801, 100)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("matrix", choices=["pilot", "smoke4"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--parallel", type=int)
    a = ap.parse_args()
    if a.matrix == "smoke4":
        day = load_config()["split"]["pilot_day"]
        specs = [RunSpec(day=day, scenario=s, fleet=60, begin_h=8, end_h=9, drain_s=900, tag="smoke4")
                 for s in ["S0", "S1", "S2", "S3"]]
    else:
        specs = pilot_specs()
    res = run_batch(specs, a.parallel, a.force)
    df = pd.DataFrame([r for r in res if "error" not in r])
    if len(df):
        cols = ["run_id", "fleet", "service_rate", "wait_mean_min", "wait_p90_min", "empty_ratio",
                "utilization", "teleports", "wall_s"]
        print(df[[c for c in cols if c in df]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
