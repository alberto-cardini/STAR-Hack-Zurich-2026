"""
S1 "ONE HUB" - parametric cost / lead-time model for one distribution hub serving the city of Zurich.

Chain:  consolidation hub --(CST freight funicular, main haul = variable)--> ONE city hub
        --(unload CST container -> tour lane -> load vehicle)--> e-cargo bikes / e-vans 3.5 t / 18 t e-truck --> B2B customers

Main entry point (used by the location threads):

    evaluate_location(lat, lon, location_type, rent_chf_m2, customers, **overrides) -> dict

    customers = [{name, lat, lon, eup_per_day, chilled_share, window "HH:MM-HH:MM",
                  optional: shipper, eup_weight_kg, site_id}, ...]
    location_type in {"inner_city", "city_edge", "periphery"}; rent_chf_m2=None -> mid of CST range.
    overrides: any key of P (see below), e.g. staff_rate_chf_h=94, level="high", offhours_mode="legal".

Run `python s1_model.py` to rebuild every table of README.md (results_s1.json + CSVs).

Tags: [CST] data pack (via work/01_data/road_model.py and hub_model.py, imported - no numbers re-typed),
      [CALC] derived, [ASSUMPTION] own (reason given). CHF excl. VAT, per EUP (1 EUP = 2 roll containers = 1 CST container).
Cost basis: FULL COST (ASTAG vehicle rates, 4_Handling section A, staff 36.51 CHF/h). Surcharges that the road
benchmark carries (congestion, off-hours, chilled) are applied identically to our last-mile vehicles, so both sides
are on the same basis.
"""
from __future__ import annotations

import copy
import csv
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "01_data"
sys.path.insert(0, str(DATA))
import road_model as rm  # noqa: E402
import hub_model as hm   # noqa: E402

try:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    HAVE_ORTOOLS = True
except Exception:  # pragma: no cover
    HAVE_ORTOOLS = False

# =====================================================================================
# 1) Parameters
# =====================================================================================
_bike_capex = 18_000      # [ASSUMPTION] heavy e-cargo bike/trike with 1-EUP box or trailer (ONO/Fulpra/Armadillo class) incl. box
_bike_life = 5            # [ASSUMPTION] years
_bike_opex = 2_500        # [ASSUMPTION] CHF/yr maintenance, insurance, battery reserve
_bike_vehicle_h = (_bike_capex * hm.annuity(0.04, _bike_life) + _bike_opex) / 2000   # [CALC] ~3.3 CHF/h over 2,000 h/yr like CST vans

FLEET = {
    # capacity in EUP-equivalent (1 roll container = 0.5), payload kg, rates, speed, stop time, emissions
    "cargobike": dict(
        label="E-cargo bike / trike with 1-EUP box (roll container or micro-hub box)",
        cap_eup=1.0, payload_kg=250,                                     # [ASSUMPTION] 1 EUP footprint, 250 kg payload
        var_chf_km=0.08,                                                 # [ASSUMPTION] tyres/brakes/energy
        fixed_chf_h=hm.STAFF_COST_H + _bike_vehicle_h,                   # [CST] rider at staff cost 36.51 + [CALC] bike
        driver_chf_h=hm.STAFF_COST_H,
        speed_kmh=14.0,                                                  # [ASSUMPTION] urban incl. lights, bike lanes
        stop_fixed_min=5.0,                                              # [ASSUMPTION] parks at the door
        dock_min=3.0, over_3_5t=False, ef_kg_km=0.0128, ef_ewz_kg_km=0.0116,   # [MOBITOOL] via README_road
        congestion_applies=False,                                        # [ASSUMPTION] bikes bypass queues
        earliest_dep_h=4.0),
    "evan": dict(
        label=rm.VEHICLES["van_electric"].label,
        cap_eup=rm.VEHICLES["van_electric"].floor_eup,                   # [ASSUMPTION road model] 4 floor positions
        payload_kg=rm.VEHICLES["van_electric"].payload_t * 1000,         # [CST] 0.85 t
        var_chf_km=rm.VEHICLES["van_electric"].var_chf_km,               # [CST]
        fixed_chf_h=rm.VEHICLES["van_electric"].fixed_chf_h,             # [CST] incl. driver
        driver_chf_h=0.65 * rm.VEHICLES["van_electric"].fixed_chf_h,     # [ASSUMPTION road model] driver share 65 %
        speed_kmh=rm.DEFAULTS["urban_speed_kmh"] + 2.0,                  # [ASSUMPTION road model] 20 km/h
        stop_fixed_min=rm.DEFAULTS["stop_fixed_min"],                    # [ASSUMPTION road model] 10 min
        dock_min=5.0, over_3_5t=False,
        ef_kg_km=rm.VEHICLES["van_electric"].ef_kg_km,
        ef_ewz_kg_km=rm.VEHICLES["van_electric"].ef_kg_km - rm.VEHICLES["van_electric"].ef_energy_kg_km
        + 27 / 100 * rm.EWZ_KG_PER_KWH,
        congestion_applies=True, earliest_dep_h=4.0),
    "etruck18": dict(
        label=rm.VEHICLES["truck18_electric"].label,
        cap_eup=rm.VEHICLES["truck18_electric"].floor_eup - 1,          # [ASSUMPTION] multi-temp partition costs 1 position
        payload_kg=rm.VEHICLES["truck18_electric"].payload_t * 1000,     # [CST] 6.8 t
        var_chf_km=rm.VEHICLES["truck18_electric"].var_chf_km,
        fixed_chf_h=rm.VEHICLES["truck18_electric"].fixed_chf_h,
        driver_chf_h=0.65 * rm.VEHICLES["truck18_electric"].fixed_chf_h,
        speed_kmh=rm.DEFAULTS["urban_speed_kmh"],
        stop_fixed_min=rm.DEFAULTS["stop_fixed_min"],
        dock_min=rm.DEFAULTS["hub_dock_min"], over_3_5t=True,
        ef_kg_km=rm.VEHICLES["truck18_electric"].ef_kg_km,
        ef_ewz_kg_km=rm.VEHICLES["truck18_electric"].ef_kg_km - rm.VEHICLES["truck18_electric"].ef_energy_kg_km
        + 150 / 100 * rm.EWZ_KG_PER_KWH,
        congestion_applies=True, earliest_dep_h=rm.NIGHT_BAN[1]),        # [CST] HGV night ban until 05:00
}

RENT_MID = {k: sum(v) / 2 for k, v in hm.RENT.items() if v[1] is not None}  # [CST] mid of range

