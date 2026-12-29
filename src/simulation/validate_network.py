"""T3.4 / T3.5 acceptance checks for the SUMO networks.

1. Random routing: N seeded random edge pairs are routed with sumolib (host) AND with
   SUMO's duarouter (container). Every pair must route.
2. Manhattan only (needs zone_edges.json from T3.6):
   - every zone reaches every other zone (one representative edge per zone, all pairs);
   - landmark routes Battery Park <-> Inwood and to/from the hardest-to-reach zones,
     with route lengths printed for a sanity check.

Usage:  python -m src.simulation.validate_network [--net midtown|manhattan] [--pairs N]
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess

import sumolib

from src.config import ROOT, load_config
from src.simulation.build_network import NET_DIR
from src.simulation.sumo_server import to_container_path

LANDMARK_ZONES = {"Battery Park": 12, "Inwood": 127,
                  "Randalls Island": 194, "Marble Hill": 153, "Midtown Center": 161}


def representative_edges(net) -> dict[int, object]:
    """The longest pickup edge in each zone."""
    mapping = json.loads((NET_DIR / "zone_edges.json").read_text())
    return {int(z): net.getEdge(v["edges"][max(range(len(v["lengths"])), key=v["lengths"].__getitem__)])
            for z, v in mapping.items()}


def route_km(net, a, b):
    path, cost = net.getShortestPath(a, b, vClass="passenger")
    if path is None:
        return None
    return sum(e.getLength() for e in path) / 1000


def duarouter_check(name: str, pairs) -> int:
    """Route the pairs with SUMO's duarouter; return the number of routes produced."""
    trips = NET_DIR / f"{name}.validation.trips.xml"
    routes = NET_DIR / f"{name}.validation.rou.xml"
    lines = ['<routes>'] + [
        f'  <trip id="t{i}" depart="0" from="{a.getID()}" to="{b.getID()}"/>'
        for i, (a, b) in enumerate(pairs)] + ['</routes>']
    trips.write_text("\n".join(lines))
    service = load_config()["sumo"]["compose_service"]
    subprocess.run(["docker", "compose", "exec", "-T", service, "duarouter",
                    "-n", to_container_path(NET_DIR / f"{name}.net.xml"),
                    "-r", to_container_path(trips), "-o", to_container_path(routes),
                    "--ignore-errors", "--no-step-log", "--no-warnings"],
                   check=True, cwd=ROOT, capture_output=True)
    n = routes.read_text().count("<vehicle ")
    for f in (trips, routes, routes.with_name(routes.name.replace(".rou.xml", ".rou.alt.xml"))):
        f.unlink(missing_ok=True)
    return n


def main(name: str, n_pairs: int) -> int:
    net = sumolib.net.readNet(str(NET_DIR / f"{name}.net.xml"))
    edges = [e for e in net.getEdges() if e.allows("passenger") and e.allows("pedestrian")]
    rng = random.Random(load_config()["seed"])
    pairs = [tuple(rng.sample(edges, 2)) for _ in range(n_pairs)]

    ok = True
    failed = [p for p in pairs if route_km(net, *p) is None]
    print(f"{name}: {len(net.getEdges())} edges ({len(edges)} usable for pickup/drop-off)")
    print(f"sumolib routing: {n_pairs - len(failed)}/{n_pairs} random pairs routed")
    ok &= not failed
    n_dua = duarouter_check(name, pairs)
    print(f"duarouter:       {n_dua}/{n_pairs} random pairs routed")
    ok &= n_dua == n_pairs

    if name == "manhattan":
        rep = representative_edges(net)
        bad = [(a, b) for a in rep for b in rep if a != b and route_km(net, rep[a], rep[b]) is None]
        print(f"zone-to-zone:    {len(rep) * (len(rep) - 1) - len(bad)}/{len(rep) * (len(rep) - 1)} "
              f"zone pairs routed" + (f"  FAILED: {bad[:10]}" if bad else ""))
        ok &= not bad
        lm = {k: rep[z] for k, z in LANDMARK_ZONES.items()}
        checks = [("Battery Park", "Inwood"), ("Inwood", "Battery Park")] + \
                 [(a, b) for z in ["Randalls Island", "Marble Hill", "Battery Park"]
                  for a, b in [("Midtown Center", z), (z, "Midtown Center")]]
        print("landmark routes:")
        for a, b in checks:
            km = route_km(net, lm[a], lm[b])
            print(f"  {a:>16} -> {b:<16} {'FAILED' if km is None else f'{km:5.1f} km'}")
            ok &= km is not None

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", default="manhattan", choices=["midtown", "manhattan"])
    ap.add_argument("--pairs", type=int, default=None, help="default: 50 midtown, 200 manhattan")
    a = ap.parse_args()
    raise SystemExit(main(a.net, a.pairs or (50 if a.net == "midtown" else 200)))
