"""T3.3 acceptance: emissions functions."""
import pytest

from src.config import load_config
from src.metrics import emissions as em


def test_plan_acceptance_case():
    # 25 miles at 25 mpg = 1 gallon = 8.887 kg CO2 (EPA)
    assert em.ice_co2_kg(25, 25) == pytest.approx(8.887)


def test_hybrid_lower_than_gasoline():
    cfg = load_config()["energy"]
    assert em.ice_co2_kg(100, cfg["ice_hybrid_mpg"]) < em.ice_co2_kg(100, cfg["ice_gasoline_mpg"])


def test_egrid_conversion_matches_config():
    # eGRID2023 NYCW total output CO2 rate 864.469 lb/MWh
    assert em.lb_per_mwh_to_kg_per_kwh(864.469) == pytest.approx(
        load_config()["energy"]["grid_kg_co2_per_kwh"], abs=1e-5)


def test_ev_without_losses_is_energy_times_factor():
    assert em.ev_co2_kg(100, grid_kg_co2_per_kwh=0.4, charging_efficiency=1.0,
                        grid_gross_loss=0.0) == pytest.approx(40.0)


def test_ev_losses_increase_emissions():
    base = em.ev_co2_kg(10, charging_efficiency=1.0, grid_gross_loss=0.0)
    assert em.ev_co2_kg(10) > base
    # 10 kWh / 0.9 / (1 - 0.042) generated
    assert em.ev_generated_kwh(10, 0.9, 0.042) == pytest.approx(10 / 0.9 / 0.958)


def test_ev_from_miles():
    assert em.ev_co2_kg_from_miles(100, kwh_per_mile=0.3) == pytest.approx(em.ev_co2_kg(30))


def test_sumo_units():
    assert em.sumo_co2_mg_to_kg(2_500_000) == pytest.approx(2.5)


@pytest.mark.parametrize("bad", [0, -1])
def test_invalid_mpg(bad):
    with pytest.raises(ValueError):
        em.gallons(10, bad)


def test_invalid_efficiency():
    with pytest.raises(ValueError):
        em.ev_generated_kwh(10, charging_efficiency=0)
