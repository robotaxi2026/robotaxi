"""T5.2: run one robotaxi simulation in SUMO, controlled over TraCI.

    spec = RunSpec(day="2025-03-19", scenario="S2", fleet=300)
    metrics = run_simulation(spec, port=8813)

Every `dispatch_period_s` (30 s) of simulated time the controller
  1. reads taxi positions/odometers (subscriptions) and taxi states (getTaxiFleet),
  2. books each taxi's distance since the last step into a mileage ledger by state:
       empty_pickup (driving to a passenger), occupied, reposition (sent by the predictive
       dispatcher), cruise (idle while circling, human-taxi scenarios), idle_other,
  3. applies the time-of-day speed calibration (vehicle speed factors, T5.4),
  4. cancels requests that have waited max_wait_min without a taxi being assigned,
  5. (predictive scenarios) repositions idle taxis at each forecast-window boundary,
  6. dispatches idle taxis to waiting requests (src/dispatch/reactive.py).
Parking (scenarios with idle = "stop"): SUMO's own "stop" idle mode re-parks an idle taxi on
its current street every step, so such a taxi can never be repositioned. SUMO therefore runs in
"randomCircling" mode and the CONTROLLER parks each newly idle taxi with its own long parking
stop (`park`), removes that stop before repositioning or dispatching it (`unpark`), and parks it
again when it reaches a repositioning target. The greedy cross-check keeps SUMO's native mode.
After the last request (plus a drain period) it reads energy, closes SUMO, and computes
metrics (src/metrics/performance.py). Run files go to sumo_projects/manhattan/runs/<run_id>/.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import sumolib
import traci
import traci.constants as tc

from src.config import ROOT, load_config
from src.data.travel_matrix import time_bucket
from src.dispatch.reactive import Request, Taxi, assign_reactive
from src.simulation.build_network import NET_DIR
from src.simulation.demand_generator import day_rng, sample_requests, write_persons, zone_edges
from src.simulation.fleet_generator import write_fleet, write_sumocfg
from src.simulation.sumo_server import start_sumo, stop_sumo_on_port, to_container_path

RUNS = ROOT / "sumo_projects" / "manhattan" / "runs"
EXPERIMENTS = ROOT / "results" / "experiments"
LEDGER_CATS = ["empty_pickup", "occupied", "reposition", "cruise", "idle_other"]


@dataclass
class RunSpec:
    day: str
    scenario: str                       # S0..S4 (config: scenarios)
    fleet: int
    frac: float | None = None           # default: simulation.demand_sample_frac
    seed: int | None = None             # default: config seed
    begin_h: float = 4.0                # service window start (hours after midnight of day)
    end_h: float = 28.0                 # last request time
    drain_s: int = 3600                 # keep simulating after the last request
    dispatcher: str = "traci"           # "traci" (our reactive/predictive) or "greedy" (SUMO built-in)
    forecast: str = "xgboost"           # xgboost | historical_average | perfect
    forecast_scale: float = 1.0         # Experiment A: multiply forecasts
    reposition_interval_min: int | None = None
    net: str = "manhattan"
    tag: str = ""
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        cfg = load_config()
        self.frac = cfg["simulation"]["demand_sample_frac"] if self.frac is None else self.frac
        self.seed = cfg["seed"] if self.seed is None else self.seed
        if self.reposition_interval_min is None:
            self.reposition_interval_min = cfg["simulation"]["reposition_interval_min"]

    @property
    def run_id(self) -> str:
        s = f"{self.day}_{self.scenario}_F{self.fleet}_f{self.frac:g}_s{self.seed}"
        if (self.begin_h, self.end_h) != (4.0, 28.0):
            s += f"_h{self.begin_h:g}-{self.end_h:g}"
        if self.dispatcher != "traci":
            s += f"_{self.dispatcher}"
        if self.forecast != "xgboost" or self.forecast_scale != 1.0:
            s += f"_fc-{self.forecast}x{self.forecast_scale:g}"
        if self.reposition_interval_min != load_config()["simulation"]["reposition_interval_min"]:
            s += f"_ri{self.reposition_interval_min}"
        return s + (f"_{self.tag}" if self.tag else "")


# --- static network data (cached per process) ---------------------------------------------

@lru_cache(maxsize=2)
def network_data(net_name: str = "manhattan"):
    net = sumolib.net.readNet(str(NET_DIR / f"{net_name}.net.xml"))
    xy = {}
    for e in net.getEdges():
        shape = e.getShape()
        xy[e.getID()] = shape[len(shape) // 2]
    ez_name = "edge_zone.json" if net_name == "manhattan" else f"edge_zone_{net_name}.json"
    edge_zone = {k: int(v) for k, v in json.loads((NET_DIR / ez_name).read_text()).items()}
    vmax = max(e.getSpeed() for e in net.getEdges() if e.allows("taxi"))
    # rightmost lane a taxi may use on each edge (lane 0 is often a sidewalk), and its length
    stop_lane = {}
    for e in net.getEdges():
        for lane in e.getLanes():
            if lane.allows("taxi"):
                stop_lane[e.getID()] = (lane.getIndex(), lane.getLength())
                break
    return xy, edge_zone, vmax, stop_lane


def speed_factor_for(ts: pd.Timestamp, cfg: dict) -> tuple[str, float, float]:
    """(bucket, vehicle speed factor, dispatcher ETA correction) at time ts."""
    b = str(time_bucket(pd.Series([ts]), cfg["forecast"]["holidays"]).iloc[0])
    return (b, float((cfg["sumo"].get("speed_calibration") or {}).get(b, 1.0)),
            float((cfg["sumo"].get("eta_correction") or {}).get(b, 1.0)))


# --- run --------------------------------------------------------------------------------------

def prepare_run(spec: RunSpec) -> tuple[Path, pd.DataFrame]:
    cfg = load_config()
    sc = cfg["scenarios"][spec.scenario]
    run_dir = RUNS / spec.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    begin_s, end_s = int(spec.begin_h * 3600), int(spec.end_h * 3600)
    req = sample_requests(spec.day, spec.frac, spec.seed)
    req = req[(req["request_s"] >= begin_s) & (req["request_s"] < end_s)].reset_index(drop=True)
    req.to_csv(run_dir / "requests.csv", index=False)
    write_persons(req, run_dir / "persons.rou.xml")
    write_fleet(spec.fleet, sc["vehicle"], spec.day, spec.seed, begin_s, run_dir / "fleet.rou.xml")
    net_rel = os.path.relpath(NET_DIR / f"{spec.net}.net.xml", run_dir)
    # idle = "stop" is implemented by the controller (see module docstring); SUMO itself circles,
    # except for the greedy cross-check, where SUMO's built-in dispatcher needs its native mode.
    sumo_idle = sc["idle"] if (sc["idle"] != "stop" or spec.dispatcher == "greedy") else "randomCircling"
    write_sumocfg(run_dir / "run.sumocfg", net_rel, begin_s, end_s + spec.drain_s, sumo_idle,
                  emissions=(sc["vehicle"] == "ice"), step_length=cfg["sumo"]["step_length_s"],
                  dispatch_period=cfg["sumo"]["dispatch_period_s"])
    if spec.dispatcher == "greedy":   # SUMO built-in dispatcher for the T5.3 cross-check
        p = run_dir / "run.sumocfg"
        p.write_text(p.read_text().replace('value="traci"', 'value="greedy"'))
    (run_dir / "spec.json").write_text(json.dumps(asdict(spec), indent=2))
    return run_dir, req


def wait_for_outputs(run_dir: Path, timeout_s: float = 300) -> None:
    """SUMO writes its XML outputs after the TraCI connection closes; wait until complete."""
    deadline = time.time() + timeout_s
    files = [run_dir / "personinfo.xml", run_dir / "tripinfo.xml"]
    while time.time() < deadline:
        if all(f.exists() and f.read_text(errors="ignore").rstrip().endswith(">") and
               f.read_text(errors="ignore").rstrip().splitlines()[-1].startswith("</") for f in files):
            return
        time.sleep(1)
    raise TimeoutError(f"SUMO outputs incomplete in {run_dir}")


MIN_PARK_EDGE_M = 10.0


def park(conn, tid: str, road: str, stop_lane: dict) -> bool:
    """Give an idle taxi a long parking stop near the end of its current street, on the rightmost
    lane taxis may use (lane 0 is often a sidewalk). If it is too close to the end to brake, or
    the street is very short, try the next streets on its route. Fails on junction lanes."""
    if road.startswith(":"):
        return False
    route, idx = conn.vehicle.getRoute(tid), conn.vehicle.getRouteIndex(tid)
    for e in [road] + list(route[idx + 1: idx + 3]):
        if e not in stop_lane or stop_lane[e][1] < MIN_PARK_EDGE_M:
            continue
        lane_idx, length = stop_lane[e]
        try:
            conn.vehicle.setStop(tid, e, pos=length - 1, laneIndex=lane_idx,
                                 duration=1e6, flags=1)              # flags=1: parking (off the lane)
            return True
        except traci.TraCIException:
            continue
    return False


def unpark(conn, tid: str) -> None:
    try:
        if conn.vehicle.getStops(tid):
            conn.vehicle.replaceStop(tid, 0, "")
    except traci.TraCIException:
        pass


def write_gui_settings(path: Path, g: dict) -> None:
    """sumo-gui view file. A scheme named like a built-in one (e.g. "real world") starts from that
    scheme; only the attributes given here are changed."""
    path.write_text(f"""<viewsettings>
    <scheme name="{g['scheme']}">
        <vehicles vehicle_exaggeration="{g['vehicle_exaggeration']}"/>
        <persons personName_show="{int(bool(g['show_person_id']))}"/>
    </scheme>
