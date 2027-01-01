"""Run with: pytest"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import energy_model as em

HOUSE = em.House("Bestand (Modernized)", 120, 40, 3, True, True)


def run(battery=5, house=HOUSE, **kw):
    w = em.example_weather()
    return em.optimise(w, em.load_profile(house, w).sum(axis=1), house.pv_kwp, battery, **kw)


def test_energy_balance_every_hour():
    r, _ = run()
    supply = r["PV"] + r["Grid import"] + r["Battery discharge"]
    use = r["Demand"] + r["Grid export"] + r["Battery charge"]
    assert np.allclose(supply, use, atol=1e-5)


def test_battery_never_makes_the_day_more_expensive():
    costs = [run(b)[1]["cost_eur"] for b in (0, 5, 10)]
    assert costs[0] >= costs[1] - 1e-6 >= costs[2] - 2e-6


def test_home_without_pv_saves_nothing():
    house = em.House("KfW 40 (High Efficiency)", 120, 0, 2, False, True)
    k = run(5, house)[1]
    assert k["savings_eur"] == pytest.approx(0, abs=1e-3)
    assert k["self_sufficiency"] == pytest.approx(0, abs=1e-3)


def test_cop_rises_with_temperature():
    cop = em.heat_pump_cop([-10, 0, 10, 20])
    assert (np.diff(cop) > 0).all() and 1.5 < cop[0] < cop[-1] < 5.5


def test_heating_follows_the_weather():
    w = em.example_weather()["temperature_c"]
    assert em.heat_demand(HOUSE, w - 15).sum() > em.heat_demand(HOUSE, w).sum() > 0
    assert em.heat_demand(HOUSE, w + 10).sum() == 0


def test_weather_files_differ_by_place_and_day():
    a = em.cutout_path(48.77, 11.43, "2023-05-01")
    assert a != em.cutout_path(52.52, 13.40, "2023-05-01") != em.cutout_path(52.52, 13.40, "2023-05-02")
