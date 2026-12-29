"""Phase 3 acceptance checks: baseline outputs, SUMO networks, zone-to-edge mapping."""
import json

import pandas as pd
import pytest

from src.config import CHARTS, ROOT, TABLES
from src.data.clean_data import manhattan_zones
from src.config import load_config

NET_DIR = ROOT / "sumo_projects" / "manhattan" / "net"


# --- T3.1 / T3.2 baseline --------------------------------------------------------

@pytest.mark.skipif(not (TABLES / "observed_baseline.csv").exists(),
                    reason="run python -m src.analysis.baseline first")
class TestBaseline:
    def test_every_metric_is_observed(self):
        df = pd.read_csv(TABLES / "observed_baseline.csv")
        assert (df["evidence"] == "Observed").all()

    def test_lower_bound_is_estimated_and_ordered(self):
        df = pd.read_csv(TABLES / "emissions_lower_bound.csv").set_index("vehicle")
        assert df["evidence"].str.startswith("Estimated").all()
        g = df["co2_g_per_passenger_mile"]
        assert g["Gasoline taxi"] > g["Hybrid taxi"] > g["Electric taxi (NYC grid)"]

    def test_six_charts(self):
        assert len(list(CHARTS.glob("baseline_*.png"))) == 6


# --- T3.4 / T3.5 / T3.6 network ----------------------------------------------------

@pytest.mark.skipif(not (NET_DIR / "manhattan.net.xml").exists(),
                    reason="run python -m src.simulation.build_network first")
class TestNetwork:
    @pytest.fixture(scope="class")
    def net(self):
        import sumolib
        return sumolib.net.readNet(str(NET_DIR / "manhattan.net.xml"))

    def test_network_strongly_connected(self, net):
        from src.simulation.build_network import largest_scc_edges
        assert len(largest_scc_edges(net)) == len(net.getEdges())

    def test_every_zone_has_edges(self):
        mapping = json.loads((NET_DIR / "zone_edges.json").read_text())
        zones = manhattan_zones(load_config())
        assert {int(z) for z in mapping} == zones
        assert all(len(v["edges"]) >= 5 for v in mapping.values())
        assert all(len(v["edges"]) == len(v["lengths"]) for v in mapping.values())

    def test_zone_edges_are_valid_pickup_edges(self, net):
        mapping = json.loads((NET_DIR / "zone_edges.json").read_text())
        for v in mapping.values():
            for eid in v["edges"]:
                e = net.getEdge(eid)
                assert e.allows("passenger") and e.allows("pedestrian")
                assert e.getParam("bridge", "no") == "no" and e.getParam("tunnel", "no") == "no"

    def test_roosevelt_island_out_of_scope(self):
        mapping = json.loads((NET_DIR / "zone_edges.json").read_text())
        assert "202" not in mapping

    def test_no_pickups_on_bridges_or_bridge_ramps(self, net):
        # Regression: bridge decks were once mapped to zones they pass over (tag check is in
        # test_zone_edges_are_valid_pickup_edges); approach/exit ramps are excluded by name.
        from src.simulation.zone_edges import is_bridge_ramp
        mapping = json.loads((NET_DIR / "zone_edges.json").read_text())
        names = {net.getEdge(e).getName() for v in mapping.values() for e in v["edges"]}
        assert not any(is_bridge_ramp(n) for n in names)
        assert is_bridge_ramp("Queensboro Bridge Approach") and not is_bridge_ramp("Bridge Street")
