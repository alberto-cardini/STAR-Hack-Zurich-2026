"""S0 "NO HUB": CST portal + direct cross-dock onto last-mile vehicles. Parametric cost / lead-time model.

Chain: consolidation hub -> (main haul, freight funicular, variable) -> CST portal in Zurich ->
       [1] unload CST container (portal worker, e-pallet truck)  -> short staging lane (<= sync slack, no storage)
       [2] load last-mile vehicle (driver loads own vehicle)       -> tour -> customer.
       Variant handling_mode="roll": the 2 roll containers are rolled straight from the CST container into the
       van / bike trailer by the driver = ONE handling step (the roll container is the last-mile load carrier).
Road comparator: direct truck from the same consolidation hub (work/01_data/road_model.py), each shipper alone.

Tags: [CST] data pack, [CALC] derived, [ASSUMPTION] own (reason given). Cost basis = FULL COST (ASTAG vehicle
rates, handling section A full cost "excl. building" + rent, staff 36.51 CHF/h) like the Phase-1 road benchmark.
Surcharges that the road benchmark carries (congestion %, off-hours +50 %, chilled +20 %) are applied to the S0
last-mile vehicles by the SAME rule, so both chains sit on the same basis (night_mode="benchmark").
night_mode="cost" switches BOTH chains to the legal night supplement (10 %, 23-06) instead.

Public API (used by the location threads):
    evaluate_location(lat, lon, location_type, rent_chf_m2, customers, **overrides) -> dict
    load_customers(scenario="2_shippers") -> list of customer dicts (from customers_base.json)
    generic_case(...) -> dict      synthetic customer grid for break-even analysis
Run `python s0_model.py` to print the README tables and write results_s0.json / sensitivity_s0.csv.
"""
from __future__ import annotations

import copy
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "01_data"
sys.path.insert(0, str(DATA))
import road_model as rm  # noqa: E402
import hub_model as hm   # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# 1. Parameters (all overridable through evaluate_location(**overrides))
# ---------------------------------------------------------------------------------------------------------------
P0 = dict(
    # --- main haul / system
    main_haul_km=50.0,                 # [CST reference ~50 km] consolidation hub -> Zurich portal
    funicular_speed_kmh=hm.SYSTEM["speed_m_s"] * 3.6,   # [CST] 10 m/s
    cons_hub_container_load_min=2.0,   # [ASSUMPTION] time to load one container at the consolidation hub (time only;
                                       #  its cost belongs to the main haul, like truck loading sits in the truck tour)
    transfer_min=hm.A("transfer_funicular_to_hub_min"),     # [ASSUMPTION hub thread] 5 min portal transfer/lift
    unload_min=hm.A("unload_container_min"),                # [ASSUMPTION hub thread] 2 min per container
    sync_slack_min=15.0,               # [ASSUMPTION] containers are scheduled to arrive this long before the vehicle
                                       #  loads (they wait on the portal siding = the ONLY buffer of S0)
    portal_open_h=3.0,                 # [ASSUMPTION] portal staffed from 03:00
    # --- handling
    handling_mode="pallet",            # "pallet" = 2 steps (unload + load); "roll" = 1 step (roll straight in)
    handling_level="mid",              # low/mid/high of CST section A and hub-thread assumptions
    basis="cost",                      # cost basis (see module doc). "market" only changes handling rate & wages
    load_min_per_eup=hm.A("handling_min_per_movement"),     # [ASSUMPTION hub thread] 2 min per movement
    dock_fixed_min=5.0,                # [ASSUMPTION] per tour at portal: pre-sequenced lane, scan, secure (road: 15)
    staff_rate_h=hm.STAFF_COST_H,      # [CST] 58,300 x 1.19 / 1,900 = 36.51 CHF/h
    staff_utilisation=hm.A("staff_utilisation"),            # [ASSUMPTION hub thread] 0.70
    min_shift_staff_h=3.0,             # [ASSUMPTION] minimum paid block per portal worker (part-time morning shift)
    discharge_by="auto",               # "auto" = cheaper of the two below       # "portal_staff": worker unloads containers, driver loads own vehicle
                                       # "driver": driver does both steps (no portal workers besides 1 coordinator)
    portal_night_supplement=0.25,      # [ASSUMPTION/ArG] portal staff 22-07 (night_mode=benchmark): 25 % = temporary
                                       #  night-work wage supplement; conservative vs. 10 % for regular night work
    night_mode="benchmark",            # "benchmark": +50 % off-hours 22-07 on vehicles AND portal staff (= road rule)
                                       # "cost": legal 10 % night supplement 23-06 on both chains
    night_supplement_cost=0.10,        # [CST/ArG] 10 % time compensation for regular night work
    operating_days=300,                # [ASSUMPTION hub thread] Mon-Sat
    # --- space & infrastructure (S0 = loading area only, no storage)
    portal_fixed_m2=40.0,              # [ASSUMPTION] dispatch box, WC/social, pallet-truck charging (hub S1: 150)
    bay_m2={"bike": 12.0, "evan": 35.0, "etruck75": 55.0, "etruck18": 70.0},  # [ASSUMPTION] bay + manoeuvre
    staging_m2_per_eup=1.9,            # [ASSUMPTION] 0.96 m2 EUP footprint x 2 for lane access
    empties_m2_per_daily_eup=0.2,      # [ASSUMPTION] empties/returns waiting for the next up-going container
    fleet_on_site=True,                # vehicles park & charge at the portal between waves
    fleet_m2={"bike": 4.0, "evan": 30.0, "etruck75": 45.0, "etruck18": 60.0},  # [ASSUMPTION hub thread + truck]
    yard_rent_factor=0.6,              # [ASSUMPTION] open yard/parking vs. built floor
    dock_invest_level="low",           # ground-level bays (no leveller) -> CHF 15k [ASSUMPTION hub thread]
    # --- last mile
    vehicles_allowed=("bike", "evan", "etruck75", "etruck18"),
    etruck_night_ban_exempt=False,     # sensitivity: permit for silent e-trucks >3.5 t before 05:00 (city/ASTRA)
    fleet_mode="auto",                 # "auto" = cheapest mix per window; or one of the vehicle keys
    detour_factor=1.3,                 # [ASSUMPTION CONTEXT.md] road km = straight line x 1.3
    bike_max_km=4.0,                   # [ASSUMPTION] max portal->customer straight-line distance for bikes
    min_shift_driver_h=4.0,            # [ASSUMPTION] minimum paid driver/rider block per vehicle and day
    max_shift_h=9.5,                   # [ASSUMPTION/ArG] max working span per driver (incl. breaks)
    congestion_pct=rm.CONGESTION_PCT,  # [CST] 7.28 % of freight, applied to vans/trucks (not bikes)
    chilled_mode="vehicle",            # "vehicle": +20 % vehicle tariff on tours carrying chilled [CST]
                                       # "passive": insulated roll-container covers + eutectic plates
    passive_chill_chf_per_eup=1.5,     # [ASSUMPTION] cover ~CHF 600 / 3 y + plate freezing & handling
    chilled_handling_surcharge=hm.A("chilled_handling_surcharge"),  # [ASSUMPTION hub thread] 20 %
    merge_radius_m=25.0,
    wave_overlap_h=1.0,                # [ASSUMPTION] windows overlapping >= 1 h are served by the same wave               # stops of different shippers at the same address are merged (bundling)
    default_kg_per_eup=300.0,          # [ASSUMPTION road thread]
    # --- road comparator
    road_distance_km=50.0,             # same consolidation hub
    road_vehicle="truck18_diesel",     # Phase-1 reference
    road_alternatives=("truck18_diesel", "truck18_electric", "van_diesel", "van_electric"),
    road_night_ban_exempt=False,
    road_margin_pct=0.0,
    traffic_time_factor=1.0,           # x driving time in the city for road trucks AND S0 vans/trucks (not bikes)
    # --- emissions
    main_haul_kwh_per_eup=2.0,         # [ASSUMPTION] cable-hauled funicular ~0.13 kWh/tkm x 0.3 t x 50 km
    electricity_kg_per_kwh=rm.EWZ_KG_PER_KWH,   # [CST] ewz 0.017
)

