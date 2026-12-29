"""T3.3: operational energy and CO2 for gasoline, hybrid, and electric vehicles.

Scope: operational emissions only. That is tank-to-wheel for gasoline and hybrid vehicles,
and power-plant-to-wheel for EVs (grid generation emissions, including grid losses and
charging losses). Vehicle and battery manufacturing are excluded (protocol assumption 5).

EV energy chain:
    battery kWh  (what SUMO's battery device reports, or miles x kWh/mile)
      / charging efficiency            -> kWh drawn at the charger (wall)
      / (1 - grid gross loss)          -> kWh generated at power plants
      x grid CO2 rate (kg/kWh generated) -> kg CO2

All factors come from config/experiment_config.yaml (energy section) unless passed explicitly.
"""
from __future__ import annotations

from src.config import load_config

LB_TO_KG = 0.45359237
KWH_PER_GALLON_GASOLINE = 33.7     # EPA energy content, for kWh-equivalent comparisons


def _energy_cfg() -> dict:
    return load_config()["energy"]


# --- gasoline / hybrid -------------------------------------------------------------

def gallons(miles, mpg):
    """Fuel used for `miles` at fuel economy `mpg`."""
    if mpg <= 0:
        raise ValueError("mpg must be positive")
    return miles / mpg


def ice_co2_kg(miles, mpg, kg_co2_per_gallon: float | None = None):
    """Tailpipe CO2 (kg) for a gasoline or hybrid vehicle driving `miles` at `mpg`."""
    if kg_co2_per_gallon is None:
        kg_co2_per_gallon = _energy_cfg()["kg_co2_per_gallon"]
    return gallons(miles, mpg) * kg_co2_per_gallon


def sumo_co2_mg_to_kg(co2_mg):
    """Convert a SUMO CO2 total to kg. SUMO's tripinfo emissions output (CO2_abs) is in mg."""
    return co2_mg / 1e6


# --- electric ------------------------------------------------------------------------

def ev_generated_kwh(battery_kwh, charging_efficiency: float | None = None,
                     grid_gross_loss: float | None = None):
    """Electricity that must be generated to put `battery_kwh` into the battery."""
    cfg = _energy_cfg()
    eff = cfg["ev_charging_efficiency"] if charging_efficiency is None else charging_efficiency
    loss = cfg["grid_gross_loss"] if grid_gross_loss is None else grid_gross_loss
    if not 0 < eff <= 1 or not 0 <= loss < 1:
        raise ValueError("charging_efficiency must be in (0, 1], grid_gross_loss in [0, 1)")
    return battery_kwh / eff / (1 - loss)


def ev_co2_kg(battery_kwh, grid_kg_co2_per_kwh: float | None = None,
              charging_efficiency: float | None = None, grid_gross_loss: float | None = None):
    """Grid CO2 (kg) for battery energy `battery_kwh` consumed by an EV."""
    ef = _energy_cfg()["grid_kg_co2_per_kwh"] if grid_kg_co2_per_kwh is None else grid_kg_co2_per_kwh
    return ev_generated_kwh(battery_kwh, charging_efficiency, grid_gross_loss) * ef


def ev_co2_kg_from_miles(miles, kwh_per_mile: float | None = None, **kwargs):
    """Grid CO2 (kg) for an EV driving `miles` at `kwh_per_mile` (battery-side)."""
    if kwh_per_mile is None:
        kwh_per_mile = _energy_cfg()["ev_kwh_per_mile_assumed"]
    return ev_co2_kg(miles * kwh_per_mile, **kwargs)


def lb_per_mwh_to_kg_per_kwh(lb_per_mwh: float) -> float:
    """Convert an eGRID emission rate (lb/MWh) to kg/kWh."""
    return lb_per_mwh * LB_TO_KG / 1000
