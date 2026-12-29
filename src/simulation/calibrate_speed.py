"""T5.4: calibrate SUMO driving speeds to observed TLC travel times, per time bucket.

Without background traffic, SUMO's empty network is much faster than real Manhattan.
We therefore scale every taxi's speed by one factor per time bucket (night, weekday AM peak,
weekday PM peak, weekday off-peak, weekend), applied by the controller with
`vehicle.setSpeedFactor` at bucket boundaries.

Probe: PROBES_PER_BUCKET real origin-destination trips per bucket are drawn from the train +
validation period (never the test days), pickup/drop-off streets sampled inside the zones as
in the simulation. They are driven as ordinary cars in one SUMO run (no TraCI), spread over
time so they hardly interact, each with the speed factor of its bucket. The SUMO travel time
of each probe is compared with the observed TLC median for its (zone pair, bucket) cell.
The factor is updated f <- f * median(SUMO / TLC) until every bucket is within TOLERANCE.

The dispatcher's ETA correction is fitted separately (src/simulation/fit_eta.py).

Outputs: config sumo.speed_calibration, results/tables/sumo_calibration.csv

Usage:  python -m src.simulation.calibrate_speed
"""
from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

from src.config import CONFIG_PATH, PROCESSED, ROOT, TABLES, load_config
from src.data.travel_matrix import BUCKETS, time_bucket
from src.simulation.build_network import NET_DIR
from src.simulation.demand_generator import zone_edges
from src.simulation.sumo_server import to_container_path

CAL_DIR = ROOT / "sumo_projects" / "manhattan" / "calibration"
PROBES_PER_BUCKET = 500
TOLERANCE = 0.10
TARGET_BAND = 0.05          # iterate until within ±5% to leave margin for the ±10% acceptance
MAX_ITER = 6


def sample_probes(cfg) -> pd.DataFrame:
    val_end = pd.Timestamp(cfg["split"]["val_end"]) + pd.Timedelta(days=1)
    trips = pd.read_parquet(PROCESSED / "trips_clean.parquet",
                            columns=["pickup_time", "PULocationID", "DOLocationID"],
                            filters=[("pickup_time", "<", val_end)])
    trips["bucket"] = time_bucket(trips["pickup_time"], cfg["forecast"]["holidays"]).astype(str)
    m = pd.read_parquet(PROCESSED / "travel_matrix.parquet")
    m = m[m["source"] == "observed"]
    m["bucket"] = m["bucket"].astype(str)
    trips = trips.merge(m[["PULocationID", "DOLocationID", "bucket", "duration_min"]],
                        on=["PULocationID", "DOLocationID", "bucket"], how="inner")
    rng = np.random.default_rng(cfg["seed"])
    ze = zone_edges()
    out = []
    for b in BUCKETS:
        sub = trips[trips["bucket"] == b]
        pick = sub.iloc[rng.choice(len(sub), size=PROBES_PER_BUCKET, replace=False)]
        for r in pick.itertuples(index=False):
            e1 = rng.choice(ze[r.PULocationID][0], p=ze[r.PULocationID][1])
            e2 = rng.choice(ze[r.DOLocationID][0], p=ze[r.DOLocationID][1])
            if e1 == e2:
                continue
            out.append({"bucket": b, "pu": r.PULocationID, "do": r.DOLocationID,
                        "from_edge": e1, "to_edge": e2, "tlc_min": r.duration_min})
    return pd.DataFrame(out).reset_index(names="probe")