# Last-mile vehicles. Van & 18 t truck rates [CST]; bike & 7.5 t truck [ASSUMPTION].
_bike_capital_h = (15_000 * hm.annuity(0.04, 5) + 2_500) / 1_500   # [ASSUMPTION] bike+trailer CHF 15k, 5 y, maint.+ins.
VEH = {
    "bike": dict(label="E-cargo bike + trailer (2 roll containers)", cap_eup=1.0, payload_kg=250.0,
                 rider_overhead=0.10, capital_h=_bike_capital_h, var_km=0.08, speed_kmh=14.0,
                 stop_fixed_min=6.0, unload_min_per_t=5.0, over_3_5t=False, ef_kg_km=0.0128, congestion=False,
                 note="[ASSUMPTION] heavy cargo bike + trailer (e.g. 2 roll containers, <=250 kg); "
                      "fixed = rider 36.51 x 1.10 overhead + bike capital/maintenance per h; 14 km/h; 6 min/stop"),
    "evan": dict(label="E-van 3.5 t", src="van_electric", speed_kmh=rm.DEFAULTS["urban_speed_kmh"] + 2.0,
                 stop_fixed_min=rm.DEFAULTS["stop_fixed_min"], unload_min_per_t=rm.DEFAULTS["unload_min_per_t"],
                 congestion=True, note="[CST] rates 69.02 CHF/h incl. driver, 0.48 CHF/km, payload 0.85 t"),
    "etruck75": dict(label="E-truck 7.5 t (small)", cap_floor=12, payload_kg=3_000.0, fixed_h=76.0, var_km=0.66,
                     speed_kmh=rm.DEFAULTS["urban_speed_kmh"], stop_fixed_min=rm.DEFAULTS["stop_fixed_min"],
                     unload_min_per_t=rm.DEFAULTS["unload_min_per_t"], over_3_5t=True, ef_kg_km=0.25, congestion=True,
                     note="[ASSUMPTION] CHF 170k BEV box truck; rates interpolated by purchase price between CST e-van "
                          "(102k: 69.02/h, 0.48/km) and CST 18 t e-truck (385k: 97.68/h, 1.23/km); 12 EUP floor, 3 t "
                          "payload; EF interpolated mobitool 0.181-0.345 kg/vkm. Night ban applies (>3.5 t)."),
    "etruck18": dict(label="E-truck 18 t", src="truck18_electric", speed_kmh=rm.DEFAULTS["urban_speed_kmh"],
                     stop_fixed_min=rm.DEFAULTS["stop_fixed_min"], unload_min_per_t=rm.DEFAULTS["unload_min_per_t"],
                     congestion=True, note="[CST] rates; night ban applies"),
}


def _veh(key, P):
    v = dict(VEH[key])
    if "src" in v:
        s = rm.VEHICLES[v["src"]]
        v.update(cap_floor=s.floor_eup, payload_kg=s.payload_t * 1000, fixed_h=s.fixed_chf_h, var_km=s.var_chf_km,
                 over_3_5t=s.over_3_5t, ef_kg_km=s.ef_kg_km)
    if key == "bike":
        v["fixed_h"] = P["staff_rate_h"] * (1 + v["rider_overhead"]) + v["capital_h"]
        v["cap_floor"] = v["cap_eup"]
        v["driver_share"] = P["staff_rate_h"] / v["fixed_h"]
    else:
        v["driver_share"] = 0.65   # [ASSUMPTION road thread]
    for k, val in P.items():       # overrides like veh_bike_fixed_h=50
        if k.startswith(f"veh_{key}_"):
            v[k[len(f"veh_{key}_"):]] = val
    return v


# ---------------------------------------------------------------------------------------------------------------
# 2. Geometry helpers
# ---------------------------------------------------------------------------------------------------------------
def hav_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(min(1.0, h)))


def _clock(x):
    x = x.strip()
    if ":" in x:
        h, m = x.split(":")
        return int(h) + int(m) / 60
    if len(x) == 4 and x.isdigit():
        return int(x[:2]) + int(x[2:]) / 60
    return float(x)


def _window(w):
    """[start, end] in decimal hours, or strings like "04:30-07:00", "0430-0700", "7-11", "pre07"."""
    if w is None:
        return (6.0, 12.0)
    if isinstance(w, str):
        s = w.lower().strip()
        if s in ("pre07", "before07", "before_07"):
            return (4.5, 7.0)
        a, b = s.replace("_", "-").split("-")
        return (_clock(a), _clock(b))
    return (float(w[0]), float(w[1]))


def _nn_order(start, pts):
    order, cur, rest = [], start, list(pts)
    while rest:
        nxt = min(rest, key=lambda p: hav_km(cur, (p["lat"], p["lon"])))
        rest.remove(nxt)
        order.append(nxt)
        cur = (nxt["lat"], nxt["lon"])
    return order


def _overlap(a0, a1, w0, w1):
    return rm._overlap(a0, a1, w0, w1)


# ---------------------------------------------------------------------------------------------------------------
# 3. Stops (merge shippers at the same address), tours, schedule
# ---------------------------------------------------------------------------------------------------------------
def _make_stops(customers, P):
    stops = []
    for c in customers:
        w = _window(c.get("window"))
        kg = float(c.get("kg_per_eup", P["default_kg_per_eup"]))
        e = float(c["eup_per_day"])
        if e <= 0:
            continue
        hit = None
        for s in stops:
            if (hav_km((s["lat"], s["lon"]), (c["lat"], c["lon"])) * 1000 <= P["merge_radius_m"]
                    and min(s["window"][1], w[1]) - max(s["window"][0], w[0]) >= 0.5):
                hit = s
                break
        if hit:
            tot = hit["eup"] + e
            hit["chilled_eup"] += e * float(c.get("chilled_share", 0))
            hit["kg"] += e * kg
            hit["window"] = (max(hit["window"][0], w[0]), min(hit["window"][1], w[1]))
            hit["eup"] = tot
            hit["members"].append(c.get("name", "?"))
            hit["shippers"].add(c.get("shipper", "default"))
        else:
            stops.append(dict(lat=float(c["lat"]), lon=float(c["lon"]), eup=e, kg=e * kg,
                              chilled_eup=e * float(c.get("chilled_share", 0)), window=w,
                              members=[c.get("name", "?")], shippers={c.get("shipper", "default")}))
    return stops


def _cap_for(v, kg_per_eup):
    return max(0.0, min(v["cap_floor"], v["payload_kg"] / kg_per_eup))


