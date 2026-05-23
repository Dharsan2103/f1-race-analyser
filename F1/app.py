import dash
from dash import dcc, html, Input, Output, State
import plotly.graph_objects as go
import pandas as pd
from data import (
    get_races_for_season, get_race_data, compute_tyre_stints,
    get_driver_standings, get_constructor_standings,
    get_driver_standings_after_round, get_constructor_standings_after_round,
    VALID_COMPOUNDS
)

# ── Theme ─────────────────────────────────────────────────────────────────────
BG     = "#0a0a0a"
CARD   = "#111111"
BORDER = "#222222"
TEXT   = "#ffffff"
MUTED  = "#888888"
RED    = "#e10600"
FONT   = "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"

TEAM_COLORS = {
    "Red Bull Racing": "#3671c6", "Red Bull": "#3671c6",
    "Mercedes": "#27f4d2",
    "Ferrari": "#e8002d",
    "McLaren": "#ff8000",
    "Aston Martin": "#358c75",
    "Alpine": "#0093cc",
    "Williams": "#64c4ff",
    "RB": "#6692ff", "Racing Bulls": "#6692ff",
    "Haas F1 Team": "#b6babd", "Haas": "#b6babd",
    "Kick Sauber": "#52e252", "Sauber": "#52e252",
}
TYRE_COLORS = {
    "SOFT": "#e10600", "MEDIUM": "#f5c518",
    "HARD": "#cccccc", "INTERMEDIATE": "#39b54a", "WET": "#0067ff",
}

def tc(team):  return TEAM_COLORS.get(str(team), "#666666")
def tyc(c):    return TYRE_COLORS.get(str(c).upper(), "#888888")

def short(name):
    if not name or (isinstance(name, float)): return "—"
    p = str(name).split()
    return p[-1].upper() if len(p) > 1 else str(name).upper()

def fmt_time(s):
    if s is None or pd.isna(s): return "—"
    return f"{int(s//60)}:{s%60:06.3f}"

# ── UI helpers ────────────────────────────────────────────────────────────────
def card(children, extra=None):
    style = {"background": CARD, "border": f"1px solid {BORDER}",
             "borderRadius": "8px", "padding": "16px"}
    if extra: style.update(extra)
    return html.Div(children, style=style)

def ctitle(text):
    return html.P(text, style={"fontSize": "11px", "color": MUTED,
                                "letterSpacing": "0.5px", "textTransform": "uppercase",
                                "marginBottom": "12px", "marginTop": "0"})

def metric(label, value, sub=""):
    return html.Div([
        html.P(label,      style={"fontSize":"11px","color":MUTED,"margin":"0 0 4px"}),
        html.P(str(value), style={"fontSize":"22px","fontWeight":"500","color":TEXT,"margin":"0"}),
        html.P(str(sub),   style={"fontSize":"11px","color":"#555","margin":"0"}),
    ], style={"background":CARD,"border":f"1px solid {BORDER}","borderRadius":"8px","padding":"12px 14px"})

def mkgraph(fig):
    return dcc.Graph(figure=fig, config={"displayModeBar": False})

def base_fig(height, extra=None):
    cfg = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
               font=dict(color=TEXT, family=FONT),
               margin=dict(l=60,r=20,t=20,b=40),
               legend=dict(bgcolor="rgba(0,0,0,0)", font_size=10),
               height=height)
    if extra: cfg.update(extra)
    return cfg

def no_data_fig(msg, height=200):
    fig = go.Figure()
    fig.add_annotation(text=msg, x=0.5, y=0.5, xref="paper", yref="paper",
                       showarrow=False, font=dict(color=MUTED, size=13))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=0,r=0,t=0,b=0), height=height)
    return fig

# ── App setup ─────────────────────────────────────────────────────────────────
app = dash.Dash(__name__, title="F1 Race Dashboard", suppress_callback_exceptions=True)

SEASONS = [2025, 2024, 2023]

