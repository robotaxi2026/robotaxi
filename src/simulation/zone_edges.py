"""T3.6: map each taxi zone to the SUMO edges where passengers can be picked up / dropped off.

An edge qualifies for a zone if
  - its midpoint lies inside the zone polygon,
  - it allows both passenger cars and pedestrians (so a person can wait there and a taxi stop),
  - it is at least MIN_LENGTH_M long (room for a taxi to stop), and
  - it is not a motorway/trunk road (no pickups on highways like the FDR Drive), and
  - it is not a bridge or tunnel (a bridge deck's midpoint can fall inside a zone it merely
    passes over, e.g. the Queensboro Bridge over Roosevelt Island, but no one can be picked
    up there), and
  - it is not a bridge approach or exit ramp (street name contains "Bridge", except
    ordinary streets such as "Bridge Street"); OSM tags these bridge=no because they are on land.
The network already contains only edges in one strongly connected component, so every
listed edge can be reached from and can reach every other.

Output: sumo_projects/manhattan/net/zone_edges.json
  {"<zone id>": {"edges": [...], "lengths": [...]}, ...}
Lengths are stored for length-weighted sampling of pickup and drop-off points.

Usage:  python -m src.simulation.zone_edges [--net manhattan] [--force]
"""
from __future__ import annotations

import argparse
import json

import geopandas as gpd
import sumolib
from shapely.geometry import Point

from src.data.zones import load_zones
from src.simulation.build_network import NET_DIR

MIN_LENGTH_M = 20.0
MIN_EDGES_PER_ZONE = 5
EXCLUDED_TYPES = ("highway.motorway", "highway.motorway_link", "highway.trunk", "highway.trunk_link")


def is_bridge_ramp(name: str) -> bool:
    """Approach/exit roads named after a bridge, e.g. 'Queensboro Bridge Approach'."""
    return "Bridge" in name and "Bridge Street" not in name


