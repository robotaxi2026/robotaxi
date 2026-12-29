"""T5.6: pilot report: fleet size vs service quality for reactive robotaxis (S2), pilot day.

Reads the pilot results (python -m src.run_experiments pilot) and writes
  results/tables/pilot_runs.csv            per fleet size: service, waits, utilization, runtime
  results/charts/pilot_service_curve.png   service rate | waits vs fleet size, with targets
  results/charts/pilot_s2_vs_s3.png        reactive vs predictive: mean wait | empty share, with F_min

Usage:  python -m src.simulation.pilot_report
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis.baseline import BLUE, INK, INK2, ORANGE, SURFACE, finish  # noqa: E402
from src.config import CHARTS, TABLES, load_config  # noqa: E402
from src.run_experiments import load_result, pilot_specs  # noqa: E402


def main() -> None:
    cfg = load_config()
    t = cfg["service_targets"]
    rows = [r for r in (load_result(s) for s in pilot_specs()) if r is not None]
    df = pd.DataFrame(rows).sort_values("fleet")
    cols = ["fleet", "n_requests", "service_rate", "wait_mean_min", "wait_p90_min", "empty_ratio",
            "utilization", "km_total", "energy_kwh", "teleports", "wall_s"]
    df[cols].round(4).to_csv(TABLES / "pilot_runs.csv", index=False)
    print(df[cols].round(3).to_string(index=False))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8), sharex=True)
    a1.plot(df["fleet"], 100 * df["service_rate"], color=BLUE, linewidth=2, marker="o", markersize=5)
    a1.axhline(100 * t["service_rate_min"], color=INK2, linewidth=1, linestyle="--")
    a1.text(df["fleet"].min(), 100 * t["service_rate_min"] - 2, f"target {100 * t['service_rate_min']:.0f}%",
            ha="left", va="top", fontsize=8, color=INK2)
    a1.set_ylabel("Requests served (%)")
    a1.set_xlabel("Fleet size (vehicles, 10% demand)")
    a1.set_ylim(0, 102)

    a2.plot(df["fleet"], df["wait_mean_min"], color=BLUE, linewidth=2, marker="o", markersize=5)
    a2.plot(df["fleet"], df["wait_p90_min"], color=ORANGE, linewidth=2, marker="o", markersize=5)
    for y, lab in [(t["avg_wait_max_min"], "mean target"), (t["p90_wait_max_min"], "P90 target")]:
        a2.axhline(y, color=INK2, linewidth=1, linestyle="--")
        a2.text(df["fleet"].max(), y, lab, ha="right", va="bottom", fontsize=8, color=INK2)
    last = df.iloc[-1]
    a2.text(last["fleet"] + 15, last["wait_mean_min"], "Mean wait", color=INK, fontsize=8.5, va="center")
    a2.text(last["fleet"] + 15, last["wait_p90_min"], "P90 wait", color=INK, fontsize=8.5, va="center")
    a2.set_ylabel("Waiting time of served passengers (min)")
    a2.set_xlabel("Fleet size (vehicles, 10% demand)")
    a2.set_ylim(bottom=0)
    a2.set_xlim(right=df["fleet"].max() * 1.12)
    finish(fig, "More robotaxis: more passengers served, shorter waits",
           f"Pilot: reactive electric robotaxis (S2), {cfg['split']['pilot_day']}, 10% demand sample · Simulated")
    fig.savefig(CHARTS / "pilot_service_curve.png", facecolor=SURFACE)
    chart_s2_vs_s3(cfg)
    print(f"mean runtime per full-day run: {df['wall_s'].mean() / 60:.1f} min "
          f"(max {df['wall_s'].max() / 60:.1f} min)")


def chart_s2_vs_s3(cfg) -> None:
    import json
    from src.simulation.sumo_controller import EXPERIMENTS
    day = cfg["split"]["pilot_day"]
    rows = []
    for sc in ["S2", "S3"]:
        for f in cfg["simulation"]["fleet_sizes"]:
            p = EXPERIMENTS / f"{day}_{sc}_F{f}_f{cfg['simulation']['demand_sample_frac']:g}_s{cfg['seed']}.json"
            if p.exists():
                rows.append(json.loads(p.read_text()))
    df = pd.DataFrame(rows)
    fmin = pd.read_csv(TABLES / "fmin.csv").query("days == @day").set_index("scenario")["fmin"]
    t = cfg["service_targets"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8), sharex=True)
    for sc, color, label in [("S2", BLUE, "Reactive (S2)"), ("S3", ORANGE, "Predictive (S3)")]:
        d = df[df["scenario"] == sc].sort_values("fleet")
        a1.plot(d["fleet"], d["wait_mean_min"], color=color, linewidth=2, marker="o", markersize=5)
        a2.plot(d["fleet"], 100 * d["empty_ratio"], color=color, linewidth=2, marker="o", markersize=5)
        last = d.iloc[-1]
        a1.text(last["fleet"] + 12, last["wait_mean_min"], label, color=INK, fontsize=8.5, va="center")
        a2.text(last["fleet"] + 12, 100 * last["empty_ratio"], label, color=INK, fontsize=8.5, va="center")
        if sc in fmin:
            a1.axvline(fmin[sc], color=color, linewidth=1, linestyle=":")
            a1.text(fmin[sc], 0.3, f" F_min {fmin[sc]}", color=INK, fontsize=8, rotation=90, va="bottom")
    a1.axhline(t["avg_wait_max_min"], color=INK2, linewidth=1, linestyle="--")
    a1.text(df["fleet"].min(), t["avg_wait_max_min"] + 0.15, "mean-wait target", fontsize=8, color=INK2)
    a1.set_ylabel("Mean waiting time (min)")
    a2.set_ylabel("Empty share of distance (%)")
    for a in (a1, a2):
        a.set_xlabel("Fleet size (vehicles, 10% demand)")
        a.set_ylim(bottom=0)
        a.set_xlim(right=df["fleet"].max() * 1.2)
    finish(fig, "Predictive repositioning cuts waits and fleet size, but adds empty driving",
           f"Pilot day {day}, 10% demand; dotted lines: F_min (all service targets met) · Simulated")
    fig.savefig(CHARTS / "pilot_s2_vs_s3.png", facecolor=SURFACE)


if __name__ == "__main__":
    main()