def _tour_metrics(portal, ordered, v, P):
    km, legs, cur = 0.0, [], portal
    for s in ordered:
        d = hav_km(cur, (s["lat"], s["lon"])) * P["detour_factor"]
        legs.append(d)
        km += d
        cur = (s["lat"], s["lon"])
    back = hav_km(cur, portal) * P["detour_factor"]
    eup = sum(s["eup"] for s in ordered)
    per_eup = P["load_min_per_eup"] + (P["unload_min"] if (P["discharge_by"] == "driver"
                                                         and P["handling_mode"] == "pallet") else 0.0)
    dock_h = (P["dock_fixed_min"] + per_eup * eup) / 60
    stop_h = [(v["stop_fixed_min"] + v["unload_min_per_t"] * s["kg"] / 1000) / 60 for s in ordered]
    return dict(stops=ordered, eup=eup, kg=sum(s["kg"] for s in ordered),
                chilled_eup=sum(s["chilled_eup"] for s in ordered), legs_km=legs, back_km=back,
                km=km + back, dock_h=dock_h, stop_h=stop_h,
                speed=v["speed_kmh"] / (P["traffic_time_factor"] if v["congestion"] else 1.0),
                window=(max(s["window"][0] for s in ordered), min(s["window"][1] for s in ordered)))


def _legal_dep(v, P):
    ban = v["over_3_5t"] and not P["etruck_night_ban_exempt"]
    return max(P["portal_open_h"], 5.0 if ban else 0.0)   # [CST] night ban 22-05 for >3.5 t


def _tour_feasible(t, v, P):
    dep = max(_legal_dep(v, P), P["portal_open_h"] + t["dock_h"],
              t["stops"][0]["window"][0] - t["legs_km"][0] / t["speed"])
    clock = dep
    for i, s in enumerate(t["stops"]):
        clock += t["legs_km"][i] / t["speed"]
        clock = max(clock, s["window"][0])
        clock += t["stop_h"][i]
        if clock > s["window"][1] + 1e-9:
            return False
    return True


def _build_tours(portal, stops, vkey, P):
    v = _veh(vkey, P)
    pieces = []
    for s in stops:
        kgpe = s["kg"] / s["eup"]
        cap = _cap_for(v, kgpe)
        if cap < 0.25:
            return None
        e = s["eup"]
        while e > cap + 1e-9:
            f = cap / s["eup"]
            pieces.append({**s, "eup": cap, "kg": s["kg"] * f, "chilled_eup": s["chilled_eup"] * f})
            e -= cap
        f = e / s["eup"]
        pieces.append({**s, "eup": e, "kg": s["kg"] * f, "chilled_eup": s["chilled_eup"] * f})
    ang = lambda p: math.atan2(p["lat"] - portal[0], (p["lon"] - portal[1]) * math.cos(math.radians(portal[0])))
    pieces.sort(key=ang)
    # start the sweep at the largest angular gap
    if len(pieces) > 2:
        a = [ang(p) for p in pieces]
        gaps = [(a[(i + 1) % len(a)] - a[i]) % (2 * math.pi) for i in range(len(a))]
        k = gaps.index(max(gaps)) + 1
        pieces = pieces[k:] + pieces[:k]
    tours, cur = [], []
    for p in pieces:
        trial = cur + [p]
        eup = sum(x["eup"] for x in trial)
        kg = sum(x["kg"] for x in trial)
        ok = eup <= v["cap_floor"] + 1e-9 and kg <= v["payload_kg"] + 1e-6
        if ok:
            t = _tour_metrics(portal, _nn_order(portal, trial), v, P)
            ok = _tour_feasible(t, v, P)
        if ok or not cur:
            cur = trial
        else:
            tours.append(_tour_metrics(portal, _nn_order(portal, cur), v, P))
            cur = [p]
    if cur:
        tours.append(_tour_metrics(portal, _nn_order(portal, cur), v, P))
    for t in tours:
        t["vkey"] = vkey
        t["dur_h"] = t["dock_h"] + t["km"] / t["speed"] + sum(t["stop_h"])
    return tours


def _run_tour(t, veh_state, v, P):
    """Place tour t on a vehicle that is free at veh_state['free'] (None = fresh). Return timing dict."""
    leg1 = t["legs_km"][0] / t["speed"]
    earliest = max(_legal_dep(v, P), P["portal_open_h"] + t["dock_h"])
    dep = max(earliest, t["stops"][0]["window"][0] - leg1)
    if veh_state["free"] is not None:
        dep = max(dep, veh_state["free"] + t["dock_h"])
    load_start = dep - t["dock_h"]
    clock, done, late = dep, [], 0.0
    for i, s in enumerate(t["stops"]):
        clock += t["legs_km"][i] / t["speed"]
        clock = max(clock, s["window"][0])
        clock += t["stop_h"][i]
        done.append(clock)
        late = max(late, clock - s["window"][1])
    ret = clock + t["back_km"] / t["speed"]
    return dict(load_start=load_start, dep=dep, done=done, ret=ret, late=late)


def _schedule(groups_tours, P):
    """groups_tours: list of (window, [tours]) sorted by window start. Vehicles are re-used across windows."""
    pool = {}
    for _, tours in groups_tours:
        by_type = {}
        for t in tours:
            by_type.setdefault(t["vkey"], []).append(t)
        for vkey, ts in by_type.items():
            v = _veh(vkey, P)
            base = pool.setdefault(vkey, [])
            ts = sorted(ts, key=lambda t: -t["dur_h"])
            for extra in range(0, len(ts) + 1):
                trial = copy.deepcopy(base) + [dict(free=None, first=None, tours=[], runs=[]) for _ in range(extra)]
                ok = True
                placed = []
                for t in ts:
                    best = None
                    for vi, vs in enumerate(trial):
                        r = _run_tour(t, vs, v, P)
                        first = vs["first"] if vs["first"] is not None else r["load_start"]
                        if r["late"] > 1e-6 or r["ret"] - first > P["max_shift_h"]:
                            continue
                        key = (r["done"][-1], vi)
                        if best is None or key < best[0]:
                            best = (key, vi, r)
                    if best is None:
                        if extra < len(ts):
                            ok = False
                            break
                        # infeasible even with one vehicle per tour: place on a fresh vehicle, flag lateness
                        vs = dict(free=None, first=None, tours=[], runs=[])
                        trial.append(vs)
                        r = _run_tour(t, vs, v, P)
                        best = ((0, 0), len(trial) - 1, r)
                    _, vi, r = best
                    vs = trial[vi]
                    vs["first"] = r["load_start"] if vs["first"] is None else vs["first"]
                    vs["free"] = r["ret"]
                    vs["tours"].append(t)
                    vs["runs"].append(r)
                    placed.append(r)
                if ok:
                    pool[vkey] = trial
                    break
    return pool