P = dict(
    # --- chain & handling -----------------------------------------------------------
    main_haul_km=50.0,                 # [CST reference] consolidation hub -> city
    basis="cost",                      # "cost" (default) or "market" for the handling rates (hub_model)
    level="mid",                       # low / mid / high of 4_Handling range and hub assumptions
    staff_rate_chf_h=hm.STAFF_COST_H,  # [CST] 36.51 cost basis; 94 = Citytrans market price
    staff_utilisation=None,            # None -> hub_model ASSUMPTION (0.70)
    unload_min=None,                   # None -> hub_model ASSUMPTION 2 min per CST container
    move_min=None,                     # None -> hub_model ASSUMPTION 2 min per pallet movement
    extra_moves_chilled=0.0,           # [ASSUMPTION] tour lanes inside the cold zone -> no extra move; 1 = put-away + retrieve
    extra_moves_buffer_share=0.0,      # share of EUP that is buffered on racks (extra movement), e.g. returns/stock
    dispatcher_h_per_day=4.0,          # [ASSUMPTION] shift lead/dispatcher hours per day (paid at staff rate x 1.2)
    min_staff_shift_h=4.0,             # [ASSUMPTION] minimum paid shift per worker
    worker_shift_h=8.0,                # [ASSUMPTION]
    inbound_window=(23.0, 5.0),        # [ASSUMPTION] funicular feeds the hub 23:00-05:00 in tour sequence
    operating_days=300,                # [ASSUMPTION hub_model] Mon-Sat
    m2_fleet=dict(cargobike=4, evan=30, etruck18=60),   # [ASSUMPTION hub_model; truck own] m2 parking+charging
    fleet_parking_rent_factor=0.6,     # [ASSUMPTION] yard/parking at 60 % of hall rent
    # --- last mile -----------------------------------------------------------------
    allowed_types=None,                # None -> all; inner_city excludes etruck18 at the hub by default
    allow_truck18=None,                # None -> True unless inner_city (dock clearance / residential street)
    detour_factor=1.5,                 # [ASSUMPTION] straight line x 1.5; other threads measured real road detours 1.4-1.7 in Zurich
    congestion_time_factor=1.0,
    offhours_mode="citytrans",         # "citytrans" (+50 % hourly 22-07, same as road benchmark) or "legal" (+10 % driver 23-06)
    chilled_mode="vehicle",            # "vehicle": +20 % vehicle tariff on trips with chilled goods [CST market surcharge]
                                       # "passive": insulated roll-container covers, CHF/EUP below, no vehicle surcharge
    passive_cool_chf_per_chilled_eup=2.0,   # [ASSUMPTION] insulated cover + eutectic plate, washing, amortised
    congestion_pct=rm.CONGESTION_PCT,  # [CST] 7.28 % of freight, motor vehicles
    min_driver_shift_h=4.0,            # [ASSUMPTION] driver paid at least 4 h
    vehicle_fixed_basis="used_hours",  # "used_hours" (as road benchmark: asset used 2,000 h/yr) or "full_day" (no 2nd use)
    max_shift_h=9.0,                   # [ASSUMPTION] ArG/ARV1: daily driving+work well below limits
    max_trip_h=4.0,
    reload_min=10.0,                   # [ASSUMPTION] between trips of the same vehicle
    merge_same_address=True,           # bundle stops of different shippers at one address
    merge_min_overlap_h=1.0,
    electricity_ef="mobitool",         # or "ewz"
    solver_time_s=None,                # per start; None -> max(5 s, stops/5 s)
    fleet_search=True,                 # <=120 stops: also solve with e-vans only, keep the cheaper plan
    use_ortools=True,
    # --- road benchmark ----------------------------------------------------------------
    road_vehicle="truck18_diesel",
    road_chilled_threshold=0.25,       # [ASSUMPTION] shipper sends a reefer truck if >= 25 % chilled
    road_override_chf_per_eup=None,
    # --- lead time ----------------------------------------------------------------------
    planned_buffer_min=60.0,           # [ASSUMPTION] container arrives on average 1 h before its tour leaves
)


def parse_window(w):
    a, b = w.split("-")
    f = lambda s: int(s.split(":")[0]) + int(s.split(":")[1]) / 60
    return f(a), f(b)


def hav_km(a, b):
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


# =====================================================================================
# 2) Stops (bundling at the same address) and node splitting
# =====================================================================================
def build_stops(customers, p):
    groups = {}
    for i, c in enumerate(customers):
        key = c.get("site_id") or f"{round(c['lat'], 5)},{round(c['lon'], 5)}"
        groups.setdefault(key if p["merge_same_address"] else f"{key}#{i}", []).append(c)
    stops = []
    for key, cs in groups.items():
        # merge customers whose windows overlap >= merge_min_overlap_h, else separate stops
        bins = []
        for c in sorted(cs, key=lambda c: parse_window(c["window"])):
            a, b = parse_window(c["window"])
            for bn in bins:
                lo, hi = max(bn["tw"][0], a), min(bn["tw"][1], b)
                if hi - lo >= p["merge_min_overlap_h"] - 1e-9:
                    bn["tw"] = (lo, hi); bn["cs"].append(c); break
            else:
                bins.append({"tw": (a, b), "cs": [c]})
        for bn in bins:
            eup = sum(c["eup_per_day"] for c in bn["cs"])
            kg = sum(c["eup_per_day"] * c.get("eup_weight_kg", 300) for c in bn["cs"])
            ch = sum(c["eup_per_day"] * c.get("chilled_share", 0) for c in bn["cs"])
            stops.append(dict(lat=bn["cs"][0]["lat"], lon=bn["cs"][0]["lon"], eup=eup, kg=kg, chilled_eup=ch,
                              tw=bn["tw"], names=[c["name"] for c in bn["cs"]],
                              shippers=sorted({c.get("shipper", "?") for c in bn["cs"]})))
    return stops


def split_stops(stops, types):
    """Split a stop larger than the biggest allowed vehicle into vehicle-sized chunks (same address)."""
    max_eup = max(FLEET[t]["cap_eup"] for t in types)
    max_kg = max(FLEET[t]["payload_kg"] for t in types)
    out = []
    for s in stops:
        k = max(1, math.ceil(max(s["eup"] / max_eup, s["kg"] / max_kg) - 1e-9))
        if k == 1:
            out.append(s); continue
        # chunks in half-EUP units
        units = round(s["eup"] * 2); per = math.ceil(units / k)
        while units > 0:
            u = min(per, units); f = u / round(s["eup"] * 2)
            out.append({**s, "eup": u / 2, "kg": s["kg"] * f, "chilled_eup": s["chilled_eup"] * f, "split": True})
            units -= u
    return out


