# ⚡ EnergyOptiAI
### *Spatially-Explicit Residential Energy Optimizer & Digital Twin*

![Python](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=Streamlit&logoColor=white)
![PyPSA](https://img.shields.io/badge/PyPSA-Optimization-blue?style=for-the-badge)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)

---

### 🛠️ Project Status: Active Development (`v0.2` — 24h Dispatch Prototype)
> **Note:** This repository is actively maintained as a personal engineering sandbox. Current work focuses on expanding the 24-hour dispatch horizon into a full-year `8760h` simulation with solar-following EV charging.

---

## 🌟 Overview
**EnergyOptiAI** is a full-stack energy modeling application designed to bridge the gap between GIS climate data and residential energy dispatch. By leveraging **`atlite`** for spatial weather processing and **`PyPSA` (`HiGHS`)** for linear optimization, the tool calculates the least-cost hourly operating strategy for a home microgrid.

It focuses on **Residential Sector Coupling**: the intelligent synchronization of rooftop PV generation, battery energy storage (BESS), electric vehicle (EV) charging, and heat pump thermal demand.

<!-- Tip: Drop a screenshot of your Streamlit dispatch plot right here once you take one:
![EnergyOptiAI Dispatch Dashboard](assets/dashboard_preview.png)
-->

---

## 🚀 Key Features
- **🌍 GIS-Integrated Weather Engine:** Automatically retrieves and processes ERA5 (Copernicus) satellite reanalysis data based on specific GPS coordinates.
- **🌡️ Empirical Heat Pump Modeling:** Uses **Scikit-Learn** regression to dynamically predict real-time Heat Pump COP across ambient temperature curves.
- **⚖️ Linear Programming Optimizer:** Utilizes the **HiGHS solver** via **PyPSA** to determine the optimal hourly dispatch of energy across a 24-hour horizon.
- **🏠 Dynamic Load Modeling:** Simulates household electricity and thermal demand based on German building standards (**KfW 40/55**), occupant count, and usage profiles.
- **📊 Automated Techno-Economic Metrics:** Calculates Self-Sufficiency Rates (SSR), annual electricity cost savings in Euros, and $\text{CO}_2$ mitigation.

---

## 🛠️ Technical Stack
| Category | Tools |
| :--- | :--- |
| **Language** | Python 3.x |
| **Data Science** | Pandas, NumPy, Xarray (NetCDF processing) |
| **Energy Modeling** | PyPSA, Atlite |
| **Regression / ML** | Scikit-Learn |
| **Frontend** | Streamlit |
| **Optimization** | HiGHS Solver |

---

## ⚡ Quickstart

```bash
# 1. Clone the repository
git clone [https://github.com/Kaustubh-DevEnergy/EnergyOptiAI.git](https://github.com/Kaustubh-DevEnergy/EnergyOptiAI.git)
cd EnergyOptiAI

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the Streamlit dashboard
streamlit run app.py
