# ⚡ EnergyOptiAI

Plan how a home with solar panels, a battery and a heat pump should use energy, hour by hour, at the lowest cost. The app combines weather data, a simple building model and linear optimisation for one day.

Developed by **Kaustubh Jagtap** (TH Ingolstadt).

![EnergyOptiAI dashboard](assets/dashboard.png)

## What it does

- **Weather:** hourly solar and temperature data from ERA5 for any place and day, read with atlite
- **Demand:** base load, cooking, EV charging and heat pump, for German building standards from unrenovated to KfW 40
- **Heat pump:** hourly efficiency (COP) from outdoor temperature, using a linear regression
- **Optimisation:** least-cost use of PV, battery and grid with PyPSA and the HiGHS solver
- **Results:** self-sufficiency, PV used at home, savings and avoided CO₂ for the chosen day

## Run it

```bash
git clone https://github.com/Kaustubh-DevEnergy/EnergyOptiAI.git
cd EnergyOptiAI
python -m venv .venv
# Windows: .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app starts with an example day, so it works without any account.

### Use real weather

ERA5 data comes from the Copernicus Climate Data Store:

1. Create a free account at https://cds.climate.copernicus.eu and accept the ERA5 licence.
2. Save your API key in a file named `.cdsapirc` in your home folder, as the site describes.
3. Choose "ERA5 weather data" in the app. The first download for a place and day can take several minutes.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit interface |
| `energy_model.py` | Weather, demand and optimisation |
| `tests/` | Checks for energy balance, battery, heating and weather files |

Run the tests with `pip install pytest` and then `pytest`.

## Limits

- It covers one day at a time. Results are not annual savings.
- Space heating follows the daily mean temperature and a typical German heating-degree value (3,500 K·d). Hot water is not included.
- The COP points, CO₂ factor, prices and module size are assumptions. They are listed at the top of `energy_model.py`.
- Investment costs and battery wear are not included.
- EV charging times are fixed and not optimised.

## Next step

Extend the optimisation from one day to a full year (8,760 hours) and charge the EV when the sun shines.

## License

[MIT](LICENSE). ERA5 data is provided by the Copernicus Climate Change Service and has its own licence.
