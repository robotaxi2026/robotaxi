"""T5.1: turn one day of real TLC trips into SUMO taxi requests.

Service day D runs from D 04:00 to D+1 04:00. Simulation time is seconds since midnight
of D, so the requests span 14,400 .. 100,800 s.

A fixed, seeded sample of `demand_sample_frac` of that day's trips is drawn. Each trip
becomes a SUMO person who appears at the historical pickup time (treated as the request
time) on a pickup street in its pickup zone, and rides a taxi (`lines="taxi"`) to a
drop-off street in its drop-off zone. Streets are drawn from zone_edges.json, weighted
by length. Same seed + same day = identical requests in every scenario (paired design).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import PROCESSED, load_config
from src.simulation.build_network import NET_DIR

SERVICE_START_H = 4


@lru_cache(maxsize=2)
def zone_edges(net_name: str = "manhattan") -> dict[int, tuple[list[str], np.ndarray]]:
    name = "zone_edges.json" if net_name == "manhattan" else f"zone_edges_{net_name}.json"
    raw = json.loads((NET_DIR / name).read_text())
    out = {}
    for z, v in raw.items():
        w = np.asarray(v["lengths"], dtype=float)
        out[int(z)] = (v["edges"], w / w.sum())
    return out


def day_rng(seed: int, day: str, stream: int) -> np.random.Generator:
    """Independent, reproducible random stream per (seed, day, purpose)."""
    return np.random.default_rng([seed, int(pd.Timestamp(day).strftime("%Y%m%d")), stream])


def service_window(day: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = pd.Timestamp(day) + pd.Timedelta(hours=SERVICE_START_H)
    return start, start + pd.Timedelta(days=1)


def sample_requests(day: str, frac: float, seed: int, trips: pd.DataFrame | None = None) -> pd.DataFrame:
    """Seeded sample of the day's trips with pickup/drop-off edges and request time (s)."""
    start, end = service_window(day)
    if trips is None:
        trips = pd.read_parquet(PROCESSED / "trips_clean.parquet", columns=[
            "pickup_time", "PULocationID", "DOLocationID", "trip_distance", "trip_duration_min"],
            filters=[("pickup_time", ">=", start), ("pickup_time", "<", end)])
    day_trips = trips[(trips["pickup_time"] >= start) & (trips["pickup_time"] < end)]
    day_trips = day_trips.sort_values("pickup_time", kind="stable").reset_index(drop=True)

    rng = day_rng(seed, day, stream=1)
    n = int(round(frac * len(day_trips)))
    idx = np.sort(rng.choice(len(day_trips), size=n, replace=False))
    req = day_trips.iloc[idx].reset_index(drop=True)

    ze = zone_edges()
    erng = day_rng(seed, day, stream=2)
    pu_edges, do_edges = [], []
    for pu, do in zip(req["PULocationID"], req["DOLocationID"]):
        e_pu = erng.choice(ze[pu][0], p=ze[pu][1])
        e_do = erng.choice(ze[do][0], p=ze[do][1])
        for _ in range(10):                      # a ride needs two different streets
            if e_do != e_pu:
                break
            e_do = erng.choice(ze[do][0], p=ze[do][1])
        pu_edges.append(e_pu)
        do_edges.append(e_do)

    midnight = pd.Timestamp(day)
    return pd.DataFrame({
        "person": [f"p{i}" for i in range(n)],
        "request_s": ((req["pickup_time"] - midnight).dt.total_seconds()).round().astype(int),
        "pu_zone": req["PULocationID"].astype(int), "do_zone": req["DOLocationID"].astype(int),
        "pu_edge": pu_edges, "do_edge": do_edges,
        "tlc_distance_mi": req["trip_distance"], "tlc_duration_min": req["trip_duration_min"],
    })


def write_persons(requests: pd.DataFrame, path: Path) -> None:
    lines = ["<routes>"]
    for r in requests.itertuples(index=False):
        lines.append(f'    <person id="{r.person}" depart="{r.request_s}">'
                     f'<ride from="{r.pu_edge}" to="{r.do_edge}" lines="taxi"/></person>')
    lines.append("</routes>")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    cfg = load_config()
    r = sample_requests(cfg["split"]["pilot_day"], cfg["simulation"]["demand_sample_frac"], cfg["seed"])
    print(f"{len(r)} requests on {cfg['split']['pilot_day']}, "
          f"{r['request_s'].min()}..{r['request_s'].max()} s")
    print(r.head())
