"""T5.7: predictive repositioning, a pure function (no TraCI), so it can be unit-tested.

At a decision time, given
  idle_by_zone      idle taxis per zone (only these can be moved),
  incoming_by_zone  taxis that will become available in a zone soon (occupied taxis at their
                    drop-off zone, taxis already repositioning at their target zone),
  forecast          expected requests per zone over the coming window,
  eta_min(i, j)     zone-to-zone travel time in minutes,
the fleet's total supply S is shared across zones in proportion to forecast demand:
        target_z = forecast_z / sum(forecast) * S.
Zones whose supply exceeds the target can give away idle taxis (surplus); zones below the
target need taxis (deficit). Moves are made greedily, shortest trips first, and never for a
trip longer than the window (the taxi would arrive after the demand it is meant to serve).
`damping` (0..1] moves only that fraction of each deficit, to limit unnecessary empty miles.
"""
from __future__ import annotations

import math
from typing import Callable


def plan_repositioning(idle_by_zone: dict[int, list[str]], incoming_by_zone: dict[int, int],
                       forecast: dict[int, float], eta_min: Callable[[int, int], float],
                       window_min: float, damping: float = 1.0) -> list[tuple[str, int]]:
    zones = set(forecast) | set(idle_by_zone) | set(incoming_by_zone)
    idle = {z: len(idle_by_zone.get(z, [])) for z in zones}
    supply = {z: idle[z] + incoming_by_zone.get(z, 0) for z in zones}
    total_supply = sum(supply.values())
    total_demand = sum(max(forecast.get(z, 0.0), 0.0) for z in zones)
    if total_supply == 0 or total_demand <= 0:
        return []

    target = {z: max(forecast.get(z, 0.0), 0.0) / total_demand * total_supply for z in zones}
    surplus = {z: min(idle[z], math.floor(supply[z] - target[z])) for z in zones}
    surplus = {z: n for z, n in surplus.items() if n >= 1}
    need = {z: math.floor((target[z] - supply[z]) * damping) for z in zones}
    need = {z: n for z, n in need.items() if n >= 1}
    if not surplus or not need:
        return []

    pairs = sorted((eta_min(i, j), i, j) for i in surplus for j in need if i != j)
    pool = {z: list(idle_by_zone[z]) for z in surplus}
    moves = []
    for eta, i, j in pairs:
        if eta > window_min:
            break
        n = min(surplus[i], need[j])
        for _ in range(n):
            moves.append((pool[i].pop(), j))
        surplus[i] -= n
        need[j] -= n
        if not any(v > 0 for v in need.values()):
            break
    return moves