app.layout = html.Div([
    dcc.Store(id="store-races"),
    dcc.Store(id="store-race-data"),
    dcc.Store(id="store-standings"),

    # ── Header ────────────────────────────────────────────────────────────────
    html.Div([
        # Left: logo + title + loaded race label
        html.Div([
            html.Span("F1", style={
                "background": RED, "color": "#fff", "fontSize": "13px", "fontWeight": "700",
                "padding": "4px 10px", "borderRadius": "4px",
                "letterSpacing": "1px", "marginRight": "12px"
            }),
            html.Span("Race Dashboard", style={"fontSize":"18px","fontWeight":"500","color":TEXT}),
            # FIX 1: Shows selected season + race name after loading
            html.Span(id="header-label", children="", style={
                "fontSize":"13px","color":RED,"marginLeft":"14px",
                "fontWeight":"600","letterSpacing":"0.3px"
            }),
        ], style={"display":"flex","alignItems":"center"}),

        # Right: dropdowns + button
        html.Div([
            dcc.Dropdown(
                id="dd-season",
                options=[{"label": str(y), "value": y} for y in SEASONS],
                value=2025, clearable=False,
                style={"width":"110px","marginRight":"8px","color":"#000"}
            ),
            dcc.Dropdown(
                id="dd-race", placeholder="Select Grand Prix…",
                style={"width":"310px","color":"#000"}
            ),
            html.Button("Load Race", id="btn-load", n_clicks=0, style={
                "marginLeft":"8px","background":RED,"color":"#fff",
                "border":"none","borderRadius":"6px","padding":"8px 18px",
                "fontSize":"13px","cursor":"pointer","fontWeight":"600"
            }),
            html.Div(id="loading-spinner", children="", style={
                "marginLeft":"10px","color":RED,"fontSize":"13px","fontWeight":"500"
            }),
        ], style={"display":"flex","alignItems":"center"}),
    ], style={
        "display":"flex","justifyContent":"space-between","alignItems":"center",
        "background":CARD,"border":f"1px solid {BORDER}",
        "borderRadius":"8px","padding":"12px 16px","marginBottom":"16px"
    }),

    # ── Tabs ──────────────────────────────────────────────────────────────────
    dcc.Tabs(id="tabs", value="tab-race", children=[
        dcc.Tab(label="🏁 Race",           value="tab-race"),
        dcc.Tab(label="⏱ Qualifying",      value="tab-quali"),
        dcc.Tab(label="🔧 Pit Stops",       value="tab-pits"),
        dcc.Tab(label="🟡 Tyre Strategy",   value="tab-tyres"),
        dcc.Tab(label="📈 Lap Times",       value="tab-laps"),
        dcc.Tab(label="🏆 Standings",       value="tab-standings"),
    ], colors={"border": BORDER, "primary": RED, "background": BG},
       style={"marginBottom":"16px"}),

    html.Div(id="tab-content",
             children=html.P("← Select a season and Grand Prix, then click Load Race.",
                             style={"color":MUTED,"padding":"20px","fontSize":"14px"})),

], style={"background":BG,"minHeight":"100vh","padding":"16px","fontFamily":FONT,"color":TEXT})


# ── Callback: season → race list ──────────────────────────────────────────────
@app.callback(
    Output("dd-race","options"),
    Output("dd-race","value"),
    Output("store-races","data"),
    Input("dd-season","value"),
)
def cb_season(year):
    if not year: return [], None, []
    races = get_races_for_season(year)
    opts  = [{"label": f"R{r['round']} — {r['label']}  ({r['date']})",
              "value": r["session_key"]} for r in races]
    val   = races[-1]["session_key"] if races else None
    return opts, val, races


# ── Callback: Load Race button ─────────────────────────────────────────────────
@app.callback(
    Output("store-race-data","data"),
    Output("store-standings","data"),
    Output("header-label","children"),
    Output("loading-spinner","children"),
    Input("btn-load","n_clicks"),
    State("dd-race","value"),
    State("dd-season","value"),
    State("store-races","data"),
    prevent_initial_call=True,
)
def cb_load(n, session_key, year, races):
    if not session_key or not races:
        return {}, {}, "", ""

    try:
        meta      = next((r for r in races if r["session_key"] == session_key), {})
        location  = meta.get("location","")
        round_num = int(meta.get("round", 1))
        label     = f"{year}  ·  {meta.get('label','')}"

        # Race data
        data = get_race_data(session_key, year, location)
        def df2j(df):
            try:
                return df.to_json(orient="records") if (df is not None and not df.empty) else "[]"
            except Exception:
                return "[]"

        serialised = {
            "race_meta":       meta,
            "drivers":         df2j(data["drivers"]),
            "positions":       df2j(data["positions"]),
            "pits":            df2j(data["pits"]),
            "laps":            df2j(data["laps"]),
            "stints":          df2j(data["stints"]),
            "quali_laps":      df2j(data["quali_laps"]),
            "quali_positions": df2j(data["quali_positions"]),
        }

        # Fetch standings safely — each one in its own try block
        try:
            d_full = get_driver_standings(year)
        except Exception as e:
            print(f"  d_full error: {e}"); d_full = pd.DataFrame()
        try:
            c_full = get_constructor_standings(year)
        except Exception as e:
            print(f"  c_full error: {e}"); c_full = pd.DataFrame()
        try:
            d_round = get_driver_standings_after_round(year, round_num)
        except Exception as e:
            print(f"  d_round error: {e}"); d_round = pd.DataFrame()
        try:
            c_round = get_constructor_standings_after_round(year, round_num)
        except Exception as e:
            print(f"  c_round error: {e}"); c_round = pd.DataFrame()

        standings = {
            "driver_full":       df2j(d_full),
            "constructor_full":  df2j(c_full),
            "driver_round":      df2j(d_round),
            "constructor_round": df2j(c_round),
            "year":              year,
            "round_num":         round_num,
            "race_label":        meta.get("label",""),
        }
        return serialised, standings, label, "✅ Loaded!"

    except Exception as e:
        print(f"  [cb_load FATAL ERROR] {e}")
        import traceback; traceback.print_exc()
        return {}, {}, "⚠ Error loading", f"Error: {str(e)[:40]}"