def run_probe(probes: pd.DataFrame, factors: dict[str, float], it: int) -> pd.DataFrame:
    CAL_DIR.mkdir(parents=True, exist_ok=True)
    lines = ["<routes>"]
    for b in BUCKETS:
        lines.append(f'    <vType id="probe_{b}" vClass="taxi" speedFactor="{factors[b]:.4f}" speedDev="0"/>')
    # 2,500 probes, one every 3 s: light traffic, little interaction between probes
    for r in probes.itertuples(index=False):
        lines.append(f'    <trip id="q{r.probe}" type="probe_{r.bucket}" depart="{3 * r.probe}" '
                     f'from="{r.from_edge}" to="{r.to_edge}" departPos="random"/>')
    lines.append("</routes>")
    rou = CAL_DIR / f"probes_{it}.rou.xml"
    rou.write_text("\n".join(lines))
    out = CAL_DIR / f"probes_{it}.tripinfo.xml"
    service = load_config()["sumo"]["compose_service"]
    subprocess.run(["docker", "compose", "exec", "-T", service, "sumo",
                    "-n", to_container_path(NET_DIR / "manhattan.net.xml"),
                    "-r", to_container_path(rou), "--tripinfo-output", to_container_path(out),
                    "--no-step-log", "--no-warnings", "--time-to-teleport", "300",
                    "--ignore-route-errors"], check=True, cwd=ROOT, capture_output=True)
    rows = [{"probe": int(v.get("id")[1:]), "sumo_min": float(v.get("duration")) / 60,
             "route_km": float(v.get("routeLength")) / 1000}
            for v in ET.parse(out).getroot().iter("tripinfo")]
    res = probes.merge(pd.DataFrame(rows), on="probe", how="inner")
    res["ratio"] = res["sumo_min"] / res["tlc_min"]
    return res


def write_config(key: str, values: dict[str, float], comment: str) -> None:
    """Replace (or append) a per-bucket mapping under the `sumo:` section of the config."""
    text = CONFIG_PATH.read_text()
    block = f"  {key}:{' ' * max(1, 34 - len(key))}# {comment}\n" + \
        "".join(f"    {b}: {values[b]:.4f}\n" for b in BUCKETS)
    pattern = rf"  {key}:.*?\n(?=  \S|\n|\S|\Z)"
    if re.search(pattern, text, flags=re.S):
        text = re.sub(pattern, block, text, count=1, flags=re.S)
    else:
        text = text.replace("\nsimulation:", "\n" + block.rstrip("\n") + "\n\nsimulation:", 1)
        text = text.replace("\n\n\n" + block.rstrip("\n"), "\n" + block.rstrip("\n"))
    CONFIG_PATH.write_text(text)


def main() -> None:
    cfg = load_config()
    probes = sample_probes(cfg)
    factors = {b: 1.0 for b in BUCKETS}
    history = []
    for it in range(MAX_ITER):
        res = run_probe(probes, factors, it)
        stats = res.groupby("bucket").agg(median_ratio=("ratio", "median"), n=("ratio", "size"),
                                          corr=("sumo_min", lambda s: np.corrcoef(s, res.loc[s.index, "tlc_min"])[0, 1]))
        for b in BUCKETS:
            history.append({"iteration": it, "bucket": b, "factor": factors[b], **stats.loc[b].to_dict()})
        print(f"iteration {it}: " + ", ".join(f"{b} f={factors[b]:.3f} r={stats.loc[b, 'median_ratio']:.3f}"
                                              for b in BUCKETS))
        if (stats["median_ratio"] - 1).abs().max() <= TARGET_BAND:
            break
        # Higher ratio (SUMO slower than real) -> raise the speed factor; lower -> reduce it.
        factors = {b: factors[b] * stats.loc[b, "median_ratio"] for b in BUCKETS}

    hist = pd.DataFrame(history)
    final = hist[hist["iteration"] == hist["iteration"].max()].copy()
    final["within_tolerance"] = (final["median_ratio"] - 1).abs() <= TOLERANCE
    TABLES.mkdir(parents=True, exist_ok=True)
    hist.round(4).to_csv(TABLES / "sumo_calibration.csv", index=False)
    print(final[["bucket", "factor", "median_ratio", "corr", "n", "within_tolerance"]].round(3).to_string(index=False))
    if not final["within_tolerance"].all():
        raise SystemExit("calibration did not converge within tolerance")
    write_config("speed_calibration", {r.bucket: r.factor for r in final.itertuples()},
                 "T5.4: vehicle speed factor per time bucket")
    print("saved  speed factors to config (sumo.speed_calibration)")


if __name__ == "__main__":
    main()