# ---------------------------------------------------------------------------------------------------------------
# 4. Costing
# ---------------------------------------------------------------------------------------------------------------
def _vehicle_costs(pool, P):
    out, rows = {}, []
    for vkey, vehicles in pool.items():
        v = _veh(vkey, P)
        for i, vs in enumerate(vehicles):
            if not vs["tours"]:
                continue
            first, last = vs["first"], max(r["ret"] for r in vs["runs"])
            span = last - first
            paid = max(span, P["min_shift_driver_h"])
            km = sum(t["km"] for t in vs["tours"])
            base_km, base_h = km * v["var_km"], paid * v["fixed_h"]
            busy = [t["dur_h"] for t in vs["tours"]]
            chill_share = sum(b for b, t in zip(busy, vs["tours"]) if t["chilled_eup"] > 1e-9) / sum(busy)
            chilled = rm.CHILLED_PCT * (base_km + base_h) * chill_share if P["chilled_mode"] == "vehicle" else 0.0
            if P["night_mode"] == "benchmark":
                off = rm.OFF_HOURS_PCT * v["fixed_h"] * _overlap(first, first + paid, 22.0, 7.0)
            else:
                off = (P["night_supplement_cost"] * v["driver_share"] * v["fixed_h"]
                       * _overlap(first, first + paid, 23.0, 6.0))
            freight = base_km + base_h + chilled + off
            cong = P["congestion_pct"] * freight if v["congestion"] else 0.0
            total = freight + cong
            rows.append(dict(vehicle=f"{vkey}#{i+1}", type=vkey, start_h=round(first, 2), end_h=round(last, 2),
                             paid_h=round(paid, 2), tours=len(vs["tours"]), eup=round(sum(t["eup"] for t in vs["tours"]), 2),
                             stops=sum(len(t["stops"]) for t in vs["tours"]), km=round(km, 1),
                             cost_chf=round(total, 1)))
            comp = out.setdefault(vkey, dict(n=0, paid_h=0.0, km=0.0, distance=0.0, time=0.0, chilled=0.0,
                                             night=0.0, congestion=0.0, total=0.0, co2=0.0, eup=0.0))
            comp["n"] += 1
            comp["paid_h"] += paid
            comp["km"] += km
            comp["distance"] += base_km
            comp["time"] += base_h
            comp["chilled"] += chilled
            comp["night"] += off
            comp["congestion"] += cong
            comp["total"] += total
            comp["co2"] += km * v["ef_kg_km"]
            comp["eup"] += sum(t["eup"] for t in vs["tours"])
            # allocate vehicle cost to tours by busy time (for per-window reporting)
            for t, b in zip(vs["tours"], busy):
                t["alloc_cost"] = total * b / sum(busy)
    return out, rows


def _portal_ops(pool, P, daily_volume):
    """Container discharge profile, portal staff, bays, staging area."""
    events = []   # (load_start, dep, eup, vkey)
    for vkey, vehicles in pool.items():
        for vs in vehicles:
            for t, r in zip(vs["tours"], vs["runs"]):
                events.append((r["load_start"], r["dep"], t["eup"], vkey))
    if not events:
        return {}
    slot = 0.25
    t0 = math.floor((min(e[0] for e in events) - P["sync_slack_min"] / 60) / slot) * slot
    t1 = max(e[1] for e in events)
    nslots = int(math.ceil((t1 - t0) / slot)) + 1
    unload = [0.0] * nslots
    for ls, dep, eup, _ in events:     # containers discharged from (loading - slack) until departure
        a, b = ls - P["sync_slack_min"] / 60, dep
        for k in range(nslots):
            s0 = t0 + k * slot
            ov = max(0.0, min(b, s0 + slot) - max(a, s0))
            if b > a:
                unload[k] += eup * ov / (b - a)
    per_worker_h = 60.0 / P["unload_min"] * P["staff_utilisation"]
    if P["handling_mode"] == "roll" or P["discharge_by"] == "driver":
        need = [1 if u > 0 else 0 for u in unload]    # coordinator only; drivers discharge/roll the containers
    else:
        need = [max(1, math.ceil(u / (per_worker_h * slot) - 1e-9)) if u > 0 else 0 for u in unload]
    first = next(k for k, n in enumerate(need) if n)
    last = max(k for k, n in enumerate(need) if n)
    need = [max(1, n) if first <= k <= last else 0 for k, n in enumerate(need)]   # coordinator present
    staff_h = sum(need) * slot
    peak = max(need)
    staff_h = max(staff_h, peak * P["min_shift_staff_h"])
    span = (first * slot + t0, (last + 1) * slot + t0)
    night_h_share = 0.0
    if staff_h > 0:
        win = (22.0, 7.0) if P["night_mode"] == "benchmark" else (23.0, 6.0)
        nh = sum(n * _overlap(t0 + k * slot, t0 + (k + 1) * slot, *win) for k, n in enumerate(need))
        night_h_share = nh / max(1e-9, sum(need) * slot)
    sup = P["portal_night_supplement"] if P["night_mode"] == "benchmark" else P["night_supplement_cost"]
    rate = P["staff_rate_h"] if P["basis"] == "cost" else hm.MARKET["staff_per_h"]
    staff_cost = staff_h * rate * (1 + night_h_share * sup)
    # bays: max simultaneous loading per vehicle type
    bays = {}
    for vkey in {e[3] for e in events}:
        ev = [e for e in events if e[3] == vkey]
        bays[vkey] = max(sum(1 for e in ev if e[0] <= x[0] < e[1]) for x in ev)
    staged = max(sum(e[2] for e in events if x[0] - P["sync_slack_min"] / 60 <= e[0] - P["sync_slack_min"] / 60 <= x[0]
                     or (e[0] - P["sync_slack_min"] / 60 <= x[0] <= e[1])) for x in events)
    peak_eup_h = max(unload) / slot
    return dict(staff_h=staff_h, staff_cost=staff_cost, peak_workers=peak, span=span, night_share=night_h_share,
                bays=bays, staged_peak_eup=staged, peak_eup_per_h=peak_eup_h,
                unloading_points=(peak if (P["handling_mode"] == "pallet" and P["discharge_by"] != "driver")
                                  else max(1, math.ceil(peak_eup_h / per_worker_h))),
                dock_check=hm.dock_capacity_check(peak_eup_h, docks=max(1, peak)))


