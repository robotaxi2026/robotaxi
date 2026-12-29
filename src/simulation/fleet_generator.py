"""T5.1: write the taxi fleet and the SUMO run configuration for one run.

Fleet: N vehicles of one vehicle type (EV or ICE), each with SUMO's taxi device.
Initial positions are drawn per zone in proportion to the zone's share of TRAIN-period
pickups (not the simulated day's own demand, to avoid peeking), then a street in the zone
weighted by length. Departures are spread over the first minute to ease insertion.

Battery: the EV battery device is given a very large capacity so SUMO never strands a
vehicle; state of charge is computed afterwards from energy used against the 60 kWh
battery in the config (charging is not simulated in the base case, protocol assumption 8).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.config import PROCESSED, load_config
from src.simulation.demand_generator import day_rng, zone_edges

# device.taxi.end: SUMO ends a taxi's service 8 h after it starts by default, and a cruising idle
# taxi is then removed from the simulation. Our service day is 24 h, so push the end far out.
TAXI_PARAMS = ('<param key="has.taxi.device" value="true"/>\n        '
               '<param key="device.taxi.end" value="1e7"/>')


def zone_weights() -> pd.Series:
    """Share of train-period pickups per zone (for initial fleet placement)."""
    cfg = load_config()
    grid = pd.read_parquet(PROCESSED / "zone_demand_30min.parquet")
    train = grid[grid["time_window"] <= pd.Timestamp(cfg["split"]["train_end"]) + pd.Timedelta(days=1)]
    w = train.groupby("zone")["pickups"].sum()
    return w / w.sum()


def place_fleet(n: int, day: str, seed: int) -> list[str]:
    rng = day_rng(seed, day, stream=3)
    w = zone_weights()
    zones = rng.choice(w.index.to_numpy(), size=n, p=w.to_numpy())
    ze = zone_edges()
    return [str(rng.choice(ze[z][0], p=ze[z][1])) for z in zones]


def vtype_xml(vehicle: str) -> str:
    vt = load_config()["vehicle_types"][vehicle]
    common = f'vClass="taxi" personCapacity="4" emissionClass="{vt["emissionClass"]}"'
    params = [TAXI_PARAMS]
    if vehicle == "ev":
        params += ['<param key="has.battery.device" value="true"/>',
                   '<param key="device.battery.capacity" value="1e9"/>',
                   '<param key="device.battery.chargeLevel" value="1e9"/>']
    body = "\n        ".join(params)
    return f'    <vType id="taxi_{vehicle}" {common}>\n        {body}\n    </vType>'


def write_fleet(n: int, vehicle: str, day: str, seed: int, begin_s: int, path: Path) -> list[str]:
    edges = place_fleet(n, day, seed)
    lines = ["<routes>", vtype_xml(vehicle)]
    for i, e in enumerate(edges):
        depart = begin_s + (i % 60)
        lines.append(f'    <vehicle id="taxi{i}" type="taxi_{vehicle}" depart="{depart}" '
                     f'departPos="random" departSpeed="0"><route edges="{e}"/></vehicle>')
    lines.append("</routes>")
    path.write_text("\n".join(lines) + "\n")
    return edges


def write_sumocfg(path: Path, net_rel: str, begin_s: int, end_s: int, idle: str,
                  emissions: bool, step_length: float, dispatch_period: int = 30) -> None:
    emis = '\n        <device.emissions.probability value="1"/>' if emissions else ""
    path.write_text(f"""<configuration>
    <input>
        <net-file value="{net_rel}"/>
        <route-files value="fleet.rou.xml,persons.rou.xml"/>
    </input>
    <time>
        <begin value="{begin_s}"/>
        <end value="{end_s}"/>
        <step-length value="{step_length}"/>
    </time>
    <processing>
        <time-to-teleport value="300"/>
    </processing>
    <taxi_device>
        <device.taxi.dispatch-algorithm value="traci"/>
        <device.taxi.idle-algorithm value="{idle}"/>
        <device.taxi.dispatch-period value="{dispatch_period}"/>
    </taxi_device>
    <emissions>{emis}
    </emissions>
    <output>
        <personinfo-output value="personinfo.xml"/>
        <tripinfo-output value="tripinfo.xml"/>
        <tripinfo-output.write-unfinished value="true"/>
    </output>
    <report>
        <log value="sumo.log"/>
        <no-step-log value="true"/>
        <duration-log.statistics value="true"/>
    </report>
</configuration>
""")
