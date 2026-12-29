"""Unit tests for the pure dispatch functions (no SUMO needed)."""
import math

import pytest

from src.dispatch.reactive import Request, Taxi, assign_reactive, shortlist

SPEED = 10.0   # m/s for the mock ETA


def eta_euclid(taxi, req):
    return math.hypot(taxi.x - req.x, taxi.y - req.y) / SPEED


def taxis(*coords):
    return [Taxi(f"t{i}", f"e{i}", x, y) for i, (x, y) in enumerate(coords)]


def test_nearest_taxi_assigned():
    out = assign_reactive([Request("r0", "a", 0, 0, 0)], taxis((100, 0), (10, 0), (50, 0)),
                          eta_euclid, max_wait_s=600)
    assert out == [("t1", "r0", 1.0)]


def test_no_taxi_assigned_twice_and_oldest_first():
    reqs = [Request("young", "a", 0, 0, waited_s=10), Request("old", "b", 0, 0, waited_s=300)]
    out = assign_reactive(reqs, taxis((5, 0)), eta_euclid, max_wait_s=600)
    assert out == [("t0", "old", 0.5)]                       # only one taxi; oldest wins
    many = [Request(f"r{i}", "a", i, 0, i) for i in range(20)]
    out = assign_reactive(many, taxis(*[(i, 1) for i in range(5)]), eta_euclid, 600)
    assert len({t for t, _, _ in out}) == len(out) == 5      # (a) no taxi twice


def test_infeasible_eta_not_assigned():
    # taxi 6 km away = 600 s; request has already waited 500 of 600 s
    out = assign_reactive([Request("r0", "a", 0, 0, waited_s=500)], taxis((6000, 0)),
                          eta_euclid, max_wait_s=600)
    assert out == []


def test_unreachable_taxi_skipped():
    def eta(taxi, req):
        return None if taxi.id == "t0" else eta_euclid(taxi, req)
    out = assign_reactive([Request("r0", "a", 0, 0, 0)], taxis((1, 0), (100, 0)), eta, 600)
    assert out == [("t1", "r0", 10.0)]


def test_only_idle_taxis_can_be_assigned():
    # (c) the function only ever returns taxis from the idle list it was given
    idle = taxis((0, 0), (1, 1))
    out = assign_reactive([Request(f"r{i}", "a", 0, 0, 0) for i in range(5)], idle, eta_euclid, 600)
    assert {t for t, _, _ in out} <= {t.id for t in idle}


def test_shortlist_returns_k_nearest_sorted():
    ts = taxis((5, 0), (1, 0), (9, 0), (3, 0))
    assert [t.id for t in shortlist(ts, Request("r", "a", 0, 0, 0), 2)] == ["t1", "t3"]


def test_empty_inputs():
    assert assign_reactive([], taxis((0, 0)), eta_euclid, 600) == []
    assert assign_reactive([Request("r", "a", 0, 0, 0)], [], eta_euclid, 600) == []


# --- predictive repositioning (T5.7) ---------------------------------------------------

from src.dispatch.predictive import plan_repositioning  # noqa: E402


def eta_line(i, j):
    return abs(i - j) * 5.0          # zones on a line, 5 min apart


def test_moves_from_surplus_to_deficit():
    idle = {1: ["a", "b", "c", "d"], 2: []}
    moves = plan_repositioning(idle, {}, {1: 1.0, 2: 3.0}, eta_line, window_min=30)
    # supply 4 shared 1:3 -> targets 1 and 3: move 3 taxis from zone 1 to zone 2
    assert len(moves) == 3 and all(z == 2 for _, z in moves)
    assert {t for t, _ in moves} <= {"a", "b", "c", "d"}


def test_balanced_fleet_does_not_move():
    idle = {1: ["a"], 2: ["b"]}
    assert plan_repositioning(idle, {}, {1: 5.0, 2: 5.0}, eta_line, 30) == []


def test_never_moves_more_than_idle_and_counts_incoming():
    # zone 1 has 1 idle + 5 incoming (occupied taxis arriving): only the 1 idle can move
    moves = plan_repositioning({1: ["a"], 2: []}, {1: 5}, {1: 0.0, 2: 10.0}, eta_line, 30)
    assert moves == [("a", 2)]


def test_trips_longer_than_window_skipped():
    idle = {1: ["a", "b"], 9: []}
    assert plan_repositioning(idle, {}, {1: 0.0, 9: 10.0}, eta_line, window_min=30) == []   # 40 min > 30


def test_nearest_deficit_served_first():
    idle = {5: ["a"]}
    moves = plan_repositioning(idle, {}, {5: 0.0, 6: 1.0, 9: 1.0}, eta_line, 30)
    assert moves == [] or moves[0][1] == 6       # 1 taxi, targets 0.5/0.5 -> floor needs are 0
    moves = plan_repositioning({5: ["a", "b", "c", "d"]}, {}, {5: 0.0, 6: 1.0, 9: 1.0}, eta_line, 30)
    assert [z for _, z in moves].count(6) == 2 and [z for _, z in moves].count(9) == 2


def test_damping_reduces_moves():
    idle = {1: [f"t{i}" for i in range(10)]}
    full = plan_repositioning(idle, {}, {1: 0.0, 2: 1.0}, eta_line, 30, damping=1.0)
    half = plan_repositioning(idle, {}, {1: 0.0, 2: 1.0}, eta_line, 30, damping=0.5)
    assert len(full) == 10 and len(half) == 5


def test_no_demand_or_no_supply():
    assert plan_repositioning({1: ["a"]}, {}, {1: 0.0, 2: 0.0}, eta_line, 30) == []
    assert plan_repositioning({}, {}, {1: 3.0}, eta_line, 30) == []


def test_lower_bound_skips_without_changing_decision():
    calls = []

    def eta(taxi, req):
        calls.append(taxi.id)
        return eta_euclid(taxi, req)

    def lb(taxi, req):
        return math.hypot(taxi.x - req.x, taxi.y - req.y) / (2 * SPEED)   # a true lower bound

    ts = taxis((100, 0), (20000, 0), (30000, 0))
    reqs = [Request("near", "a", 0, 0, 0), Request("far", "b", 50000, 0, 0)]
    with_lb = assign_reactive(reqs, ts, eta, 600, eta_lower_bound=lb)
    n_with = len(calls)
    calls.clear()
    without = assign_reactive(reqs, ts, eta, 600)
    assert with_lb == without                  # same decisions
    assert n_with < len(calls)                 # fewer router calls


# --- fleet optimizer feasibility (T5.8) ---------------------------------------------------

from src.config import load_config  # noqa: E402
from src.dispatch.fleet_optimizer import feasible, summarize  # noqa: E402


def test_feasible_requires_all_three_targets():
    cfg = load_config()
    ok = {"service_rate": 0.96, "wait_mean_min": 4.9, "wait_p90_min": 9.9}
    assert feasible(ok, cfg)
    assert not feasible({**ok, "service_rate": 0.94}, cfg)
    assert not feasible({**ok, "wait_mean_min": 5.1}, cfg)
    assert not feasible({**ok, "wait_p90_min": 10.1}, cfg)


def test_summarize_averages_over_days():
    s = summarize([{"service_rate": 1.0, "wait_mean_min": 4, "wait_p90_min": 8},
                   {"service_rate": 0.9, "wait_mean_min": 6, "wait_p90_min": 12}])
    assert s == {"service_rate": 0.95, "wait_mean_min": 5, "wait_p90_min": 10, "n_days": 2}
