"""CST jury demo: pharmacy deliveries in Zurich via the freight funicular + city hub, against a direct truck.
Start:  ./demo/start.sh      Every number comes from the team engine (model/), nothing is typed by hand.

Never blocks: a slider that needs new route plans hands the solving to a background process; the page keeps the
previous routes (with the new cost inputs) on screen and refreshes by itself when the plans arrive."""
import json
import math
import multiprocessing as mp
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import roads  # noqa: E402
import twin  # noqa: E402

st.set_page_config(page_title="CST · Funicular or truck", layout="wide",
                   initial_sidebar_state="expanded")
D = engine.DEFAULTS
VEH = list(engine.params.VEHICLES)

# ------------------------------------------------------------------ look and feel
INK, INK2, LINE, SURF = "#191919", "#666666", "#e6e8eb", "#f6f7f9"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
TRUCK, CST = ORANGE, BLUE                      # one colour per chain, on every chart
GOOD, BAD = "#0a7d32", "#c62828"
FONT = "Inter, -apple-system, Segoe UI, sans-serif"
st.markdown(f"""
<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"]
  {{visibility:hidden;height:0}}
/* never grey the page out while the script reruns */
[data-stale="true"], .stale-element {{opacity:1 !important; filter:none !important; transition:none !important}}
.block-container {{padding-top:2.6rem; padding-bottom:2rem; max-width:1480px}}
.apptitle {{font-size:2rem; font-weight:750; letter-spacing:-.015em; color:{INK}; line-height:1.15}}
.appsub {{font-size:.95rem; color:{INK2}; margin:.15rem 0 .4rem}}
/* tabs: big, at the top */
[role="tablist"] {{gap:4px; border-bottom:1px solid {LINE}; margin-bottom:.7rem}}
[data-testid="stTab"] {{padding:12px 22px !important; border-radius:10px 10px 0 0}}
[data-testid="stTab"] p {{font-size:1.12rem !important; font-weight:650 !important; word-spacing:.15em}}
[data-testid="stTab"][aria-selected="true"] {{background:#eef4fd}}
[data-testid="stTab"]:hover {{background:{SURF}}}
/* KPI cards: one grid, identical boxes */
.kpis {{display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); gap:12px; margin:.4rem 0 1rem}}
.kpis.four {{grid-template-columns:repeat(4, minmax(0, 1fr))}}
.kpis.three {{grid-template-columns:repeat(3, minmax(0, 1fr)); max-width:1080px}}
.kpis.two {{grid-template-columns:repeat(2, minmax(0, 1fr)); max-width:720px}}
.kpi {{background:#fff; border:1px solid {LINE}; border-radius:14px; padding:14px 16px; height:118px;
       overflow:hidden; display:flex; flex-direction:column; justify-content:space-between}}
.kpi .lbl {{color:{INK2}; font-size:.74rem; font-weight:650; text-transform:uppercase; letter-spacing:.06em;
            white-space:nowrap; overflow:hidden; text-overflow:ellipsis}}
.kpi .val {{color:{INK}; font-size:clamp(1.2rem, 2.2vw, 2.05rem); font-weight:750; line-height:1.1; white-space:nowrap}}
.kpi .unit {{color:{INK2}; font-size:clamp(.65rem, .9vw, .85rem); font-weight:500; margin-left:4px}}
.kpi .sub {{color:{INK2}; font-size:.8rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}}
.kpi.pos {{border-top:4px solid {GOOD}}} .kpi.pos .val {{color:{GOOD}}}
.kpi.neg {{border-top:4px solid {BAD}}} .kpi.neg .val {{color:{BAD}}}
.kpi.cst {{border-top:4px solid {BLUE}}} .kpi.cst .val {{color:{BLUE}}}
.kpi.ass {{border-top:4px solid #b88a00}} .kpi.ass .val {{color:#8a6700}}
.kpi .vs {{color:{INK2}; font-size:.8rem; font-weight:500; margin:0 8px}}
.delta {{display:inline-block; padding:1px 8px; border-radius:999px; font-size:.78rem; font-weight:700}}
.delta.good {{background:#e3f4e8; color:{GOOD}}} .delta.bad {{background:#fde8e8; color:{BAD}}}
.legend {{font-size:.84rem; color:{INK2}; margin:.1rem 0 .3rem}}
.sw {{display:inline-block; width:11px; height:11px; border-radius:3px; margin:0 6px 0 14px; vertical-align:-1px}}
.ct {{font-size:1.3rem; font-weight:750; color:{INK}; margin:.9rem 0 .15rem; letter-spacing:-.01em}}
.cs {{font-size:.92rem; color:{INK2}; margin:0 0 .4rem; max-width:720px; line-height:1.4}}
.ct.small {{font-size:1.02rem; margin-top:.3rem}}
/* map tour list */
.tourhead {{font-size:.8rem; font-weight:650; color:{INK2}; text-transform:uppercase; letter-spacing:.05em;
            margin:.2rem 0 .5rem}}
.tour {{border:1px solid {LINE}; border-radius:10px; padding:8px 12px; margin-bottom:6px; background:#fff}}
.tour.off {{opacity:.45}}
.tour .sw {{margin:0 8px 0 0; width:12px; height:12px; border-radius:50%}}
.tour .tm {{float:right; color:{INK2}; font-size:.85rem}}
.tour .tn {{color:{INK2}; font-size:.82rem; margin:2px 0 0 20px}}
/* sources */
.srchead {{font-size:1.02rem; font-weight:700; color:{INK}; margin:1rem 0 .5rem}}
.srcgrid {{display:grid; grid-template-columns:repeat(auto-fill, minmax(240px, 1fr)); gap:10px}}
.src {{border:1px solid {LINE}; border-radius:12px; padding:12px 14px; background:#fff}}
.src .sl {{font-size:.8rem; color:{INK2}}}
.src .sv {{font-size:1.08rem; font-weight:700; color:{INK}; margin:3px 0 8px}}
.badge {{display:inline-block; font-size:.72rem; font-weight:700; padding:2px 8px; border-radius:999px}}
.badge.cst {{background:#e7f0fc; color:#1b5fae}} .badge.ass {{background:#f6efd9; color:#7a5b00}}
/* twin event log */
.ev {{border-left:3px solid {LINE}; padding:6px 10px; margin-bottom:6px; font-size:.88rem; color:{INK};
       background:#fff; border-radius:0 8px 8px 0}}
.ev .et {{font-weight:700; margin-right:8px; font-variant-numeric:tabular-nums}}
.ev.outage {{border-left-color:{BAD}}} .ev.resume {{border-left-color:{GOOD}}}
.ev.late {{border-left-color:{ORANGE}}} .ev.ok {{border-left-color:{GOOD}}} .ev.more {{color:{INK2}}}
.busy {{position:fixed; bottom:22px; right:24px; z-index:1000; max-width:560px; background:#fff8e6;
        border:1px solid #f2d38a; color:#6b4e00; border-radius:10px; padding:8px 14px; font-size:.88rem;
        box-shadow:0 6px 20px rgba(0,0,0,.12)}}
.busy .dot {{display:inline-block; width:8px; height:8px; border-radius:50%; background:{YELLOW}; margin-right:8px;
             animation:pulse 1s infinite}}
@keyframes pulse {{0%{{opacity:.3}} 50%{{opacity:1}} 100%{{opacity:.3}}}}
[data-testid="stSidebar"] {{background:{SURF}}}
</style>""", unsafe_allow_html=True)


def kpi(label, value, unit="", sub="", cls=""):
    """One KPI card. cls: pos (green), neg (red), cst / ass (source colours) or empty (neutral)."""
    return (f'<div class="kpi {cls}"><div class="lbl">{label}</div>'
            f'<div class="val">{value}<span class="unit">{unit}</span></div><div class="sub">{sub}</div></div>')


def delta(v, unit, good_if_negative=True):
    good = (v < 0) == good_if_negative
    return f'<span class="delta {"good" if good else "bad"}">{v:+.1f} {unit}</span>'


