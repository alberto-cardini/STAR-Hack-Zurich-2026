"""Bridge between the jury demo and the team engine in `model/` (read-only: nothing in model/ is edited).

Every engine parameter can be changed. The slow part is the VRP solver (OR-Tools), so:
  * `vrp.solve` is wrapped with a disk cache keyed on its exact inputs (distance matrix, windows, fleet...).
    Any parameter that changes the routes changes the key; parameters that only change costs never do;
  * a combination never seen before is solved live with a short time limit (LIVE_SECONDS) and stored,
    so coming back to it is instant;
  * all costs come from the engine's own `compare()` / `food_on_shared_fleet()`: demo == engine by construction.
"""
import copy
import hashlib
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # repo root (archive/v2_demo/demo)
MODEL = ROOT / "model"
if str(MODEL) not in sys.path:
    sys.path.insert(0, str(MODEL))

import chain  # noqa: E402
import osm  # noqa: E402
import params  # noqa: E402
import vrp  # noqa: E402
from hub import locate  # noqa: E402

CACHE_FILE = Path(__file__).resolve().parent / "cache" / "solves.json"
LIVE_SECONDS = 2          # time limit for a combination that is not cached yet
ENGINE_SECONDS = 10       # the engine's default; precomputed solves use it

PH = dict(params.PRODUCTS["pharmacy"])
FD = dict(params.PRODUCTS["food"])
P0 = params.Params()

# every parameter the demo exposes, with the engine's default
DEFAULTS = dict(
    # demand
    eup_per_stop=PH["eup_per_stop"], active_share=PH["active_share"], shippers=P0.shippers,
    restocks=P0.restocks, restock_prob=P0.restock_prob, restock_fee=P0.restock_fee_chf,
    restock_deadline=P0.restock_deadline_h,
    window_start=PH["window"][0], window_end=PH["window"][1],
    service_fixed=PH["service_fixed_min"], service_per_eup=PH["service_min_per_eup"],
    days=PH["days_per_year"],
    # fresh food on the same hub
    food=False, food_eup_per_stop=FD["eup_per_stop"], food_share=FD["active_share"],
    food_window_start=FD["window"][0], food_window_end=FD["window"][1], food_cover=FD["cool_box_chf_eup"],
    # network
    road_km=P0.road_haul_km, circuity=P0.circuity, v_urban=P0.v_urban_kmh, v_highway=P0.v_highway_kmh,
    night_ban_end=P0.heavy_earliest_h, max_shift=P0.max_shift_h, prep_h=P0.vehicle_prep_h,
    road_fleet=tuple(PH["road_fleet"]), hub_fleet=tuple(PH["hub_fleet"]),
    # hub
    site="way/14390488",   # Schlachthofareal = hub of the team model (model/demo_data.py)
    rent_level=P0.rent_level, handling_level=P0.handling_level,
    unload_min=P0.unload_min_per_container, move_min=P0.min_per_move, hub_dwell=P0.hub_dwell_min,
    min_crew=P0.hub_min_crew, m2_per_eup=P0.m2_per_eup_day, m2_per_vehicle=P0.m2_per_vehicle,
    staff_wage=params.STAFF["gross_year"],
    # cold chain
    chilled_share=PH["chilled_share"], temp_vehicle=PH["temp_vehicle"], cool_box=PH["cool_box_chf_eup"],
    # what CST charges
    main_haul_price=30.0,
)

_ORIGINAL_SOLVE = vrp.solve
_STAFF_DEFAULT = params.STAFF_COST_H


def model_hash():
    h = hashlib.sha256()
    for name in ("chain.py", "vrp.py", "hub.py", "params.py"):
        h.update((MODEL / name).read_bytes())
    return h.hexdigest()[:16]


_MODEL_HASH = model_hash()


class MissingSolve(Exception):
    """A strict cache was asked for a route plan it does not hold yet."""


