"""T5.3: reactive dispatch, a pure function (no TraCI), so it can be unit-tested.

Rule: process waiting requests oldest first. For each, shortlist the K idle taxis nearest
by straight-line distance, ask `eta_fn` for their road travel time to the pickup, and assign
the fastest one, but only if it can arrive before the request's waiting limit runs out.
Requests with no feasible taxi stay pending (and are cancelled by the controller once they
have waited `max_wait_s`).

Speed-up: an optional `eta_lower_bound` (e.g. straight-line distance / top network speed) is a
guaranteed minimum travel time. Candidates whose lower bound already exceeds the request's
remaining budget are skipped without calling `eta_fn`; since the shortlist is sorted by
distance, the search stops at the first such candidate. Decisions are unchanged.

The plan suggested shortlisting by zone-matrix travel time; straight-line distance between
actual positions is used instead because it also ranks taxis inside the same zone.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np


@dataclass(frozen=True)
class Request:
    id: str
    from_edge: str
    x: float
    y: float
    waited_s: float


@dataclass(frozen=True)
class Taxi:
    id: str
    edge: str
    x: float
    y: float


EtaFn = Callable[[Taxi, Request], Optional[float]]   # seconds, or None if unreachable


def shortlist(taxis: list[Taxi], req: Request, k: int) -> list[Taxi]:
    if len(taxis) <= k:
        return list(taxis)
    xy = np.array([(t.x, t.y) for t in taxis])
    d2 = (xy[:, 0] - req.x) ** 2 + (xy[:, 1] - req.y) ** 2
    idx = np.argpartition(d2, k)[:k]
    return [taxis[i] for i in idx[np.argsort(d2[idx])]]


def assign_reactive(requests: list[Request], idle: list[Taxi], eta_fn: EtaFn,
                    max_wait_s: float, k: int = 6,
                    eta_lower_bound: Callable[[Taxi, Request], float] | None = None
                    ) -> list[tuple[str, str, float]]:
    """Return (taxi_id, request_id, eta_s) assignments. Each taxi is used at most once."""
    available = list(idle)
    out = []
    for req in sorted(requests, key=lambda r: (-r.waited_s, r.id)):
        if not available:
            break
        budget = max_wait_s - req.waited_s
        if budget <= 0:
            continue
        best = None
        for taxi in shortlist(available, req, k):
            if eta_lower_bound is not None and eta_lower_bound(taxi, req) > budget:
                break                       # this and every farther candidate are infeasible
            eta = eta_fn(taxi, req)
            if eta is not None and eta <= budget and (best is None or eta < best[1]):
                best = (taxi, eta)
        if best is not None:
            out.append((best[0].id, req.id, best[1]))
            available.remove(best[0])
    return out
