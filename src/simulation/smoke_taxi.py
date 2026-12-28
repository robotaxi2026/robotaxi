"""T1.4 — SUMO taxi smoke test.

Checks, on a small grid network, everything the Manhattan simulation will rely on:
  1. SUMO in Docker + host TraCI client can talk to each other.
  2. Python can dispatch taxis itself (--device.taxi.dispatch-algorithm traci).
  3. All passengers are picked up and delivered; waiting times are recorded.
  4. Risk R3: a taxi that is being repositioned (changeTarget while idle) is still
     reported as idle and can still be dispatched.
  5. The battery device reports energy use.

Usage:  python -m src.simulation.smoke_taxi [--port 8813]
"""
from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET

from src.simulation.sumo_server import HOST_SUMO_DIR, start_sumo

SCENARIO = HOST_SUMO_DIR / "taxi_hello"
N_PERSONS = 3
DISPATCH_PERIOD = 5          # seconds between dispatch calls
REPOSITION_TAXI = "taxi1"
REPOSITION_EDGE = "A4B4"     # far corner; taxi1 starts at the opposite corner


def nearest_idle_taxi(conn, idle, from_edge):
    """Return (taxi, travel_time) of the idle taxi with the shortest route to from_edge."""
    best = None
    for taxi in idle:
        here = conn.vehicle.getRoadID(taxi)
        if not here or here.startswith(":"):      # on an internal junction lane
            here = conn.vehicle.getRoute(taxi)[conn.vehicle.getRouteIndex(taxi)]
        tt = conn.simulation.findRoute(here, from_edge, vType="taxi").travelTime
        if best is None or tt < best[1]:
            best = (taxi, tt)
    return best


def main(port: int) -> int:
    conn = start_sumo(SCENARIO / "taxi.sumocfg", port)
    print(f"Connected. TraCI API {conn.getVersion()}")

    checks = {}
    repositioned = False
    dispatched = {}
    arrived = 0

    while arrived < N_PERSONS and conn.simulation.getTime() < 2000:
        conn.simulationStep()
        t = conn.simulation.getTime()
        arrived += conn.simulation.getArrivedPersonNumber()

        # Reposition taxi1 before any request reaches it (tests risk R3).
        if not repositioned and t >= 2:
            conn.vehicle.changeTarget(REPOSITION_TAXI, REPOSITION_EDGE)
            repositioned = True
            print(f"t={t:5.0f}  reposition {REPOSITION_TAXI} -> {REPOSITION_EDGE}")

        if int(t) % DISPATCH_PERIOD:
            continue

        idle = list(conn.vehicle.getTaxiFleet(0))       # 0 = empty / idle
        if REPOSITION_TAXI in idle and conn.vehicle.getRoadID(REPOSITION_TAXI) != REPOSITION_EDGE:
            checks["repositioning taxi listed as idle"] = True

        for res in conn.person.getTaxiReservations(1 | 2):   # new + retrieved, unassigned
            if res.id in dispatched or not idle:
                continue
            taxi, tt = nearest_idle_taxi(conn, idle, res.fromEdge)
            conn.vehicle.dispatchTaxi(taxi, [res.id, res.id])  # pickup, then drop-off
            dispatched[res.id] = taxi
            idle.remove(taxi)
            print(f"t={t:5.0f}  {res.persons[0]}: {res.fromEdge}->{res.toEdge} "
                  f"assigned {taxi} (ETA {tt:.0f}s)")
            if taxi == REPOSITION_TAXI and conn.vehicle.getRoadID(taxi) != REPOSITION_EDGE:
                checks["repositioning taxi dispatchable"] = True

    energy = {v: float(conn.vehicle.getParameter(v, "device.battery.totalEnergyConsumed"))
              for v in ("taxi0", "taxi1")}
    end_t = conn.simulation.getTime()
    conn.close()

    # Waiting times from personinfo output (written by SUMO on close).
    waits = {}
    for person in ET.parse(SCENARIO / "personinfo.xml").getroot().iter("personinfo"):
        ride = person.find("ride")
        waits[person.get("id")] = float(ride.get("waitingTime"))

    print(f"\nFinished at t={end_t:.0f}s")
    print("Waiting times (s):", waits)
    print("Battery energy used (Wh):", {k: round(v, 1) for k, v in energy.items()})

    checks["all persons delivered"] = arrived == N_PERSONS and len(waits) == N_PERSONS
    checks["battery energy recorded"] = all(e > 0 for e in energy.values())
    checks.setdefault("repositioning taxi listed as idle", False)
    checks.setdefault("repositioning taxi dispatchable", False)

    print("\nChecks:")
    for name, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8813)
    raise SystemExit(main(ap.parse_args().port))