</viewsettings>
""")


def run_simulation(spec: RunSpec, port: int, verbose: bool = True, gui: bool = False,
                   gui_delay_ms: int | None = None) -> dict:
    """Run one simulation. gui=True opens sumo-gui (for watching only, never for results): the
    run gets a "gui" tag, so its run_id, run folder and result JSON never match a real run.
    View settings come from config sumo.gui (gui_delay_ms overrides delay_ms). The window stays
    open after the run (SUMO still writes its outputs when the controller disconnects); close it
    yourself."""
    from src.metrics.performance import compute_metrics          # avoid import cycle
    if gui and "gui" not in spec.tag.split("-"):
        spec = replace(spec, tag=f"{spec.tag}-gui" if spec.tag else "gui")
    cfg = load_config()
    sc = cfg["scenarios"][spec.scenario]
    t_wall = time.time()
    run_dir, req = prepare_run(spec)
    xy, edge_zone, vmax, stop_lane = network_data(spec.net)
    period = cfg["sumo"]["dispatch_period_s"]
    max_wait = cfg["simulation"]["max_wait_min"] * 60
    begin_s, end_s = int(spec.begin_h * 3600), int(spec.end_h * 3600)
    stop_s = end_s + spec.drain_s
    day0 = pd.Timestamp(spec.day)
    taxis = [f"taxi{i}" for i in range(spec.fleet)]
    vtype = f"taxi_{sc['vehicle']}"
    predictive = sc["dispatch"] == "predictive" and spec.dispatcher == "traci"
    repo = None
    if predictive:
        from src.simulation.reposition import Repositioner
        repo = Repositioner(spec, cfg, begin_s)

    ledger = {t: dict.fromkeys(LEDGER_CATS, 0.0) for t in taxis}
    prev_dist, prev_state = {}, {}
    repositioning: dict[str, str] = {}
    controller_parks = sc["idle"] == "stop" and spec.dispatcher == "traci"
    parked: set[str] = set()
    park_stats = {"attempts": 0, "failures": 0}
    n_invalid_distance = 0
    dropped, dispatch_log, n_dispatched, n_repositioned = [], [], 0, 0
    speed_log = []
    bucket, factor, eta_corr = None, 1.0, 1.0
    use_eta_corr = not spec.extra.get("no_eta_correction", False)
    subscribed = False
    rng = day_rng(spec.seed, spec.day, stream=4)

    gui_args = None
    if gui:     # --start: run without waiting for the Play button
        g = cfg["sumo"]["gui"]
        write_gui_settings(run_dir / "view.xml", g)
        gui_args = ["--start", "--gui-settings-file", to_container_path(run_dir / "view.xml"),
                    "--delay", str(g["delay_ms"] if gui_delay_ms is None else gui_delay_ms)]
    conn = start_sumo(run_dir / "run.sumocfg", port, gui=gui, extra_args=gui_args)
    try:
        t = begin_s
        while t < stop_s:
            t += period
            conn.simulationStep(float(t))

            if not subscribed and t >= begin_s + 60:
                for tid in taxis:
                    conn.vehicle.subscribe(tid, [tc.VAR_ROAD_ID, tc.VAR_POSITION, tc.VAR_DISTANCE])
                subscribed = True
            if not subscribed:
                continue
            subs = conn.vehicle.getAllSubscriptionResults()
            if len(subs) < len(taxis):
                gone = sorted(set(taxis) - set(subs), key=lambda x: int(x[4:]))
                raise RuntimeError(f"{len(gone)} taxis left the simulation by t={t} (e.g. {gone[:3]})")

            state = {}
            for flag, name in [(0, "idle"), (1, "pickup"), (2, "occupied"), (3, "occupied")]:
                for tid in conn.vehicle.getTaxiFleet(flag):
                    state[tid] = name

            # 2. mileage ledger (distance since last step, booked to the state at the last step)
            for tid, r in subs.items():
                d = r[tc.VAR_DISTANCE]
                if d < 0:      # SUMO's INVALID_DOUBLE (-2^30) while a vehicle is teleporting: skip,
                    n_invalid_distance += 1      # keep the last valid odometer value
                    continue
                if tid in prev_dist and d >= prev_dist[tid]:
                    delta = d - prev_dist[tid]
                    s = prev_state.get(tid)
                    if s == "pickup":
                        cat = "empty_pickup"
                    elif s == "occupied":
                        cat = "occupied"
                    elif tid in repositioning:
                        cat = "reposition"
                    elif sc["idle"] == "randomCircling":
                        cat = "cruise"
                    else:
                        cat = "idle_other"
                    ledger[tid][cat] += delta
                prev_dist[tid] = d
            prev_state = state

            # 3. speed calibration by time bucket
            b, f, ec = speed_factor_for(day0 + pd.Timedelta(seconds=t), cfg)
            if b != bucket:
                for tid in taxis:
                    conn.vehicle.setSpeedFactor(tid, f)
                bucket, factor, eta_corr = b, f, (ec if use_eta_corr else 1.0)
                speed_log.append((t, b, f))

            for tid, target in list(repositioning.items()):
                if state.get(tid) != "idle" or subs.get(tid, {}).get(tc.VAR_ROAD_ID) == target:
                    del repositioning[tid]
            if controller_parks:                          # park newly idle taxis
                parked &= {tid for tid, s in state.items() if s == "idle"}
                for tid, s in state.items():
                    if s == "idle" and tid not in parked and tid not in repositioning and tid in subs:
                        park_stats["attempts"] += 1
                        if park(conn, tid, subs[tid][tc.VAR_ROAD_ID], stop_lane):
                            parked.add(tid)
                        else:
                            park_stats["failures"] += 1

            # 4. cancel requests that waited too long without an assigned taxi
            pending, res_by_id = [], {}
            for res in conn.person.getTaxiReservations(3):          # new + retrieved (unassigned)
                res_by_id[res.id] = res
                waited = t - res.reservationTime
                if waited >= max_wait:
                    for pid in res.persons:
                        try:
                            conn.person.remove(pid)
                        except traci.TraCIException:
                            pass
                        dropped.append({"person": pid, "request_s": res.reservationTime, "cancel_s": t})
                elif res.fromEdge in xy:
                    pending.append(Request(res.id, res.fromEdge, *xy[res.fromEdge], waited))

            if spec.dispatcher != "traci":
                continue

            idle = [Taxi(tid, subs[tid][tc.VAR_ROAD_ID], *subs[tid][tc.VAR_POSITION])
                    for tid, s in state.items()
                    if s == "idle" and tid in subs and not subs[tid][tc.VAR_ROAD_ID].startswith(":")]

            # 5. predictive repositioning at forecast-window boundaries
            if repo is not None and repo.due(t):
                moves = repo.plan(t, idle, state, conn, edge_zone, repositioning)
                for tid, target_zone in moves:
                    edges, w = zone_edges()[target_zone]
                    target = str(rng.choice(edges, p=w))
                    try:
                        if tid in parked:
                            unpark(conn, tid)
                            parked.discard(tid)
                        conn.vehicle.changeTarget(tid, target)
                        repositioning[tid] = target
                        n_repositioned += 1
                    except traci.TraCIException:
                        pass

            # 6. reactive dispatch
            def eta_fn(taxi: Taxi, r: Request):
                route = conn.simulation.findRoute(taxi.edge, r.from_edge, vType=vtype)
                return route.travelTime / factor * eta_corr if route.edges else None

            def eta_lb(taxi: Taxi, r: Request):     # straight line at top network speed
                return np.hypot(taxi.x - r.x, taxi.y - r.y) / (vmax * factor) * eta_corr

            for tid, res_id, eta in assign_reactive(pending, idle, eta_fn, max_wait, eta_lower_bound=eta_lb):
                try:
                    if tid in parked:
                        unpark(conn, tid)
                        parked.discard(tid)
                    conn.vehicle.dispatchTaxi(tid, [res_id, res_id])
                    repositioning.pop(tid, None)
                    n_dispatched += 1
                    persons = res_by_id[res_id].persons if res_id in res_by_id else ()
                    dispatch_log.append({"t": t, "taxi": tid, "person": persons[0] if persons else "",
                                         "eta_s": eta, "eta_corr": eta_corr, "bucket": bucket})
                except traci.TraCIException:
                    pass

            if t >= end_s and conn.person.getIDCount() == 0:
                break

            if verbose and t % 3600 < period:
                print(f"  {spec.run_id}: {t / 3600:5.1f} h  persons {conn.person.getIDCount():4d}  "
                      f"dispatched {n_dispatched}  dropped {len(dropped)}  ({time.time() - t_wall:.0f} s)",
                      flush=True)

        t_end = t
    finally:
        try:
            conn.close()
        except Exception:
            stop_sumo_on_port(port)

    wait_for_outputs(run_dir)
    pd.DataFrame(dropped).to_csv(run_dir / "dropped.csv", index=False)
    pd.DataFrame([{"taxi": k, **v} for k, v in ledger.items()]).to_csv(run_dir / "ledger.csv", index=False)
    pd.DataFrame(dispatch_log).to_csv(run_dir / "dispatch_log.csv", index=False)
    pd.DataFrame(speed_log, columns=["t", "bucket", "factor"]).to_csv(run_dir / "speed_log.csv", index=False)
    if repo is not None:
        pd.DataFrame(repo.log).to_csv(run_dir / "reposition_log.csv", index=False)

    metrics = compute_metrics(spec, run_dir, req, ledger, dropped,
                              sim_hours=(t_end - begin_s) / 3600, n_dispatched=n_dispatched,
                              n_repositioned=n_repositioned, wall_s=time.time() - t_wall)
    metrics["km_odometer"] = sum(prev_dist.values()) / 1000     # check: ~= km_total (T5.2)
    metrics["park_attempts"], metrics["park_failures"] = park_stats["attempts"], park_stats["failures"]
    metrics["n_invalid_distance_readings"] = n_invalid_distance
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    (EXPERIMENTS / f"{spec.run_id}.json").write_text(json.dumps(metrics, indent=2, default=float))
    if verbose:
        print(f"  {spec.run_id}: done in {metrics['wall_s']:.0f} s · service {metrics['service_rate']:.3f} · "
              f"wait {metrics['wait_mean_min']:.2f} min")
    return metrics


if __name__ == "__main__":
    import argparse
    _cfg = load_config()
    ap = argparse.ArgumentParser(description="Run one simulation, optionally in sumo-gui to watch it.")
    ap.add_argument("--day", default=_cfg["split"]["pilot_day"], help="a test day (default: pilot day)")
    ap.add_argument("--scenario", default="S2")
    ap.add_argument("--fleet", type=int, default=350)
    ap.add_argument("--begin-h", type=float, default=7.0, help="hours after midnight of --day")
    ap.add_argument("--end-h", type=float, default=8.0, help="last request time")
    ap.add_argument("--drain-s", type=int, default=900, help="keep simulating after the last request")
    ap.add_argument("--port", type=int, default=_cfg["sumo"]["base_port"])
    ap.add_argument("--gui", action="store_true", help="open sumo-gui (watching only, not for results)")
    ap.add_argument("--delay", type=int, default=None, help="sumo-gui pause per 1-s step, in ms "
                    "(default: config sumo.gui.delay_ms)")
    a = ap.parse_args()
    run_simulation(RunSpec(day=a.day, scenario=a.scenario, fleet=a.fleet, begin_h=a.begin_h,
                           end_h=a.end_h, drain_s=a.drain_s), a.port, gui=a.gui, gui_delay_ms=a.delay)