# ── Callback: tab render ──────────────────────────────────────────────────────
@app.callback(
    Output("tab-content","children"),
    Input("tabs","value"),
    Input("store-race-data","data"),
    Input("store-standings","data"),
)
def cb_tab(tab, raw, st_raw):
    if not raw:
        return html.P("← Select a season and Grand Prix, then click Load Race.",
                      style={"color":MUTED,"padding":"20px","fontSize":"14px"})

    def rj(key): return pd.read_json(raw[key], orient="records") if raw.get(key,"[]") != "[]" else pd.DataFrame()
    drivers   = rj("drivers")
    positions = rj("positions")
    pits      = rj("pits")
    laps      = rj("laps")
    stints    = rj("stints")
    qlaps     = rj("quali_laps")
    qpos      = rj("quali_positions")
    meta      = raw.get("race_meta", {})

    if tab == "tab-race":      return build_race(drivers, positions, laps, qlaps, qpos, meta)
    if tab == "tab-quali":     return build_quali(drivers, qlaps, qpos)
    if tab == "tab-pits":      return build_pits(drivers, pits)
    if tab == "tab-tyres":     return build_tyres(drivers, laps, stints)
    if tab == "tab-laps":      return build_laps(drivers, laps, positions)
    if tab == "tab-standings": return build_standings(st_raw)
    return html.P("Unknown tab")


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Race
# ══════════════════════════════════════════════════════════════════════════════
def build_race(drivers, positions, laps, qlaps, qpos, meta):
    results = pd.DataFrame()
    if not drivers.empty and not positions.empty:
        results = positions.merge(drivers, on="driver_number", how="left").sort_values("position")

    win_name = short(results.iloc[0]["full_name"]) if not results.empty else "—"
    win_team = str(results.iloc[0].get("team_name","")) if not results.empty else "—"

    fl_time, fl_drv = "—", "—"
    if not laps.empty and "lap_duration" in laps.columns:
        row = laps.dropna(subset=["lap_duration"]).sort_values("lap_duration").iloc[0]
        fl_time = fmt_time(row["lap_duration"])
        d = drivers[drivers["driver_number"] == row["driver_number"]]
        fl_drv = short(d.iloc[0]["full_name"]) if not d.empty else "—"

    total_laps = int(laps["lap_number"].max()) if not laps.empty and "lap_number" in laps.columns else "—"

    pole_name, pole_time = "—", "—"
    if not qpos.empty and not qlaps.empty and not drivers.empty and "lap_duration" in qlaps.columns:
        pdn = qpos.sort_values("position").iloc[0]["driver_number"]
        pd_ = drivers[drivers["driver_number"] == pdn]
        pole_name = short(pd_.iloc[0]["full_name"]) if not pd_.empty else "—"
        pl = qlaps[qlaps["driver_number"] == pdn].dropna(subset=["lap_duration"])
        if not pl.empty: pole_time = fmt_time(pl["lap_duration"].min())

    # Podium block
    def podium_block(rank, h, bg, fg):
        if results.empty or len(results) < rank: return html.Div()
        row  = results.iloc[rank-1]
        name = short(row.get("full_name",""))
        team = str(row.get("team_name",""))
        return html.Div([
            html.Div(str(rank), style={"width":"68px","height":f"{h}px","background":bg,
                                        "borderRadius":"4px 4px 0 0","display":"flex",
                                        "alignItems":"center","justifyContent":"center",
                                        "fontSize":"20px","fontWeight":"700","color":fg}),
            html.P(name, style={"fontSize":"12px","color":"#ccc","margin":"4px 0 0","textAlign":"center"}),
            html.Div(style={"width":"10px","height":"10px","borderRadius":"50%",
                            "background":tc(team),"margin":"4px auto 0"}),
        ], style={"display":"flex","flexDirection":"column","alignItems":"center"})

    podium = html.Div([
        podium_block(2, 65, "#888","#000"),
        podium_block(1, 85, "#c9a227","#000"),
        podium_block(3, 48, "#a05a30","#fff"),
    ], style={"display":"flex","alignItems":"flex-end","justifyContent":"center",
              "gap":"8px","height":"160px"})

    # Results table rows
    def res_rows():
        rows = []
        for _, row in results.head(20).iterrows():
            pos  = row.get("position","—")
            name = str(row.get("full_name","—"))
            team = str(row.get("team_name","—"))
            col  = RED if pos==1 else ("#c9a227" if pos==2 else ("#a05a30" if pos==3 else MUTED))
            rows.append(html.Tr([
                html.Td(str(int(pos)), style={"color":col,"fontWeight":"600","padding":"6px","fontSize":"12px"}),
                html.Td(name,          style={"color":"#ccc","padding":"6px","fontSize":"12px"}),
                html.Td([
                    html.Span(style={"width":"8px","height":"8px","borderRadius":"50%",
                                     "background":tc(team),"display":"inline-block","marginRight":"6px"}),
                    html.Span(team[:20], style={"color":"#555","fontSize":"11px"})
                ], style={"padding":"6px"}),
            ]))
        return rows

    th_style = {"color":MUTED,"fontWeight":"400","padding":"4px 6px",
                "fontSize":"11px","borderBottom":f"1px solid {BORDER}"}
    table = html.Table([
        html.Thead(html.Tr([html.Th("Pos",th_style), html.Th("Driver",th_style), html.Th("Team",th_style)])),
        html.Tbody(res_rows()),
    ], style={"width":"100%","borderCollapse":"collapse"})

    return html.Div([
        html.Div([
            metric("WINNER",        win_name,   win_team),
            metric("FASTEST LAP",   fl_time,    fl_drv),
            metric("TOTAL LAPS",    total_laps, meta.get("circuit","")),
            metric("POLE POSITION", pole_name,  pole_time),
        ], style={"display":"grid","gridTemplateColumns":"repeat(4,1fr)","gap":"10px","marginBottom":"16px"}),
        html.Div([
            card([ctitle("Podium"), podium]),
            card([ctitle("Race Results"), table]),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px"}),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Qualifying
# ══════════════════════════════════════════════════════════════════════════════
def build_quali(drivers, qlaps, qpos):
    if qpos.empty or drivers.empty:
        return card([ctitle("Qualifying"), html.P("No qualifying data found.", style={"color":MUTED})])

    qm = qpos.merge(drivers, on="driver_number", how="left").sort_values("position")
    best = {}
    if not qlaps.empty and "lap_duration" in qlaps.columns:
        best = qlaps.dropna(subset=["lap_duration"]).groupby("driver_number")["lap_duration"].min().to_dict()

    pole_t = best.get(qm.iloc[0]["driver_number"]) if not qm.empty else None

    rows = []
    for _, row in qm.iterrows():
        pos  = int(row["position"])
        name = str(row.get("full_name","—"))
        team = str(row.get("team_name","—"))
        t    = best.get(row["driver_number"])
        ts   = fmt_time(t) if t else "—"
        gap  = "POLE" if pos==1 else (f"+{t-pole_t:.3f}" if t and pole_t else "—")
        col  = RED if pos==1 else ("#c9a227" if pos==2 else ("#a05a30" if pos==3 else MUTED))
        rows.append(html.Div([
            html.Span(str(pos),  style={"width":"24px","color":col,"fontSize":"12px","fontWeight":"600"}),
            html.Div(style={"width":"8px","height":"8px","borderRadius":"50%","background":tc(team)}),
            html.Span(name,      style={"flex":"1","color":"#ccc","fontSize":"12px","marginLeft":"6px"}),
            html.Span(team[:18], style={"color":"#555","fontSize":"11px","width":"130px"}),
            html.Span(ts,        style={"color":"#aaa","fontSize":"12px","width":"90px","textAlign":"right"}),
            html.Span(gap,       style={"color":"#444","fontSize":"11px","width":"75px","textAlign":"right"}),
        ], style={"display":"flex","alignItems":"center","gap":"4px",
                  "padding":"6px 0","borderBottom":f"1px solid #181818"}))

    # Bar chart
    fig = go.Figure()
    for _, row in qm.iterrows():
        t = best.get(row["driver_number"])
        if not t: continue
        fig.add_trace(go.Bar(
            x=[t], y=[short(str(row.get("full_name","")))],
            orientation="h", marker_color=tc(str(row.get("team_name",""))),
            showlegend=False,
            hovertemplate=f"<b>{row.get('full_name','')}</b><br>{fmt_time(t)}<extra></extra>"
        ))
    fig.update_layout(**base_fig(280, {
        "xaxis": dict(title="Lap Time (s)", gridcolor=BORDER, tickfont_size=10),
        "yaxis": dict(autorange="reversed", gridcolor="rgba(0,0,0,0)", tickfont_size=10),
    }))

    return html.Div([
        card([ctitle("Qualifying — All Drivers"), html.Div(rows)], {"marginBottom":"12px"}),
        card([ctitle("Qualifying Time Comparison"), mkgraph(fig)]),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Pit Stops
# ══════════════════════════════════════════════════════════════════════════════
def build_pits(drivers, pits):
    if pits.empty:
        return card([ctitle("Pit Stops"), html.P("No pit stop data available.", style={"color":MUTED})])

    pm = pits.merge(drivers[["driver_number","full_name","team_name"]], on="driver_number", how="left")
    pm = pm.dropna(subset=["pit_duration"]).sort_values("pit_duration")

    fig = go.Figure()
    for _, row in pm.iterrows():
        name = str(row.get("full_name","—"))
        team = str(row.get("team_name","—"))
        lbl  = f"{short(name)} L{int(row.get('lap_number',0))}"
        fig.add_trace(go.Bar(
            x=[row["pit_duration"]], y=[lbl], orientation="h",
            marker_color=tc(team), showlegend=False,
            hovertemplate=f"<b>{name}</b><br>Lap {row.get('lap_number','?')}<br>{row['pit_duration']:.1f}s<extra></extra>"
        ))
    fig.update_layout(**base_fig(max(250, len(pm)*28), {
        "xaxis": dict(title="Duration (s)", gridcolor=BORDER, tickfont_size=10),
        "yaxis": dict(autorange="reversed", gridcolor="rgba(0,0,0,0)", tickfont_size=10),
    }))

    # Summary per driver
    summary = pm.groupby(["driver_number","full_name","team_name"]).agg(
        stops=("pit_duration","count"),
        total=("pit_duration","sum"),
        fastest=("pit_duration","min"),
    ).reset_index().sort_values("total")

    th = {"color":MUTED,"fontWeight":"400","padding":"4px 6px","fontSize":"11px","borderBottom":f"1px solid {BORDER}"}
    sum_rows = []
    for _, row in summary.iterrows():
        team = str(row.get("team_name","—"))
        sum_rows.append(html.Tr([
            html.Td(str(row.get("full_name","—")),        style={"padding":"6px","fontSize":"12px","color":"#ccc"}),
            html.Td([html.Span(style={"width":"8px","height":"8px","borderRadius":"50%",
                                       "background":tc(team),"display":"inline-block","marginRight":"6px"}),
                     html.Span(team[:18], style={"color":"#555","fontSize":"11px"})], style={"padding":"6px"}),
            html.Td(str(int(row["stops"])),               style={"padding":"6px","fontSize":"12px","textAlign":"center"}),
            html.Td(f"{row['fastest']:.1f}s",             style={"padding":"6px","fontSize":"12px","color":"#aaa","textAlign":"center"}),
            html.Td(f"{row['total']:.1f}s",               style={"padding":"6px","fontSize":"12px","color":MUTED,"textAlign":"center"}),
        ]))

    table = html.Table([
        html.Thead(html.Tr([html.Th("Driver",th), html.Th("Team",th),
                            html.Th("Stops",{**th,"textAlign":"center"}),
                            html.Th("Fastest",{**th,"textAlign":"center"}),
                            html.Th("Total Time",{**th,"textAlign":"center"})])),
        html.Tbody(sum_rows),
    ], style={"width":"100%","borderCollapse":"collapse"})

    return html.Div([
        card([ctitle("Pit Stop Durations"), mkgraph(fig)], {"marginBottom":"12px"}),
        card([ctitle("Pit Stop Summary"), table]),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Tyre Strategy
# Uses /stints API (primary) then falls back to /laps compound column
# ══════════════════════════════════════════════════════════════════════════════
def build_tyres(drivers, laps, stints_df):
    # ── Try /stints first (most reliable) ────────────────────────────────────
    sdf = pd.DataFrame()

    if not stints_df.empty and "compound" in stints_df.columns:
        sdf = stints_df.copy()
        # stints API uses lap_start / lap_end
        if "lap_start" in sdf.columns and "lap_end" in sdf.columns:
            sdf = sdf.rename(columns={"lap_start": "start_lap", "lap_end": "end_lap"})
        sdf = sdf.merge(drivers[["driver_number","full_name","team_name"]],
                        on="driver_number", how="left")
        sdf["compound"] = sdf["compound"].fillna("").astype(str).str.strip().str.upper()
        sdf = sdf[sdf["compound"].isin(VALID_COMPOUNDS)]

    # ── Fallback: derive stints from /laps compound column ────────────────────
    if sdf.empty and not laps.empty and "compound" in laps.columns:
        laps2 = laps.copy()
        laps2["compound"] = laps2["compound"].fillna("").astype(str).str.strip().str.upper()
        valid = laps2[laps2["compound"].isin(VALID_COMPOUNDS)]
        if not valid.empty:
            raw_stints = compute_tyre_stints(valid)
            if raw_stints:
                sdf = pd.DataFrame(raw_stints)
                sdf = sdf.merge(drivers[["driver_number","full_name","team_name"]],
                                on="driver_number", how="left")

    if sdf.empty:
        return card([
            ctitle("Tyre Strategy"),
            html.P("No tyre compound data available for this race.",
                   style={"color": MUTED, "fontSize": "13px", "marginBottom": "6px"}),
            html.P("OpenF1 does not have compound data for all races. "
                   "Try a different race — most 2024 races have full data.",
                   style={"color": "#555", "fontSize": "12px"}),
        ])

    sdf["full_name"] = sdf["full_name"].fillna("Unknown")
    sdf["short"]     = sdf["full_name"].apply(lambda x: short(str(x)))

    driver_order = (sdf.drop_duplicates("driver_number")
                       .sort_values("driver_number")["short"].tolist())

    # Total laps for x-axis range
    max_lap = int(sdf["end_lap"].max()) if "end_lap" in sdf.columns else 60
    if not laps.empty and "lap_number" in laps.columns:
        max_lap = max(max_lap, int(laps["lap_number"].max()))

    fig = go.Figure()
    seen = set()
    for _, row in sdf.sort_values(["driver_number","start_lap"]).iterrows():
        name     = str(row.get("short",""))
        full     = str(row.get("full_name",""))
        compound = str(row.get("compound",""))
        col      = tyc(compound)
        s_lap    = int(row["start_lap"])
        e_lap    = int(row["end_lap"])
        laps_cnt = e_lap - s_lap + 1
        show_leg = compound not in seen
        seen.add(compound)

        fig.add_trace(go.Bar(
            x=[laps_cnt],
            y=[name],
            base=[s_lap],
            orientation="h",
            name=compound,
            legendgroup=compound,
            showlegend=show_leg,
            marker=dict(color=col, line=dict(color=BG, width=1)),
            hovertemplate=(
                f"<b>{full}</b><br>"
                f"Tyre: <b>{compound}</b><br>"
                f"Laps {s_lap} – {e_lap} ({laps_cnt} laps)"
                "<extra></extra>"
            )
        ))

    h = max(380, len(driver_order) * 34)
    fig.update_layout(**base_fig(h, {
        "barmode": "stack",
        "xaxis": dict(title="Lap Number", range=[1, max_lap + 2],
                      gridcolor=BORDER, tickfont_size=10, zeroline=False),
        "yaxis": dict(categoryorder="array",
                      categoryarray=list(reversed(driver_order)),
                      gridcolor="rgba(0,0,0,0)", tickfont_size=11),
        "legend": dict(orientation="h", y=1.06, x=0, font_size=12,
                       bgcolor="rgba(0,0,0,0)", itemsizing="constant"),
        "hoverlabel": dict(bgcolor="#1a1a1a", font_size=12),
    }))

    # Compound pie
    counts = sdf.groupby("compound").size().reset_index(name="n")
    pie = go.Figure(go.Pie(
        labels=counts["compound"], values=counts["n"],
        marker_colors=[tyc(c) for c in counts["compound"]],
        textinfo="label+percent", hole=0.4, textfont_size=12,
    ))
    pie.update_layout(**base_fig(220, {"showlegend": False, "margin": dict(l=10,r=10,t=20,b=10)}))

    tyre_key = html.Div([
        html.Div([
            html.Span(style={"width":"16px","height":"16px","borderRadius":"50%",
                             "background": col, "display":"inline-block",
                             "marginRight":"10px","border":"1px solid #333"}),
            html.Span(name, style={"fontSize":"13px","color":"#ccc","fontWeight":"500"}),
        ], style={"display":"flex","alignItems":"center","marginBottom":"10px"})
        for name, col in TYRE_COLORS.items()
    ])

    return html.Div([
        card([ctitle("Tyre Strategy — All Drivers"), mkgraph(fig)], {"marginBottom":"12px"}),
        html.Div([
            card([ctitle("Compound Usage"), mkgraph(pie)]),
            card([ctitle("Tyre Key"), tyre_key]),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px"}),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Lap Times  (FIX 3)
# ══════════════════════════════════════════════════════════════════════════════
def build_laps(drivers, laps, positions):
    if laps.empty or "lap_duration" not in laps.columns:
        return card([ctitle("Lap Times"), html.P("No lap data.", style={"color":MUTED})])

    lm = laps.merge(drivers[["driver_number","full_name","team_name"]], on="driver_number", how="left")
    lm = lm.dropna(subset=["lap_duration","lap_number"])
    # Remove pit/SC laps per driver: keep laps within 110% of that driver's own fastest lap
    def filter_driver(grp):
        fastest = grp["lap_duration"].min()
        return grp[grp["lap_duration"] <= fastest * 1.10]
    lm = lm.groupby("driver_number", group_keys=False).apply(filter_driver).reset_index(drop=True)

    pos_order = (positions.sort_values("position")["driver_number"].tolist()
                 if not positions.empty else lm["driver_number"].unique().tolist())

    fig = go.Figure()
    for dn in pos_order:
        grp = lm[lm["driver_number"] == dn]
        if grp.empty: continue
        full = str(grp.iloc[0].get("full_name",""))
        name = short(full)
        team = str(grp.iloc[0].get("team_name",""))
        fig.add_trace(go.Scatter(
            x=grp["lap_number"], y=grp["lap_duration"],
            mode="lines", name=name,
            line=dict(color=tc(team), width=1.5),
            # FIX 3: use "closest" hover so clicking shows driver name
            # NOT "x unified" which causes the white floating panel bug
            hovertemplate=(
                f"<b>{full}</b><br>"
                "Lap %{x}<br>"
                "%{y:.3f}s"
                "<extra></extra>"
            )
        ))

    fig.update_layout(**base_fig(520, {
        "xaxis": dict(title="Lap", gridcolor=BORDER, tickfont_size=10),
        "yaxis": dict(title="Lap Time (s)", gridcolor=BORDER, tickfont_size=10),
        "hovermode": "closest",   # KEY FIX: this removes the white panel
        "hoverlabel": dict(bgcolor="#1a1a1a", font_size=12, namelength=-1),
        "legend": dict(orientation="h", y=-0.18, x=0, font_size=10, itemsizing="constant"),
    }))

    # Fastest lap table
    best = lm.groupby("driver_number").agg(
        fastest=("lap_duration","min"),
        full_name=("full_name","first"),
        team_name=("team_name","first"),
    ).reset_index().sort_values("fastest")
    top_t = best.iloc[0]["fastest"] if not best.empty else None

    th = {"color":MUTED,"fontWeight":"400","padding":"4px 6px","fontSize":"11px","borderBottom":f"1px solid {BORDER}"}
    fl_rows = []
    for _, row in best.iterrows():
        t   = row["fastest"]
        gap = "FASTEST" if t == top_t else f"+{t - top_t:.3f}"
        col = "#c000c0" if gap == "FASTEST" else "#ccc"
        team = str(row.get("team_name","—"))
        fl_rows.append(html.Tr([
            html.Td(str(row.get("full_name","—")),  style={"padding":"5px 6px","fontSize":"12px","color":col}),
            html.Td([html.Span(style={"width":"8px","height":"8px","borderRadius":"50%",
                                       "background":tc(team),"display":"inline-block","marginRight":"6px"}),
                     html.Span(team[:18], style={"color":"#555","fontSize":"11px"})], style={"padding":"5px 6px"}),
            html.Td(fmt_time(t), style={"padding":"5px 6px","fontSize":"12px","color":col,"textAlign":"right"}),
            html.Td(gap,         style={"padding":"5px 6px","fontSize":"11px","color":"#444","textAlign":"right"}),
        ]))

    fl_table = html.Table([
        html.Thead(html.Tr([html.Th("Driver",th), html.Th("Team",th),
                            html.Th("Best Lap",{**th,"textAlign":"right"}),
                            html.Th("Gap",{**th,"textAlign":"right"})])),
        html.Tbody(fl_rows),
    ], style={"width":"100%","borderCollapse":"collapse"})

    return html.Div([
        card([ctitle("Lap Times — All Drivers  (hover over a line to see driver name)"), mkgraph(fig)],
             {"marginBottom":"12px"}),
        card([ctitle("Fastest Laps — Ranked"), fl_table]),
    ])


# ══════════════════════════════════════════════════════════════════════════════
# TAB: Standings — shows both after-race and full-season
# ══════════════════════════════════════════════════════════════════════════════
def build_standings(st_raw):
    if not st_raw:
        return html.P("Load a race first to see standings.", style={"color":MUTED,"padding":"20px"})

    def rj(key):
        val = st_raw.get(key,"[]")
        if not val or val == "[]": return pd.DataFrame()
        try: return pd.read_json(val, orient="records")
        except: return pd.DataFrame()

    d_round  = rj("driver_round")
    c_round  = rj("constructor_round")
    d_full   = rj("driver_full")
    c_full   = rj("constructor_full")
    year      = st_raw.get("year","")
    round_num = st_raw.get("round_num","")
    race_lbl  = st_raw.get("race_label","this race")

    th = {"color":MUTED,"fontWeight":"400","padding":"4px 6px","fontSize":"11px","borderBottom":f"1px solid {BORDER}"}

    def make_driver_table(df, label):
        if df.empty:
            return card([ctitle(label),
                         html.P("No data available.", style={"color":MUTED,"fontSize":"12px"})])
        rows = []
        for _, row in df.iterrows():
            pos  = int(row["position"])
            team = str(row.get("team","—"))
            col  = RED if pos==1 else ("#c9a227" if pos==2 else ("#a05a30" if pos==3 else MUTED))
            rows.append(html.Tr([
                html.Td(str(pos),                   style={"padding":"6px","fontSize":"12px","color":col,"fontWeight":"600"}),
                html.Td(str(row.get("driver","—")), style={"padding":"6px","fontSize":"12px","color":"#ccc"}),
                html.Td([
                    html.Span(style={"width":"8px","height":"8px","borderRadius":"50%",
                                     "background":tc(team),"display":"inline-block","marginRight":"6px"}),
                    html.Span(team[:16], style={"color":"#555","fontSize":"11px"})
                ], style={"padding":"6px"}),
                html.Td(str(int(row["points"])), style={"padding":"6px","fontSize":"13px","color":TEXT,"fontWeight":"600","textAlign":"right"}),
                html.Td(str(int(row["wins"])),   style={"padding":"6px","fontSize":"12px","color":MUTED,"textAlign":"center"}),
            ]))
        table = html.Table([
            html.Thead(html.Tr([html.Th("Pos",th), html.Th("Driver",th), html.Th("Team",th),
                                html.Th("Pts",{**th,"textAlign":"right"}),
                                html.Th("Wins",{**th,"textAlign":"center"})])),
            html.Tbody(rows),
        ], style={"width":"100%","borderCollapse":"collapse"})
        return card([ctitle(label), table])

    def make_constructor_table(df, label):
        if df.empty:
            return card([ctitle(label),
                         html.P("No data available.", style={"color":MUTED,"fontSize":"12px"})])
        rows = []
        for _, row in df.iterrows():
            pos  = int(row["position"])
            team = str(row.get("team","—"))
            col  = RED if pos==1 else ("#c9a227" if pos==2 else ("#a05a30" if pos==3 else MUTED))
            rows.append(html.Tr([
                html.Td(str(pos), style={"padding":"6px","fontSize":"12px","color":col,"fontWeight":"600"}),
                html.Td([
                    html.Span(style={"width":"8px","height":"8px","borderRadius":"50%",
                                     "background":tc(team),"display":"inline-block","marginRight":"6px"}),
                    html.Span(team, style={"color":"#ccc","fontSize":"12px"})
                ], style={"padding":"6px"}),
                html.Td(str(int(row["points"])), style={"padding":"6px","fontSize":"13px","color":TEXT,"fontWeight":"600","textAlign":"right"}),
                html.Td(str(int(row["wins"])),   style={"padding":"6px","fontSize":"12px","color":MUTED,"textAlign":"center"}),
            ]))
        table = html.Table([
            html.Thead(html.Tr([html.Th("Pos",th), html.Th("Team",th),
                                html.Th("Pts",{**th,"textAlign":"right"}),
                                html.Th("Wins",{**th,"textAlign":"center"})])),
            html.Tbody(rows),
        ], style={"width":"100%","borderCollapse":"collapse"})
        return card([ctitle(label), table])

    def bar_chart(df, name_col, title, h):
        if df.empty: return no_data_fig("No data")
        colors = [tc(str(row.get("team", row.get(name_col,"")))) for _, row in df.iterrows()]
        fig = go.Figure(go.Bar(
            x=df["points"], y=df[name_col], orientation="h",
            marker_color=colors, showlegend=False,
            hovertemplate="<b>%{y}</b><br>%{x} pts<extra></extra>"
        ))
        fig.update_layout(**base_fig(h, {
            "title": dict(text=title, font=dict(size=11, color=MUTED), x=0),
            "xaxis": dict(title="Points", gridcolor=BORDER, tickfont_size=10),
            "yaxis": dict(autorange="reversed", gridcolor="rgba(0,0,0,0)", tickfont_size=10),
            "margin": dict(l=120, r=20, t=30, b=40),
        }))
        return fig

    dh = max(300, len(d_round)*26) if not d_round.empty else max(300, len(d_full)*26)
    ch = max(200, len(c_round)*26) if not c_round.empty else max(200, len(c_full)*26)

    # Section header style
    sec_hdr = {"fontSize":"14px","fontWeight":"600","color":RED,
                "marginBottom":"10px","marginTop":"0","letterSpacing":"0.3px"}

    return html.Div([

        # ── After this race ──────────────────────────────────────────────────
        html.P(f"After {race_lbl} (Round {round_num})", style=sec_hdr),
        html.Div([
            make_driver_table(d_round, f"Driver Championship — After Round {round_num}"),
            make_constructor_table(c_round, f"Constructor Championship — After Round {round_num}"),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px","marginBottom":"12px"}),

        html.Div([
            card([ctitle(f"Driver Points after Round {round_num}"),
                  mkgraph(bar_chart(d_round, "driver", "", dh))]),
            card([ctitle(f"Constructor Points after Round {round_num}"),
                  mkgraph(bar_chart(c_round, "team", "", ch))]),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px","marginBottom":"20px"}),

        # Divider
        html.Hr(style={"border":"none","borderTop":f"1px solid {BORDER}","margin":"4px 0 16px"}),

        # ── Full season ──────────────────────────────────────────────────────
        html.P(f"Full {year} Season", style=sec_hdr),
        html.Div([
            make_driver_table(d_full, f"{year} Driver Championship — Full Season"),
            make_constructor_table(c_full, f"{year} Constructor Championship — Full Season"),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px","marginBottom":"12px"}),

        html.Div([
            card([ctitle(f"{year} Driver Points — Full Season"),
                  mkgraph(bar_chart(d_full, "driver", "", dh))]),
            card([ctitle(f"{year} Constructor Points — Full Season"),
                  mkgraph(bar_chart(c_full, "team", "", ch))]),
        ], style={"display":"grid","gridTemplateColumns":"1fr 1fr","gap":"12px"}),
    ])



# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🏎️  F1 Race Dashboard v3")
    print("─" * 35)
    print("Open: http://127.0.0.1:8050\n")
    app.run(debug=True)