class SolveCache:
    """Disk cache around vrp.solve. Key = hash of every solver input except the time limit.
    strict=True never solves: it raises MissingSolve, so the page can hand the work to a background process."""

    def __init__(self, path=CACHE_FILE, live_seconds=LIVE_SECONDS, strict=False):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.live_seconds = live_seconds
        self.strict = strict
        self.misses = 0
        self.live_time = 0.0
        self.dirty = False

    def save(self):
        if self.dirty and str(self.path) != "/nonexistent":
            self.path.parent.mkdir(exist_ok=True)
            self.path.write_text(json.dumps(self.data, separators=(",", ":")))
            self.dirty = False

    def solve(self, dist_km, time_s, demand, windows_s, service_s, fleet, max_span_s, seconds=10, allowed=None):
        raw = json.dumps([_MODEL_HASH, [[round(d, 6) for d in row] for row in dist_km], time_s, demand, windows_s,
                          service_s, fleet, max_span_s, allowed], separators=(",", ":"), default=str)
        key = hashlib.sha256(raw.encode()).hexdigest()[:24]
        if key not in self.data:
            if self.strict:
                raise MissingSolve(key)
            self.misses += 1
            t0 = time.perf_counter()
            secs = seconds if self.live_seconds is None else min(seconds, self.live_seconds)
            routes, unserved = _ORIGINAL_SOLVE(dist_km, time_s, demand, windows_s, service_s, fleet, max_span_s,
                                               secs, allowed)
            self.live_time += time.perf_counter() - t0
            self.data[key] = dict(routes=routes, unserved=unserved, seconds=secs)
            self.dirty = True
        hit = self.data[key]
        return copy.deepcopy(hit["routes"]), list(hit["unserved"])


def merge(dst, src):
    """Add the plans of src to dst; on the same key keep the one solved with the longer time limit (better).
    Returns the number of entries added or upgraded."""
    n = 0
    for k, v in src.items():
        if k not in dst or v.get("seconds", 0) > dst[k].get("seconds", 0):
            dst[k] = v
            n += 1
    return n


_POIS = {}


def pois(kind):
    if kind not in _POIS:
        _POIS[kind] = osm.load(kind)
    return _POIS[kind]


def build_params(s):
    """Engine Params for demo state s. Product dicts are copied, never mutated."""
    ph = dict(PH, eup_per_stop=s["eup_per_stop"], active_share=s["active_share"],
              window=(s["window_start"], s["window_end"]), service_fixed_min=s["service_fixed"],
              service_min_per_eup=s["service_per_eup"], days_per_year=s["days"],
              chilled_share=s["chilled_share"], temp_vehicle=s["temp_vehicle"], cool_box_chf_eup=s["cool_box"],
              road_fleet=list(s["road_fleet"]), hub_fleet=list(s["hub_fleet"]))
    fd = dict(FD, eup_per_stop=s["food_eup_per_stop"], active_share=s["food_share"],
              window=(s["food_window_start"], s["food_window_end"]), cool_box_chf_eup=s["food_cover"],
              days_per_year=s["days"])
    return replace(P0, products={"pharmacy": ph, "food": fd}, road_haul_km=s["road_km"], circuity=s["circuity"],
                   v_urban_kmh=s["v_urban"], v_highway_kmh=s["v_highway"], heavy_earliest_h=s["night_ban_end"],
                   max_shift_h=s["max_shift"], vehicle_prep_h=s["prep_h"], rent_level=s["rent_level"],
                   handling_level=s["handling_level"], unload_min_per_container=s["unload_min"],
                   min_per_move=s["move_min"], hub_dwell_min=s["hub_dwell"], hub_min_crew=s["min_crew"],
                   m2_per_eup_day=s["m2_per_eup"], m2_per_vehicle=s["m2_per_vehicle"], shippers=s["shippers"],
                   restocks=s["restocks"], restock_prob=s["restock_prob"], restock_fee_chf=s["restock_fee"],
                   restock_deadline_h=s["restock_deadline"], solver_seconds=ENGINE_SECONDS)


_SITES = {}


