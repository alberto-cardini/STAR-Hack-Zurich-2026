"""Shared helpers for the S0-MUL location test. Imports the S0 model UNCHANGED and (optionally) patches it at
runtime, inside this process only, with real road distances / times from the OSRM table (raw/osrm_table.json).

Modes
  "model"  : S0 model as delivered: straight line x 1.3 detour, 18 km/h trucks / 20 km/h vans [ASSUMPTION S0 thread].
  "osrm"   : every leg (portal->stop, stop->stop, stop->portal, road-truck hops) = OSRM road km [OSRM];
             S0 vehicle time per tour = OSRM car free-flow minutes x TRUCK_FACTOR [ASSUMPTION 1.3: truck/van slower
             than a car, traffic lights, kerbside approach]; road-benchmark city speed set to the same calibrated
             value (consistency). Points not in the table (densified 300-EUP case) use the measured detour factors
             (portal legs 1.25, customer pairs 1.58) and measured OSRM speeds [OSRM].
  rush_factor F (osrm mode): every S0 leg STARTING at or after 06:30 takes F x longer [ASSUMPTION morning peak];
             rush_road=True also gives the road trucks of windows starting >= 06:30 the same factor
             (road wave-1 trucks keep 1.0, which slightly favours road).
"""
import contextlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S0DIR = HERE.parents[1] / "02_scenarios" / "S0"
sys.path.insert(0, str(S0DIR))
import s0_model as m  # noqa: E402
rm = m.rm

SITES = {
    # as given in candidates.json [ASSUMPTION S0 thread]; OSM shows this point is NOT rail land (see README)
    "MUL_given": (47.3855, 8.4735),
    # corrected: south edge of Rangierbahnhof Muelligen [OSM landuse=railway, Cargo Domizil Zentrum Muelligen]
    "MUL_rail": (47.3945, 8.4745),
    "BINZ": (47.3615, 8.5200),   # reference site (S0 recommended)
}
RENT = 120.0                     # [CST edge range; candidates.json base]
TRUCK_FACTOR = 1.3               # [ASSUMPTION] see module doc
RUSH_START_H = 6.5               # [ASSUMPTION] morning peak builds from 06:30
DETOUR_PORTAL, DETOUR_CUST = 1.25, 1.58     # [OSRM] measured, see results/osrm_analysis.json
SPEED_PORTAL, SPEED_CUST = 34.4, 28.6       # [OSRM] car free-flow km/h, measured

_pts = json.loads((HERE / "raw" / "osrm_points.json").read_text())
_tab = json.loads((HERE / "raw" / "osrm_table.json").read_text())
_IDX = {(round(p["lat"], 4), round(p["lon"], 4)): i for i, p in enumerate(_pts)}
_PORTAL_KEYS = {(round(a, 4), round(b, 4)) for a, b in SITES.values()}
_orig = dict(hav_km=m.hav_km, _tour_metrics=m._tour_metrics, _run_tour=m._run_tour,
             _tour_feasible=m._tour_feasible, _road_group=m._road_group)
_STRAIGHT = _orig["hav_km"]
STATE = dict(active=False, rush=1.0, rush_road=False, truck_factor=TRUCK_FACTOR)


def road(a, b):
    """(road km, car free-flow minutes) between two (lat, lon) points."""
    ka, kb = (round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))
    if ka in _IDX and kb in _IDX:
        i, j = _IDX[ka], _IDX[kb]
        return _tab["distances"][i][j] / 1000, _tab["durations"][i][j] / 60
    s = _STRAIGHT(a, b)
    portal = ka in _PORTAL_KEYS or kb in _PORTAL_KEYS
    km = s * (DETOUR_PORTAL if portal else DETOUR_CUST)
    return km, km / (SPEED_PORTAL if portal else SPEED_CUST) * 60


def _hav_patched(a, b):
    s = _STRAIGHT(a, b)
    if s < 0.1:                       # keep merging / identical points on straight-line logic
        return s
    return road(a, b)[0] / 1.3        # model multiplies by detour_factor (pinned to 1.3) -> OSRM km


def _tour_metrics_patched(portal, ordered, v, P):
    t = _orig["_tour_metrics"](portal, ordered, v, P)
    if v.get("congestion", True):     # motor vehicles: tour speed from OSRM minutes x truck factor
        cur, mins, leg_h = portal, 0.0, []
        for s in ordered:
            mm = road(cur, (s["lat"], s["lon"]))[1] if _STRAIGHT(cur, (s["lat"], s["lon"])) >= 0.1 else 0.3
            leg_h.append(mm * STATE["truck_factor"] / 60)
            cur = (s["lat"], s["lon"])
        back_h = road(cur, portal)[1] * STATE["truck_factor"] / 60
        tot = sum(leg_h) + back_h
        t["speed"] = t["km"] / max(tot, 1e-6) / P["traffic_time_factor"]
        t["leg_h"] = [h * P["traffic_time_factor"] for h in leg_h]
        t["back_h"] = back_h * P["traffic_time_factor"]
    return t


def _leg(t, i, clock):
    h = t["leg_h"][i] if "leg_h" in t else t["legs_km"][i] / t["speed"]
    return h * (STATE["rush"] if clock >= RUSH_START_H - 1e-9 else 1.0)


