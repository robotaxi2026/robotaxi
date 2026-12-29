"""Simulation side of predictive repositioning: forecasts, supply, and the decision clock.

Forecast source (RunSpec.forecast):
  xgboost / historical_average  forecasts_test.parquet (full demand; scaled by the demand
                                sample fraction and by RunSpec.forecast_scale)
  perfect                       actual pickups from zone_demand_30min.parquet (Experiment A's
                                oracle and the T5.7 sanity test), scaled the same way

Horizon: repositioning happens every `reposition_interval_min`. The forecast used is the one for
the 30-minute window containing the decision time, scaled to the interval length (x interval/30).
Forecasts for LATER windows are never used, because they depend on demand that has not happened yet.
The perfect oracle uses the actual pickups over [t, t + interval).
"""
from __future__ import annotations

import pandas as pd

from src.config import PROCESSED
from src.data.travel_matrix import time_bucket
from src.dispatch.predictive import plan_repositioning

WINDOW_S = 1800


class Repositioner:
    def __init__(self, spec, cfg, begin_s: int):
        self.spec = spec
        self.cfg = cfg
        self.interval_s = spec.reposition_interval_min * 60
        self.next_t = -(-begin_s // self.interval_s) * self.interval_s       # first boundary >= begin
        self.day0 = pd.Timestamp(spec.day)
        scale = spec.frac * spec.forecast_scale
        start = self.day0 + pd.Timedelta(seconds=begin_s)
        end = self.day0 + pd.Timedelta(days=1, hours=4)
        if spec.forecast == "perfect":
            g = pd.read_parquet(PROCESSED / "zone_demand_30min.parquet")
            g = g[(g["time_window"] >= start.floor("30min")) & (g["time_window"] < end)]
            self.fc = g.pivot(index="time_window", columns="zone", values="pickups").astype(float) * scale
        else:
            f = pd.read_parquet(PROCESSED / "forecasts_test.parquet")
            f = f[(f["time_window"] >= start.floor("30min")) & (f["time_window"] < end)]
            if f.empty:
                raise ValueError(f"no forecasts for {spec.day}; forecasts exist for test days only")
            self.fc = f.pivot(index="time_window", columns="zone", values=f"forecast_{spec.forecast}") * scale
        m = pd.read_parquet(PROCESSED / "travel_matrix.parquet")
        self.eta = {b: dict(zip(zip(g["PULocationID"], g["DOLocationID"]), g["duration_min"]))
                    for b, g in m.groupby("bucket", observed=True)}
        self.log = []

    def due(self, t: int) -> bool:
        return t >= self.next_t

    def forecast_at(self, t: int) -> dict[int, float]:
        ts = self.day0 + pd.Timedelta(seconds=t)
        if self.spec.forecast == "perfect":
            hi = ts + pd.Timedelta(seconds=self.interval_s)
            rows = self.fc[(self.fc.index + pd.Timedelta(seconds=WINDOW_S) > ts) & (self.fc.index < hi)]
            total = pd.Series(0.0, index=self.fc.columns)
            for w, row in rows.iterrows():                 # overlap-weighted actual counts
                ov = (min(w + pd.Timedelta(seconds=WINDOW_S), hi) - max(w, ts)).total_seconds()
                total += row * ov / WINDOW_S
            return total.to_dict()
        w = ts.floor("30min")
        if w not in self.fc.index:
            return {}
        return (self.fc.loc[w] * self.interval_s / WINDOW_S).to_dict()

    def plan(self, t, idle, state, conn, edge_zone, repositioning) -> list[tuple[str, int]]:
        self.next_t += self.interval_s
        idle_by_zone: dict[int, list[str]] = {}
        incoming: dict[int, int] = {}
        for taxi in idle:
            if taxi.id in repositioning:                  # already on its way: count at target
                z = edge_zone.get(repositioning[taxi.id])
                incoming[z] = incoming.get(z, 0) + 1
            else:
                z = edge_zone.get(taxi.edge)
                idle_by_zone.setdefault(z, []).append(taxi.id)
        for tid, s in state.items():
            if s == "occupied":                           # will be free at its drop-off zone
                z = edge_zone.get(conn.vehicle.getRoute(tid)[-1])
                incoming[z] = incoming.get(z, 0) + 1
        idle_by_zone.pop(None, None)
        incoming.pop(None, None)
        ts = self.day0 + pd.Timedelta(seconds=t)
        b = str(time_bucket(pd.Series([ts]), self.cfg["forecast"]["holidays"]).iloc[0])
        eta = self.eta[b]
        moves = plan_repositioning(idle_by_zone, incoming, self.forecast_at(t),
                                   lambda i, j: eta.get((i, j), 1e9),
                                   window_min=self.interval_s / 60,
                                   damping=self.spec.extra.get("damping", 1.0))
        self.log.append({"t": t, "n_idle": sum(map(len, idle_by_zone.values())),
                         "n_incoming": sum(incoming.values()), "n_moves": len(moves)})
        return moves