def edge_midpoint_lonlat(net, edge):
    shape = edge.getShape()
    # point halfway along the polyline
    total = edge.getLength()
    acc, target = 0.0, total / 2
    for (x1, y1), (x2, y2) in zip(shape, shape[1:]):
        seg = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if acc + seg >= target and seg > 0:
            f = (target - acc) / seg
            return net.convertXY2LonLat(x1 + f * (x2 - x1), y1 + f * (y2 - y1))
        acc += seg
    return net.convertXY2LonLat(*shape[len(shape) // 2])


def build_edge_zone(net_name: str = "manhattan") -> dict[str, int]:
    """Zone of EVERY passenger edge (where a taxi can be), by edge midpoint.

    Edges outside all zone polygons (bridges over the river, highways along the shore) get
    the nearest zone, measured in a metric CRS.
    """
    net = sumolib.net.readNet(str(NET_DIR / f"{net_name}.net.xml"))
    zones = load_zones().reset_index()[["LocationID", "geometry"]]
    rows = [{"edge": e.getID(), "geometry": Point(*edge_midpoint_lonlat(net, e))}
            for e in net.getEdges() if e.allows("passenger")]
    pts = gpd.GeoDataFrame(rows, crs="EPSG:4326").to_crs(epsg=2263)
    joined = gpd.sjoin_nearest(pts, zones.to_crs(epsg=2263), how="left")
    joined = joined[~joined.index.duplicated(keep="first")]      # ties on shared borders
    return dict(zip(joined["edge"], joined["LocationID"].astype(int)))


def build_zone_edges(net_name: str = "manhattan") -> dict[int, dict]:
    net = sumolib.net.readNet(str(NET_DIR / f"{net_name}.net.xml"))
    zones = load_zones()
    rows = []
    for e in net.getEdges():
        if not (e.allows("passenger") and e.allows("pedestrian")):
            continue
        if e.getLength() < MIN_LENGTH_M or e.getType() in EXCLUDED_TYPES:
            continue
        if e.getParam("bridge", "no") != "no" or e.getParam("tunnel", "no") != "no":
            continue
        if is_bridge_ramp(e.getName()):
            continue
        lon, lat = edge_midpoint_lonlat(net, e)
        rows.append({"edge": e.getID(), "length": round(e.getLength(), 1), "geometry": Point(lon, lat)})
    pts = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    joined = gpd.sjoin(pts, zones.reset_index()[["LocationID", "geometry"]],
                       predicate="within", how="inner")
    out = {}
    for zone_id in sorted(zones.index):
        sub = joined[joined["LocationID"] == zone_id].sort_values("edge")
        out[int(zone_id)] = {"edges": sub["edge"].tolist(), "lengths": sub["length"].tolist()}
    return out


def plot_zone_edges(mapping: dict, net_name: str = "manhattan"):
    """Map of pickup edges coloured by zone (visual check for T3.6)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    from src.config import CHARTS

    net = sumolib.net.readNet(str(NET_DIR / f"{net_name}.net.xml"))
    zones = load_zones()
    # The 8 validated categorical slots, repeated only to separate neighbouring zones;
    # colour carries no zone identity, the black boundaries do.
    pal = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
    lonlat = lambda e: [net.convertXY2LonLat(*p) for p in e.getShape()]
    fig, ax = plt.subplots(figsize=(6, 10.5))
    ax.add_collection(LineCollection([lonlat(e) for e in net.getEdges()], colors="#cfcfcf", linewidths=0.4))
    for i, z in enumerate(sorted(mapping)):
        segs = [lonlat(net.getEdge(eid)) for eid in mapping[z]["edges"]]
        ax.add_collection(LineCollection(segs, colors=pal[i % 8], linewidths=1.0))
    zones.boundary.plot(ax=ax, color="#191919", linewidth=0.5)
    ax.set_xlim(-74.03, -73.90)
    ax.set_ylim(40.695, 40.885)
    ax.set_aspect(1 / 0.758)
    ax.set_axis_off()
    fig.text(0.02, 0.985, "Pickup and drop-off streets for each taxi zone", fontsize=11,
             fontweight="bold", color="#191919", va="top")
    fig.text(0.02, 0.962, f"{len(mapping)} zones · grey: highways, bridges, tunnels, and bridge ramps "
             "(no pickups)", fontsize=8.5, color="#666666", va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = CHARTS / "network_zone_edges.png"
    fig.savefig(out, dpi=130, facecolor="white")
    plt.close(fig)
    print(f"saved  {out.name}")


def main(net_name: str = "manhattan", force: bool = False) -> int:
    path = NET_DIR / ("zone_edges.json" if net_name == "manhattan" else f"zone_edges_{net_name}.json")
    if path.exists() and not force:
        print(f"skip   {path.name} (exists)")
        mapping = {int(k): v for k, v in json.loads(path.read_text()).items()}
    else:
        mapping = build_zone_edges(net_name)
        path.write_text(json.dumps({str(k): v for k, v in mapping.items()}))
        print(f"saved  {path.name}")
        edge_zone = build_edge_zone(net_name)
        ez_path = path.with_name(path.name.replace("zone_edges", "edge_zone"))
        ez_path.write_text(json.dumps(edge_zone))
        print(f"saved  {ez_path.name} ({len(edge_zone)} edges)")
        if net_name == "manhattan":
            plot_zone_edges(mapping, net_name)

    counts = {z: len(v["edges"]) for z, v in mapping.items()}
    weak = {z: n for z, n in counts.items() if n < MIN_EDGES_PER_ZONE}
    print(f"zones: {len(counts)}  edges per zone: min {min(counts.values())}, "
          f"median {sorted(counts.values())[len(counts) // 2]}, max {max(counts.values())}")
    if weak:
        print(f"zones with < {MIN_EDGES_PER_ZONE} edges: {weak}")
    return 0 if not weak else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", default="manhattan", choices=["midtown", "manhattan"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    raise SystemExit(main(a.net, a.force))
