import requests
import pandas as pd

OPENF1 = "https://api.openf1.org/v1"
JOLPI  = "https://api.jolpi.ca/ergast/f1"

VALID_COMPOUNDS = {"SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"}

def _get(url, params=None):
    try:
        r = requests.get(url, params=params or {}, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  [API ERROR] {url} -> {e}")
        return []

def _ergast(path):
    try:
        r = requests.get(f"{JOLPI}/{path}", timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  [ERGAST ERROR] {path} -> {e}")
        return {}

# ── Season / Race list ─────────────────────────────────────────────────────────

def get_races_for_season(year):
    data = _get(f"{OPENF1}/sessions", {"session_type": "Race", "year": year})
    races = []
    for i, s in enumerate(data):
        races.append({
            "session_key": s["session_key"],
            "label":       s.get("location", "Unknown") + " GP",
            "location":    s.get("location", ""),
            "country":     s.get("country_name", ""),
            "date":        (s.get("date_start") or "")[:10],
            "year":        year,
            "circuit":     s.get("circuit_short_name", s.get("location", "")),
            "round":       i + 1,
        })
    return races

# ── Core data fetchers ─────────────────────────────────────────────────────────

def get_drivers(session_key):
    data = _get(f"{OPENF1}/drivers", {"session_key": session_key})
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    cols = [c for c in ["driver_number","full_name","name_acronym","team_name","team_colour"] if c in df.columns]
    df = df[cols].drop_duplicates("driver_number").copy()
    df["driver_number"] = df["driver_number"].astype(int)
    return df

def get_final_positions(session_key):
    data = _get(f"{OPENF1}/position", {"session_key": session_key})
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").groupby("driver_number").last().reset_index()
    df["driver_number"] = df["driver_number"].astype(int)
    return df[["driver_number","position"]].sort_values("position")

def get_pit_stops(session_key):
    data = _get(f"{OPENF1}/pit", {"session_key": session_key})
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    cols = [c for c in ["driver_number","lap_number","pit_duration"] if c in df.columns]
    df = df[cols].dropna(subset=["pit_duration"]).copy()
    df["driver_number"] = df["driver_number"].astype(int)
    return df

def get_all_laps(session_key):
    data = _get(f"{OPENF1}/laps", {"session_key": session_key})
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    cols = [c for c in ["driver_number","lap_number","lap_duration","compound","tyre_age_at_start"] if c in df.columns]
    df = df[cols].copy()
    df["driver_number"] = df["driver_number"].astype(int)
    return df

def get_stints(session_key):
    """
    Fetch tyre stints from OpenF1 /stints endpoint.
    This is the most reliable source of compound data — the /laps endpoint
    often has null compounds, but /stints almost always has them.
    Returns a DataFrame with: driver_number, compound, lap_start, lap_end
    """
    data = _get(f"{OPENF1}/stints", {"session_key": session_key})
    if not data:
        print("  [STINTS] No data returned from /stints")
        return pd.DataFrame()

    df = pd.DataFrame(data)
    print(f"  [STINTS] columns: {list(df.columns)}")
    print(f"  [STINTS] sample: {df.head(3).to_dict('records')}")

    # Rename lap_start/lap_end fields (API uses these names)
    rename = {}
    if "lap_start" not in df.columns and "stint_lap_start" in df.columns:
        rename["stint_lap_start"] = "lap_start"
    if "lap_end" not in df.columns and "stint_lap_end" in df.columns:
        rename["stint_lap_end"] = "lap_end"
    if rename:
        df = df.rename(columns=rename)

    needed = ["driver_number", "compound", "lap_start", "lap_end"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        print(f"  [STINTS] Missing columns: {missing}")
        return pd.DataFrame()

    df = df[needed].copy()
    df["driver_number"] = df["driver_number"].astype(int)
    df["compound"] = df["compound"].fillna("").astype(str).str.strip().str.upper()
    df = df[df["compound"].isin(VALID_COMPOUNDS)]
    df = df.dropna(subset=["lap_start", "lap_end"])
    df["lap_start"] = df["lap_start"].astype(int)
    df["lap_end"]   = df["lap_end"].astype(int)
    print(f"  [STINTS] valid stints after filter: {len(df)}")
    return df

def get_race_data(session_key, year, location):
    print(f"  Fetching: session={session_key} year={year} location={location}")
    drivers   = get_drivers(session_key)
    positions = get_final_positions(session_key)
    pits      = get_pit_stops(session_key)
    laps      = get_all_laps(session_key)
    stints    = get_stints(session_key)
    print(f"  drivers={len(drivers)} positions={len(positions)} pits={len(pits)} laps={len(laps)} stints={len(stints)}")

    quali_laps = pd.DataFrame()
    quali_positions = pd.DataFrame()
    qdata = _get(f"{OPENF1}/sessions", {"session_type": "Qualifying", "location": location, "year": year})
    if qdata:
        qsk = qdata[-1]["session_key"]
        quali_laps      = get_all_laps(qsk)
        quali_positions = get_final_positions(qsk)

    return {
        "session_key":     session_key,
        "drivers":         drivers,
        "positions":       positions,
        "pits":            pits,
        "laps":            laps,
        "stints":          stints,
        "quali_laps":      quali_laps,
        "quali_positions": quali_positions,
    }

# ── Tyre stints from /laps fallback ───────────────────────────────────────────

def compute_tyre_stints(laps_df):
    """Fallback: derive stints from lap-by-lap compound changes."""
    if laps_df.empty or "compound" not in laps_df.columns:
        return []
    df = laps_df.dropna(subset=["compound","lap_number"]).copy()
    df["compound"] = df["compound"].astype(str).str.strip().str.upper()
    df = df[df["compound"].isin(VALID_COMPOUNDS)]
    if df.empty:
        return []
    stints = []
    for dn, grp in df.groupby("driver_number"):
        grp = grp.sort_values("lap_number")
        cur_c = grp.iloc[0]["compound"]
        start = int(grp.iloc[0]["lap_number"])
        for _, row in grp.iloc[1:].iterrows():
            if row["compound"] != cur_c:
                stints.append({"driver_number": dn, "compound": cur_c,
                                "start_lap": start, "end_lap": int(row["lap_number"]) - 1})
                cur_c = row["compound"]
                start = int(row["lap_number"])
        stints.append({"driver_number": dn, "compound": cur_c,
                        "start_lap": start, "end_lap": int(grp.iloc[-1]["lap_number"])})
    return stints

# ── Championship standings ─────────────────────────────────────────────────────

def get_driver_standings(year):
    data = _ergast(f"{year}/driverStandings.json")
    try:
        lists = data["MRData"]["StandingsTable"]["StandingsLists"]
        if not lists:
            return pd.DataFrame()
        rows = []
        for s in lists[0]["DriverStandings"]:
            rows.append({
                "position": int(s["position"]),
                "driver":   s["Driver"]["givenName"] + " " + s["Driver"]["familyName"],
                "team":     s["Constructors"][0]["name"] if s.get("Constructors") else "—",
                "points":   float(s["points"]),
                "wins":     int(s["wins"]),
            })
        return pd.DataFrame(rows)
    except Exception as e:
        print(f"  [DRIVER STANDINGS ERROR] {e}")
        return pd.DataFrame()

def get_constructor_standings(year):
    data = _ergast(f"{year}/constructorStandings.json")
    try:
        lists = data["MRData"]["StandingsTable"]["StandingsLists"]
        if not lists:
            return pd.DataFrame()
        rows = []
        for s in lists[0]["ConstructorStandings"]:
            rows.append({
                "position": int(s["position"]),
                "team":     s["Constructor"]["name"],
                "points":   float(s["points"]),
                "wins":     int(s["wins"]),
            })
        return pd.DataFrame(rows)
    except Exception as e:
        print(f"  [CONSTRUCTOR STANDINGS ERROR] {e}")
        return pd.DataFrame()

def get_driver_standings_after_round(year, round_num):
    """Standings after a specific round (not full season)."""
    data = _ergast(f"{year}/{round_num}/driverStandings.json")
    try:
        lists = data["MRData"]["StandingsTable"]["StandingsLists"]
        if not lists:
            return pd.DataFrame()
        rows = []
        for s in lists[0]["DriverStandings"]:
            rows.append({
                "position": int(s["position"]),
                "driver":   s["Driver"]["givenName"] + " " + s["Driver"]["familyName"],
                "team":     s["Constructors"][0]["name"] if s.get("Constructors") else "—",
                "points":   float(s["points"]),
                "wins":     int(s["wins"]),
            })
        return pd.DataFrame(rows)
    except Exception as e:
        print(f"  [ROUND DRIVER STANDINGS ERROR] {e}")
        return pd.DataFrame()

def get_constructor_standings_after_round(year, round_num):
    """Constructor standings after a specific round."""
    data = _ergast(f"{year}/{round_num}/constructorStandings.json")
    try:
        lists = data["MRData"]["StandingsTable"]["StandingsLists"]
        if not lists:
            return pd.DataFrame()
        rows = []
        for s in lists[0]["ConstructorStandings"]:
            rows.append({
                "position": int(s["position"]),
                "team":     s["Constructor"]["name"],
                "points":   float(s["points"]),
                "wins":     int(s["wins"]),
            })
        return pd.DataFrame(rows)
    except Exception as e:
        print(f"  [ROUND CONSTRUCTOR STANDINGS ERROR] {e}")
        return pd.DataFrame()