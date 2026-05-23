# 🏎️ F1 Race Dashboard v2

A Python + Dash dashboard that lets you explore any F1 race across multiple seasons.

## Features
- **Season selector** — choose 2023, 2024, or 2025
- **Race selector** — all Grand Prix in that season
- **Race tab** — podium, top metrics, full results for all drivers
- **Qualifying tab** — full qualifying order with lap times and gaps
- **Pit Stops tab** — bar chart of all pit durations + summary table
- **Tyre Strategy tab** — full stint chart per driver with compound colours
- **Lap Times tab** — all drivers lap-by-lap, + fastest lap table
- **Standings tab** — Driver & Constructor championship points + bar charts

## Setup (do this once)

### Step 1 — Install packages
```bash
pip install -r requirements.txt
```

### Step 2 — Run
```bash
python app.py
```

### Step 3 — Open browser
```
http://127.0.0.1:8050
```

## How to use
1. Pick a **Season** from the top dropdown
2. Pick a **Grand Prix** from the race dropdown
3. Click **Load Race**
4. Switch between tabs to explore the data!

## Data sources
- **OpenF1 API** (https://openf1.org) — lap times, pit stops, tyres, positions
- **Ergast API** (https://ergast.com) — championship standings

## Project files
```
f1_dashboard/
├── app.py            ← Main Dash app (all tabs and charts)
├── data.py           ← API fetching (OpenF1 + Ergast)
├── requirements.txt  ← Python packages
└── README.md         ← This file
```

## Notes
- First load takes ~10–15 seconds (fetches multiple API endpoints)
- Tyre data may be missing for some older races
- Standings are fetched from Ergast — may not include the very latest race