# ---------------------------------------------------------------------------------------------------------------
# 5. Road comparator (same customers, each shipper drives its own direct truck from the consolidation hub)
# ---------------------------------------------------------------------------------------------------------------
def _road_group(custs, vehicle, P):
    n = len(custs)
    eup = sum(float(c["eup_per_day"]) for c in custs)
    kg = sum(float(c["eup_per_day"]) * float(c.get("kg_per_eup", P["default_kg_per_eup"])) for c in custs) / eup
    chilled = sum(float(c["eup_per_day"]) * float(c.get("chilled_share", 0)) for c in custs) / eup >= 0.5
    ws, we = _window(custs[0].get("window"))
    pps = eup / n
    hops = []
    if n > 1:
        order = _nn_order((custs[0]["lat"], custs[0]["lon"]), [dict(c, lat=float(c["lat"]), lon=float(c["lon"]))
                                                               for c in custs[1:]])
        cur = (custs[0]["lat"], custs[0]["lon"])
        for o in order:
            hops.append(hav_km(cur, (o["lat"], o["lon"])) * P["detour_factor"])
            cur = (o["lat"], o["lon"])
    hop = sum(hops) / len(hops) if hops else rm.DEFAULTS["inter_stop_km"]
    veh = rm.resolve_vehicle(vehicle)
    cap = rm.capacity_eup(veh, kg, chilled)
    if cap <= 0:
        return None
    pps_eff = min(pps, cap)
    kw = dict(distance_km_one_way=P["road_distance_km"], inter_stop_km=hop, eup_weight_kg=kg, chilled=chilled,
              deliver_before_h=we, earliest_drop_h=ws, night_ban_exempt=P["road_night_ban_exempt"],
              margin_pct=P["road_margin_pct"], congestion_time_factor=P["traffic_time_factor"])
    if P["night_mode"] == "cost":
        kw.update(off_hours=False, night_supplement=True)
    # stops per tour limited by capacity and window; split drops larger than capacity into extra stops
    n_eff = max(n, math.ceil(eup / cap - 1e-9))
    pps_eff = min(eup / n_eff, float(cap))
    full = rm.road_tour(vehicle, pallets_per_stop=pps_eff, **kw)
    smax = min(full["stops"], n_eff)
    q, r = divmod(n_eff, smax)
    tours = [rm.road_tour(vehicle, pallets_per_stop=pps_eff, stops_per_tour=smax, **kw)] * q
    if r:
        tours.append(rm.road_tour(vehicle, pallets_per_stop=pps_eff, stops_per_tour=r, **kw))
    cost = sum(t["cost_tour_chf"] for t in tours)
    lt = sum(t["lead_time_avg_h"] * t["pallets"] for t in tours) / sum(t["pallets"] for t in tours)
    return dict(vehicle=vehicle, eup=eup, stops=n_eff, pps=pps_eff, inter_stop_km=hop, tours=len(tours),
                cost=cost, cost_per_eup=cost / eup, lead_time_avg_h=lt,
                lead_time_max_h=max(t["lead_time_max_h"] for t in tours),
                km=sum(t["tour_km"] for t in tours), co2=sum(t["co2_kg_tour"] for t in tours),
                truck_hours=sum(t["tour_h"] for t in tours),
                latest_dispatch_h=min(t["start_loading_h"] for t in tours),
                flags=sorted({f for t in tours for f in t["flags"]}))


def road_baseline(customers, **overrides):
    P = {**P0, **overrides}
    groups = {}
    for c in customers:
        groups.setdefault((c.get("shipper", "default"), _window(c.get("window"))), []).append(c)
    res = {"ref": [], "best": []}
    for (sh, w), cs in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0])):
        ref = _road_group(cs, P["road_vehicle"], P)
        alts = [x for x in (_road_group(cs, a, P) for a in P["road_alternatives"]) if x]
        best = min(alts, key=lambda x: x["cost"])
        for k, r in (("ref", ref), ("best", best)):
            res[k].append(dict(r, shipper=sh, window=w))
    out = {}
    for k in ("ref", "best"):
        rows = res[k]
        eup = sum(r["eup"] for r in rows)
        out[k] = dict(cost_per_eup=sum(r["cost"] for r in rows) / eup,
                      lead_time_avg_h=sum(r["lead_time_avg_h"] * r["eup"] for r in rows) / eup,
                      lead_time_max_h=max(r["lead_time_max_h"] for r in rows),
                      km=sum(r["km"] for r in rows), co2_per_eup=sum(r["co2"] for r in rows) / eup,
                      tours=sum(r["tours"] for r in rows), truck_hours=sum(r["truck_hours"] for r in rows),
                      groups=[{kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in r.items()} for r in rows])
    return out


# ---------------------------------------------------------------------------------------------------------------
# 6. Main entry point
# ---------------------------------------------------------------------------------------------------------------
DEFAULT_RENT = {"inner_city": 205.0, "city_edge": 130.0, "periphery": 90.0, "rail_land": 120.0,
                "industrial": 140.0}   # [CST] range mids; rail_land/industrial = [ASSUMPTION] between edge and inner


def _plan_window(portal, stops, P):
    """Choose the vehicle plan for one delivery window (auto = cheapest of pure and bike+motor mixes)."""
    allowed = [P["fleet_mode"]] if P["fleet_mode"] != "auto" else list(P["vehicles_allowed"])
    options = []
    motor = [k for k in allowed if k != "bike"]
    for m in motor:
        options.append({m: stops})
    if "bike" in allowed:
        for thr in (0.5, 1.0, 2.0):
            near = [s for s in stops if hav_km(portal, (s["lat"], s["lon"])) <= P["bike_max_km"]
                    and s["eup"] <= thr + 1e-9]
            far = [s for s in stops if s not in near]
            if not far:
                options.append({"bike": near})
            for m in motor:
                if near and far:
                    options.append({"bike": near, m: far})
    best = None
    for opt in options:
        tours = []
        ok = True
        for vkey, sts in opt.items():
            ts = _build_tours(portal, sts, vkey, P)
            if ts is None:
                ok = False
                break
            tours += ts
        if not ok:
            continue
        # exact: schedule this wave alone and cost the vehicles (min shifts, night, chilled, congestion)
        pool = _schedule([(None, tours)], P)
        vc, _ = _vehicle_costs(pool, P)
        est = sum(d["total"] for d in vc.values())
        if best is None or est < best[0]:
            best = (est, tours)
    return best[1]


def _split_bike(portal, stops, thr, P):
    near = [s for s in stops if hav_km(portal, (s["lat"], s["lon"])) <= P["bike_max_km"] and s["eup"] <= thr + 1e-9]
    return near, [s for s in stops if s not in near]


def _best_day_plan(portal, groups, P):
    """Whole-day fleet plans (vehicles are re-used across waves, so the choice must be made for the day):
    (a) cheapest mix per wave (myopic), (b) one motor type all day, optionally with e-cargo bikes for small drops
    near the portal. Each plan is scheduled and costed exactly; the cheapest is returned."""
    allowed = [P["fleet_mode"]] if P["fleet_mode"] != "auto" else list(P["vehicles_allowed"])
    motor = [k for k in allowed if k != "bike"]
    plans = {"per-wave cheapest": lambda w, sts: _plan_window(portal, sts, P)}
    for m in motor:
        plans[f"{m} all day"] = (lambda m: lambda w, sts: _build_tours(portal, sts, m, P))(m)
        if "bike" in allowed:
            for thr in (0.5, 1.0):
                def f(w, sts, m=m, thr=thr):
                    near, far = _split_bike(portal, sts, thr, P)
                    a = _build_tours(portal, near, "bike", P) if near else []
                    b = _build_tours(portal, far, m, P) if far else []
                    return None if (a is None or b is None) else a + b
                plans[f"{m} + bikes (drops <= {thr} EUP, <= {P['bike_max_km']} km)"] = f
    if not motor:
        plans["bike all day"] = lambda w, sts: _build_tours(portal, sts, "bike", P)
    best = None
    for name, fn in plans.items():
        gt = []
        for w, sts in groups:
            ts = fn(w, sts)
            if ts is None:
                gt = None
                break
            for t in ts:
                t["wave"] = w
            gt.append((w, ts))
        if gt is None:
            continue
        pool = _schedule(gt, P)
        vc, vrows = _vehicle_costs(pool, P)
        late = sum(1 for vs in pool.values() for v in vs for r in v["runs"] if r["late"] > 1e-6)
        cost = sum(d["total"] for d in vc.values()) + 1e6 * late
        if best is None or cost < best[0]:
            best = (cost, pool, vc, vrows, name)
    return best[1], best[2], best[3], best[4]