def sites(p, with_food):
    """All candidate plots, ranked as the engine ranks them (eligible first, then annual cost).
    Memoised on every Params field except the distance, which hub.locate does not read (the engine never
    mutates the rows), so the distance curve and repeated reruns skip the ranking."""
    key = (repr(replace(p, road_haul_km=0.0)), with_food)
    if key not in _SITES:
        pts = {"pharmacy": pois("pharmacies")}
        if with_food:
            pts["food"] = pois("food")
        _, rows, area = locate(p, pts, pois("industrial"))
        if len(_SITES) > 256:
            _SITES.clear()
        _SITES[key] = (rows, area)
    return _SITES[key]


def set_staff_wage(gross_year):
    """Hub staff cost per hour [CST 8]. Set absolutely on every call: the params module outlives a rerun."""
    val = gross_year * (1 + params.STAFF["social"]) / params.STAFF["hours_year"]
    params.STAFF_COST_H = val
    chain.STAFF_COST_H = val
    return val


def scenario(s, cache):
    """Engine results for state s. Returns dict(res, h, r, row, p, food, rows)."""
    set_staff_wage(s["staff_wage"])
    p = build_params(s)
    rows, _ = sites(p, s["food"])
    row = next(r for r in rows if r["id"] == s["site"])
    chain.solve = cache.solve
    try:
        res, h, r = chain.compare(p, "pharmacy", pois("pharmacies"), row)
        food = chain.food_on_shared_fleet(p, pois("pharmacies"), pois("food"), row, h) if s["food"] else None
    finally:
        chain.solve = _ORIGINAL_SOLVE
        set_staff_wage(params.STAFF["gross_year"])
    cache.save()
    return dict(res=res, h=h, r=r, row=row, p=p, food=food, rows=rows)


def solve_missing(state, known_data):
    """Runs in a worker process (own copy of the engine, so no shared globals): solve the route plans that
    `state` needs and `known_data` (the page's cache) lacks, at the live time limit. Returns only the new plans.
    Starting from the page's own plans keeps every later solve consistent with what the page already shows."""
    cache = SolveCache(path="/nonexistent")    # the page merges and saves; the worker never writes
    cache.data = dict(known_data)
    known = set(cache.data)
    scenario(state, cache)
    return {k: v for k, v in cache.data.items() if k not in known}


# ------------------------------------------------------------------ cost breakdown (engine formulas)
def freight_parts(p, chain_res, cfg):
    """Split chain.freight(..., 'cost') into km, hours, night, temperature control and surcharges."""
    out = dict(km=0.0, hours=0.0, night=0.0, cold=0.0, surcharges=0.0)
    night_rate = params.NIGHT_SUPPLEMENT_COST * params.DRIVER_SHARE_OF_HOURLY
    chill = chain.vehicle_chill(cfg)
    for r in chain_res["routes"]:
        v = params.VEHICLES[r["vehicle"]]
        start_h = r["start_s"] / 3600 - p.vehicle_prep_h
        night_h = max(0.0, min(params.NIGHT_END_H, start_h + r["span_h"] + p.vehicle_prep_h) - max(0.0, start_h))
        km, hrs, nig = v["c_km"] * r["km"], v["c_h"] * (r["span_h"] + p.vehicle_prep_h), night_rate * v["c_h"] * night_h
        base = km + hrs + nig
        pct = params.SURCHARGES["congestion"] + (params.SURCHARGES["fuel_diesel"] if v["diesel"] else 0)
        out["km"] += km
        out["hours"] += hrs
        out["night"] += nig
        out["cold"] += base * (chill - 1)
        out["surcharges"] += base * chill * pct
    return out


def breakdown(out):
    """CHF per EUP, COST basis, morning round (the engine's max main haul)."""
    res, h, r, p = out["res"], out["h"], out["r"], out["p"]
    cfg = p.products["pharmacy"]
    rp = {k: v / r["eup"] for k, v in freight_parts(p, r, cfg).items()}
    hp = {k: v / h["eup"] for k, v in freight_parts(p, h, cfg).items()}
    return dict(road=rp, hub=hp, handling=res["handling_eup"], space=res["hub_space_eup"],
                cool_box=res["cool_box_eup"], crew=res["hub_crew_extra_eup"])