def _back(t, clock):
    h = t["back_h"] if "back_h" in t else t["back_km"] / t["speed"]
    return h * (STATE["rush"] if clock >= RUSH_START_H - 1e-9 else 1.0)


def _tour_feasible_patched(t, v, P):
    l0 = t["leg_h"][0] if "leg_h" in t else t["legs_km"][0] / t["speed"]
    dep = max(m._legal_dep(v, P), P["portal_open_h"] + t["dock_h"], t["stops"][0]["window"][0] - l0)
    clock = dep
    for i, s in enumerate(t["stops"]):
        clock += _leg(t, i, clock)
        clock = max(clock, s["window"][0])
        clock += t["stop_h"][i]
        if clock > s["window"][1] + 1e-9:
            return False
    return True


def _run_tour_patched(t, veh_state, v, P):
    l0 = t["leg_h"][0] if "leg_h" in t else t["legs_km"][0] / t["speed"]
    earliest = max(m._legal_dep(v, P), P["portal_open_h"] + t["dock_h"])
    dep = max(earliest, t["stops"][0]["window"][0] - l0)
    if veh_state["free"] is not None:
        dep = max(dep, veh_state["free"] + t["dock_h"])
    load_start = dep - t["dock_h"]
    clock, done, late = dep, [], 0.0
    for i, s in enumerate(t["stops"]):
        clock += _leg(t, i, clock)
        clock = max(clock, s["window"][0])
        clock += t["stop_h"][i]
        done.append(clock)
        late = max(late, clock - s["window"][1])
    ret = clock + _back(t, clock)
    return dict(load_start=load_start, dep=dep, done=done, ret=ret, late=late)


def _road_group_patched(custs, vehicle, P):
    if STATE["rush_road"] and STATE["rush"] != 1.0:
        ws, _ = m._window(custs[0].get("window"))
        if ws >= RUSH_START_H - 1e-9:
            P = dict(P, traffic_time_factor=P["traffic_time_factor"] * STATE["rush"])
    return _orig["_road_group"](custs, vehicle, P)


@contextlib.contextmanager
def mode(name="osrm", rush=1.0, rush_road=False, truck_factor=TRUCK_FACTOR, road_stop_min=None):
    """Context manager: activate a distance/time mode. Always restores the original model afterwards."""
    saved_defaults = dict(rm.DEFAULTS)
    try:
        STATE.update(rush=rush, rush_road=rush_road, truck_factor=truck_factor)
        m._run_tour, m._tour_feasible, m._road_group = _run_tour_patched, _tour_feasible_patched, _road_group_patched
        if name == "osrm":
            m.hav_km, m._tour_metrics = _hav_patched, _tour_metrics_patched
            # road benchmark city speed = same calibrated value [OSRM 28.6 km/h car between customers / truck factor]
            rm.DEFAULTS["urban_speed_kmh"] = round(SPEED_CUST / truck_factor, 1)
        if road_stop_min is not None:
            rm.DEFAULTS["stop_fixed_min"] = road_stop_min
        yield
    finally:
        for k, f in _orig.items():
            setattr(m, k, f)
        rm.DEFAULTS.clear()
        rm.DEFAULTS.update(saved_defaults)


def ev(site, customers, rent=RENT, **ov):
    lat, lon = SITES[site] if isinstance(site, str) else site
    kw = dict(detour_factor=1.3) if m.hav_km is _hav_patched else {}
    kw.update(ov)
    return m.evaluate_location(lat, lon, "rail_land" if "MUL" in str(site) else "industrial", rent, customers, **kw)


def row(label, r):
    lt = r["lead_time"]
    w = r["by_window"]
    return dict(
        case=label, eup_day=r["volume_eup_per_day"], s0=r["s0_total_excl_main_haul"],
        last_mile=r["cost_per_eup"]["last_mile_vehicles"], road_ref=r["road_ref_per_eup"],
        road_best=r["road_best_per_eup"], max_mh_ref=r["max_main_haul_per_eup"],
        max_mh_best=r["max_main_haul_vs_best_road"],
        wave_max_mh="; ".join(f"{x['window']}:{x['max_main_haul']}" for x in w),
        lt_s0_avg=lt["s0_avg_h"], lt_s0_max=lt["s0_max_h"], lt_road_avg=lt["road_avg_h"], lt_road_max=lt["road_max_h"],
        dispatch_w1=w[0]["container_dispatch_from_cons_hub"] if w else None,
        fleet=json.dumps(r["vehicles"]), plan=r["fleet_plan"],
        bike_eup_share=round(sum(x["eup"] for x in r["shift_plan"] if x["type"] == "bike") / r["volume_eup_per_day"], 3),
        km_s0=r["km"]["s0_last_mile"], km_road=r["km"]["road"],
        co2_s0=r["co2_kg_per_eup"]["s0"], co2_road=r["co2_kg_per_eup"]["road"],
        drivers=r["staff"]["drivers_riders"], portal_workers=r["staff"]["portal_peak_workers"],
        portal_shift=r["staff"]["portal_shift"], portal_m2=r["portal"]["area_m2"],
        yard_m2=r["portal"]["fleet_parking_m2"], late_eup=r["late_eup_in_plan"],
        robust=json.dumps(r["robustness_on_time_share_after_funicular_delay"]),
        first_start=min(x["start_h"] for x in r["shift_plan"]),
        last_end=max(x["end_h"] for x in r["shift_plan"]),
    )