# =====================================================================================
# 3) Tour builder: OR-Tools VRPTW (heterogeneous fleet, 2 capacities) + greedy fallback
# =====================================================================================
def _matrices(hub, stops, types, p):
    pts = [hub] + [(s["lat"], s["lon"]) for s in stops]
    n = len(pts)
    km = [[hav_km(pts[i], pts[j]) * p["detour_factor"] for j in range(n)] for i in range(n)]
    tmin = {t: [[km[i][j] / FLEET[t]["speed_kmh"] * 60 * p["congestion_time_factor"] for j in range(n)]
                for i in range(n)] for t in types}
    svc = {t: [0.0] + [FLEET[t]["stop_fixed_min"] + rm.UNLOAD_ALLOWANCE_MIN_PER_T * s["kg"] / 1000 for s in stops]
           for t in types}
    return km, tmin, svc


def _vehicle_slots(stops, types, p):
    """Physical vehicles offered to the solver (each can do several trips via reload visits at the hub)."""
    units = sum(s["eup"] for s in stops)
    kg = sum(s["kg"] for s in stops)
    slots = []
    for t in types:
        f = FLEET[t]
        need = math.ceil(max(units / f["cap_eup"], kg / f["payload_kg"]))     # trips if only this type
        n = {"cargobike": min(len(stops), math.ceil(need / 3) + 2),
             "evan": math.ceil(need / (3 if "etruck18" in types else 2)) + 3,
             "etruck18": min(math.ceil(need / 2) + 1, 8)}[t]
        slots += [t] * max(1, n)
    return slots


_VRP_CACHE = {}   # identical routing inputs -> identical tours (sensitivity runs only change costs, not solver noise)


def solve_vrp(hub, stops, types, p):
    key = (round(hub[0], 6), round(hub[1], 6), tuple(types),
           tuple((round(s["lat"], 6), round(s["lon"], 6), s["eup"], round(s["kg"]), s["tw"]) for s in stops),
           p["detour_factor"], p["congestion_time_factor"], p["reload_min"], p["max_shift_h"], p["min_driver_shift_h"],
           p["use_ortools"], p["solver_time_s"])
    if key not in _VRP_CACHE:
        _VRP_CACHE[key] = _solve_vrp(hub, stops, types, p)
    return _VRP_CACHE[key]


def _solve_vrp(hub, stops, types, p):
    km, tmin, svc = _matrices(hub, stops, types, p)
    if p["use_ortools"] and HAVE_ORTOOLS:
        try:
            best = None
            for strat in ("PARALLEL_CHEAPEST_INSERTION", "SAVINGS", "PATH_CHEAPEST_ARC"):
                if best is not None and strat == "PATH_CHEAPEST_ARC":
                    break
                r = _solve_ortools(stops, types, km, tmin, svc, p, strat)
                if r is None:
                    continue
                c = sum(last_mile_cost(chain_trips(r, p), p)[0].values())    # keep the cheaper of 2 starts
                if best is None or c < best[0]:
                    best = (c, r, strat)
            if best is not None:
                return best[1], km, tmin, svc, f"ortools_multitrip_vrptw ({best[2]}+GLS)"
        except Exception as e:  # pragma: no cover
            print("OR-Tools failed, fallback:", e)
    return _solve_greedy(stops, types, km, tmin, svc, p), km, tmin, svc, "nearest_neighbour"


