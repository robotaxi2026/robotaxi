"""T3.4 / T3.5: build the SUMO road networks (Midtown pilot and full Manhattan).

Steps
  1. Download drivable roads from OpenStreetMap (Overpass API): all roads inside the
     Manhattan borough boundary (relation 8398124), with turn-restriction relations so
     netconvert can apply them. Roosevelt Island (zone 202) is outside the study scope;
     its streets are reachable by car only from Queens, so step 3 drops them automatically.
  2. netconvert (in the SUMO container) with the options from the plan.
  3. Keep only the largest strongly connected component for passenger cars, so every
     remaining edge can be both reached and left. This removes one-way traps and bridge
     stubs cut off at the download boundary.

Usage:  python -m src.simulation.build_network [--force] [--only midtown|manhattan]
"""
from __future__ import annotations

import argparse
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import sumolib

from src.config import ROOT, load_config
from src.simulation.sumo_server import to_container_path

NET_DIR = ROOT / "sumo_projects" / "manhattan" / "net"
OSM_DIR = ROOT / "sumo_projects" / "manhattan" / "osm"
OSM_FILE = OSM_DIR / "manhattan.osm.xml"

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
MANHATTAN_AREA_ID = 3600000000 + 8398124          # Overpass area id for relation 8398124
MIDTOWN_BBOX = (-74.012, 40.733, -73.958, 40.768)            # W, S, E, N (about 14th-59th St)

ROAD_TYPES = ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
              "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
              "residential", "living_street"]

NETCONVERT_OPTS = [
    "--geometry.remove", "--ramps.guess", "--junctions.join",
    "--tls.guess-signals", "--tls.join", "--keep-edges.by-vclass", "passenger",
    "--remove-edges.isolated", "--keep-edges.components", "1", "--sidewalks.guess",
    "--roundabouts.guess", "--output.street-names", "--no-warnings",
    # keep OSM bridge/tunnel tags as edge params so zone_edges can exclude them
    "--osm.all-attributes", "--osm.extra-attributes", "bridge,tunnel",
]


def overpass_query() -> str:
    types = "|".join(ROAD_TYPES)
    return f"""[out:xml][timeout:600];
area({MANHATTAN_AREA_ID})->.man;
(
  way["highway"~"^({types})$"](area.man);
)->.roads;
(.roads; .roads >;)->.withnodes;
rel(bw.roads)["type"="restriction"]->.restr;
(.withnodes; .restr;);
out body;"""


def download_osm(force: bool = False) -> None:
    if OSM_FILE.exists() and not force:
        print(f"skip   {OSM_FILE.name} (exists)")
        return
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    data = urllib.parse.urlencode({"data": overpass_query()}).encode()
    req = urllib.request.Request(OVERPASS_URL, data=data,
                                 headers={"User-Agent": "robotaxi-research-pipeline/1.0"})
    print("fetch  OSM roads from Overpass (may take a few minutes)")
    tmp = OSM_FILE.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=900) as resp, open(tmp, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    tmp.replace(OSM_FILE)
    print(f"saved  {OSM_FILE} ({OSM_FILE.stat().st_size / 1e6:.1f} MB)")


def container(cmd: list[str]) -> None:
    service = load_config()["sumo"]["compose_service"]
    subprocess.run(["docker", "compose", "exec", "-T", service, *cmd], check=True, cwd=ROOT)


def largest_scc_edges(net) -> set[str]:
    """Edge ids in the largest strongly connected component for passenger cars."""
    edges = [e for e in net.getEdges() if e.allows("passenger")]
    succ = {e.getID(): [o.getID() for o in e.getAllowedOutgoing("passenger")] for e in edges}
    pred: dict[str, list[str]] = {k: [] for k in succ}
    for k, outs in succ.items():
        for o in outs:
            if o in pred:
                pred[o].append(k)

    # Iterative Kosaraju.
    order, seen = [], set()
    for start in succ:
        if start in seen:
            continue
        stack = [(start, iter(succ[start]))]
        seen.add(start)
        while stack:
            node, it = stack[-1]
            nxt = next((o for o in it if o in succ and o not in seen), None)
            if nxt is None:
                order.append(node)
                stack.pop()
            else:
                seen.add(nxt)
                stack.append((nxt, iter(succ[nxt])))
    comp, best = {}, set()
    for root in reversed(order):
        if root in comp:
            continue
        members, stack = {root}, [root]
        comp[root] = root
        while stack:
            for p in pred[stack.pop()]:
                if p not in comp:
                    comp[p] = root
                    members.add(p)
                    stack.append(p)
        if len(members) > len(best):
            best = members
    return best


def build(name: str, extra_opts: list[str], force: bool = False) -> Path:
    out = NET_DIR / f"{name}.net.xml"
    if out.exists() and not force:
        print(f"skip   {out.name} (exists)")
        return out
    NET_DIR.mkdir(parents=True, exist_ok=True)
    raw = NET_DIR / f"{name}.raw.net.xml"
    print(f"netconvert {name} ...")
    container(["netconvert", "--osm-files", to_container_path(OSM_FILE), *NETCONVERT_OPTS,
               *extra_opts, "-o", to_container_path(raw)])

    net = sumolib.net.readNet(str(raw))
    keep = largest_scc_edges(net)
    drop = [e.getID() for e in net.getEdges() if e.getID() not in keep]
    print(f"  {len(net.getEdges())} edges; largest strongly connected component: {len(keep)}; "
          f"removing {len(drop)}")
    drop_file = NET_DIR / f"{name}.drop_edges.txt"
    drop_file.write_text("\n".join(drop))
    container(["netconvert", "-s", to_container_path(raw),
               "--remove-edges.input-file", to_container_path(drop_file),
               "--remove-edges.isolated", "--no-warnings", "-o", to_container_path(out)])
    raw.unlink()

    final = sumolib.net.readNet(str(out))
    n_edges = len(final.getEdges())
    still = len(largest_scc_edges(final))
    print(f"saved  {out.name}: {n_edges} edges, {len(final.getNodes())} nodes, "
          f"strongly connected: {still}/{n_edges}")
    return out


def main(force: bool = False, only: str | None = None) -> None:
    download_osm()
    if only in (None, "midtown"):
        w, s, e, n = MIDTOWN_BBOX
        build("midtown", ["--keep-edges.in-geo-boundary", f"{w},{s},{e},{n}"], force)
    if only in (None, "manhattan"):
        build("manhattan", [], force)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild networks (OSM is not re-downloaded)")
    ap.add_argument("--only", choices=["midtown", "manhattan"])
    args = ap.parse_args()
    main(args.force, args.only)
