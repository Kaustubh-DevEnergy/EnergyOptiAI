"""EnergyOptiAI: plan PV, battery and heat pump use for a home, for one day."""
import datetime as dt

import pandas as pd
import streamlit as st

import energy_model as em

st.set_page_config(page_title="EnergyOptiAI", page_icon="⚡", layout="wide")

EXAMPLE, ERA5 = "Example day (no download)", "ERA5 weather data"

# --- INPUTS ---------------------------------------------------------------
with st.sidebar:
    st.header("🌦️ 1. Weather")
    source = st.radio("Source", [EXAMPLE, ERA5])
    use_era5 = source == ERA5
    lat = st.number_input("Latitude", -60.0, 75.0, 48.7667, format="%.4f", disabled=not use_era5)
    lon = st.number_input("Longitude", -180.0, 180.0, 11.4250, format="%.4f", disabled=not use_era5)
    day = st.date_input("Day", dt.date(2023, 5, 1), min_value=dt.date(1980, 1, 2),
                        max_value=dt.date.today() - dt.timedelta(days=10), disabled=not use_era5)
    timezone = st.selectbox("Time zone", ["Europe/Berlin", "Europe/London", "Europe/Athens", "UTC"],
                            disabled=not use_era5)

    st.header("🏠 2. Building")
    standard = st.selectbox("Energy standard", list(em.BUILDING_STANDARDS))
    living_area = st.number_input("Living area (m²)", 10, 1000, 120)
    roof = st.number_input("Roof for PV (m²)", 0, 500, 40)

    st.header("👤 3. Lifestyle")
    residents = st.slider("Residents", 1, 6, 3)
    has_ev = st.checkbox("Electric vehicle (charges 1-6 am)")
    cooks = st.checkbox("Daily home cooking", value=True)

    st.header("🔋 4. Battery and prices")
    battery = st.slider("Battery size (kWh)", 0, 20, 5)
    price = st.slider("Grid price (€/kWh)", 0.20, 0.60, 0.40, 0.01)
    feed_in = st.slider("Feed-in tariff (€/kWh)", 0.00, 0.15, 0.08, 0.01)

house = em.House(standard, living_area, roof, residents, has_ev, cooks)

# --- OVERVIEW -------------------------------------------------------------
st.title("⚡ EnergyOptiAI")
st.markdown("#### Least-cost energy plan for a home with PV, battery and heat pump")
c1, c2, c3 = st.columns(3)
c1.metric("Annual heat demand", f"{house.annual_heat_kwh:,.0f} kWh")
c2.metric("PV size", f"{house.pv_kwp:.1f} kWp")
c3.metric("Annual base load", f"{house.annual_base_load_kwh:,.0f} kWh")


@st.cache_data(show_spinner="Loading ERA5 weather. The first download can take several minutes...")
def era5_weather(lat, lon, day, timezone):
    cutout = em.open_cutout(lat, lon, day)
    return em.weather_from_cutout(cutout, lat, lon, day, timezone)


if use_era5:
    st.map(pd.DataFrame({"lat": [lat], "lon": [lon]}), zoom=9)
    request = (lat, lon, day, timezone)
    if st.button("🌍 Load weather and optimise", type="primary"):
        st.session_state["request"] = request
    if st.session_state.get("request") != request:
        st.info("Press the button to load the weather for this place and day.")
        st.stop()
    try:
        weather = era5_weather(*request)
    except Exception as error:
        st.error(f"The ERA5 weather could not be loaded: {error}")
        st.info("ERA5 needs a free Copernicus account and an API key. The README explains the setup. "
                "Until then, choose the example day.")
        st.stop()
else:
    weather = em.example_weather()
    st.caption("The example day is made up: a mild, sunny spring day. Choose ERA5 for real weather.")

# --- MODEL ----------------------------------------------------------------
load = em.load_profile(house, weather)
result, kpi = em.optimise(weather, load.sum(axis=1), house.pv_kwp, battery, price, feed_in)

# --- RESULTS --------------------------------------------------------------
st.divider()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Self-sufficiency", f"{kpi['self_sufficiency']:.0%}", help="Share of demand not bought from the grid")
k2.metric("PV used at home", f"{kpi['self_consumption']:.0%}", help="Share of PV energy not exported")
k3.metric("Savings on this day", f"€{kpi['savings_eur']:.2f}", help="Compared with the same home without PV and battery")
k4.metric("CO₂ avoided on this day", f"{kpi['co2_avoided_kg']:.1f} kg")

st.subheader("Where the electricity comes from")
supply = result[["PV", "Battery discharge", "Grid import"]].copy()
supply["PV"] = result["PV"] - result["Grid export"] - result["Battery charge"]
supply = supply.rename(columns={"PV": "PV used directly"}).clip(lower=0)
st.bar_chart(supply, y_label="kW")

left, right = st.columns(2)
with left:
    st.subheader("What uses it")
    st.bar_chart(load, y_label="kW")
with right:
    st.subheader("PV output")
    st.line_chart(result[["PV", "Grid export"]], y_label="kW")
    if battery > 0:
        st.subheader("Battery level")
        st.line_chart(result["Battery level (kWh)"], y_label="kWh")

cop = em.heat_pump_cop(weather["temperature_c"])
st.caption(f"Mean temperature {weather['temperature_c'].mean():.1f} °C. Heat pump COP between "
           f"{cop.min():.1f} and {cop.max():.1f}. All results are for this single day, not for a year.")
st.download_button("⬇️ Download hourly results (CSV)", result.to_csv().encode("utf-8"),
                   "energyoptiai_results.csv", "text/csv")
