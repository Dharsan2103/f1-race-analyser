# 🏎️ F1 Race Analyser

An interactive Formula 1 analytics dashboard built with **Python**, **Dash**, and **Plotly** — visualising race results, lap times, pit strategies, tyre strategies, qualifying performance, and championship standings using real-time data from the **OpenF1** and **Ergast (Jolpica)** APIs.

---

## 📸 Overview

This dashboard provides a multi-tab interface for deep-diving into F1 race data across multiple seasons. It was built as a portfolio project to demonstrate end-to-end data engineering and visualisation skills — from API integration and data wrangling to interactive web-based dashboards.

---

## 🚀 Features

| Tab | What it shows |
|-----|--------------|
| **Race Overview** | Race results, finishing positions, and driver performance summaries |
| **Qualifying** | Grid positions, Q1/Q2/Q3 lap times, and session breakdowns |
| **Pit Stops** | Pit stop timings, lap of stop, and team strategy comparison |
| **Tyre Strategy** | Compound usage per driver across the race (sourced from the `/stints` endpoint) |
| **Lap Times** | Lap-by-lap time evolution for selected drivers |
| **Championship Standings** | Driver and constructor standings for the selected season |

---

## 🛠️ Tech Stack

- **Language:** Python 3
- **Dashboard Framework:** [Dash](https://dash.plotly.com/) + [Plotly](https://plotly.com/python/)
- **Data Manipulation:** Pandas
- **APIs:**
  - [OpenF1 API](https://openf1.org/) — live and historical session data
  - [Jolpica API](https://api.jolpi.ca/ergast/f1) — Ergast F1 mirror for race/championship data

---

## 📦 Installation

### 1. Clone the repository

```bash
git clone https://github.com/Dharsan2103/f1-race-analyser.git
cd f1-race-analyser
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the app

```bash
cd F1/rum
python app.py
```

The dashboard will be available at `http://127.0.0.1:8050/` in your browser.

---

## 🔧 Project Structure

```
f1-race-analyser/
│
├── F1/
│   └── rum/          # Main application (latest version)
│       ├── app.py    # Entry point — Dash app initialisation and layout
│       ├── callbacks.py   # All interactive callback logic
│       └── ...
│
└── .gitignore
```

---

## 💡 Key Engineering Decisions

**API Migration mid-project**
The original Ergast API was deprecated during development. Migrated seamlessly to the Jolpica mirror (`api.jolpi.ca/ergast/f1`) with no loss of functionality.

**Reliable Tyre Data**
Initial tyre compound data from the `/laps` endpoint proved unreliable. Switched to the dedicated `/stints` endpoint for accurate compound and stint information.

**Startup Performance**
Eliminated server timeout issues on launch by lazy-loading race data — seasons are hardcoded at startup rather than fetched dynamically, with data loading only when requested by the user.

**Dash Callback Architecture**
Resolved duplicate callback output conflicts inherent to multi-tab Dash apps through careful output mapping and state management.

---

## 📋 Requirements

```
dash
plotly
pandas
requests
```

> Full list available in `requirements.txt`

---

## 🌐 Data Sources

- **OpenF1 API** — `https://api.openf1.org/v1/`
- **Jolpica (Ergast mirror)** — `https://api.jolpi.ca/ergast/f1/`

---

## 👤 Author

**Dharsan** — [github.com/Dharsan2103](https://github.com/Dharsan2103)

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).
