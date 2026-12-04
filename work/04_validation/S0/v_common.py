"""Shared helpers for the S0 validation. Imports the S0 model UNCHANGED; patches only in memory.

ONE consistent distance/speed basis for all sites (check 5/8):
  * every leg of BOTH chains (S0 portal<->customer, customer<->customer, road-truck in-city hops) = real OSRM road km
    (cached tables: osrm/table_corrected.json for the corrected portals + 03_locations/S0_MUL/raw/osrm_table.json
    for the original candidate points); points outside the tables: straight line x 1.55 [OSRM mean of the 3 sites]
  * speeds: the SAME model urban speeds for both chains (18 km/h > 3.5 t, 20 km/h vans) [road thread ASSUMPTION];
    the 50 km line-haul of the road truck is untouched (55 km/h).
  * speed sensitivity "osrm22": city speed 22 km/h trucks / 24 vans for BOTH chains (OSRM car 28.6 km/h / 1.3),
    implemented by patching road_model.DEFAULTS and the S0 vehicle speeds (NOT traffic_time_factor, which in
    road_model also scales the 50 km line-haul).
"""
import contextlib, copy, json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "work/02_scenarios/S0"))
import s0_model as m  # noqa: E402
rm, hm = m.rm, m.hm

SITES = {  # id: (lat, lon, location_type, rent)
    "HB_orig": (47.3812, 8.5355, "inner_city", 230.0),
    "BINZ_orig": (47.3615, 8.5200, "industrial", 150.0),
    "MUL_orig": (47.3855, 8.4735, "rail_land", 120.0),
    "HB_c": (47.3805, 8.5325, "inner_city", 230.0),     # SBB yard strip (snaps to Zollstrasse)
    "BINZ_c": (47.3620, 8.5132, "industrial", 150.0),   # Binz industrial core fallback
    "MUL_c": (47.3945, 8.4745, "rail_land", 120.0),     # Muelligen yard south edge
}
_tabs = []
for pts_file, tab_file in ((HERE / "osrm/points_corrected.json", HERE / "osrm/table_corrected.json"),
                           (ROOT / "work/03_locations/S0_MUL/raw/osrm_points.json",
                            ROOT / "work/03_locations/S0_MUL/raw/osrm_table.json")):
    pts = json.loads(pts_file.read_text()); tab = json.loads(tab_file.read_text())
    _tabs.append(({(round(p["lat"], 4), round(p["lon"], 4)): i for i, p in enumerate(pts)}, tab))
_STRAIGHT = m.hav_km
FALLBACK = 1.55
STATS = dict(hit=0, miss=0)


def road_km(a, b):
    ka, kb = (round(float(a[0]), 4), round(float(a[1]), 4)), (round(float(b[0]), 4), round(float(b[1]), 4))
    for idx, tab in _tabs:
        if ka in idx and kb in idx:
            STATS["hit"] += 1
            return tab["distances"][idx[ka]][idx[kb]] / 1000
    STATS["miss"] += 1
    return _STRAIGHT(a, b) * FALLBACK


def _hav_osrm(a, b):
    s = _STRAIGHT(a, b)
    if s < 0.05:          # merging radius / same address: keep geometry
        return s
    return road_km(a, b)


@contextlib.contextmanager
def basis(name="osrm", city_kmh=None):
    """name: 'model' (straight x 1.3, as delivered) | 'osrm' (real km, detour 1.0). city_kmh: truck city speed for
    BOTH chains (vans +2), None = model default 18."""
    saved = dict(rm.DEFAULTS); saved_hav = m.hav_km
    try:
        if name == "osrm":
            m.hav_km = _hav_osrm
        if city_kmh is not None:
            rm.DEFAULTS["urban_speed_kmh"] = city_kmh
        yield
    finally:
        m.hav_km = saved_hav
        rm.DEFAULTS.clear(); rm.DEFAULTS.update(saved)


def ev(site, customers, mode="osrm", city_kmh=None, rent=None, **ov):
    lat, lon, lt, r0 = SITES[site] if isinstance(site, str) else site
    kw = {}
    if mode == "osrm":
        kw["detour_factor"] = 1.0
    if city_kmh is not None:
        kw.update(veh_etruck75_speed_kmh=city_kmh, veh_etruck18_speed_kmh=city_kmh, veh_evan_speed_kmh=city_kmh + 2)
    kw.update(ov)
    with basis(mode, city_kmh):
        return m.evaluate_location(lat, lon, lt, r0 if rent is None else rent, customers, **kw)


def plan(site, customers, mode="osrm", **ov):
    """Return the internal day plan (pool of vehicles with tours/runs) for independent checks."""
    lat, lon, lt, r0 = SITES[site]
    P = {**m.P0, "detour_factor": 1.0 if mode == "osrm" else 1.3, **ov}
    r = ev(site, customers, mode, **ov)
    P["discharge_by"] = r["discharge_by"]
    with basis(mode):
        stops = m._make_stops(customers, P)
        groups = m._waves(stops, P)
        pool, vc, vrows, name = m._best_day_plan((lat, lon), groups, P)
    return r, P, pool


CUST = {k: m.load_customers(k) for k in ("1_shipper_20eup", "2_shippers", "3_shippers_100eup")}
CUST["300_drops_x3"] = m.scale_customers(CUST["3_shippers_100eup"], 3.0)
CUST["300_addr_x3"] = m.densify_customers(CUST["3_shippers_100eup"], 3)


def short(r):
    lt = r["lead_time"]
    return dict(s0=r["s0_total_excl_main_haul"], road_ref=r["road_ref_per_eup"], road_best=r["road_best_per_eup"],
                mh_ref=r["max_main_haul_per_eup"], mh_best=r["max_main_haul_vs_best_road"],
                lt_s0=lt["s0_avg_h"], lt_s0_max=lt["s0_max_h"], lt_road=lt["road_avg_h"], lt_road_max=lt["road_max_h"],
                fleet=r["vehicles"], steps=r["handling_steps"], discharge=r["discharge_by"],
                late=r["late_eup_in_plan"], robust=r["robustness_on_time_share_after_funicular_delay"],
                km_s0=r["km"]["s0_last_mile"], km_road=r["km"]["road"],
                waves=[(w["window"], w["s0_cost_per_eup"], w["road_ref_cost_per_eup"], w["max_main_haul"]) for w in r["by_window"]])