def _waves(stops, P):
    """Group stops into delivery waves: windows overlapping >= wave_overlap_h are planned together."""
    waves = []
    for s in sorted(stops, key=lambda s: s["window"]):
        for w in waves:   # compare with the wave's common core (intersection), so waves do not chain
            if min(w["core"][1], s["window"][1]) - max(w["core"][0], s["window"][0]) >= P["wave_overlap_h"]:
                w["stops"].append(s)
                w["core"] = (max(w["core"][0], s["window"][0]), min(w["core"][1], s["window"][1]))
                w["win"] = (min(w["win"][0], s["window"][0]), max(w["win"][1], s["window"][1]))
                break
        else:
            waves.append(dict(win=s["window"], core=s["window"], stops=[s]))
    return [(w["win"], w["stops"]) for w in waves]


def evaluate_location(lat, lon, location_type="city_edge", rent_chf_m2=None, customers=None, **overrides):
    """Evaluate the S0 design (CST portal + direct cross-dock) at a portal location.

    lat, lon        portal coordinates (WGS84)
    location_type   'inner_city' | 'city_edge' | 'industrial' | 'rail_land' | 'periphery' (sets default rent)
    rent_chf_m2     CHF/m2/yr for the portal loading area (None -> default by type, [CST] range mids)
    customers       list of {name, lat, lon, eup_per_day, chilled_share, window, [shipper], [kg_per_eup]}
                    window = [start_h, end_h] or "04:30-07:00" style string. None -> base scenario "2_shippers".
    overrides       any key of P0 (e.g. handling_mode="roll", main_haul_km=30, staff_rate_h=94,
                    vehicles_allowed=("evan",), night_mode="cost", veh_bike_fixed_h=50 ...)
    Returns a dict; all money in CHF per EUP unless stated, excl. VAT; main haul EXCLUDED from S0 cost.
    """
    P = {**P0, **overrides}
    if customers is None:
        customers = load_customers("2_shippers")
    if P["discharge_by"] == "auto":
        ov = {k: v for k, v in overrides.items() if k != "discharge_by"}
        rs = [evaluate_location(lat, lon, location_type, rent_chf_m2, customers, discharge_by=d, **ov)
              for d in ("portal_staff", "driver")]
        return min(rs, key=lambda r: r["s0_total_excl_main_haul"])
    rent = float(rent_chf_m2) if rent_chf_m2 is not None else DEFAULT_RENT.get(location_type, 150.0)
    portal = (float(lat), float(lon))
    V = sum(float(c["eup_per_day"]) for c in customers)
    stops = _make_stops(customers, P)
    groups = _waves(stops, P)
    pool, vc, vrows, plan_name = _best_day_plan(portal, groups, P)
    ops = _portal_ops(pool, P, V)

    # ---- portal handling (hub_model, cost basis, bottom-up staff replaces personnel component)
    steps = ["unload_container", "movement"] if P["handling_mode"] == "pallet" else ["unload_container"]
    chilled_eup = sum(s["chilled_eup"] for s in stops)
    chilled_share = chilled_eup / V
    bay_m2 = sum(P["bay_m2"][k] * n for k, n in ops["bays"].items())
    staging = ops["staged_peak_eup"] * P["staging_m2_per_eup"] if P["handling_mode"] == "pallet" else 0.0
    area = P["portal_fixed_m2"] + bay_m2 + staging + P["empties_m2_per_daily_eup"] * V
    fleet_n = {k: d["n"] for k, d in vc.items()}
    fleet_area = sum(P["fleet_m2"][k] * n for k, n in fleet_n.items()) if P["fleet_on_site"] else 0.0
    parking_annual = fleet_area * rent * P["yard_rent_factor"]
    infra_docks, _ = hm.infra_annual(n_docks=sum(ops["bays"].values()), level=P["dock_invest_level"])
    infra_ch, _ = hm.infra_annual(n_evan_chargers=sum(n for k, n in fleet_n.items() if k != "bike"),
                                  n_bike_chargers=fleet_n.get("bike", 0))
    hub = hm.hub_chain_cost_per_pallet(steps=steps, basis=P["basis"], level=P["handling_level"],
                                       space_cost_per_m2=rent, m2=area, daily_volume=V,
                                       operating_days=P["operating_days"], staff=0, shift_hours=0,
                                       chilled_share=chilled_share, chilled_surcharge=P["chilled_handling_surcharge"],
                                       cold_rent=rent, extra_fixed_annual=0.0)
    D = V * P["operating_days"]
    staff_pe = ops["staff_cost"] / V
    lm_total = sum(d["total"] for d in vc.values())
    passive = P["passive_chill_chf_per_eup"] * chilled_eup / V if P["chilled_mode"] == "passive" else 0.0
    cost = {
        "portal_handling_rate (equipment, energy, IT, admin, reserve)": hub["breakdown"]["handling"],
        "portal_staff (bottom-up)": staff_pe * (1 + chilled_share * P["chilled_handling_surcharge"]),
        "portal_chilled_handling": hub["breakdown"]["chilled_handling"],
        "portal_space (loading area)": hub["breakdown"]["space"],
        "portal_bays_chargers_fleet_parking": (infra_docks + infra_ch + parking_annual) / D,
        "last_mile_vehicles": lm_total / V,
        "passive_cooling_boxes": passive,
    }
    total = sum(cost.values())
    lm_break = {}
    for k, d in vc.items():
        for c in ("distance", "time", "chilled", "night", "congestion"):
            lm_break[f"{k}: {c}"] = round(d[c] / V, 2)

    # ---- lead time per EUP (from container loading at the consolidation hub to unloaded at customer)
    pre = (P["cons_hub_container_load_min"] + P["main_haul_km"] / P["funicular_speed_kmh"] * 60
           + P["transfer_min"] + P["unload_min"] + P["sync_slack_min"]) / 60
    lt, slack_rows, by_win = [], [], {}
    for vkey, vehicles in pool.items():
        for vs in vehicles:
            for t, r in zip(vs["tours"], vs["runs"]):
                for s, d in zip(t["stops"], r["done"]):
                    lt.append((pre + d - r["load_start"], s["eup"]))
                    slack_rows.append((s["window"][1] - d, s["eup"]))
                bw = by_win.setdefault(t["wave"], dict(eup=0.0, cost=0.0, tours=0, dispatch=[]))
                bw["eup"] += t["eup"]
                bw["cost"] += t.get("alloc_cost", 0.0)
                bw["tours"] += 1
                bw["dispatch"].append(r["load_start"] - pre + P["cons_hub_container_load_min"] / 60)
    lt_avg = sum(a * w for a, w in lt) / V
    late_eup = sum(w for s, w in slack_rows if s < -1e-6)
    robust = {f"{m}min": round(sum(w for s, w in slack_rows if s >= m / 60 - 1e-9) / V, 3) for m in (15, 30, 60)}

    # ---- road comparator
    road = road_baseline(customers, **overrides)
    # per-window S0 cost (vehicle cost allocated by window + portal cost per EUP uniformly)
    portal_pe = total - cost["last_mile_vehicles"]
    windows = []
    for w, bw in sorted(by_win.items()):
        rr = [g for g in road["ref"]["groups"] if min(g["window"][1], w[1]) - max(g["window"][0], w[0]) > 0]
        r_eup = sum(g["eup"] for g in rr)
        r_cost = sum(g["cost"] for g in rr) / r_eup if r_eup else None
        s0 = portal_pe + bw["cost"] / bw["eup"]
        windows.append(dict(window=f"{w[0]:05.2f}-{w[1]:05.2f}", eup=round(bw["eup"], 1), tours=bw["tours"],
                            s0_cost_per_eup=round(s0, 2),
                            road_ref_cost_per_eup=round(r_cost, 2) if r_cost else None,
                            max_main_haul=round(r_cost - s0, 2) if r_cost else None,
                            container_dispatch_from_cons_hub=f"{min(bw['dispatch']):.2f}-{max(bw['dispatch']):.2f} h"))

    km_lm = sum(d["km"] for d in vc.values())
    co2 = (sum(d["co2"] for d in vc.values()) + V * P["main_haul_kwh_per_eup"] * P["electricity_kg_per_kwh"]) / V
    drivers = {k: d["n"] for k, d in vc.items()}
    return {
        "location": dict(lat=lat, lon=lon, location_type=location_type, rent_chf_m2=rent),
        "volume_eup_per_day": round(V, 2), "stops_after_merging": len(stops),
        "customer_records": len(customers), "avg_eup_per_stop": round(V / len(stops), 2),
        "cost_per_eup": {k: round(v, 2) for k, v in cost.items()},
        "last_mile_breakdown_per_eup": lm_break,
        "s0_total_excl_main_haul": round(total, 2),
        "road_ref_per_eup": round(road["ref"]["cost_per_eup"], 2),
        "road_best_per_eup": round(road["best"]["cost_per_eup"], 2),
        "max_main_haul_per_eup": round(road["ref"]["cost_per_eup"] - total, 2),
        "max_main_haul_vs_best_road": round(road["best"]["cost_per_eup"] - total, 2),
        "handling_steps": len(steps), "handling_steps_list": steps,
        "handling_mode": P["handling_mode"], "discharge_by": P["discharge_by"], "fleet_plan": plan_name,
        "lead_time": dict(s0_avg_h=round(lt_avg, 2), s0_max_h=round(max(a for a, _ in lt), 2),
                          s0_fixed_part_h=round(pre, 2),
                          road_avg_h=round(road["ref"]["lead_time_avg_h"], 2),
                          road_max_h=round(road["ref"]["lead_time_max_h"], 2)),
        "by_window": windows,
        "vehicles": drivers,
        "vehicle_paid_hours": {k: round(d["paid_h"], 1) for k, d in vc.items()},
        "staff": dict(drivers_riders=sum(drivers.values()), portal_peak_workers=ops["peak_workers"],
                      portal_staff_hours=round(ops["staff_h"], 1),
                      portal_shift=f"{ops['span'][0]:.2f}-{ops['span'][1]:.2f}",
                      night_share_portal=round(ops["night_share"], 2)),
        "portal": dict(area_m2=round(area, 0), fleet_parking_m2=round(fleet_area, 0), bays=ops["bays"],
                       peak_container_discharge_eup_per_h=round(ops["peak_eup_per_h"], 1),
                       unloading_points=ops["unloading_points"], staged_peak_eup=round(ops["staged_peak_eup"], 1)),
        "km": dict(s0_last_mile=round(km_lm, 1), road=round(road["ref"]["km"], 1),
                   road_truck_tours=road["ref"]["tours"]),
        "co2_kg_per_eup": dict(s0=round(co2, 2), road=round(road["ref"]["co2_per_eup"], 2)),
        "robustness_on_time_share_after_funicular_delay": robust,
        "late_eup_in_plan": round(late_eup, 2),
        "shift_plan": sorted(vrows, key=lambda r: (r["start_h"], r["vehicle"])),
        "road_groups": road["ref"]["groups"],
        "road_best_groups": [dict(shipper=g["shipper"], window=g["window"], vehicle=g["vehicle"],
                                  cost_per_eup=g["cost_per_eup"]) for g in road["best"]["groups"]],
        "params_used": {k: (list(v) if isinstance(v, tuple) else v) for k, v in P.items() if k in overrides},
    }


