"""T5.5: performance, energy, and emissions metrics for one simulation run.

Sources
  personinfo.xml   per passenger: waiting time; picked up if ride vehicle != NULL
  tripinfo.xml     per taxi: <taxi occupiedDistance occupiedTime>, <emissions CO2_abs> (ICE)
  ledger           per taxi odometer split by state (controller)
  tripinfo.xml     per taxi <battery totalEnergyConsumed totalEnergyRegenerated> (EV, Wh).
                   Net battery energy = consumed - regenerated (regenerative braking recovers
                   a large share in stop-and-go traffic).
  dropped          requests cancelled after max_wait without a taxi

All outputs are Simulated (protocol §5), except the hybrid figure, which is Estimated
(post-hoc from simulated miles at the configured mpg).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import load_config
from src.metrics import emissions as em

M_PER_MILE = 1609.344


def parse_personinfo(path: Path) -> pd.DataFrame:
    rows = []
    for p in ET.parse(path).getroot().iter("personinfo"):
        ride = p.find("ride")
        if ride is None:
            continue
        rows.append({"person": p.get("id"), "request_s": float(p.get("depart")),
                     "vehicle": ride.get("vehicle"), "wait_s": float(ride.get("waitingTime")),
                     "pickup_s": float(ride.get("depart")), "arrival_s": float(ride.get("arrival"))})
    return pd.DataFrame(rows)


def parse_tripinfo(path: Path) -> pd.DataFrame:
    rows = []
    for v in ET.parse(path).getroot().iter("tripinfo"):
        taxi = v.find("taxi")
        emis = v.find("emissions")
        bat = v.find("battery")
        rows.append({
            "bat_consumed_wh": float(bat.get("totalEnergyConsumed")) if bat is not None else np.nan,
            "bat_regen_wh": float(bat.get("totalEnergyRegenerated")) if bat is not None else np.nan,
            "taxi": v.get("id"),
            "customers": int(taxi.get("customers")) if taxi is not None else 0,
            "occupied_m": float(taxi.get("occupiedDistance")) if taxi is not None else 0.0,
            "occupied_s": float(taxi.get("occupiedTime")) if taxi is not None else 0.0,
            "co2_mg": float(emis.get("CO2_abs")) if emis is not None else np.nan,
            "fuel_mg": float(emis.get("fuel_abs")) if emis is not None else np.nan,
        })
    return pd.DataFrame(rows)


def teleports(log: Path) -> int:
    if not log.exists():
        return -1
    for line in log.read_text(errors="ignore").splitlines():
        if line.strip().startswith("Teleports:"):
            return int(line.split(":")[1].split()[0])
    return 0


def compute_metrics(spec, run_dir: Path, requests: pd.DataFrame, ledger: dict, dropped: list, sim_hours: float, n_dispatched: int, n_repositioned: int,
                    wall_s: float) -> dict:
    cfg = load_config()
    e = cfg["energy"]
    sc = cfg["scenarios"][spec.scenario]
    pi = parse_personinfo(run_dir / "personinfo.xml")
    ti = parse_tripinfo(run_dir / "tripinfo.xml")
    led = pd.DataFrame.from_dict(ledger, orient="index")

    n_req = len(requests)
    served = pi[(pi["vehicle"] != "NULL") & (pi["pickup_s"] >= 0)]
    n_served = len(served)
    n_dropped = len({d["person"] for d in dropped})
    waits = served["wait_s"] / 60

    km = led.sum() / 1000
    total_km = float(km.sum())
    occupied_km_tripinfo = float(ti["occupied_m"].sum() / 1000)
    empty_km = total_km - float(km["occupied"])
    miles = total_km * 1000 / M_PER_MILE

    m = {
        "run_id": spec.run_id, "day": spec.day, "scenario": spec.scenario, "fleet": spec.fleet,
        "frac": spec.frac, "seed": spec.seed, "dispatcher": spec.dispatcher,
        "forecast": spec.forecast, "forecast_scale": spec.forecast_scale,
        "reposition_interval_min": spec.reposition_interval_min,
        "vehicle": sc["vehicle"], "idle": sc["idle"], "dispatch": sc["dispatch"],
        "parking": "controller" if (sc["idle"] == "stop" and spec.dispatcher == "traci") else "sumo",
        "evidence": "Simulated",
        # service
        "n_requests": n_req, "n_served": n_served, "n_dropped": n_dropped,
        "n_unresolved": n_req - n_served - n_dropped,
        "service_rate": n_served / n_req if n_req else np.nan,
        "wait_mean_min": float(waits.mean()) if n_served else np.nan,
        "wait_p50_min": float(waits.quantile(0.5)) if n_served else np.nan,
        "wait_p90_min": float(waits.quantile(0.9)) if n_served else np.nan,
        "wait_max_min": float(waits.max()) if n_served else np.nan,
        # mileage (km)
        "km_total": total_km, "km_occupied": float(km["occupied"]),
        "km_occupied_tripinfo": occupied_km_tripinfo,
        "km_empty_pickup": float(km["empty_pickup"]), "km_reposition": float(km["reposition"]),
        "km_cruise": float(km["cruise"]), "km_idle_other": float(km["idle_other"]),
        "km_empty": empty_km, "empty_ratio": empty_km / total_km if total_km else np.nan,
        "miles_total": miles,
        # time
        "sim_hours": sim_hours,
        "utilization": float(ti["occupied_s"].sum() / (spec.fleet * sim_hours * 3600)),
        "n_dispatched": n_dispatched, "n_repositioned": n_repositioned,
        "teleports": teleports(run_dir / "sumo.log"),
        "wall_s": wall_s,
    }
    # dispatcher ETA accuracy: actual time from dispatch to pickup vs predicted ETA
    dl_path = run_dir / "dispatch_log.csv"
    if dl_path.exists() and dl_path.stat().st_size > 1:
        dl = pd.read_csv(dl_path).merge(served[["person", "pickup_s"]], on="person", how="inner")
        if len(dl):
            ratio = (dl["pickup_s"] - dl["t"]) / dl["eta_s"].clip(lower=1)
            m["eta_ratio_median"] = float(ratio.median())
            m["eta_ratio_p90"] = float(ratio.quantile(0.9))
    # energy and emissions (operational)
    if sc["vehicle"] == "ev":
        wh = (ti["bat_consumed_wh"] - ti["bat_regen_wh"]).to_numpy()
        kwh = float(np.nansum(wh) / 1000)
        soc_end = e["soc_init"] - wh / cfg["vehicle_types"]["ev"]["battery_wh"]
        m.update({"energy_kwh": kwh, "energy_kwh_consumed": float(ti["bat_consumed_wh"].sum() / 1000),
                  "energy_kwh_regenerated": float(ti["bat_regen_wh"].sum() / 1000),
                  "kwh_per_mile": kwh / miles if miles else np.nan,
                  "co2_kg": float(em.ev_co2_kg(kwh)),
                  "kwh_per_km": kwh / total_km if total_km else np.nan,
                  "n_taxis_below_soc_min": int((soc_end < e["soc_min"]).sum()),
                  "soc_end_min": float(np.nanmin(soc_end))})
    else:
        co2_kg = float(ti["co2_mg"].sum() / 1e6)
        m.update({"co2_kg": co2_kg, "fuel_kg": float(ti["fuel_mg"].sum() / 1e6),
                  "co2_kg_gasoline_25mpg_check": float(em.ice_co2_kg(miles, e["ice_gasoline_mpg"]))})
    m["co2_kg_hybrid_estimated"] = float(em.ice_co2_kg(miles, e["ice_hybrid_mpg"]))
    for k in ["co2_kg", "co2_kg_hybrid_estimated"]:
        m[k.replace("co2_kg", "co2_kg_per_trip")] = m[k] / n_served if n_served else np.nan
    if "energy_kwh" in m:
        m["kwh_per_trip"] = m["energy_kwh"] / n_served if n_served else np.nan
    return m