def _solve_ortools(stops, types, km, tmin, svc, p, strategy="PARALLEL_CHEAPEST_INSERTION"):
    """Multi-trip VRP with time windows, heterogeneous fleet (bike / e-van / 18 t e-truck), two capacities
    (EUP-eq in half-EUP units = roll containers, and kg). Each vehicle = one driver shift; it may return to
    the hub for a reload (optional 'reload' nodes, capacity reset by slack - OR-Tools cvrp_reload pattern).
    Objective: km x variable rate + shift span x fixed rate (incl. waiting) + fixed cost per vehicle used."""
    n = len(stops)
    slots = _vehicle_slots(stops, types, p)
    reload_type = []
    for t in types:
        nv = slots.count(t)
        reload_type += [t] * (nv * (2 if t == "etruck18" else 4))
    N = n + 1 + len(reload_type)
    mi = lambda node: node if node <= n else 0          # matrix index (reload nodes sit at the hub)
    man = pywrapcp.RoutingIndexManager(N, len(slots), 0)
    R = pywrapcp.RoutingModel(man)
    tcb, ccb = {}, {}
    for t in types:
        f = FLEET[t]
        rsv = p["reload_min"] + f["dock_min"]
        def tt(a, b, t=t, rsv=rsv):
            i, j = man.IndexToNode(a), man.IndexToNode(b)
            s_i = rsv if i > n else svc[t][i]
            return int(round((tmin[t][mi(i)][mi(j)] + s_i) * 60))
        tcb[t] = R.RegisterTransitCallback(tt)
        def cc(a, b, t=t):
            return int(round(km[mi(man.IndexToNode(a))][mi(man.IndexToNode(b))] * FLEET[t]["var_chf_km"] * 1000))
        ccb[t] = R.RegisterTransitCallback(cc)
    for v, t in enumerate(slots):
        f = FLEET[t]
        R.SetArcCostEvaluatorOfVehicle(ccb[t], v)
        # fixed cost per shift: first loading + minimum paid driver shift (proxy for max(span, 4 h); biases to fewer, longer shifts)
        R.SetFixedCostOfVehicle(int((f["dock_min"] / 60 * f["fixed_chf_h"]
                                     + p["min_driver_shift_h"] * f["driver_chf_h"]) * 1000), v)
    R.AddDimensionWithVehicleTransits([tcb[t] for t in slots], 4 * 3600, 24 * 3600, False, "Time")
    TD = R.GetDimensionOrDie("Time")
    for v, t in enumerate(slots):
        TD.SetSpanCostCoefficientForVehicle(int(round(FLEET[t]["fixed_chf_h"] / 3.6)), v)
        TD.SetSpanUpperBoundForVehicle(int(p["max_shift_h"] * 3600), v)
        TD.CumulVar(R.Start(v)).SetRange(int(FLEET[t]["earliest_dep_h"] * 3600), 14 * 3600)
        R.AddVariableMaximizedByFinalizer(TD.CumulVar(R.Start(v)))
        R.AddVariableMinimizedByFinalizer(TD.CumulVar(R.End(v)))
    ref = "evan" if "evan" in types else types[0]
    for k, s in enumerate(stops, 1):
        a, b = s["tw"]
        latest = b * 60 - svc[ref][k]                    # service finished by window end
        TD.CumulVar(man.NodeToIndex(k)).SetRange(int(a * 3600), int(max(a * 60, latest) * 60))

    def unit_dem(i):
        node = man.IndexToNode(i)
        if node == 0:
            return 0
        if node > n:
            return -int(FLEET[reload_type[node - n - 1]]["cap_eup"] * 2)
        return int(round(stops[node - 1]["eup"] * 2))

    def kg_dem(i):
        node = man.IndexToNode(i)
        if node == 0:
            return 0
        if node > n:
            return -int(FLEET[reload_type[node - n - 1]]["payload_kg"])
        return int(round(stops[node - 1]["kg"]))
    ucb = R.RegisterUnaryTransitCallback(unit_dem)
    kcb = R.RegisterUnaryTransitCallback(kg_dem)
    max_u = max(int(FLEET[t]["cap_eup"] * 2) for t in slots)
    max_k = max(int(FLEET[t]["payload_kg"]) for t in slots)
    R.AddDimensionWithVehicleCapacity(ucb, max_u, [int(FLEET[t]["cap_eup"] * 2) for t in slots], True, "Units")
    R.AddDimensionWithVehicleCapacity(kcb, max_k, [int(FLEET[t]["payload_kg"]) for t in slots], True, "Kg")
    UD, KD = R.GetDimensionOrDie("Units"), R.GetDimensionOrDie("Kg")
    for k in range(1, n + 1):
        idx = man.NodeToIndex(k)
        UD.SlackVar(idx).SetValue(0); KD.SlackVar(idx).SetValue(0)
    for v in range(len(slots)):
        UD.SlackVar(R.Start(v)).SetValue(0); KD.SlackVar(R.Start(v)).SetValue(0)
    for r, t in enumerate(reload_type):
        idx = man.NodeToIndex(n + 1 + r)
        R.AddDisjunction([idx], 0)
        R.VehicleVar(idx).SetValues([-1] + [v for v, tt_ in enumerate(slots) if tt_ == t])
    sp = pywrapcp.DefaultRoutingSearchParameters()
    sp.first_solution_strategy = getattr(routing_enums_pb2.FirstSolutionStrategy, strategy)
    sp.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    sp.time_limit.FromSeconds(int(p["solver_time_s"] or max(5, n // 5)))
    sol = R.SolveWithParameters(sp)
    if sol is None:
        return None
    trips = []
    for v, t in enumerate(slots):
        i = R.Start(v)
        if R.IsEnd(sol.Value(R.NextVar(i))):
            continue
        dep = sol.Min(TD.CumulVar(i)) / 3600
        seq, arr = [], []
        i = sol.Value(R.NextVar(i))
        while True:
            node = man.IndexToNode(i)
            if R.IsEnd(i) or node > n:
                ret = sol.Min(TD.CumulVar(i)) / 3600
                if seq:
                    tr = _trip_record(t, seq, arr, dep, ret, stops, km, svc); tr["veh"] = v
                    trips.append(tr)
                if R.IsEnd(i):
                    break
                nxt = sol.Value(R.NextVar(i))
                dep = ret + (p["reload_min"] + FLEET[t]["dock_min"]) / 60
                seq, arr = [], []
                i = nxt
                continue
            seq.append(node); arr.append(sol.Min(TD.CumulVar(i)) / 3600)
            i = sol.Value(R.NextVar(i))
    return trips


def _trip_record(t, seq, arr, dep, ret, stops, km, svc):
    path = [0] + seq + [0]
    dist = sum(km[a][b] for a, b in zip(path, path[1:]))
    return dict(type=t, seq=seq, arrivals=arr, dep_h=dep, ret_h=ret, km=dist,
                eup=sum(stops[n - 1]["eup"] for n in seq), kg=sum(stops[n - 1]["kg"] for n in seq),
                chilled_eup=sum(stops[n - 1]["chilled_eup"] for n in seq),
                done=[a + svc[t][n] / 60 for a, n in zip(arr, seq)])


def _solve_greedy(stops, types, km, tmin, svc, p):
    """Fallback: nearest-neighbour with time windows, e-vans (or the largest allowed type) only."""
    t = "evan" if "evan" in types else max(types, key=lambda x: FLEET[x]["cap_eup"])
    f = FLEET[t]
    todo = set(range(1, len(stops) + 1))
    trips = []
    while todo:
        first = min(todo, key=lambda n: (stops[n - 1]["tw"][1], km[0][n]))
        dep = max(f["earliest_dep_h"], stops[first - 1]["tw"][0] - tmin[t][0][first] / 60,
                  min(stops[first - 1]["tw"][1] - 1.0, 99) - tmin[t][0][first] / 60)
        cur, time, eup, kg, seq, arr = 0, dep, 0, 0, [], []
        while True:
            best = None
            for n in todo:
                s = stops[n - 1]
                if eup + s["eup"] > f["cap_eup"] + 1e-9 or kg + s["kg"] > f["payload_kg"] + 1e-9:
                    continue
                a = max(time + tmin[t][cur][n] / 60, s["tw"][0])
                if a + svc[t][n] / 60 > s["tw"][1] + 1e-9 or a - dep > p["max_trip_h"]:
                    continue
                wait = a - (time + tmin[t][cur][n] / 60)
                if seq and wait > 0.25:              # do not idle > 15 min on a tour
                    continue
                score = km[cur][n] + wait * 20        # 1 h waiting ~ 20 km
                if best is None or score < best[1]:
                    best = (n, score, a)
            if best is None:
                break
            n, _, a = best
            seq.append(n); arr.append(a); todo.discard(n)
            eup += stops[n - 1]["eup"]; kg += stops[n - 1]["kg"]
            time = a + svc[t][n] / 60; cur = n
        if not seq:   # infeasible window: serve alone, late flag
            seq, arr = [first], [dep + tmin[t][0][first] / 60]; todo.discard(first)
            time = arr[0] + svc[t][first] / 60; cur = first
        trips.append(_trip_record(t, seq, arr, dep, time + tmin[t][cur][0] / 60, stops, km, svc))
    return trips


def chain_trips(trips, p):
    """Greedy: assign trips to physical vehicles of the same type (sequential trips, reload in between)."""
    vehicles = []
    if trips and all("veh" in t for t in trips):          # solver already built multi-trip shifts
        byv = {}
        for tr in sorted(trips, key=lambda x: x["dep_h"]):
            byv.setdefault(tr["veh"], []).append(tr)
        for trs in byv.values():
            f = FLEET[trs[0]["type"]]
            start = trs[0]["dep_h"] - (f["dock_min"] + rm.UNLOAD_ALLOWANCE_MIN_PER_T * trs[0]["kg"] / 1000) / 60
            vehicles.append({"type": trs[0]["type"], "start_h": start, "free_h": trs[-1]["ret_h"], "trips": trs})
        return vehicles
    for tr in sorted(trips, key=lambda x: x["dep_h"]):
        f = FLEET[tr["type"]]
        start = tr["dep_h"] - (f["dock_min"] + rm.UNLOAD_ALLOWANCE_MIN_PER_T * tr["kg"] / 1000) / 60
        best = None
        for v in vehicles:
            if v["type"] != tr["type"]:
                continue
            if v["free_h"] + p["reload_min"] / 60 <= start + 1e-9 and tr["ret_h"] - v["start_h"] <= p["max_shift_h"]:
                if best is None or v["free_h"] > best["free_h"]:
                    best = v
        if best is None:
            best = {"type": tr["type"], "start_h": start, "free_h": start, "trips": []}
            vehicles.append(best)
        best["trips"].append(tr); best["free_h"] = tr["ret_h"]
    return vehicles


# =====================================================================================
# 4) Cost of the last mile (same surcharge logic as road_model.road_tour)
# =====================================================================================
def last_mile_cost(vehicles, p):
    tot = dict(distance=0.0, time=0.0, chilled=0.0, offhours=0.0, night_supplement=0.0, congestion=0.0, passive_cooling=0.0)
    hours = 0.0
    for v in vehicles:
        f = FLEET[v["type"]]
        used_h = v["free_h"] + 5 / 60 - v["start_h"]          # +5 min check-in/returns at the end
        drv_h = max(used_h, p["min_driver_shift_h"])
        veh_rate = f["fixed_chf_h"] - f["driver_chf_h"]
        veh_h = used_h if p["vehicle_fixed_basis"] == "used_hours" else 2000 / p["operating_days"]
        dist = sum(t["km"] for t in v["trips"]) * f["var_chf_km"]
        time = drv_h * f["driver_chf_h"] + max(veh_h, used_h) * veh_rate
        chilled = 0.0
        if p["chilled_mode"] == "vehicle":
            for t in v["trips"]:
                if t["chilled_eup"] > 1e-9:
                    th = t["ret_h"] - t["dep_h"] + f["dock_min"] / 60
                    chilled += rm.CHILLED_PCT * (t["km"] * f["var_chf_km"] + th * f["fixed_chf_h"])
        off = night = 0.0
        if p["offhours_mode"] == "citytrans":
            off = rm.OFF_HOURS_PCT * f["fixed_chf_h"] * rm._overlap(v["start_h"], v["start_h"] + drv_h, 22.0, 7.0)
        else:
            night = rm.NIGHT_WORK_SUPPLEMENT * f["driver_chf_h"] * rm._overlap(v["start_h"], v["start_h"] + drv_h, *rm.NIGHT_WORK)
        freight = dist + time + chilled + off + night
        cong = p["congestion_pct"] * freight if f["congestion_applies"] else 0.0
        for k, x in zip(("distance", "time", "chilled", "offhours", "night_supplement", "congestion"),
                        (dist, time, chilled, off, night, cong)):
            tot[k] += x
        hours += drv_h
    if p["chilled_mode"] == "passive":
        tot["passive_cooling"] = p["passive_cool_chf_per_chilled_eup"] * sum(
            t["chilled_eup"] for v in vehicles for t in v["trips"])
    return tot, hours


# =====================================================================================
# 5) Road benchmark on the same customers (road_model, per shipper, own truck)
# =====================================================================================
def road_benchmark(customers, p):
    """Each shipper runs its own direct trucks from the consolidation hub (no cross-shipper bundling on road).
    Regime per shipper [ASSUMPTION, slightly flatters road]: if >= 50 % of its EUP must arrive by 07:00 the whole
    shipper is a pre-07:00 tour (deadline 07:00), otherwise a day tour (earliest window start, latest window end)."""
    by = {}
    for c in customers:
        by.setdefault(c.get("shipper", "ALL"), []).append(c)
    out, cost, eup_tot, lt_w, co2 = {}, 0.0, 0.0, 0.0, 0.0
    road_kw = {}
    if p["offhours_mode"] == "legal":
        road_kw = dict(off_hours=False, night_supplement=True)
    for sh, cs in by.items():
        wins = [parse_window(c["window"]) for c in cs]
        eup = sum(c["eup_per_day"] for c in cs)
        early = sum(c["eup_per_day"] for c, w in zip(cs, wins) if w[1] <= 7.0 + 1e-9)
        if early >= 0.5 * eup:
            a, b = min(w[0] for w in wins), 7.0
        else:
            a, b = min(w[0] for w in wins), max(w[1] for w in wins)
        win = f"{_hm(a)}-{_hm(b)}"
        pps = max(0.5, round(eup / len(cs) * 2) / 2)
        w = sum(c["eup_per_day"] * c.get("eup_weight_kg", 300) for c in cs) / eup
        chilled = sum(c["eup_per_day"] * c.get("chilled_share", 0) for c in cs) / eup >= p["road_chilled_threshold"]
        kw = dict(distance_km_one_way=p["main_haul_km"], pallets_per_stop=pps, deliver_before_h=b,
                  earliest_drop_h=a, chilled=chilled, eup_weight_kg=w,
                  congestion_time_factor=p["congestion_time_factor"], **road_kw)
        r = rm.road_tour(p["road_vehicle"], **kw)
        spt = r["stops"]; n = len(cs)
        full, rem = divmod(n, spt)
        c_tot = full * r["cost_tour_chf"]; lt = full * spt * pps * r["lead_time_avg_h"]; co = full * r["co2_kg_tour"]
        if rem:
            r2 = rm.road_tour(p["road_vehicle"], stops_per_tour=rem, **kw)
            c_tot += r2["cost_tour_chf"]; lt += rem * pps * r2["lead_time_avg_h"]; co += r2["co2_kg_tour"]
        e = n * pps
        out[f"{sh} {win}"] = dict(stops=n, eup_per_stop=pps, chilled_truck=chilled, trucks=full + (1 if rem else 0),
                                  stops_per_truck=spt, chf_per_eup=round(c_tot / e, 2),
                                  lead_time_avg_h=round(lt / e, 2), flags=r["flags"])
        cost += c_tot * eup / e; eup_tot += eup; lt_w += lt / e * eup; co2 += co * eup / e
    return dict(chf_per_eup=cost / eup_tot, by_shipper=out, lead_time_avg_h=lt_w / eup_tot,
                co2_kg_per_eup=co2 / eup_tot, trucks=sum(v["trucks"] for v in out.values()))


# =====================================================================================
# 6) Main function
# =====================================================================================
def evaluate_location(lat, lon, location_type, rent_chf_m2, customers, **overrides):
    """Evaluate ONE hub at (lat, lon) serving `customers`. Returns a dict (CHF per EUP, excl. main haul)."""
    p = {**copy.deepcopy(P), **overrides}
    lvl = "base" if p["level"] == "mid" else p["level"]
    if rent_chf_m2 is None:
        rent_chf_m2 = RENT_MID.get(location_type, RENT_MID["city_edge"])
    types = p["allowed_types"] or list(FLEET)
    allow_truck = p["allow_truck18"] if p["allow_truck18"] is not None else (location_type != "inner_city")
    if not allow_truck:
        types = [t for t in types if t != "etruck18"]
    flags = []
    hub = (lat, lon)
    stops = split_stops(build_stops(customers, p), types)
    vol = sum(s["eup"] for s in stops)
    chilled_share = sum(s["chilled_eup"] for s in stops) / vol

    # ---- tours ----
    trips, km, tmin, svc, solver = solve_vrp(hub, stops, types, p)
    vehicles = chain_trips(trips, p)
    lm, drv_hours = last_mile_cost(vehicles, p)
    if p["fleet_search"] and len(types) > 1 and "evan" in types and len(stops) <= 120:
        # heuristic fleet-mix search: also plan with e-vans only, keep the cheaper last mile
        t2, km2, tm2, sv2, so2 = solve_vrp(hub, stops, ["evan"], p)
        v2 = chain_trips(t2, p); lm2, dh2 = last_mile_cost(v2, p)
        if sum(lm2.values()) < sum(lm.values()):
            trips, km, tmin, svc, solver, vehicles, lm, drv_hours = t2, km2, tm2, sv2, so2 + " [vans-only plan cheaper]", v2, lm2, dh2
    for tr in trips:
        for n, d in zip(tr["seq"], tr["done"]):
            if d > stops[n - 1]["tw"][1] + 1 / 60:
                flags.append(f"late: {stops[n-1]['names'][0][:40]} done {d:.2f} h > {stops[n-1]['tw'][1]:.2f}")

    # ---- hub staff (bottom-up) ----
    util = p["staff_utilisation"] or hm.A("staff_utilisation", lvl)
    unload_min = p["unload_min"] if p["unload_min"] is not None else hm.A("unload_container_min", lvl)
    move_min = p["move_min"] if p["move_min"] is not None else hm.A("handling_min_per_movement", lvl)
    n_moves_extra = p["extra_moves_chilled"] * chilled_share + p["extra_moves_buffer_share"]
    unload_h = vol * unload_min / 60 / util
    load_h = vol * move_min * (1 + n_moves_extra) / 60 / util
    work_h = unload_h + load_h
    workers = max(1, math.ceil(work_h / p["worker_shift_h"]))
    paid_h = max(work_h, workers * p["min_staff_shift_h"])
    ib0, ib1 = p["inbound_window"]
    ib_len = (ib1 - ib0) % 24 or 24
    # off-hours share: unloading inside the inbound window, loading at the departures
    dep_times = [tr["dep_h"] for tr in trips]
    unload_off = rm._overlap(ib0, ib0 + ib_len, 22.0, 7.0) / ib_len
    load_off = sum(1 for d in dep_times if d < 7.0) / max(1, len(dep_times))
    off_share = (unload_h * unload_off + (paid_h - unload_h) * load_off) / paid_h
    if p["offhours_mode"] == "citytrans":
        sup = rm.OFF_HOURS_PCT * off_share
    else:
        night = rm._overlap(ib0, ib0 + ib_len, *rm.NIGHT_WORK) / ib_len
        sup = hm.A("night_supplement_cost_basis", lvl) * (unload_h * night) / paid_h
    staff_day = paid_h * p["staff_rate_chf_h"] * (1 + sup) + p["dispatcher_h_per_day"] * p["staff_rate_chf_h"] * 1.2
    chilled_sur = hm.A("chilled_handling_surcharge", lvl)
    staff_day *= (1 + chilled_share * chilled_sur)

    # ---- docks, space, infra ----
    peak_in = vol / ib_len
    dock = hm.dock_capacity_check(peak_in, min_per_eup=unload_min, utilisation=util)
    by_hour = {}
    for tr in trips:
        by_hour[int(tr["dep_h"])] = by_hour.get(int(tr["dep_h"]), 0) + tr["eup"]
    peak_out = max(by_hour.values())
    load_points = math.ceil(peak_out / (60 / move_min * util))
    fleet_n = {t: sum(1 for v in vehicles if v["type"] == t) for t in FLEET}
    m2_stage = hm.hub_m2(vol, lvl)
    m2_fleet = sum(fleet_n[t] * p["m2_fleet"][t] for t in FLEET)
    infra, infra_parts = hm.infra_annual(n_docks=dock["docks_needed"] + load_points,
                                         n_pallet_trucks=max(workers, dock["docks_needed"]),
                                         n_evan_chargers=fleet_n["evan"] + 3 * fleet_n["etruck18"],
                                         n_bike_chargers=fleet_n["cargobike"], level=lvl)
    fleet_space = m2_fleet * rent_chf_m2 * p["fleet_parking_rent_factor"]
    hc = hm.hub_chain_cost_per_pallet(steps=("unload_container", "movement"), basis=p["basis"], level=p["level"],
                                      space_cost_per_m2=rent_chf_m2, m2=m2_stage, daily_volume=vol,
                                      operating_days=p["operating_days"], staff=0, shift_hours=1,
                                      chilled_share=chilled_share, extra_fixed_annual=infra + fleet_space)
    move_rate_np = hm._movement_rate(p["basis"], p["level"], True) - (
        hm.component("personnel", p["level"]) if p["basis"] == "cost" else hm.component("personnel", p["level"]) * (1 + hm._MARKUP_MID))
    extra_moves_cost = n_moves_extra * move_rate_np

    D = vol
    cost = {
        "hub_unload+load_rates_excl_staff": hc["breakdown"]["handling"] + extra_moves_cost,
        "hub_chilled_handling_rates": hc["breakdown"]["chilled_handling"],
        "hub_staff_bottom_up": staff_day / D,
        "hub_space_staging": hc["breakdown"]["space"],
        "hub_infra_and_fleet_parking": hc["breakdown"]["fixed_extra"],
        "lastmile_distance": lm["distance"] / D,
        "lastmile_time_driver_vehicle": lm["time"] / D,
        "lastmile_chilled_surcharge": (lm["chilled"] + lm["passive_cooling"]) / D,
        "lastmile_offhours_or_night": (lm["offhours"] + lm["night_supplement"]) / D,
        "lastmile_congestion": lm["congestion"] / D,
    }
    hub_total = sum(v for k, v in cost.items() if k.startswith("hub"))
    lm_total = sum(v for k, v in cost.items() if k.startswith("lastmile"))
    cost = {k: round(v, 2) for k, v in cost.items()}
    cost["hub_subtotal"] = round(hub_total, 2)
    cost["lastmile_subtotal"] = round(lm_total, 2)
    cost["total_excl_main_haul"] = round(hub_total + lm_total, 2)

    road = road_benchmark(customers, p)
    road_cost = p["road_override_chf_per_eup"] or road["chf_per_eup"]
    max_mh = road_cost - (hub_total + lm_total)

    # ---- lead time (from start of loading at the consolidation hub to unloaded at the customer) ----
    fun = hm.funicular_transit(p["main_haul_km"], unload_min=unload_min, level=lvl)
    chain_min = fun["transit_min"] + fun["transfer_min"] + fun["unload_min"] + move_min
    lts, cut = [], []
    for tr in trips:
        f = FLEET[tr["type"]]
        dock_h = (f["dock_min"] + rm.UNLOAD_ALLOWANCE_MIN_PER_T * tr["kg"] / 1000) / 60
        for n, d in zip(tr["seq"], tr["done"]):
            lt = chain_min / 60 + dock_h + (d - tr["dep_h"])
            lts.append((lt, stops[n - 1]["eup"]))
        cut.append(tr["dep_h"] - dock_h - chain_min / 60)
    lt_avg = sum(a * w for a, w in lts) / sum(w for _, w in lts)

    # ---- km, CO2 ----
    efk = "ef_ewz_kg_km" if p["electricity_ef"] == "ewz" else "ef_kg_km"
    km_by = {t: round(sum(tr["km"] for tr in trips if tr["type"] == t), 1) for t in FLEET}
    co2 = sum(km_by[t] * FLEET[t][efk] for t in FLEET)

    return {
        "location": dict(lat=lat, lon=lon, location_type=location_type, rent_chf_m2=rent_chf_m2),
        "volume_eup_day": round(vol, 1), "n_customers": len(customers), "n_stops": len(stops),
        "avg_eup_per_stop": round(vol / len(stops), 2), "chilled_share": round(chilled_share, 3),
        "cost_per_eup": cost,
        "road": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in road.items()},
        "road_chf_per_eup": round(road_cost, 2),
        "max_main_haul_chf_per_eup": round(max_mh, 2),
        "lead_time_h": dict(hub_chain_jit_avg=round(lt_avg, 2), hub_chain_jit_max=round(max(a for a, _ in lts), 2),
                            hub_chain_planned_avg=round(lt_avg + p["planned_buffer_min"] / 60, 2),
                            road_avg=round(road["lead_time_avg_h"], 2),
                            latest_cutoff_consolidation_hub_first_wave=_hm(min(cut)),
                            funicular_to_vehicle_ready_min=round(chain_min, 1)),
        "vehicles": {t: fleet_n[t] for t in FLEET}, "trips": len(trips),
        "trips_by_type": {t: sum(1 for tr in trips if tr["type"] == t) for t in FLEET},
        "driver_hours": round(drv_hours, 1),
        "staff": dict(hub_work_h=round(work_h, 1), hub_paid_h=round(paid_h, 1), hub_workers=workers,
                      dispatcher_h=p["dispatcher_h_per_day"], drivers=len(vehicles), offhours_share=round(off_share, 2)),
        "docks": dict(unloading_points=dock["docks_needed"], loading_points=load_points,
                      peak_inbound_eup_h=round(peak_in, 1), peak_outbound_eup_h=peak_out),
        "area_m2": dict(staging=round(m2_stage), fleet=m2_fleet),
        "km": dict(by_type=km_by, total=round(sum(km_by.values()), 1)),
        "co2": dict(lastmile_kg_per_eup=round(co2 / vol, 2), road_kg_per_eup=round(road["co2_kg_per_eup"], 2),
                    note="main haul (funicular) CO2 not included"),
        "solver": solver, "flags": flags[:20],
        "trip_list": [dict(type=tr["type"], dep=_hm(tr["dep_h"]), ret=_hm(tr["ret_h"]), stops=len(tr["seq"]),
                           eup=tr["eup"], km=round(tr["km"], 1), last_drop=_hm(max(tr["done"])))
                      for tr in sorted(trips, key=lambda x: x["dep_h"])],
    }


def _hm(h):
    h = h % 24
    return f"{int(h):02d}:{int(round((h - int(h)) * 60)) % 60:02d}"


# =====================================================================================
# 7) Helpers for scenarios
# =====================================================================================
def load_customers(path=HERE / "customers_base.json"):
    return json.load(open(path))["customers"]


def load_candidates(path=HERE / "candidates.json"):
    return json.load(open(path))["candidates"]


def scale_customers(customers, target_eup, seed=7, jitter_km=0.5):
    """[ASSUMPTION] grow volume by adding synthetic customers cloned from the base set, moved by ~jitter_km
    (same drop sizes/windows). Keeps the base set; returns >= target_eup."""
    rnd = random.Random(seed)
    out = [dict(c) for c in customers]
    vol = sum(c["eup_per_day"] for c in out)
    k = 0
    while vol < target_eup - 1e-9:
        c = dict(rnd.choice(customers)); k += 1
        c["lat"] += rnd.gauss(0, jitter_km) / 111.0
        c["lon"] += rnd.gauss(0, jitter_km) / 75.0
        c["site_id"] = f"syn{k}_{c.get('site_id','')}"
        c["name"] = f"SYN{k}-" + c["name"]
        out.append(c); vol += c["eup_per_day"]
    return out


def synthetic_area(n_stops, eup_per_stop, spacing_km, center=(47.3745, 8.5400), window="06:00-10:00",
                   chilled_share=0.5, weight=300, seed=3):
    """Grid of n stops with ~spacing_km between neighbours (for break-even curves)."""
    rnd = random.Random(seed)
    side = math.ceil(math.sqrt(n_stops))
    cs = []
    for i in range(n_stops):
        r, c = divmod(i, side)
        dy = (r - (side - 1) / 2) * spacing_km / 1.3 + rnd.uniform(-0.1, 0.1) * spacing_km
        dx = (c - (side - 1) / 2) * spacing_km / 1.3 + rnd.uniform(-0.1, 0.1) * spacing_km
        cs.append(dict(name=f"grid{i}", lat=center[0] + dy / 111.0, lon=center[1] + dx / 75.0,
                       eup_per_day=eup_per_stop, chilled_share=chilled_share, window=window,
                       shipper="GRID", eup_weight_kg=weight, site_id=f"g{i}"))
    return cs


# =====================================================================================
# 8) Report (README tables)
# =====================================================================================
def _flat(r):
    c = r["cost_per_eup"]
    return dict(eup_day=r["volume_eup_day"], stops=r["n_stops"], eup_per_stop=r["avg_eup_per_stop"],
                hub=c["hub_subtotal"], lastmile=c["lastmile_subtotal"], total=c["total_excl_main_haul"],
                road=r["road_chf_per_eup"], max_main_haul=r["max_main_haul_chf_per_eup"],
                lt_hub_h=r["lead_time_h"]["hub_chain_jit_avg"], lt_road_h=r["lead_time_h"]["road_avg"],
                bikes=r["vehicles"]["cargobike"], vans=r["vehicles"]["evan"], trucks=r["vehicles"]["etruck18"],
                trips=r["trips"], hub_paid_h=r["staff"]["hub_paid_h"], drivers=r["staff"]["drivers"],
                km=r["km"]["total"], co2_lm=r["co2"]["lastmile_kg_per_eup"], co2_road=r["co2"]["road_kg_per_eup"],
                late=len(r["flags"]), solver=r["solver"].split(" ")[0] + ("*" if "cheaper" in r["solver"] else ""))


def _write_csv(path, rows):
    if not rows:
        return
    keys = list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def _be_case(args):
    win, pps, spacing, vol = args
    A = load_candidates()[0]
    cs = synthetic_area(max(2, round(vol / pps)), pps, spacing, window=win)
    r = evaluate_location(A["lat"], A["lon"], A["location_type"], A["rent_mid"], cs, solver_time_s=5)
    return dict(window=win, eup_per_stop=pps, spacing_km=spacing, eup_day=vol,
                hub_chain=r["cost_per_eup"]["total_excl_main_haul"], road=r["road_chf_per_eup"],
                max_main_haul=r["max_main_haul_chf_per_eup"], late=len(r["flags"]), solver=r["solver"][:30])


def main(sections=("base", "bundling", "breakeven", "sensitivity")):
    """`python s1_model.py [base|bundling|breakeven|sensitivity ...]` - sections can run in parallel processes."""
    cust = load_customers()
    cands = load_candidates()
    res = {"base": {}, "bundling": [], "breakeven": [], "sensitivity": []}
    T = 5
    if "base" in sections:
        print("== Base: 3 shippers, 3 candidates ==")
        base_rows = []
        for c in cands:
            r = evaluate_location(c["lat"], c["lon"], c["location_type"], c["rent_mid"], cust, solver_time_s=None)
            res["base"][c["id"]] = r
            row = {"site": c["id"], **_flat(r)}; base_rows.append(row); print(row)
        _write_csv(HERE / "results_base.csv", base_rows)

    A = cands[0]
    if "bundling" in sections:
        print("== Bundling ==")
        rows = []
        for label, sh in (("1 shipper CAFE", {"CAFE"}), ("2 shippers CAFE+FV", {"CAFE", "FV"}),
                          ("3 shippers +GASTRO", {"CAFE", "FV", "GASTRO"})):
            cs = [x for x in cust if x["shipper"] in sh]
            for c in cands:
                r = evaluate_location(c["lat"], c["lon"], c["location_type"], c["rent_mid"], cs, solver_time_s=None)
                row = {"case": label, "site": c["id"], **_flat(r)}; rows.append(row); print(row)
        for vol in (100, 300):
            cs = scale_customers(cust, vol)
            for c in cands:
                r = evaluate_location(c["lat"], c["lon"], c["location_type"], c["rent_mid"], cs,
                                      solver_time_s=None)
                row = {"case": f"3 shippers scaled to {vol} EUP/d [ASSUMPTION synthetic clones]", "site": c["id"], **_flat(r)}
                rows.append(row); print(row)
        res["bundling"] = rows
        _write_csv(HERE / "results_bundling.csv", rows)

    if "breakeven" in sections:
        print("== Break-even grid (synthetic area around Zurich centre, hub = candidate A), parallel ==")
        from multiprocessing import Pool
        grid = [(win, pps, spacing, vol) for win in ("05:00-07:00", "06:00-10:00") for pps in (0.5, 1.0, 2.0, 4.0)
                for spacing in (0.5, 2.0) for vol in (30, 100) if not (vol == 100 and spacing == 2.0)]
        with Pool(10) as pool:
            rows = pool.map(_be_case, grid)
        for r in rows:
            print(r)
        res["breakeven"] = rows
        _write_csv(HERE / "results_breakeven.csv", rows)

    if "sensitivity" in sections:
        print("== Sensitivity (3 shippers, 56 EUP/d, site A) ==")
        cases = [("base", {}),
                 ("staff 94 CHF/h (market) hub + bike riders", dict(staff_rate_chf_h=94.0)),
                 ("handling level low", dict(level="low")), ("handling level high", dict(level="high")),
                 ("market basis handling rates", dict(basis="market")),
                 ("unload 4 min/container (manual, lift)", dict(unload_min=4.0)),
                 ("unload 1 min (automated discharge)", dict(unload_min=1.0)),
                 ("rent 260 (inner-city top)", dict(_rent=260)), ("rent 110", dict(_rent=110)),
                 ("off-hours legal 10 % (both sides)", dict(offhours_mode="legal")),
                 ("chilled passive covers instead of +20 % vehicle", dict(chilled_mode="passive")),
                 ("vehicles charged full day (no 2nd use)", dict(vehicle_fixed_basis="full_day")),
                 ("min driver shift 6 h", dict(min_driver_shift_h=6.0)),
                 ("travel time x1.3 (both sides)", dict(congestion_time_factor=1.3)),
             ("detour factor 1.3", dict(detour_factor=1.3)), ("detour factor 1.7", dict(detour_factor=1.7)),
                 ("no e-truck (vans+bikes)", dict(allow_truck18=False)),
                 ("vans only", dict(allowed_types=["evan"])),
                 ("road = 18 t electric", dict(road_vehicle="truck18_electric")),
                 ("main haul 30 km", dict(main_haul_km=30.0)), ("main haul 75 km", dict(main_haul_km=75.0)),
                 ("no same-address merging", dict(merge_same_address=False)),
                 ("extra put-away move for all chilled", dict(extra_moves_chilled=1.0)),
                 ("dispatcher 8 h/day", dict(dispatcher_h_per_day=8.0))]
        rows = []
        for name, ov in cases:
            ov = dict(ov); rent = ov.pop("_rent", A["rent_mid"])
            r = evaluate_location(A["lat"], A["lon"], A["location_type"], rent, cust, solver_time_s=None, **ov)
            row = {"case": name, **_flat(r)}; rows.append(row); print(row)
        res["sensitivity"] = rows
        _write_csv(HERE / "results_sensitivity.csv", rows)
    for k in sections:
        json.dump(res[k], open(HERE / f"results_s1_{k}.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("base", "bundling", "breakeven", "sensitivity"))