def title(t, sub=""):
    st.markdown(f'<div class="ct">{t}</div>' + (f'<div class="cs">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def chain_legend():
    st.markdown(f'<div class="legend"><span class="sw" style="background:{TRUCK};margin-left:0"></span>Direct truck'
                f'<span class="sw" style="background:{CST}"></span>CST: funicular + city hub</div>',
                unsafe_allow_html=True)


def layout(fig, height, **kw):
    kw.setdefault("showlegend", False)
    fig.update_layout(height=height, margin=dict(l=0, r=10, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family=FONT, color=INK, size=12), **kw)
    return fig


def show(fig):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def hhmm(h):
    m = int(round(h * 60))
    return f"{m // 60:02d}:{m % 60:02d}"


QUARTERS = [x / 4 for x in range(0, 24 * 4 + 1)]
# inputs that change costs only, never the route plans (checked by test_demo.py)
COST_ONLY = ("main_haul_price", "staff_wage", "rent_level", "handling_level", "cool_box", "min_crew",
             "chilled_share", "restock_fee", "days", "food_cover")
SHORT = dict(road_km="distance", eup_per_stop="EUP per pharmacy", active_share="share delivered", restocks="restocks",
             food="fresh food", site="hub site", shippers="wholesalers", window_start="window", window_end="window",
             service_fixed="time per stop", service_per_eup="unload time", restock_prob="restock share",
             restock_deadline="restock deadline", road_fleet="truck fleet", hub_fleet="CST fleet",
             night_ban_end="night ban", v_urban="urban speed", v_highway="motorway speed", circuity="circuity",
             max_shift="shift", prep_h="preparation", unload_min="unloading", move_min="pallet move",
             hub_dwell="dwell", m2_per_eup="area per EUP", m2_per_vehicle="area per vehicle",
             temp_vehicle="chilled vehicles", food_eup_per_stop="food EUP", food_share="stores served",
             food_window_start="food window", food_window_end="food window")


# ------------------------------------------------------------------ engine access (cache + background solver)
@st.cache_resource
def solve_cache():
    return engine.SolveCache(strict=True)


@st.cache_resource
def workers():
    return dict(pool=ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn")),
                jobs={}, tries={}, lock=threading.Lock(), mtime=0.0, curve_base=None, curve={}, curve_tried=set())


CACHE, W = solve_cache(), workers()


def skey(s):
    return json.dumps(s, sort_keys=True, default=list)


class Missing(Exception):
    """Route plans for this state are not cached yet."""


def compute(s):
    """Engine result for state s from cached plans only; raises Missing otherwise. Matched by name: Streamlit can
    reload engine.py while the cached SolveCache still raises the class of the first import."""
    with W["lock"]:
        try:
            return engine.scenario(s, CACHE)
        except Exception as e:
            if type(e).__name__ == "MissingSolve":
                raise Missing from e
            raise


def harvest():
    """Merge finished background solves (and plans precomputed by other processes) into the page cache."""
    with W["lock"]:
        f = engine.CACHE_FILE
        if f.exists() and f.stat().st_mtime != W["mtime"]:
            mt = f.stat().st_mtime
            engine.merge(CACHE.data, json.loads(f.read_text()))
            W["mtime"] = mt
        done = [(k, f) for k, (f, _t0, _s) in W["jobs"].items() if f.done()]
        done += [(None, f) for f in W["curve"].values() if f.done()]
        W["curve"] = {km: f for km, f in W["curve"].items() if not f.done()}
        for k, fut in done:
            if k is not None:
                del W["jobs"][k]
            if fut.cancelled():
                continue
            try:
                new = fut.result()
            except Exception as e:  # noqa: BLE001
                W.setdefault("errors", {})[k] = repr(e)
                continue
            if engine.merge(CACHE.data, new):
                CACHE.dirty = True
                CACHE.save()
                W["mtime"] = engine.CACHE_FILE.stat().st_mtime


def submit(s):
    k = skey(s)
    if k not in W["jobs"]:
        for f in W["curve"].values():              # the slider the user just moved goes first
            f.cancel()
        W["curve_base"] = None
        W["tries"][k] = W["tries"].get(k, 0) + 1
        W["jobs"][k] = (W["pool"].submit(engine.solve_missing, s, dict(CACHE.data)), time.time(), s)
    return k


def fill_curve(s, have):
    """Route, in the background, the distances the curve lacks for these settings (after the main job)."""
    base = skey({k: v for k, v in s.items() if k not in ("main_haul_price", "road_km")})
    if W["curve_base"] != base:
        for f in W["curve"].values():
            f.cancel()
        W["curve_base"], W["curve"], W["curve_tried"] = base, {}, set()
    for km in range(10, 125, 5):
        if km not in have and km not in W["curve"] and km not in W["curve_tried"]:
            W["curve_tried"].add(km)                 # one attempt per distance and setting: no retry loop
            W["curve"][km] = W["pool"].submit(engine.solve_missing, dict(s, road_km=float(km), food=False),
                                             dict(CACHE.data))


def solve_now(s):
    """Blocking fallback (first page load with a stale cache, or a worker failing twice)."""
    with W["lock"], st.spinner("Routing the tours with OR-Tools…"):
        CACHE.strict = False
        try:
            return engine.scenario(s, CACHE)
        finally:
            CACHE.strict = True


@st.cache_resource
def site_rows(with_food):
    rows, _ = engine.sites(engine.build_params(dict(D, food=with_food)), with_food)
    return [(r["id"], r["name"] or "unnamed plot", r["zone"], r["d_max_km"], r["eligible"]) for r in rows]


@st.cache_data(max_entries=64, show_spinner=False)
def distance_curve(state_json, n_plans):
    """Max funicular price for every distance already routed with these settings (pharmacies, morning round)."""
    s = json.loads(state_json)
    pts = []
    for km in range(10, 125, 5):
        try:
            res = compute(dict(s, road_km=float(km), food=False))["res"]
        except Exception:  # noqa: BLE001  (not routed yet, or infeasible at that distance: just no point)
            continue
        pts.append((km, res["max_main_haul_eup"], res["road_eup"], res["road_eup"] - res["max_main_haul_eup"]))
    return pts


# ------------------------------------------------------------------ parameters (every engine input)
if "init" not in st.session_state or st.session_state.get("reset"):
    for k, v in D.items():
        st.session_state[k] = list(v) if isinstance(v, tuple) else v
    st.session_state["init"] = True
    st.session_state["reset"] = False

with st.sidebar:
    st.markdown("### Scenario")
    if st.button("↺  Reset to engine defaults", use_container_width=True):
        st.session_state["reset"] = True
        st.rerun()

    with st.expander("Headline levers", expanded=True):
        st.slider("Funicular price charged by CST (CHF/EUP)", 0.0, 120.0, step=1.0, key="main_haul_price",
                  help="[ASS] The main haul. The headline shows the highest price that still beats the truck.")
        st.slider("Distance consolidation hub → Zurich (km)", 10.0, 120.0, step=5.0, key="road_km",
                  help="[CST handbook] 50 km. Same distance for the truck and the funicular.")
        st.select_slider("Pallets (EUP) per pharmacy per day", [0.5, 1.0, 1.5, 2.0, 2.5, 3.0], key="eup_per_stop",
                         help="[ASS] 1 EUP = 2 roll containers [CST 5]. The engine works in whole roll containers.")
        st.slider("Share of the 101 pharmacies delivered", 0.1, 1.0, step=0.05, key="active_share",
                  help="[ASS] OpenStreetMap: 101 pharmacies in Zurich city.")
        st.slider("Extra restock rounds per day", 0, 5, key="restocks",
                  help="[ASS] Same-day deliveries that do not happen today, possible because the line runs all day.")
        st.toggle("Add fresh food for supermarkets", key="food",
                  help="[ASS] 174 supermarkets and markets (OSM), on the pharmacy vans when there is room.")
        rows = site_rows(st.session_state["food"])
        labels = {i: f"{n} · {z}, ≤{d:.1f} km{'' if ok else ' · not fair/too small'}" for i, n, z, d, ok in rows}
        st.selectbox("City hub site (real plots, OSM)", [x[0] for x in rows], key="site",
                     format_func=lambda i: labels.get(i, i),
                     help="Ranked like the engine: fair (max distance) and big enough first, then annual cost.")

    with st.expander("Demand and service"):
        st.slider("Wholesalers sharing the tours", 1, 3, key="shippers", help="[ASS] Bundling: more shippers, same addresses.")
        st.select_slider("Delivery window opens", QUARTERS[16:40], key="window_start", format_func=hhmm, help="[ASS]")
        st.select_slider("Delivery window closes", QUARTERS[20:48], key="window_end", format_func=hhmm,
                         help="[ASS] before opening")
        st.slider("Fixed time per stop (min)", 1.0, 20.0, step=1.0, key="service_fixed",
                  help="[ASS] delivery, signature, GDP check")
        st.slider("Unloading time per EUP (min)", 1.0, 15.0, step=1.0, key="service_per_eup", help="[ASS]")
        st.slider("Restock: share of pharmacies asking per round", 0.05, 0.8, step=0.05, key="restock_prob", help="[ASS]")
        st.slider("Restock: price paid per delivery (CHF)", 10.0, 150.0, step=5.0, key="restock_fee",
                  help="[CST 1] proxy: Swiss Post 2-hour window, 50 CHF")
        st.slider("Restock: delivered within (h)", 2.0, 6.0, step=0.5, key="restock_deadline", help="[ASS]")
        st.slider("Operating days per year", 250, 310, step=5, key="days", help="[ASS] Mon-Sat = 300")

    with st.expander("Network and vehicles"):
        st.multiselect("Truck benchmark fleet", VEH, key="road_fleet", help="[CST 1, 2] ASTAG rates incl. driver")
        st.multiselect("CST last-mile fleet", VEH, key="hub_fleet", help="[CST 2]; e-cargo bike [ASS]")
        st.select_slider("Night ban > 3.5 t ends at", QUARTERS[0:29], key="night_ban_end", format_func=hhmm,
                         help="[CST 1] 22:00-05:00, applies to pharmacy trucks. Fresh food is already exempt in the model (VRV art. 91a lett. g), so its own trucks may leave at night.")
        st.slider("Average urban speed (km/h)", 10.0, 40.0, step=1.0, key="v_urban", help="[ASS]")
        st.slider("Motorway speed incl. ramps (km/h)", 50.0, 90.0, step=5.0, key="v_highway", help="[ASS]")
        st.slider("Road km / straight-line km", 1.1, 1.7, step=0.05, key="circuity", help="[ASS] 1.2-1.4 typical")
        st.slider("Maximum shift (h)", 6.0, 12.0, step=0.5, key="max_shift", help="[ASS] OLR 1")
        st.slider("Paid preparation per tour (h)", 0.0, 2.0, step=0.25, key="prep_h", help="[ASS]")

    with st.expander("City hub"):
        st.slider("Rent level within the zone band", 0.0, 1.0, step=0.1, key="rent_level",
                  help="[CST 3] city edge 110-150, inner city 150-260 CHF/m²/year")
        st.slider("Handling cost level (range A)", 0.0, 1.0, step=0.1, key="handling_level", help="[CST 4]")
        st.slider("Hub staff gross wage (CHF/year)", 45000, 85000, step=500, key="staff_wage",
                  help="[CST 8] median 58,300")
        st.slider("Unloading one CST container (min)", 0.5, 6.0, step=0.5, key="unload_min", help="[ASS]")
        st.slider("One pallet move (min)", 1.0, 8.0, step=0.5, key="move_min", help="[ASS]")
        st.slider("Minimum crew always present", 0, 4, key="min_crew", help="[ASS] 03:00-08:00")
        st.slider("Dwell time in hub (min)", 10.0, 120.0, step=5.0, key="hub_dwell", help="[ASS]")
        st.slider("Floor area per EUP per day (m²)", 2.0, 10.0, step=0.5, key="m2_per_eup", help="[ASS]")
        st.slider("Floor area per vehicle (m²)", 20.0, 80.0, step=5.0, key="m2_per_vehicle", help="[ASS]")

    with st.expander("Cold chain"):
        st.slider("Share at 2-8 °C", 0.0, 0.5, step=0.05, key="chilled_share", help="[ASS] insulin, vaccines, biologics")
        st.toggle("All vehicles temperature-controlled (GDP)", key="temp_vehicle", help="[CST 1] +20% vehicle rate")
        st.slider("Cool box per chilled EUP on the funicular (CHF)", 0.0, 30.0, step=1.0, key="cool_box",
                  help="[ASS] the CST container is not refrigerated")

    with st.expander("Fresh food (when switched on)"):
        st.select_slider("Food EUP per store per day", [0.5, 1.0, 1.5, 2.0, 3.0, 4.0], key="food_eup_per_stop",
                         help="[ASS]")
        st.slider("Share of stores served", 0.1, 1.0, step=0.05, key="food_share", help="[ASS]")
        st.select_slider("Food window opens", QUARTERS[12:36], key="food_window_start", format_func=hhmm, help="[ASS]")
        st.select_slider("Food window closes", QUARTERS[20:44], key="food_window_end", format_func=hhmm, help="[ASS]")
        st.slider("Insulated cover per food EUP (CHF)", 0.0, 15.0, step=0.5, key="food_cover", help="[ASS]")
    st.caption("[CST] = CST Data Pack · [ASS] = our assumption (see each ⓘ)")

wanted = {k: st.session_state[k] for k in D}
problems = []
if not wanted["road_fleet"]:
    problems.append("Pick at least one vehicle for the truck benchmark.")
if not wanted["hub_fleet"]:
    problems.append("Pick at least one vehicle for the CST last mile.")
if wanted["window_end"] <= wanted["window_start"] or wanted["food_window_end"] <= wanted["food_window_start"]:
    problems.append("A delivery window closes before it opens.")
if problems:
    for msg in problems:
        st.error(msg)
    st.stop()

# ------------------------------------------------------------------ result for the wanted state, never blocking
harvest()
pending = None
try:
    out, state = compute(wanted), wanted
except Missing:
    k = skey(wanted)
    last = st.session_state.get("last")
    if W["tries"].get(k, 0) >= 2 and k not in W["jobs"] or last is None:
        out, state = solve_now(wanted), wanted          # rare: no previous result to show, or worker failed twice
    else:
        pending = submit(wanted)
        state = dict(last, **{c: wanted[c] for c in COST_ONLY})   # previous routes, new cost inputs
        try:
            out = compute(state)
        except Missing:
            out, state = compute(last), last
st.session_state["last"] = {k: v for k, v in state.items()}
curve = distance_curve(skey({k: v for k, v in state.items() if k != "main_haul_price"}), len(CACHE.data))
if not pending and len(curve) < 23:
    fill_curve(state, {c[0] for c in curve})

res, h, r, row, p, food = out["res"], out["h"], out["r"], out["row"], out["p"], out["food"]
b = engine.breakdown(out)
price = state["main_haul_price"]
road = res["road_eup"]
max_mh = res["max_main_haul_eup"]
cst_ex = road - max_mh
cst = cst_ex + price
eup = res["eup_day"]
rs_eup = res["restock_eup_day"]
fd_eup = food["food_eup_day"] if food else 0.0
line_eup = eup + rs_eup + fd_eup
margin_day = res["margin_day_chf"] + (food["max_main_haul_eup"] * fd_eup if food else 0.0)
saving_day = margin_day - price * line_eup
breakeven_all = margin_day / line_eup if line_eup else 0.0
trucks = res["road_trucks"] + (food["road_trucks"] if food else 0)
site_name = row["name"] or "unnamed plot"
co2_road = res["road_co2_kg_eup"] * eup
co2_hub = res["hub_co2_kg_eup"] * eup
co2_rs = res["restock_co2_kg_day"]                 # restocks are new deliveries: CST only, they add CO2
co2_fd_road = food["road_co2_kg_day"] if food else 0.0
co2_fd_hub = food["hub_co2_kg_day"] if food else 0.0
co2_saved_t = (co2_road - co2_hub - co2_rs + co2_fd_road - co2_fd_hub) / 1000

ORIGIN_CST, ORIGIN_TRUCK = (row["lat"], row["lon"]), tuple(p.city_entry)


def tour_paths(ch, origin):
    """(ORS profile, [[lon, lat], ...]) per tour: origin → stops → origin."""
    return [(roads.profile_for(rt["vehicle"]),
             [[q[1], q[0]] for q in [origin] + [ch["xy"][n] for n in rt["nodes"]] + [origin]]) for rt in ch["routes"]]


PATHS = {"cst": tour_paths(h, ORIGIN_CST), "truck": tour_paths(r, ORIGIN_TRUCK)}
roads.prefetch(PATHS["cst"] + PATHS["truck"])          # background: the map shows straight lines until they arrive
ROADS_SEEN = roads.count()

# ------------------------------------------------------------------ header + tabs (tabs first, as on any app)
st.markdown('<div class="apptitle">Funicular or truck?</div>'
            '<div class="appsub">What it costs to deliver one pallet (EUP) to Zurich\'s pharmacies · CHF, full cost'
            '</div>', unsafe_allow_html=True)


@st.fragment(run_every=0.5 if pending else (1.5 if (W["curve"] or roads.pending()) else None))
def busy_banner():
    """Floating note while new route plans are solved in the background; reruns the page when they arrive.
    Always rendered at the same place (empty when idle), so the page layout never shifts."""
    if not pending:
        if any(f.done() for f in W["curve"].values()) or roads.count() != ROADS_SEEN:
            st.rerun(scope="app")
        return
    job = W["jobs"].get(pending)
    if job is None or job[0].done():
        st.rerun(scope="app")
    diff = sorted({SHORT.get(c, c) for c in D if c not in COST_ONLY and wanted[c] != state[c]})
    st.markdown(f'<div class="busy"><span class="dot"></span>Routing new tours for <b>{", ".join(diff)}</b> · '
                f'{time.time() - job[1]:.0f} s · the page shows the previous routes until then, keep moving the '
                f'sliders</div>', unsafe_allow_html=True)


busy_banner()
if res["unserved"] or (food and food["unserved"]):
    st.warning(f"{res['unserved'] + (food['unserved'] if food else 0)} stops cannot be served in their window "
               "with these settings: costs cover the served stops only.")

t_over, t_cost, t_env, t_map, t_day, t_twin, t_rs, t_food, t_src = st.tabs(
    ["Overview", "Costs", "Environment", "Map", "Day plan", "Digital twin", "Restocks", "Fresh food", "Sources"],
    key="view")


def waterfall(total, steps, end_label, colour_end):
    """Truck cost (orange) − each CST cost (grey) = what is left for the funicular (green/red). Plain bars, so each
    bar gets its own colour."""
    labels = ["Direct<br>truck"] + [s_[0].replace(" ", "<br>", 1) for s_ in steps] + [end_label.replace(" ", "<br>", 1)]
    end = total - sum(v for _, v in steps)
    bases, heights, run = [0.0], [total], total
    for _, v in steps:
        run -= v
        bases.append(run)
        heights.append(v)
    bases.append(0.0)
    heights.append(end)
    colours = [TRUCK] + ["#c9ced4"] * len(steps) + [colour_end]
    texts = [f"{total:.1f}"] + [f"−{v:.1f}" for _, v in steps] + [f"{end:+.1f}"]
    fig = go.Figure(go.Bar(x=labels, y=heights, base=bases, marker=dict(color=colours, cornerradius=3),
                           text=texts, textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}: %{text} CHF/EUP<extra></extra>"))
    layout(fig, 340, bargap=0.25, yaxis=dict(ticksuffix=" CHF", gridcolor=LINE, zeroline=True, zerolinecolor=INK2),
           xaxis=dict(tickfont=dict(size=11), tickangle=0))
    fig.update_layout(margin=dict(l=0, r=10, t=28, b=0))
    return fig


def pair(title_, unit, v_truck, v_cst, fmt="{:.0f}"):
    """Mini comparison: one bar per chain, value at the end."""
    fig = go.Figure(go.Bar(y=["Truck", "CST"], x=[v_truck, v_cst], orientation="h",
                           marker=dict(color=[TRUCK, CST], cornerradius=4),
                           text=[fmt.format(v_truck), fmt.format(v_cst)], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.1f} " + unit + "<extra></extra>"))
    layout(fig, 130, xaxis=dict(visible=False, range=[0, max(v_truck, v_cst, 1e-9) * 1.3]),
           yaxis=dict(autorange="reversed", tickfont=dict(size=12)), bargap=0.35)
    st.markdown(f'<div class="ct small">{title_}</div><div class="cs">{unit}</div>', unsafe_allow_html=True)
    show(fig)


def sign_cls(good):
    return "pos" if good else "neg"


# ------------------------------------------------------------------ Overview
with t_over:
    wins = price <= max_mh
    cards = [
        kpi("Max CST price", f"{max_mh:+.1f}", "CHF/EUP",
            f"margin {max_mh - price:+.1f} at your {price:.0f} CHF", cls=sign_cls(wins)),
        kpi("Truck cost", f"{road:.1f}", "CHF/EUP", f"{len(r['routes'])} diesel trucks, {state['road_km']:.0f} km"),
        kpi("CST cost", f"{cst:.1f}", "CHF/EUP", f"{cst - road:+.1f} vs truck", cls=sign_cls(cst <= road)),
        kpi("Shipper saving", f"{saving_day / 1000:+.1f}", "kCHF/day",
            f"{saving_day * state['days'] / 1e6:+.2f} MCHF per year", cls=sign_cls(saving_day >= 0)),
        kpi("Trucks avoided", f"{trucks}", "per day", f"−{co2_saved_t:.1f} t CO₂ per day", cls="pos"),
    ]
    st.markdown('<div class="kpis">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    if state["restocks"] or food:
        st.caption(f"Cards = pharmacies, morning round. Whole day incl. "
                   f"{'restocks' if state['restocks'] else ''}{' and ' if state['restocks'] and food else ''}"
                   f"{'fresh food' if food else ''}: max price {breakeven_all:+.1f} CHF/EUP.")

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        title("How much can CST charge for the funicular?", "Start from what the truck costs per pallet and subtract every "
              "other cost of the CST chain. What is left (last bar) is the highest funicular price at which CST still "
              "beats the truck.")
        steps = [("Last mile (e-trucks)", res["lastmile_eup"]), ("Hub handling", res["handling_eup"]),
                 ("Hub space", res["hub_space_eup"]), ("Cool boxes", res["cool_box_eup"]),
                 ("Min. crew", res["hub_crew_extra_eup"])]
        fig = waterfall(road, [s for s in steps if s[1] > 0.005], "Max funicular price", GOOD if wins else BAD)
        fig.add_hline(y=price, line=dict(color=INK2, width=1.5, dash="dash"),
                      annotation_text=f"your price {price:.0f}", annotation_position="top right",
                      annotation_font=dict(color=INK2, size=11))
        show(fig)
    with right:
        title("Does CST beat the truck at every distance?", "Highest funicular price (blue line) for each distance between "
              "the consolidation hub and Zurich. Green: CST is cheaper at your price. Red: the truck is cheaper.")
        fig = go.Figure()
        if curve:
            xs, ys = [c[0] for c in curve], [c[1] for c in curve]
            for side, colour in ((max, "rgba(10,125,50,0.14)"), (min, "rgba(198,40,40,0.12)")):
                fig.add_scatter(x=xs, y=[price] * len(xs), mode="lines", line=dict(width=0), hoverinfo="skip")
                fig.add_scatter(x=xs, y=[side(y, price) for y in ys], mode="lines", line=dict(width=0),
                                fill="tonexty", fillcolor=colour, hoverinfo="skip")
            fig.add_scatter(x=xs, y=ys, mode="lines+markers", line=dict(color=CST, width=2.5),
                            marker=dict(size=6, color=CST, line=dict(color="white", width=1.5)),
                            customdata=[[c[2], c[3]] for c in curve],
                            hovertemplate="<b>%{x} km</b><br>max price %{y:+.1f} CHF/EUP<br>"
                                          "truck %{customdata[0]:.1f} · CST before price %{customdata[1]:.1f}"
                                          "<extra></extra>")
        fig.add_hline(y=price, line=dict(color=INK2, width=1.5, dash="dash"))
        fig.add_scatter(x=[state["road_km"]], y=[max_mh], mode="markers+text", text=[f"  {max_mh:+.1f}"],
                        textposition="middle right", textfont=dict(size=13, color=INK),
                        marker=dict(size=14, color=GOOD if wins else BAD, line=dict(color="white", width=2)),
                        hoverinfo="skip")
        fig.add_annotation(x=1, y=price, xref="paper", text=f"your price {price:.0f}", showarrow=False, yshift=9,
                           xanchor="right", font=dict(color=INK2, size=11))
        layout(fig, 340, xaxis=dict(ticksuffix=" km", gridcolor=LINE, range=[5, 125]),
               yaxis=dict(ticksuffix=" CHF", gridcolor=LINE, zeroline=True, zerolinecolor=INK2))
        show(fig)
        if len(curve) < 23 and W["curve"]:
            st.caption(f"{len(curve)} of 23 distances routed with these settings, the rest is being added in the "
                       "background")
    title("Truck vs CST in one day", "Same pharmacies, same morning: what each chain needs on the road.")
    chain_legend()
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        pair("Vehicles needed", "per morning round", len(r["routes"]), len(h["routes"]))
    with c2:
        pair("Kilometres driven", "per day, incl. the motorway for the truck", r["km"], h["km"])
    with c3:
        pair("CO₂ emitted", "kg CO₂-eq per day, vehicle life cycle (mobitool v3.1, ewz power mix)", co2_road, co2_hub, "{:.0f}")
    with c4:
        pair("Time to the pharmacy", "minutes from the consolidation hub", res["road_lead_min"], res["hub_lead_min"])

# ------------------------------------------------------------------ Costs
with t_cost:
    title("What one pallet costs: truck vs CST", "Each colour is one cost item, in CHF per pallet (pharmacy morning "
          "round). Hover a segment to see where the number comes from.")
    rp, hp = b["road"], b["hub"]
    groups = [
        ("Vehicles: km + driver", BLUE, "[CST 2] ASTAG rates incl. driver", rp["km"] + rp["hours"], hp["km"] + hp["hours"]),
        ("Night + chilled", ORANGE, "[CST 1] chilled +20%, night +25% on driver; cool boxes [ASS]",
         rp["night"] + rp["cold"], hp["night"] + hp["cold"] + b["cool_box"]),
        ("Road surcharges", AQUA, "[CST 1] congestion 7.28%, diesel 8%", rp["surcharges"], hp["surcharges"]),
        ("Hub: handling, space, crew", YELLOW, "[CST 3, 4, 8]; crew [ASS]", 0.0, b["handling"] + b["space"] + b["crew"]),
        ("Funicular price", MAGENTA, "[ASS] slider", 0.0, price),
    ]
    fig = go.Figure()
    for label, colour, tag, vr, vh in groups:
        fig.add_bar(y=["CST chain", "Direct truck"], x=[vh, vr], name=label, orientation="h",
                    marker=dict(color=colour, line=dict(color="white", width=2)), customdata=[tag, tag],
                    hovertemplate="<b>%{y}</b><br>" + label + ": %{x:.1f} CHF/EUP<br><i>%{customdata}</i><extra></extra>")
    for k_, tot in (("Direct truck", road), ("CST chain", cst)):
        fig.add_annotation(y=k_, x=tot, text=f"<b>{tot:.1f}</b>", showarrow=False, xanchor="left", xshift=8,
                           font=dict(size=15, color=INK))
    layout(fig, 250, barmode="stack", bargap=0.35, showlegend=True,
           legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0, traceorder="normal"),
           xaxis=dict(ticksuffix=" CHF", gridcolor=LINE, zeroline=False, range=[0, max(road, cst) * 1.13]))
    fig.update_layout(margin=dict(l=0, r=50, t=40, b=0))
    show(fig)

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        title("How much do the shippers save per day?", "Depends on the funicular price CST charges (whole day, all goods). "
              "Above zero the shippers save money; the dotted line is the break-even price.")
        xs = list(range(0, 121, 2))
        ys = [(margin_day - x * line_eup) / 1000 for x in xs]
        fig = go.Figure()
        fig.add_scatter(x=xs, y=[max(y, 0) for y in ys], fill="tozeroy", fillcolor="rgba(10,125,50,0.10)",
                        line=dict(width=0), hoverinfo="skip")
        fig.add_scatter(x=xs, y=[min(y, 0) for y in ys], fill="tozeroy", fillcolor="rgba(198,40,40,0.08)",
                        line=dict(width=0), hoverinfo="skip")
        fig.add_scatter(x=xs, y=ys, mode="lines", line=dict(color=CST, width=2.5),
                        hovertemplate="price %{x} CHF/EUP → saving %{y:+.1f} kCHF/day<extra></extra>")
        fig.add_scatter(x=[price], y=[saving_day / 1000], mode="markers+text", text=[f"  {saving_day / 1000:+.1f}"],
                        textposition="middle right", marker=dict(size=13, color=INK, line=dict(color="white", width=2)),
                        hoverinfo="skip")
        fig.add_vline(x=breakeven_all, line=dict(color=INK2, width=1, dash="dot"),
                      annotation_text=f"break-even {breakeven_all:.1f}", annotation_font=dict(size=11, color=INK2))
        layout(fig, 300, xaxis=dict(ticksuffix=" CHF", gridcolor=LINE), yaxis=dict(ticksuffix=" k", gridcolor=LINE,
                                                                                   zeroline=True, zerolinecolor=INK2))
        show(fig)
    with right:
        title("The same costs in numbers", "CHF per pallet")
        rows_ = [("Vehicles: km + driver", rp["km"] + rp["hours"], hp["km"] + hp["hours"]),
                 ("Night supplement", rp["night"], hp["night"]),
                 ("Chilled vehicles", rp["cold"], hp["cold"]),
                 ("Road surcharges", rp["surcharges"], hp["surcharges"]),
                 ("Cool boxes", 0.0, b["cool_box"]), ("Hub handling", 0.0, b["handling"]),
                 ("Hub space", 0.0, b["space"]), ("Minimum crew", 0.0, b["crew"]),
                 ("Funicular price", 0.0, price), ("Total", road, cst)]
        st.dataframe(pd.DataFrame(rows_, columns=["Cost", "Truck", "CST"]).style.format({"Truck": "{:.1f}", "CST": "{:.1f}"}),
                     hide_index=True, use_container_width=True, height=36 * (len(rows_) + 1) + 2)

# ------------------------------------------------------------------ Environment
with t_env:
    V = engine.params.VEHICLES
    days_ph = p.products["pharmacy"]["days_per_year"]
    days_fd = p.products["food"]["days_per_year"]
    road_day = co2_road + co2_fd_road
    cst_day = co2_hub + co2_rs + co2_fd_hub
    year_t = ((co2_road - co2_hub - co2_rs) * days_ph + (co2_fd_road - co2_fd_hub) * days_fd) / 1000
    cut = 100 * (1 - cst_day / road_day) if road_day else 0.0

    def km_split(routes):
        d = sum(rt["km"] for rt in routes if V[rt["vehicle"]]["diesel"])
        return d, sum(rt["km"] for rt in routes) - d

    r_d, r_e = km_split(r["routes"])
    h_d, h_e = km_split(h["routes"])
    st.markdown(
        '<div class="kpis">'
        + kpi("CO₂ per day", f"{road_day:,.0f} → {cst_day:,.0f}", "kg", "truck → CST, all flows shown", cls="pos")
        + kpi("CO₂ cut", f"−{cut:.0f}", "%", "against the direct truck", cls=sign_cls(cut > 0))
        + kpi("CO₂ saved per year", f"{year_t:,.0f}", "t CO₂-eq", f"{days_ph} days, net of extra restocks",
              cls=sign_cls(year_t > 0))
        + kpi("Diesel km avoided", f"{r_d - h_d:,.0f}", "km per day", "pharmacy morning round", cls="pos")
        + kpi("CO₂ per pallet", f"{res['road_co2_kg_eup']:.1f} → {res['hub_co2_kg_eup']:.1f}", "kg/EUP",
              "pharmacies, truck → CST", cls="pos")
        + "</div>", unsafe_allow_html=True)
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        title("Where the CO₂ comes from", "kg CO₂-eq per day for each flow. Restocks only exist with CST (new "
              "same-day deliveries), so they only add CO₂.")
        chain_legend()
        cats = ["Pharmacies<br>morning"] + (["Restocks"] if rs_eup else []) + (["Fresh food"] if food else [])
        tv = [co2_road] + ([0.0] if rs_eup else []) + ([co2_fd_road] if food else [])
        cv = [co2_hub] + ([co2_rs] if rs_eup else []) + ([co2_fd_hub] if food else [])
        fig = go.Figure([
            go.Bar(name="Direct truck", x=cats, y=tv, marker=dict(color=TRUCK, cornerradius=4),
                   text=[f"{v:,.0f}" if v else "none" for v in tv], textposition="outside", cliponaxis=False,
                   hovertemplate="Truck, %{x}: %{y:,.0f} kg<extra></extra>"),
            go.Bar(name="CST", x=cats, y=cv, marker=dict(color=CST, cornerradius=4),
                   text=[f"{v:,.0f}" for v in cv], textposition="outside", cliponaxis=False,
                   hovertemplate="CST, %{x}: %{y:,.0f} kg<extra></extra>")])
        layout(fig, 360, barmode="group", bargap=0.35, bargroupgap=0.08,
               yaxis=dict(ticksuffix=" kg", gridcolor=LINE, rangemode="tozero"))
        show(fig)
    with right:
        title("Diesel or electric: kilometres per day", "Pharmacy morning round. The truck drives diesel from the "
              "consolidation hub; CST drives electric in the city, the funicular does the long haul.")
        fig = go.Figure([
            go.Bar(name="Diesel", y=["Truck", "CST"], x=[r_d, h_d], orientation="h",
                   marker=dict(color="#5b6470", cornerradius=4),
                   text=[f"{v:,.0f} km" if v else "" for v in (r_d, h_d)], textposition="inside",
                   hovertemplate="%{y}: %{x:,.0f} km diesel<extra></extra>"),
            go.Bar(name="Electric", y=["Truck", "CST"], x=[r_e, h_e], orientation="h",
                   marker=dict(color=AQUA, cornerradius=4),
                   text=[f"{v:,.0f} km" if v else "" for v in (r_e, h_e)], textposition="inside",
                   hovertemplate="%{y}: %{x:,.0f} km electric<extra></extra>")])
        layout(fig, 190, barmode="stack", bargap=0.35, showlegend=True,
               legend=dict(orientation="h", y=1.25, x=0, traceorder="normal"), xaxis=dict(ticksuffix=" km", gridcolor=LINE),
               yaxis=dict(autorange="reversed", tickfont=dict(size=13)))
        show(fig)
        title("CO₂ per km, by vehicle", "Life cycle (mobitool v3.1); electric vehicles on Zurich's ewz power mix.")
        used = sorted({rt["vehicle"] for rt in r["routes"] + h["routes"]} | {"diesel truck 18t", "e-truck 18t"},
                      key=lambda v: -V[v]["co2_km"])
        vals = [V[v]["co2_km"] for v in used]
        fig = go.Figure(go.Bar(y=used, x=vals, orientation="h",
                               marker=dict(color=["#5b6470" if V[v]["diesel"] else AQUA for v in used],
                                           cornerradius=4),
                               text=[f"{x:.2f} kg" for x in vals], textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}: %{x:.3f} kg/km<extra></extra>"))
        layout(fig, 40 + 36 * len(used), xaxis=dict(visible=False, range=[0, max(vals) * 1.3]),
               yaxis=dict(autorange="reversed"), bargap=0.3)
        show(fig)
    st.caption("Not counted (no consumption data in the CST Data Pack): funicular electricity, hub building. "
               "Emissions are calculated only, they do not steer the route optimisation.")


# ------------------------------------------------------------------ Map (real streets, OpenRouteService)
PALETTE = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, "#008a17", "#6a4ce2", "#ec4647", "#00a3c4", "#a05a2c"]
ALLP = engine.pois("pharmacies")
NAMES = {(round(x["lat"], 6), round(x["lon"], 6)): x.get("name") or "pharmacy" for x in ALLP}


def tour_rows(ch):
    return [dict(i=i, stops=len(rt["nodes"]), km=rt["km"], start=rt["start_s"] / 3600,
                 end=rt["start_s"] / 3600 + rt["span_h"], eup=rt["eup"]) for i, rt in enumerate(ch["routes"])]


with t_map:
    title("The delivery tours on the map", "Pick the chain and, if you like, one tour. Each colour is one vehicle; "
          "hover a stop to see the pharmacy and the arrival time.")
    top1, top2, _sp = st.columns([1.2, 1, 2])
    with top1:
        which = st.segmented_control("Chain", ["CST e-trucks", "Direct truck"], default="CST e-trucks",
                                     key="map_which", label_visibility="collapsed") or "CST e-trucks"
    cst_view = which == "CST e-trucks"
    ch, paths = (h, PATHS["cst"]) if cst_view else (r, PATHS["truck"])
    origin = ORIGIN_CST if cst_view else ORIGIN_TRUCK
    options = ["All tours"] + [f"Tour {i + 1}" for i in range(len(ch["routes"]))]
    if st.session_state.get("map_pick") not in options:
        st.session_state["map_pick"] = "All tours"
    with top2:
        pick = st.selectbox("Show", options, key="map_pick", label_visibility="collapsed")
    sel = None if pick == "All tours" else int(pick.split()[1]) - 1

    mcol, lcol = st.columns([2.6, 1], gap="medium")
    with mcol:
        fig = go.Figure()
        served = {tuple(round(v, 6) for v in ch["xy"][n]) for rt in ch["routes"] for n in rt["nodes"]}
        idle = [x for x in ALLP if (round(x["lat"], 6), round(x["lon"], 6)) not in served]
        if idle:
            fig.add_scattermap(lat=[x["lat"] for x in idle], lon=[x["lon"] for x in idle], mode="markers",
                               marker=dict(size=6, color="#9aa3ad"), hovertext=[x.get("name", "") for x in idle],
                               hoverinfo="text")
        order = [i for i in range(len(ch["routes"])) if i != sel] + ([sel] if sel is not None else [])
        for i in order:
            rt, (prof, ll) = ch["routes"][i], paths[i]
            geo = roads.cached(prof, ll) or ll
            on = sel is None or sel == i
            colour = PALETTE[i % len(PALETTE)] if on else "#cfd4da"
            fig.add_scattermap(lon=[g[0] for g in geo], lat=[g[1] for g in geo], mode="lines",
                               line=dict(color=colour, width=4 if sel == i else 3), hoverinfo="skip")
            stops = [ch["xy"][n] for n in rt["nodes"]]
            fig.add_scattermap(
                lat=[q[0] for q in stops], lon=[q[1] for q in stops], mode="markers",
                marker=dict(size=10 if on else 7, color=colour),
                hovertext=[f"<b>Tour {i + 1} · stop {k + 1}/{len(stops)}</b><br>"
                           f"{NAMES.get((round(q[0], 6), round(q[1], 6)), 'pharmacy')}<br>arrival "
                           f"{hhmm(a / 3600)}" for k, (q, a) in enumerate(zip(stops, rt["arrivals_s"]))],
                hoverinfo="text")
        fig.add_scattermap(lat=[origin[0]], lon=[origin[1]], mode="markers", marker=dict(size=24, color="white"),
                           hoverinfo="skip")
        fig.add_scattermap(lat=[origin[0]], lon=[origin[1]], mode="markers+text",
                           marker=dict(size=16, color=INK),
                           text=[f"Hub · {site_name}" if cst_view else "Motorway exit (A1)"],
                           textposition="top right", textfont=dict(size=14, color=INK),
                           hovertext=["CST city hub: pallets arrive by funicular" if cst_view else
                                      f"Trucks arrive here after {state['road_km']:.0f} km of motorway"],
                           hoverinfo="text")
        lat0 = sum(x["lat"] for x in ALLP) / len(ALLP)
        lon0 = sum(x["lon"] for x in ALLP) / len(ALLP)
        fig.update_layout(map=dict(style="carto-positron", center=dict(lat=lat0, lon=lon0), zoom=11.6),
                          height=640, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
                          paper_bgcolor="white", font=dict(family=FONT))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "scrollZoom": True})
    with lcol:
        rows_html = []
        for t in tour_rows(ch):
            on = sel is None or sel == t["i"]
            rows_html.append(
                f'<div class="tour{"" if on else " off"}"><span class="sw" style="background:'
                f'{PALETTE[t["i"] % len(PALETTE)]}"></span><b>Tour {t["i"] + 1}</b>'
                f'<span class="tm">{hhmm(t["start"])} → {hhmm(t["end"])}</span>'
                f'<div class="tn">{t["stops"]} stops · {t["km"]:.1f} km · {t["eup"]:.1f} EUP</div></div>')
        st.markdown(f'<div class="tourhead">{len(ch["routes"])} tours · {ch["km"]:.0f} km · '
                    f'{res["stops"]} pharmacies</div>' + "".join(rows_html), unsafe_allow_html=True)
    if not roads.api_key():
        st.caption("Straight lines between stops. To follow the streets, put a free OpenRouteService key in "
                   "archive/v2_demo/demo/.ors_key (or ORS_API_KEY) and reload: tours are fetched once and cached for offline use.")
    elif roads.pending():
        st.caption("Loading street routes from OpenRouteService…")
    elif roads.last_error() and any(roads.cached(pr, ll) is None for pr, ll in paths):
        st.caption(f"Street routes unavailable ({roads.last_error()[:90]}): straight lines shown.")

# ------------------------------------------------------------------ Day plan
with t_day:
    def driver_h(ch):
        return sum(rt["span_h"] + p.vehicle_prep_h for rt in ch["routes"])

    def first_last(ch):
        arr = [a / 3600 for rt in ch["routes"] for a in rt["arrivals_s"]]
        return (min(arr), max(arr)) if arr else (0, 0)

    fr, fh = first_last(r), first_last(h)
    two = (lambda a, b_: f'<span style="color:{TRUCK}">{a}</span><span class="vs">vs</span>'
                         f'<span style="color:{CST}">{b_}</span>')
    cards = [kpi("First delivery", two(hhmm(fr[0]), hhmm(fh[0])), "", "truck vs CST"),
             kpi("Last delivery", two(hhmm(fr[1]), hhmm(fh[1])), "",
                 f"window closes {hhmm(state['window_end'])}"),
             kpi("Driver-hours per day", two(f"{driver_h(r):.0f}", f"{driver_h(h):.0f}"), "h",
                 f"{driver_h(h) - driver_h(r):+.0f} h with CST", cls=sign_cls(driver_h(h) <= driver_h(r))),
             kpi("Tours", two(len(r["routes"]), len(h["routes"])), "",
                 f"{res['stops'] / max(1, len(r['routes'])):.0f} vs {res['stops'] / max(1, len(h['routes'])):.0f} stops each")]
    st.markdown('<div class="kpis four">' + "".join(cards) + "</div>", unsafe_allow_html=True)

    title("When does each vehicle drive?", "One bar per vehicle, from departure to return; each dot is one "
          "delivery. Trucks over 3.5 t may not leave before the night ban ends.")
    st.markdown(f'<div class="legend"><span class="sw" style="background:#dfe2e6;margin-left:0"></span>'
                f'night ban for trucks over 3.5 t (until {hhmm(state["night_ban_end"])})'
                f'<span class="sw" style="background:#dbe9fb"></span>delivery window '
                f'{hhmm(state["window_start"])}–{hhmm(state["window_end"])}'
                f'<span class="sw" style="background:white;border:2px solid {INK2};border-radius:50%"></span>'
                f'one delivery</div>', unsafe_allow_html=True)
    waves = [(max(st0, t_arr), e) for t_arr, rts in h.get("waves", []) for st0, e in rts]
    n_r, n_h = len(r["routes"]), len(h["routes"]) + (1 if waves else 0)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.09, row_heights=[n_r, max(1, n_h)],
                        subplot_titles=[f"<b>Direct truck</b>  ·  {n_r} diesel trucks 18 t, from the motorway exit",
                                        f"<b>CST</b>  ·  {len(h['routes'])} electric trucks, from the hub {site_name}"])
    for row_i, (lbl, ch, colour) in enumerate((("Truck", r, TRUCK), ("Tour", h, CST)), start=1):
        for i, rt in enumerate(ch["routes"]):
            s0 = rt["start_s"] / 3600
            name = f"{lbl} {i + 1}"
            fig.add_bar(y=[name], x=[rt["span_h"]], base=[s0], orientation="h", row=row_i, col=1,
                        marker=dict(color=colour, cornerradius=5), width=0.62,
                        text=[f"{len(rt['nodes'])} stops · {rt['km']:.0f} km"], textposition="outside",
                        textfont=dict(color=INK2, size=11), cliponaxis=False,
                        hovertemplate=f"<b>{name}</b><br>{hhmm(s0)} → {hhmm(s0 + rt['span_h'])}<br>"
                                      f"{len(rt['nodes'])} stops · {rt['eup']:.1f} EUP · {rt['km']:.0f} km<extra></extra>")
            fig.add_scatter(x=[a / 3600 for a in rt["arrivals_s"]], y=[name] * len(rt["arrivals_s"]), mode="markers",
                            row=row_i, col=1, marker=dict(size=7, color="white", line=dict(color=colour, width=1.5)),
                            hovertemplate="delivery %{x:.2f} h<extra></extra>",
                            customdata=[hhmm(a / 3600) for a in rt["arrivals_s"]])
            fig.data[-1].hovertemplate = "delivery at %{customdata}<extra></extra>"
        if row_i == 2 and waves:
            for t0, e in waves:
                fig.add_bar(y=["Restocks"], x=[0.5], base=[t0], orientation="h", row=2, col=1, width=0.62,
                            marker=dict(color=AQUA, cornerradius=5),
                            hovertemplate=f"restock departure {hhmm(t0)} · {e:.1f} EUP<extra></extra>")
    for row_i in (1, 2):
        if state["night_ban_end"] > 0:
            fig.add_vrect(x0=0, x1=state["night_ban_end"], fillcolor="#dfe2e6", opacity=0.8, line_width=0, layer="below",
                          row=row_i, col=1)
        fig.add_vrect(x0=state["window_start"], x1=state["window_end"], fillcolor="#dbe9fb", opacity=0.7,
                      line_width=0, layer="below", row=row_i, col=1)
    last_h = max([rt["start_s"] / 3600 + rt["span_h"] for rt in h["routes"] + r["routes"]] + [w[0] + 1 for w in waves])
    first_h = min(rt["start_s"] / 3600 for rt in h["routes"] + r["routes"])
    span = (math.floor(min(first_h, state["window_start"]) - 0.5), math.ceil(last_h + 1.2))   # room for the labels
    ticks = list(range(span[0], span[1] + 1))
    fig.update_xaxes(range=list(span), tickvals=ticks, ticktext=[f"{x:02d}:00" for x in ticks], gridcolor=LINE,
                     showticklabels=True)
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=12))
    for a in fig.layout.annotations:                       # subplot titles: left-aligned, like section headers
        a.update(x=0, xanchor="left", font=dict(size=13, color=INK))
    layout(fig, 70 + 30 * (n_r + n_h) + 80, barmode="overlay")
    fig.update_layout(margin=dict(l=0, r=10, t=30, b=0))
    show(fig)
    tours = pd.DataFrame([dict(chain=lbl, tour=f"{lbl} {i + 1}", departure=hhmm(rt["start_s"] / 3600),
                               first_delivery=hhmm(rt["arrivals_s"][0] / 3600),
                               last_delivery=hhmm(rt["arrivals_s"][-1] / 3600),
                               stops=len(rt["nodes"]), EUP=rt["eup"], km=round(rt["km"], 1))
                          for lbl, ch in (("Truck", r), ("Tour", h)) for i, rt in enumerate(ch["routes"])])
    with st.expander("All tours as a table"):
        st.dataframe(tours, hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ Digital twin (SimPy replay of one morning)
TW_SCEN = {
    "Normal morning": dict(tw_crew=2, tw_out_min=0, tw_peak=0, tw_traffic=0),
    "Funicular outage": dict(tw_crew=2, tw_out_start=3.5, tw_out_min=60, tw_peak=0, tw_traffic=0),
    "Demand peak": dict(tw_crew=2, tw_out_min=0, tw_peak=40, tw_traffic=0),
    "Staff absent": dict(tw_crew=1, tw_out_min=0, tw_peak=0, tw_traffic=0),
    "Traffic jam": dict(tw_crew=2, tw_out_min=0, tw_peak=0, tw_traffic=30),
}
for _k, _v in dict(tw_scen="Normal morning", tw_crew=2, tw_out_start=3.5, tw_out_min=0, tw_peak=0, tw_traffic=0,
                   tw_arrive_end=4.5).items():
    st.session_state.setdefault(_k, _v)


def _apply_scenario():
    for k_, v_ in TW_SCEN.get(st.session_state.get("tw_scen") or "Normal morning", {}).items():
        st.session_state[k_] = v_


def twin_kwargs(s_):
    return dict(arrive=(3.0, s_["tw_arrive_end"]),
                outage=(s_["tw_out_start"], s_["tw_out_min"]) if s_["tw_out_min"] else None,
                peak=s_["tw_peak"] / 100, traffic=s_["tw_traffic"] / 100, window_end=state["window_end"],
                ban_end=state["night_ban_end"],
                heavy=any("van" not in rt["vehicle"] and "bike" not in rt["vehicle"] for rt in h["routes"]))


with t_twin:
    title("Digital twin: one morning at the hub, minute by minute",
          "The route plan is made the evening before. The twin plays the morning event by event: containers arrive by "
          "funicular, the crew unloads them and loads the e-trucks, the tours leave and deliver. Break something and "
          "see which pharmacies are served late.")
    st.segmented_control("Scenario", list(TW_SCEN), key="tw_scen", on_change=_apply_scenario,
                         label_visibility="collapsed")
    s1, s2, s3, s4, s5 = st.columns(5, gap="medium")
    s1.slider("Staff at the hub", 1, 6, key="tw_crew", help="[ASS] people unloading containers and loading vehicles")
    s2.select_slider("Funicular outage starts", QUARTERS[8:28], key="tw_out_start", format_func=hhmm)
    s3.slider("Outage length (min)", 0, 180, step=15, key="tw_out_min", help="0 = no outage")
    s4.slider("Extra volume (%)", 0, 80, step=10, key="tw_peak", help="Demand peak; the route plan stays the same")
    s5.slider("Traffic: speed loss (%)", 0, 50, step=5, key="tw_traffic", help="Every tour takes longer")

    tws = {k_: st.session_state[k_] for k_ in ("tw_crew", "tw_out_start", "tw_out_min", "tw_peak", "tw_traffic",
                                               "tw_arrive_end")}
    sim = twin.simulate(h, p, tws["tw_crew"], **twin_kwargs(tws))
    base = twin.simulate(h, p, 2, **twin_kwargs(dict(tws, tw_out_min=0, tw_peak=0, tw_traffic=0)))
    kq = sim["kpi"]
    all_ok = kq["on_time"] == kq["stops"]
    st.markdown('<div class="kpis">'
                + kpi("Pharmacies on time", f"{kq['on_time']}/{kq['stops']}", "",
                      f"delivered by {hhmm(state['window_end'])}", cls=sign_cls(all_ok))
                + kpi("Last delivery", twin.hhmm(kq["last"]), "", f"window closes {hhmm(state['window_end'])}",
                      cls=sign_cls(kq["last"] <= state["window_end"] + 1e-9))
                + kpi("Tours leaving late", f"{kq['late_tours']}/{len(sim['tours'])}", "", "load not ready in time",
                      cls=sign_cls(kq["late_tours"] == 0))
                + kpi("Containers waiting", f"{kq['queue_max']}", "max", f"of {kq['containers']} arriving")
                + kpi("Staff busy", f"{kq['crew_busy']:.0%}", "", f"{tws['tw_crew']} people on shift")
                + "</div>", unsafe_allow_html=True)
    if all_ok:
        st.success("Every pharmacy is served on time in this scenario.")
    else:
        need = twin.crew_needed(h, p, **twin_kwargs(tws))
        if need and need > tws["tw_crew"]:
            n_late = kq['stops'] - kq['on_time']
            st.error(f"{n_late} {'pharmacy is' if n_late == 1 else 'pharmacies are'} served late. Fix: with **{need} people** at the "
                     f"hub instead of {tws['tw_crew']}, every delivery is on time again.")
        else:
            n_late = kq['stops'] - kq['on_time']
            st.error(f"{n_late} {'pharmacy is' if n_late == 1 else 'pharmacies are'} served late, and more staff does not help: the "
                     "tours themselves are too slow or the goods arrive too late. It needs more vehicles or a new "
                     "route plan.")

    mleft, mright = st.columns([1.7, 1], gap="large")
    with mleft:
        title("Replay of the morning", "Press ▶ to play. Grey: not yet delivered · green: on time · red: late. "
                                       "Dots on the move are the e-trucks.", )
        hub_xy = ORIGIN_CST
        stops_xy = [[h["xy"][n_] for n_ in rt["nodes"]] for rt in h["routes"]]
        t_start = min((tt["departure"] or tt["planned"]) for tt in sim["tours"]) - 0.25
        t_end = max(tt.get("return", t_start + 1) for tt in sim["tours"]) + 0.1
        times = [t_start + k_ * 2 / 60 for k_ in range(int((t_end - t_start) * 30) + 2)]   # one frame per 2 min
        all_stops = [(q, tt, k_) for tt, qs in zip(sim["tours"], stops_xy) for k_, q in enumerate(qs)]

        def stop_colours(t):
            out_ = []
            for q, tt, k_ in all_stops:
                if k_ < len(tt["arrivals"]) and tt["arrivals"][k_][0] <= t:
                    out_.append(BAD if tt["arrivals"][k_][1] else GOOD)
                else:
                    out_.append("#b8bec6")
            return out_

        tour_legs = [twin.legs_along(roads.cached(prof, ll), [hub_xy] + qs + [hub_xy])
                     for (prof, ll), qs in zip(PATHS["cst"], stops_xy)]

        def vehicles_at(t):
            return [twin.position(t, tt, lg, hub_xy) for tt, lg in zip(sim["tours"], tour_legs)]

        def clock(t):
            done = sum(1 for q, tt, k_ in all_stops if k_ < len(tt["arrivals"]) and tt["arrivals"][k_][0] <= t)
            return f"<b>{twin.hhmm(t)}</b>   ·   {done}/{kq['stops']} delivered"

        figm = go.Figure()
        for i_, (prof, ll) in enumerate(PATHS["cst"]):
            geo = roads.cached(prof, ll) or ll
            figm.add_scattermap(lon=[g[0] for g in geo], lat=[g[1] for g in geo], mode="lines",
                                line=dict(color=PALETTE[i_ % len(PALETTE)], width=2), opacity=0.35, hoverinfo="skip")
        n_static = len(figm.data)
        figm.add_scattermap(lat=[q[0] for q, _, _ in all_stops], lon=[q[1] for q, _, _ in all_stops], mode="markers",
                            marker=dict(size=9, color=stop_colours(times[0])), hoverinfo="skip")
        v0 = vehicles_at(times[0])
        figm.add_scattermap(lat=[v[0] for v in v0], lon=[v[1] for v in v0], mode="markers",
                            marker=dict(size=15, color=[PALETTE[i_ % len(PALETTE)] for i_ in range(len(v0))]),
                            text=[f"Tour {i_ + 1}" for i_ in range(len(v0))], hoverinfo="text")
        figm.add_scattermap(lat=[hub_xy[0]], lon=[hub_xy[1]], mode="markers+text", marker=dict(size=18, color=INK),
                            text=[f"Hub · {site_name}"], textposition="top right", textfont=dict(size=13, color=INK),
                            hoverinfo="skip")
        frames = []
        for t in times:
            vs = vehicles_at(t)
            frames.append(go.Frame(name=f"{t:.4f}", traces=[n_static, n_static + 1],
                                   data=[go.Scattermap(marker=dict(size=9, color=stop_colours(t))),
                                         go.Scattermap(lat=[v[0] for v in vs], lon=[v[1] for v in vs])],
                                   layout=dict(title=dict(text=clock(t)))))
        figm.frames = frames
        lat0 = sum(x["lat"] for x in ALLP) / len(ALLP)
        lon0 = sum(x["lon"] for x in ALLP) / len(ALLP)
        figm.update_layout(
            map=dict(style="carto-positron", center=dict(lat=lat0, lon=lon0), zoom=11.75), height=560,
            margin=dict(l=0, r=0, t=40, b=0), showlegend=False, paper_bgcolor="white", font=dict(family=FONT),
            title=dict(text=clock(times[0]), x=0.01, y=0.98, font=dict(size=16, color=INK)),
            updatemenus=[dict(type="buttons", direction="left", x=0.01, y=0.05, xanchor="left", yanchor="bottom",
                              pad=dict(r=6, t=6), bgcolor="white", bordercolor=LINE, font=dict(size=13),
                              buttons=[dict(label="▶ Play", method="animate",
                                            args=[None, dict(frame=dict(duration=180, redraw=True),
                                                             transition=dict(duration=0), fromcurrent=True)]),
                                       dict(label="❚❚ Pause", method="animate",
                                            args=[[None], dict(frame=dict(duration=0, redraw=False),
                                                               mode="immediate")])])],
            sliders=[dict(active=0, x=0.2, y=0.05, len=0.55, xanchor="left", yanchor="bottom", pad=dict(t=0, b=4),
                          currentvalue=dict(visible=False), font=dict(size=10), bgcolor="white",
                          steps=[dict(label=twin.hhmm(t) if k_ % 15 == 0 else "", method="animate",
                                      args=[[f"{t:.4f}"], dict(frame=dict(duration=0, redraw=True), mode="immediate")])
                                 for k_, t in enumerate(times)])])
        st.plotly_chart(figm, use_container_width=True, config={"displayModeBar": False, "scrollZoom": True})
    with mright:
        title("What happened, in order", "Events of this morning")
        ev_rows = [f'<div class="ev {e["kind"].split()[0]}"><span class="et">{twin.hhmm(e["t"])}</span>{e["text"]}</div>'
                   for e in sim["events"][:14]]
        if len(sim["events"]) > 14:
            ev_rows.append(f'<div class="ev more">… and {len(sim["events"]) - 14} more</div>')
        st.markdown("".join(ev_rows) or '<div class="ev ok">Nothing unusual: every tour leaves on time and every '
                                        'pharmacy is served before the window closes.</div>', unsafe_allow_html=True)

    cleft, cright = st.columns(2, gap="large")
    with cleft:
        title("How many containers wait to be unloaded?", "Containers at the hub not yet unloaded. Grey dashed: a "
              "normal morning with 2 people.")
        fq = go.Figure()
        fq.add_scatter(x=[s_["t"] for s_ in base["series"]], y=[s_["queue"] for s_ in base["series"]], mode="lines",
                       line=dict(color="#9aa3ad", width=2, dash="dash"), hovertemplate="normal: %{y}<extra></extra>")
        fq.add_scatter(x=[s_["t"] for s_ in sim["series"]], y=[s_["queue"] for s_ in sim["series"]], mode="lines",
                       line=dict(color=CST, width=2.5), fill="tozeroy", fillcolor="rgba(37,125,224,0.10)",
                       hovertemplate="this scenario: %{y}<extra></extra>")
        if tws["tw_out_min"]:
            fq.add_vrect(x0=tws["tw_out_start"], x1=tws["tw_out_start"] + tws["tw_out_min"] / 60, fillcolor=BAD,
                         opacity=0.08, line_width=0, annotation_text="outage", annotation_position="top left",
                         annotation_font=dict(color=BAD, size=11))
        tk = [x_ / 2 for x_ in range(4, 24)]
        layout(fq, 300, xaxis=dict(range=[2.75, 7], tickvals=tk, ticktext=[twin.hhmm(x_) for x_ in tk], gridcolor=LINE),
               yaxis=dict(gridcolor=LINE, title="containers"))
        show(fq)
    with cright:
        title("Did the tours leave on time?", "Hollow dot: planned departure · filled dot: real departure. Red if "
              "late.")
        fd = go.Figure()
        for tt in sim["tours"]:
            late = tt["departure"] is not None and tt["departure"] - tt["planned"] > 1 / 60
            col = BAD if late else GOOD
            y_ = f"Tour {tt['i'] + 1}"
            fd.add_scatter(x=[tt["planned"], tt["departure"]], y=[y_, y_], mode="lines",
                           line=dict(color=col, width=3), hoverinfo="skip")
            fd.add_scatter(x=[tt["planned"]], y=[y_], mode="markers", hoverinfo="skip",
                           marker=dict(size=11, color="white", line=dict(color=col, width=2)))
            fd.add_scatter(x=[tt["departure"]], y=[y_], mode="markers", marker=dict(size=11, color=col),
                           hovertemplate=f"{y_}: planned {twin.hhmm(tt['planned'])}, left "
                                         f"{twin.hhmm(tt['departure'] or 0)}<extra></extra>")
        xs_ = [tt["planned"] for tt in sim["tours"]] + [tt["departure"] or 0 for tt in sim["tours"]]
        lo, hi = math.floor(min(xs_) * 2) / 2, math.ceil(max(xs_) * 2) / 2 + 0.25
        tk = [lo + x_ / 4 for x_ in range(int((hi - lo) * 4) + 1)]
        layout(fd, 300, xaxis=dict(range=[lo - 0.1, hi], tickvals=tk, ticktext=[twin.hhmm(x_) for x_ in tk],
                                   gridcolor=LINE), yaxis=dict(autorange="reversed"))
        show(fd)
    st.caption("Twin of the average morning (fixed times, no randomness). The plan is not re-optimised after an "
               "incident: a late tour waits for its own goods. One container = 1 EUP; unloading "
               f"{p.unload_min_per_container:.0f} min per container and loading {p.min_per_move:.0f} min per EUP [ASS].")

# ------------------------------------------------------------------ Restocks
with t_rs:
    if not state["restocks"]:
        st.info("Set **Extra restock rounds per day** above 0 (sidebar) to see same-day deliveries.")
    else:
        gain = res["restock_gain_day"]
        st.markdown('<div class="kpis four">'
                    + kpi("Deliveries", f"{res['restock_ships_day']}", "per day",
                          f"{rs_eup:.1f} EUP · {res['restock_unserved']} not served")
                    + kpi("Net gain", f"{gain:+.0f}", "CHF/day", "before the funicular price", cls=sign_cls(gain >= 0))
                    + kpi("Lead time", f"{res['restock_lead_min']:.0f}", "min", "request → pharmacy")
                    + kpi("Whole-day max price", f"{res['max_main_haul_all_eup']:+.1f}", "CHF/EUP",
                          f"{res['max_main_haul_all_eup'] - max_mh:+.1f} vs morning only",
                          cls=sign_cls(res["max_main_haul_all_eup"] >= price))
                    + "</div>", unsafe_allow_html=True)
        left, right = st.columns(2, gap="large")
        with left:
            title("Does a restock delivery pay for itself?", "What one same-day delivery costs CST "
                  "and what the pharmacy pays for it, in CHF.")
            fig = go.Figure(go.Bar(x=["Cost to deliver", "Price paid"], y=[res["restock_cost_ship"], state["restock_fee"]],
                                   marker=dict(color=[CST, GOOD], cornerradius=4),
                                   text=[f"{res['restock_cost_ship']:.1f}", f"{state['restock_fee']:.0f}"],
                                   textposition="outside", cliponaxis=False))
            layout(fig, 280, yaxis=dict(ticksuffix=" CHF", gridcolor=LINE), bargap=0.5)
            show(fig)
        with right:
            title("Restocks: money in and out per day", "CHF per day. Last bar = net gain, green if "
                  "positive.")
            fig = go.Figure(go.Bar(x=["Revenue", "Cost", "Crew on duty", "Net gain"],
                                   y=[res["restock_revenue_day"], -res["restock_cost_day"],
                                      -res["restock_crew_extra_day"], res["restock_gain_day"]],
                                   marker=dict(color=[GOOD, "#b8bec6", "#b8bec6",
                                                      GOOD if res["restock_gain_day"] >= 0 else BAD], cornerradius=4),
                                   texttemplate="%{y:+.0f}", textposition="outside", cliponaxis=False))
            layout(fig, 280, yaxis=dict(ticksuffix=" CHF", gridcolor=LINE, zeroline=True, zerolinecolor=INK2),
                   bargap=0.4)
            show(fig)

# ------------------------------------------------------------------ Fresh food
with t_food:
    if not food:
        st.info("Switch on **Add fresh food for supermarkets** (sidebar) to fill the funicular with chilled food on "
                "the same hub.")
    else:
        fmh = food["max_main_haul_eup"]
        st.markdown('<div class="kpis four">'
                    + kpi("Fresh food", f"{fd_eup:.0f}", "EUP/day",
                          f"{food['food_stops']} stores · {food['food_on_pharmacy_fleet_eup']:.0f} on pharmacy trucks")
                    + kpi("Food max price", f"{fmh:+.1f}", "CHF/EUP", f"you charge {price:.0f} → {fmh - price:+.1f}",
                          cls=sign_cls(fmh >= price))
                    + kpi("Food trucks avoided", f"{food['road_trucks']}", "per day",
                          f"−{(food['road_co2_kg_day'] - food['hub_co2_kg_day']) / 1000:.1f} t CO₂ per day", cls="pos")
                    + kpi("On the funicular", f"{line_eup:.0f}", "EUP/day",
                          f"{100 * line_eup / engine.params.SYSTEM['per_day']:.1f}% of line capacity")
                    + "</div>", unsafe_allow_html=True)
        left, right = st.columns([1.2, 1], gap="large")
        with left:
            title("How much can CST charge for fresh food?", "Truck cost per pallet minus every CST cost for fresh food. What is "
                  "left (last bar) is the highest funicular price that still beats the truck.")
            steps = [("Last mile", food["lastmile_incr_eup"]), ("Handling", food["handling_eup"]),
                     ("Cold room", food["cold_space_eup"]), ("Insulated cover", food["cover_eup"])]
            fig = waterfall(food["road_eup"], steps, "Max funicular price", GOOD if fmh >= price else BAD)
            fig.add_hline(y=price, line=dict(color=INK2, width=1.5, dash="dash"),
                          annotation_text=f"your price {price:.0f}", annotation_position="top right",
                          annotation_font=dict(color=INK2, size=11))
            show(fig)
        with right:
            title("What travels on the funicular each day", "Pallets (EUP) per day, by type "
                  "of goods.")
            fig = go.Figure(go.Bar(x=["Pharmacies", "Restocks", "Fresh food"], y=[eup, rs_eup, fd_eup],
                                   marker=dict(color=[CST, AQUA, YELLOW], cornerradius=4),
                                   text=[f"{eup:.0f}", f"{rs_eup:.0f}", f"{fd_eup:.0f}"], textposition="outside",
                                   cliponaxis=False))
            layout(fig, 340, yaxis=dict(gridcolor=LINE), bargap=0.45)
            show(fig)

# ------------------------------------------------------------------ Sources
with t_src:
    cfg = p.products["pharmacy"]
    groups = [
        ("Funicular and route", [
            ("Distance consolidation hub → city", f"{state['road_km']:.0f} km", "CST handbook"),
            ("Funicular speed", "10 m/s", "CST 5"),
            ("Funicular capacity", "1,800 containers/h per direction", "CST 5"),
            ("Night ban for trucks > 3.5 t", f"22:00–{hhmm(state['night_ban_end'])}", "CST 1"),
            ("Fresh food exempt from the night ban", "VRV art. 91a lett. g", "EXT Swiss law")]),
        ("Emissions", [
            ("CO₂ per km, vehicle life cycle", "mobitool v3.1 (as CST 8 asks)", "EXT mobitool"),
            ("Diesel van", "0.38 kg/km", "CST 8"),
            ("Electricity for e-vehicles", "ewz mix 0.017 kg/kWh", "CST 8"),
            ("Diesel / e-truck 18 t", "0.99 / 0.22 kg/km", "EXT mobitool"),
            ("Funicular and hub building", "not counted (no data)", "ASS")]),
        ("Vehicles", [
            ("Vehicle rates", "ASTAG, CHF/h and CHF/km incl. driver", "CST 2"),
            ("Temperature-controlled vehicle", "+20%" if state["temp_vehicle"] else "off", "CST 1"),
            ("Congestion / diesel surcharge", "7.28% / 8%", "CST 1"),
            ("Urban speed", f"{state['v_urban']:.0f} km/h", "ASS"),
            ("Road km per straight-line km", f"×{state['circuity']:.2f}", "ASS")]),
        ("City hub", [
            ("Site", f"{site_name} ({row['zone']})", "ASS"),
            ("Rent", f"{row['rent_m2']:.0f} CHF/m²/year", "CST 3"),
            ("Cold room minimum", "200 CHF/m²/year", "CST 3"),
            ("Handling cost, range A", f"level {state['handling_level']:.1f}", "CST 4"),
            ("Staff cost", f"{state['staff_wage'] * 1.19 / 1900:.2f} CHF/h", "CST 8"),
            ("Floor area", f"{res['hub_area_m2']:.0f} m²", "ASS"),
            ("Minimum crew", f"{state['min_crew']} from 03:00 to 08:00", "ASS"),
            ("Unload / pallet move", f"{state['unload_min']} / {state['move_min']} min", "ASS")]),
        ("Demand", [
            ("Pharmacies served", f"{res['stops']} of 101 (OpenStreetMap)", "ASS"),
            ("Pallets per pharmacy", f"{state['eup_per_stop']} EUP/day", "ASS"),
            ("Delivery window", f"{hhmm(state['window_start'])}–{hhmm(state['window_end'])}", "ASS"),
            ("Chilled share (2–8 °C)", f"{cfg['chilled_share']:.0%}", "ASS"),
            ("Cool box per chilled EUP", f"{cfg['cool_box_chf_eup']:.0f} CHF", "ASS"),
            ("Funicular price", f"{price:.0f} CHF/EUP", "ASS")]),
    ]
    n_cst = sum(1 for _, items in groups for it in items if it[2].startswith("CST"))
    n_ext = sum(1 for _, items in groups for it in items if it[2].startswith("EXT"))
    n_ass = sum(1 for _, items in groups for it in items if it[2].startswith("ASS"))
    st.markdown(
        '<div class="kpis three">'
        + kpi("From the CST Data Pack", f"{n_cst}", "inputs", "official figures", cls="cst")
        + kpi("Public sources", f"{n_ext}", "inputs", "Swiss law, mobitool", cls="cst")
        + kpi("Our assumptions", f"{n_ass}", "inputs", "every one is a slider in the sidebar", cls="ass")
        + "</div>", unsafe_allow_html=True)
    for head, items in groups:
        cells = "".join(
            f'<div class="src"><div class="sl">{lab}</div><div class="sv">{val}</div>'
            f'<span class="badge {"ass" if s.startswith("ASS") else "cst"}">'
            f'{s.replace("CST", "CST Data Pack") if s.startswith("CST") else s[4:] if s.startswith("EXT") else "our assumption"}</span></div>'
            for lab, val, s in items)
        st.markdown(f'<div class="srchead">{head}</div><div class="srcgrid">{cells}</div>', unsafe_allow_html=True)
    st.caption("Engine: model/ (chain.compare, food_on_shared_fleet). Routes: OR-Tools; solver noise about ±4 CHF/EUP.")
