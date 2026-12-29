"""Phase 5 acceptance checks for scenario generation (T5.1) and run bookkeeping."""
import json

import pandas as pd
import pytest

from src.config import PROCESSED, ROOT, load_config

NET_DIR = ROOT / "sumo_projects" / "manhattan" / "net"
pytestmark = pytest.mark.skipif(not (NET_DIR / "manhattan.net.xml").exists(),
                                reason="run python -m src.simulation.build_network first")
DAY = "2025-03-19"


@pytest.fixture(scope="module")
def net_edges():
    import sumolib
    return {e.getID() for e in sumolib.net.readNet(str(NET_DIR / "manhattan.net.xml")).getEdges()}


@pytest.fixture(scope="module")
def requests():
    from src.simulation.demand_generator import sample_requests
    return sample_requests(DAY, 0.10, 42)


def test_person_count_matches_sample(requests):
    start = pd.Timestamp(DAY) + pd.Timedelta(hours=4)
    trips = pd.read_parquet(PROCESSED / "trips_clean.parquet", columns=["pickup_time"],
                            filters=[("pickup_time", ">=", start), ("pickup_time", "<", start + pd.Timedelta(days=1))])
    assert len(requests) == round(0.10 * len(trips))
    assert requests["request_s"].between(4 * 3600, 28 * 3600 - 1).all()
    assert requests["request_s"].is_monotonic_increasing


def test_every_edge_exists_and_matches_zone(requests, net_edges):
    ze = json.loads((NET_DIR / "zone_edges.json").read_text())
    assert set(requests["pu_edge"]) | set(requests["do_edge"]) <= net_edges
    for r in requests.sample(200, random_state=0).itertuples():
        assert r.pu_edge in ze[str(r.pu_zone)]["edges"] and r.do_edge in ze[str(r.do_zone)]["edges"]
    assert (requests["pu_edge"] != requests["do_edge"]).mean() > 0.99


def test_same_seed_same_requests_and_days_differ(requests):
    from src.simulation.demand_generator import sample_requests
    pd.testing.assert_frame_equal(requests, sample_requests(DAY, 0.10, 42))
    other = sample_requests("2025-03-20", 0.10, 42)
    assert not requests["pu_edge"].head(50).equals(other["pu_edge"].head(50))


def test_fleet_placement_valid(net_edges):
    from src.simulation.fleet_generator import place_fleet
    edges = place_fleet(300, DAY, 42)
    assert len(edges) == 300 and set(edges) <= net_edges
    assert edges == place_fleet(300, DAY, 42)


def test_edge_zone_covers_all_taxi_edges(net_edges):
    import sumolib
    net = sumolib.net.readNet(str(NET_DIR / "manhattan.net.xml"))
    ez = json.loads((NET_DIR / "edge_zone.json").read_text())
    taxi_edges = {e.getID() for e in net.getEdges() if e.allows("taxi")}
    assert taxi_edges <= set(ez)
    assert set(ez.values()) <= set(int(z) for z in json.loads((NET_DIR / "zone_edges.json").read_text()))


def test_config_calibration_present():
    cfg = load_config()["sumo"]
    from src.data.travel_matrix import BUCKETS
    assert set(cfg["speed_calibration"]) == set(BUCKETS)
    assert set(cfg["eta_correction"]) == set(BUCKETS)