# ---------------------------------------------------------------------------------------------------------------
# 7. Data helpers and synthetic cases
# ---------------------------------------------------------------------------------------------------------------
def load_customers(scenario="2_shippers", path=None):
    d = json.load(open(path or HERE / "customers_base.json"))
    ships = d["scenarios"][scenario]
    return [c for c in d["customers"] if c["shipper"] in ships]


def scale_customers(customers, factor):
    """Same addresses, drop size x factor (more shippers / more volume per address). [ASSUMPTION]"""
    return [dict(c, eup_per_day=float(c["eup_per_day"]) * factor) for c in customers]


def densify_customers(customers, factor, seed=7, jitter_m=150.0):
    """Factor x more addresses (integer part replicated with ~150 m jitter) at the same drop size. [ASSUMPTION]"""
    import random
    rnd = random.Random(seed)
    out = list(customers)
    for k in range(1, int(round(factor))):
        for c in customers:
            dl = rnd.uniform(-1, 1) * jitter_m / 111_000
            dn = rnd.uniform(-1, 1) * jitter_m / (111_000 * math.cos(math.radians(c["lat"])))
            out.append(dict(c, name=f"{c['name']} (density copy {k})", lat=c["lat"] + dl, lon=c["lon"] + dn,
                            osm_ref=None))
    return out


def generic_case(eup_per_stop=2.0, inter_stop_km=2.5, daily_volume=20.0, window=(4.5, 7.0), portal_to_area_km=2.0,
                 chilled_share=0.3, kg_per_eup=300.0, area_side_km=None, **overrides):
    """Synthetic square grid of stops whose centre lies portal_to_area_km (straight line) east of a portal at
    Zurich HB latitude. Grid spacing = inter_stop_km / detour, or, if area_side_km is given, the n stops are spread
    evenly over a square of that side (fixed service area: more volume = denser). Used for break-even tables."""
    P = {**P0, **overrides}
    n = max(1, round(daily_volume / eup_per_stop))
    side = math.ceil(math.sqrt(n))
    sp = inter_stop_km / P["detour_factor"] if area_side_km is None else area_side_km / side
    lat0, lon0 = 47.378, 8.540
    kx = 1 / (111.32 * math.cos(math.radians(lat0)))
    cust = []
    for i in range(n):
        gx, gy = i % side - (side - 1) / 2, i // side - (side - 1) / 2
        cust.append(dict(name=f"g{i}", lat=lat0 + gy * sp / 111.0, lon=lon0 + portal_to_area_km * kx + gx * sp * kx,
                         eup_per_day=daily_volume / n, chilled_share=chilled_share, window=list(window),
                         kg_per_eup=kg_per_eup, shipper="generic"))
    return evaluate_location(lat0, lon0, "city_edge", None, cust, **overrides)


# ---------------------------------------------------------------------------------------------------------------
# 8. Report tables (python s0_model.py)
# ---------------------------------------------------------------------------------------------------------------
def _short(r):
    return dict(V=r["volume_eup_per_day"], stops=r["stops_after_merging"], eup_stop=r["avg_eup_per_stop"],
                s0=r["s0_total_excl_main_haul"], road=r["road_ref_per_eup"], road_best=r["road_best_per_eup"],
                mmh=r["max_main_haul_per_eup"], mmh_best=r["max_main_haul_vs_best_road"],
                lt_s0=r["lead_time"]["s0_avg_h"], lt_road=r["lead_time"]["road_avg_h"], veh=r["vehicles"],
                staff=r["staff"]["portal_peak_workers"], co2=r["co2_kg_per_eup"])


