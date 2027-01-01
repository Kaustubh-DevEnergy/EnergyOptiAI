"""
Model behind EnergyOptiAI: weather, demand and least-cost dispatch for one day.

Everything here runs without Streamlit, so it can be tested and reused.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Annual space-heating demand per living area [kWh_th/m2]
BUILDING_STANDARDS = {
    "Altbau (Unrenovated)": 200,
    "Bestand (Modernized)": 100,
    "KfW 55 (New Build)": 55,
    "KfW 40 (High Efficiency)": 40,
}

# --- Assumptions (change them here) ---
PANEL_AREA_M2 = 1.7          # area of one PV module
PANEL_KWP = 0.4              # rated power of one PV module
INDOOR_TEMP_C = 20.0         # indoor temperature for heating
HEATING_LIMIT_C = 15.0       # no heating when the daily mean is above this
HEATING_DEGREE_DAYS = 3500   # typical German value [K d per year] for the two limits above
BATTERY_HOURS = 2            # a 10 kWh battery can charge or discharge at 5 kW
BATTERY_EFFICIENCY = 0.95    # one way, so about 90 % round trip
GRID_CO2_KG_PER_KWH = 0.38   # approximate German grid mix

# Illustrative air-to-water heat pump points: outdoor temperature [C] -> COP
COP_POINTS = {-15: 1.8, -5: 2.4, 2: 3.1, 10: 4.0, 20: 5.2}


@dataclass
class House:
    standard: str
    living_area_m2: float
    roof_area_m2: float
    residents: int
    has_ev: bool
    cooks_at_home: bool

    @property
    def annual_heat_kwh(self) -> float:
        return BUILDING_STANDARDS[self.standard] * self.living_area_m2

    @property
    def annual_base_load_kwh(self) -> float:
        return 1200 + 500 * self.residents

    @property
    def pv_kwp(self) -> float:
        return int(self.roof_area_m2 / PANEL_AREA_M2) * PANEL_KWP


# ---------------------------------------------------------------------------
# Weather
# ---------------------------------------------------------------------------

def cutout_path(lat: float, lon: float, day, folder="weather") -> Path:
    """One weather file per location and day, so results never mix."""
    return Path(folder) / f"era5_{lat:.2f}_{lon:.2f}_{pd.Timestamp(day):%Y-%m-%d}.nc"


def open_cutout(lat: float, lon: float, day, folder="weather"):
    """Download ERA5 data with atlite, or reuse the file for this place and day."""
    import atlite

    path = cutout_path(lat, lon, day, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    day = pd.Timestamp(day)
    # One day either side, because ERA5 is in UTC and the result is in local time
    cutout = atlite.Cutout(
        path=path, module="era5",
        x=slice(lon - 0.25, lon + 0.25), y=slice(lat - 0.25, lat + 0.25),
        time=slice(f"{day - pd.Timedelta(days=1):%Y-%m-%d}", f"{day + pd.Timedelta(days=1):%Y-%m-%d}"),
    )
    cutout.prepare(features=["influx", "temperature"])
    return cutout


def weather_from_cutout(cutout, lat: float, lon: float, day, timezone="Europe/Berlin",
                        slope=30.0, azimuth=180.0) -> pd.DataFrame:
    """Hourly PV output per kWp and outdoor temperature [C] for one local day."""
    here = dict(x=lon, y=lat, method="nearest")
    # aggregate_time=None keeps the hourly values; the default sums them up
    pv = cutout.pv(panel="CSi", orientation={"slope": slope, "azimuth": azimuth}, aggregate_time=None)
    # atlite already returns degrees Celsius
    temperature = cutout.temperature(aggregate_time=None)

    weather = pd.DataFrame({
        "pv_per_kwp": pv.sel(**here).to_pandas(),
        "temperature_c": temperature.sel(**here).to_pandas(),
    })
    weather.index = weather.index.tz_localize("UTC").tz_convert(timezone).tz_localize(None)
    weather = weather[~weather.index.duplicated()]
    hours = pd.date_range(pd.Timestamp(day).normalize(), periods=24, freq="h")
    weather = weather.reindex(hours).interpolate(limit_direction="both")
    if weather.isna().any().any():
        raise ValueError("The weather file does not cover the chosen day.")
    weather["pv_per_kwp"] = weather["pv_per_kwp"].clip(0, 1)
    return weather


def example_weather(day="2023-05-01") -> pd.DataFrame:
    """Made-up mild spring day. Lets people try the app without an ERA5 account."""
    index = pd.date_range(pd.Timestamp(day).normalize(), periods=24, freq="h")
    hour = index.hour.to_numpy()
    sun = np.clip(np.sin(np.pi * (hour - 6) / 14), 0, None)
    return pd.DataFrame({
        "pv_per_kwp": 0.65 * sun ** 1.3,
        "temperature_c": 11 + 5 * np.sin(2 * np.pi * (hour - 9) / 24),
    }, index=index)


# ---------------------------------------------------------------------------
# Demand
# ---------------------------------------------------------------------------

def heat_pump_cop(temperature_c) -> np.ndarray:
    """Linear regression of COP on outdoor temperature, kept within the data range."""
    from sklearn.linear_model import LinearRegression

    x = np.array(list(COP_POINTS), dtype=float).reshape(-1, 1)
    y = np.array(list(COP_POINTS.values()))
    model = LinearRegression().fit(x, y)
    t = np.clip(np.asarray(temperature_c, dtype=float), x.min(), x.max())
    return model.predict(t.reshape(-1, 1))


def heat_demand(house: House, temperature_c: pd.Series) -> np.ndarray:
    """Hourly space-heating demand [kWh_th], scaled by how cold the day is."""
    daily_mean = float(temperature_c.mean())
    if daily_mean >= HEATING_LIMIT_C:
        return np.zeros(len(temperature_c))
    loss_kw_per_k = house.annual_heat_kwh / (HEATING_DEGREE_DAYS * 24)
    return np.full(len(temperature_c), loss_kw_per_k * (INDOOR_TEMP_C - daily_mean))


def load_profile(house: House, weather: pd.DataFrame) -> pd.DataFrame:
    """Hourly electricity demand [kW], split by use."""
    load = pd.DataFrame(index=weather.index)
    load["Base load"] = house.annual_base_load_kwh / 8760
    load["Heat pump"] = heat_demand(house, weather["temperature_c"]) / heat_pump_cop(weather["temperature_c"])
    load["Cooking"] = 0.0
    load["EV"] = 0.0
    hour = load.index.hour
    if house.cooks_at_home:
        load.loc[(hour >= 7) & (hour < 9), "Cooking"] = 0.8
        load.loc[(hour >= 18) & (hour < 20), "Cooking"] = 2.0
    if house.has_ev:
        load.loc[(hour >= 1) & (hour < 6), "EV"] = 2.5
    return load


# ---------------------------------------------------------------------------
# Optimisation
# ---------------------------------------------------------------------------

def optimise(weather: pd.DataFrame, load: pd.Series, pv_kwp: float, battery_kwh: float,
             grid_price=0.40, feed_in=0.08) -> tuple[pd.DataFrame, dict]:
    """Least-cost dispatch for one day with PyPSA and HiGHS."""
    import pypsa

    if feed_in >= grid_price:
        raise ValueError("The feed-in tariff must be lower than the grid price.")

    n = pypsa.Network()
    n.set_snapshots(weather.index)
    n.add("Bus", "Home")
    n.add("Load", "Demand", bus="Home", p_set=load)
    n.add("Generator", "Grid", bus="Home", p_nom=100, marginal_cost=grid_price)
    # Export is a generator with negative output, so its cost becomes income
    n.add("Generator", "Export", bus="Home", p_nom=100, p_min_pu=-1, p_max_pu=0, marginal_cost=feed_in)
    if pv_kwp > 0:
        n.add("Generator", "PV", bus="Home", p_nom=pv_kwp, p_max_pu=weather["pv_per_kwp"])
    if battery_kwh > 0:
        n.add("StorageUnit", "Battery", bus="Home", p_nom=battery_kwh / BATTERY_HOURS,
              max_hours=BATTERY_HOURS, efficiency_store=BATTERY_EFFICIENCY,
              efficiency_dispatch=BATTERY_EFFICIENCY, cyclic_state_of_charge=True,
              marginal_cost=0.001)  # tiny cost, so the battery never cycles for nothing

    status, condition = n.optimize(solver_name="highs")
    if status != "ok":
        raise RuntimeError(f"No optimal solution found ({condition}).")

    result = pd.DataFrame(index=weather.index)
    result["Demand"] = load
    result["PV"] = n.generators_t.p["PV"] if pv_kwp > 0 else 0.0
    result["Grid import"] = n.generators_t.p["Grid"]
    result["Grid export"] = -n.generators_t.p["Export"]
    battery = n.storage_units_t.p["Battery"] if battery_kwh > 0 else pd.Series(0.0, index=weather.index)
    result["Battery discharge"] = battery.clip(lower=0)
    result["Battery charge"] = -battery.clip(upper=0)
    result["Battery level (kWh)"] = n.storage_units_t.state_of_charge["Battery"] if battery_kwh > 0 else 0.0

    demand, grid = result["Demand"].sum(), result["Grid import"].sum()
    pv, export = result["PV"].sum(), result["Grid export"].sum()
    cost = grid * grid_price - export * feed_in
    return result, {
        "demand_kwh": demand,
        "pv_kwh": pv,
        "self_sufficiency": 1 - grid / demand if demand > 0 else 0.0,
        "self_consumption": (pv - export) / pv if pv > 1e-9 else 0.0,
        "cost_eur": cost,
        "cost_without_pv_eur": demand * grid_price,
        "savings_eur": demand * grid_price - cost,
        "co2_avoided_kg": (demand - grid) * GRID_CO2_KG_PER_KWH,
    }