def _be(r):
    return dict(s0=r["s0_total_excl_main_haul"], road=r["road_ref_per_eup"], road_best=r["road_best_per_eup"],
                mmh=r["max_main_haul_per_eup"], mmh_best=r["max_main_haul_vs_best_road"], veh=r["vehicles"],
                lt_s0=r["lead_time"]["s0_avg_h"], lt_road=r["lead_time"]["road_avg_h"], late=r["late_eup_in_plan"])


def main():
    cands = json.load(open(HERE / "candidates.json"))["candidates"]
    base = next(c for c in cands if c["id"] == "S0-BINZ")   # recommended site = base for bundling/sensitivity
    res = {"candidates": {}, "bundling": {}, "sensitivity": [], "breakeven": {}}
    L = lambda **kw: evaluate_location(base["lat"], base["lon"], base["location_type"],
                                       base["rent_chf_m2_base"], **kw)
    print("=== Candidates, base scenario (2 shippers) ===")
    for c in cands:
        for sc in ("1_shipper_20eup", "2_shippers", "3_shippers_100eup"):
            r = evaluate_location(c["lat"], c["lon"], c["location_type"], c["rent_chf_m2_base"], load_customers(sc))
            res["candidates"][f"{c['id']}|{sc}"] = r
            print(c["id"], sc, _short(r))
    print("\n=== Bundling (at", base["id"], ") ===")
    c3 = load_customers("3_shippers_100eup")
    bund = [("1 shipper (cafe chain)", load_customers("1_shipper_20eup")),
            ("2 shippers (+F&V)", load_customers("2_shippers")),
            ("3 shippers (+gastro supplies)", c3),
            ("3 shippers, 300 EUP/d: drops x3", scale_customers(c3, 3.0)),
            ("3 shippers, 300 EUP/d: addresses x3", densify_customers(c3, 3))]
    for name, cs in bund:
        r = L(customers=cs)
        res["bundling"][name] = r
        print(name, _short(r), r["by_window"])
    print("\n=== Sensitivity (base location, 2 shippers) ===")
    c2 = load_customers("2_shippers")
    base_r = L(customers=c2)
    sens = [("base", {}),
            ("handling_mode=roll (1 step)", dict(handling_mode="roll")),
            ("handling level low", dict(handling_level="low")),
            ("handling level high", dict(handling_level="high")),
            ("unload 4 min/container", dict(unload_min=4.0)),
            ("staff 94 CHF/h (market)", dict(staff_rate_h=94.0, veh_bike_fixed_h=94 * 1.1 + _bike_capital_h)),
            ("night_mode=cost (10 % legal, both chains)", dict(night_mode="cost")),
            ("chilled passive boxes", dict(chilled_mode="passive")),
            ("e-vans only", dict(fleet_mode="evan")),
            ("bikes allowed only near (2 km)", dict(bike_max_km=2.0)),
            ("no bikes", dict(vehicles_allowed=("evan", "etruck75"))),
            ("sync slack 30 min", dict(sync_slack_min=30.0)),
            ("min driver shift 6 h", dict(min_shift_driver_h=6.0)),
            ("detour 1.5", dict(detour_factor=1.5)),
            ("road distance 20 km", dict(road_distance_km=20.0, main_haul_km=20.0)),
            ("road distance 100 km", dict(road_distance_km=100.0, main_haul_km=100.0)),
            ("city traffic time x1.25 (road + S0 vans)", dict(traffic_time_factor=1.25)),
            ("road night-ban exemption", dict(road_night_ban_exempt=True)),
            ("S0 e-truck night-ban permit (from 04:30)", dict(etruck_night_ban_exempt=True)),
            ("both night-ban exempt", dict(etruck_night_ban_exempt=True, road_night_ban_exempt=True)),
            ("no 7.5 t e-truck (CST vehicles only)", dict(vehicles_allowed=("bike", "evan", "etruck18"))),
            ("road carrier margin 15 %", dict(road_margin_pct=0.15)),
            ("rent 260 (inner city top)", "rent260"),
            ("operating days 250", dict(operating_days=250)),
            ]
    for name, ov in sens:
        if ov == "rent260":
            r = evaluate_location(base["lat"], base["lon"], base["location_type"], 260.0, c2)
        else:
            r = L(customers=c2, **ov)
        row = dict(case=name, s0=r["s0_total_excl_main_haul"], road=r["road_ref_per_eup"],
                   road_best=r["road_best_per_eup"], max_main_haul=r["max_main_haul_per_eup"],
                   max_main_haul_vs_best=r["max_main_haul_vs_best_road"], lt_s0=r["lead_time"]["s0_avg_h"],
                   lt_road=r["lead_time"]["road_avg_h"], vehicles=json.dumps(r["vehicles"]),
                   portal_workers=r["staff"]["portal_peak_workers"])
        res["sensitivity"].append(row)
        print(row)
    print("\n=== Break-even A: fixed service area 5 x 5 km (~Kreise 1-8), portal 2 km from area centre ===")
    for win_name, win in (("pre07", (4.5, 7.0)), ("day", (7.0, 11.0))):
        for vol in (20, 50, 100, 300):
            for eps in (0.5, 1, 2, 4, 8):
                r = generic_case(eup_per_stop=eps, daily_volume=vol, window=win, area_side_km=5.0)
                key = f"A|{win_name}|{vol}|{eps}"
                res["breakeven"][key] = _be(r)
                print(key, res["breakeven"][key])
    print("\n=== Break-even B: road km between stops, 100 EUP/day ===")
    for win_name, win in (("pre07", (4.5, 7.0)), ("day", (7.0, 11.0))):
        for eps in (1, 2, 4):
            for isk in (0.5, 1.0, 2.0, 3.0):
                r = generic_case(eup_per_stop=eps, inter_stop_km=isk, daily_volume=100, window=win)
                key = f"B|{win_name}|{eps}|{isk}"
                res["breakeven"][key] = _be(r)
                print(key, res["breakeven"][key])
    print("\n=== Break-even C: portal distance to service-area centre, 100 EUP/day, 1.5 EUP/stop, 5x5 km ===")
    for win_name, win in (("pre07", (4.5, 7.0)), ("day", (7.0, 11.0))):
        for dk in (0.0, 2.0, 4.0, 6.0, 8.0):
            r = generic_case(eup_per_stop=1.5, daily_volume=100, window=win, area_side_km=5.0, portal_to_area_km=dk)
            key = f"C|{win_name}|{dk}"
            res["breakeven"][key] = _be(r)
            print(key, res["breakeven"][key])
    slim = json.loads(json.dumps(res, default=str))
    for k in list(slim["candidates"]) + list(slim["bundling"]):
        pass
    (HERE / "results_s0.json").write_text(json.dumps(slim, indent=1, default=str))
    with open(HERE / "sensitivity_s0.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res["sensitivity"][0]))
        w.writeheader()
        w.writerows(res["sensitivity"])


if __name__ == "__main__":
    main()
