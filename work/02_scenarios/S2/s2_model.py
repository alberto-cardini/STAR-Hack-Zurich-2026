"""S2 "TWO HUBS": parametric model of a CST chain with two distribution hubs in Zurich.

    evaluate_location(hubs, customers, **overrides) -> dict

hubs      : list of dicts {name, lat, lon, location_type, rent_chf_m2, role, [feed], [funicular_km],
            [min_lease_m2], [allowed_vehicles], [satellite_radius_km]}
            role  = "peer" | "main" | "satellite" | "single"   (works with 1, 2 or more hubs)
            feed  = "funicular" (default) | "shuttle" (satellite fed by e-truck swap box from the main hub)
customers : list of dicts {name, lat, lon, eup_per_day, chilled_share, window, [flows]}
            window = "pre07" | "early" | "morning" (see WINDOWS); flows = {shipper: {eup, chilled_share}}
overrides : any key of DEFAULTS (e.g. eup_weight_kg=250, min_paid_h=6.67, staff_rate=94, level="high").

Cost basis: FULL COST, the same as the road benchmark (work/01_data/README_road.md, README_hub.md):
  - vehicles: CST ASTAG full-cost rates (fixed CHF/h incl. driver + CHF/km), road surcharges applied the same way as on
    the road side (congestion 7.28 % of freight for motor vehicles, chilled +20 % of vehicle tariff, off-hours +50 % of
    hourly rate in 22-07 by default = identical rule to road_model; alternative off_hours_mode="cost": 10 % night supplement)
  - hub: hub_model.hub_chain_cost_per_pallet(basis="cost", level="mid"): section A full cost per movement excl. building,
    personnel bottom-up at CHF 36.51/h, space = m2 x rent, + infrastructure annuities + per-site fixed costs.
Excluded (both chains): loading at the consolidation hub, pre-carriage. Main haul = the residual we solve for.

Tags: [CST] data pack (via road_model / hub_model / params_*.json), [CALC] derived, [ASSUMPTION] own, labelled here.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent.parent / "01_data"
sys.path.insert(0, str(DATA))
import road_model as rm  # noqa: E402
import hub_model as hm   # noqa: E402

PARAMS_ROAD = json.loads((DATA / "params_road.json").read_text())

try:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    HAVE_ORTOOLS = True
except Exception:  # pragma: no cover
    HAVE_ORTOOLS = False

# ------------------------------------------------------------------------------------------------
# 1. Parameters
# ------------------------------------------------------------------------------------------------
WINDOWS = {  # delivery windows (h) [ASSUMPTION, see customers_base.json]
    "pre07": (4.5, 7.0),     # cafe/bakery: key / night drop from 04:30, must be done by 07:00 (handbook example)
    "early": (6.0, 10.0),    # F&V to restaurants/shops (kitchens start mise en place 06-10)
    "morning": (8.0, 11.5),  # gastro dry goods / beverages before lunch service
}
# Road status quo: each shipper runs its own trucks in its own window (no cross-shipper bundling on the road)
SHIPPER_ROAD_WINDOW = {"cafe_chain": "pre07", "fv_wholesaler": "early", "gastro_supplier": "morning"}
PORTAL = (47.3893, 8.4830)   # [ASSUMPTION] CST city portal Zurich-Altstetten (line from the Limmattal / west)


def _bike_vehicle():
    """E-cargo bike: NOT in the CST data -> own assumption (handbook: 'e-cargo bikes are your own assumption')."""
    purchase, life, i = 15_000.0, 5, 0.04       # [ASSUMPTION] heavy e-cargo trike/bike + EUP-size box/trailer
    maint_ins = 2_000.0                         # [ASSUMPTION] service, tyres, battery reserve, insurance, CHF/yr
    hours = 1_500.0                             # [ASSUMPTION] 300 d x 5 h
    own_h = (purchase * hm.annuity(i, life) + maint_ins) / hours
    rider = hm.STAFF_COST_H                     # [CST] 58,300 x 1.19 / 1,900 (README_road pitfall 1)
    return {"key": "bike", "label": "E-cargo bike (heavy, 1 EUP / 2 roll containers)", "fixed_chf_h": rider + own_h,
            "var_chf_km": 0.07, "payload_kg": 300.0, "floor_eup": 1.0, "over_3_5t": False, "motor": False,
            "ef_kg_km": PARAMS_ROAD["emission_factors_8B"]["MOBITOOL_v3_1_urban_delivery_kg_per_vkm"]["e_cargo_bike"],
            "driver_share": rider / (rider + own_h), "own_chf_h": own_h}


def _cst_vehicle(key, short):
    v = rm.VEHICLES[key]  # [CST] rates, [MOBITOOL] EF via road_model
    return {"key": short, "label": v.label, "fixed_chf_h": v.fixed_chf_h, "var_chf_km": v.var_chf_km,
            "payload_kg": v.payload_t * 1000, "floor_eup": float(v.floor_eup), "over_3_5t": v.over_3_5t, "motor": True,
            "ef_kg_km": v.ef_kg_km, "driver_share": 0.65}


VEH = {"bike": _bike_vehicle(), "van": _cst_vehicle("van_electric", "van"),
       "truck": _cst_vehicle("truck18_electric", "truck")}

DEFAULTS = dict(
    # --- geometry / speeds [ASSUMPTION]
    detour_factor=1.3,            # road km = straight line x 1.3 (CONTEXT.md fallback rule; no routing API used)
    bike_detour_factor=1.2,       # bikes use contraflow lanes / short cuts
    speed_kmh={"bike": 14.0, "van": rm.DEFAULTS["urban_speed_kmh"] + 2.0, "truck": rm.DEFAULTS["urban_speed_kmh"]},
    early_speed_factor=1.15,      # before 07:00 streets are empty -> +15 % speed (pre07 wave only)
    stop_fixed_min={"bike": 5.0, "van": 8.0, "truck": rm.DEFAULTS["stop_fixed_min"]},  # bike parks at the door
    unload_min_per_t=rm.DEFAULTS["unload_min_per_t"],   # [CST] 5 min / 1000 kg time standard
    eup_weight_kg=rm.DEFAULTS["eup_weight_kg"],         # 300 kg/EUP (road model)
    vehicle_load_min=10.0,        # vehicle at hub door, lanes pre-staged by hub staff
    bike_max_radius_km=5.0,       # bikes only serve customers within 5 km road distance of their hub
    slot_min={"bike": 60, "van": 60, "truck": 150},   # dispatch intervals (delivery waves) per vehicle type
    max_shift_h=9.0,              # driver/rider shift incl. breaks (ArG/ARV 1 compatible)
    prep_h=0.25,                  # vehicle check, charging plug-in, papers per shift
    min_paid_h=4.0,               # min paid hours per vehicle-day (part-time shift; vehicle reused for returns/other work after)
    # --- surcharges (same rules as the road benchmark)
    off_hours_mode="citytrans",   # "citytrans": +50 % hourly rate in 22-07 [CST] (= road_model); "cost": 10 % night supplement 23-06
    congestion_pct=rm.CONGESTION_PCT,    # [CST] motor vehicles only (bikes use cycle lanes) [ASSUMPTION]
    chilled_vehicle_pct=rm.CHILLED_PCT,  # [CST] +20 % vehicle tariff for vans/trucks carrying chilled
    bike_chilled_pct=0.05,        # insulated box + eutectic plates on bikes [ASSUMPTION]
    # --- hub [CST via hub_model] and [ASSUMPTION]
    basis="cost", level="mid",
    staff_rate=None,              # None -> hub_model CST 36.51 (cost basis); set 94 for market-rate sensitivity
    staff_utilisation=hm.A("staff_utilisation"),
    unload_min=hm.A("unload_container_min"), load_min=hm.A("handling_min_per_movement"),
    min_staff_per_hub=1.0,        # one worker always on shift per hub (lone working at night allowed with alarm) [ASSUMPTION]
    inbound_window_h=2.0,         # each wave's containers arrive in the 2 h before its first departure
    operating_days=hm.A("operating_days"),
    site_fixed_chf_yr=25_000.0,   # per site: utilities base load, alarm/security, cleaning, IT/connectivity, waste, insurance min. [ASSUMPTION]
    satellite_fixed_m2=60.0,      # micro-hub fixed area instead of hub_model's 150 m2 [ASSUMPTION]
    fleet_m2={"bike": hm.A("fleet_m2_per_cargobike"), "van": hm.A("fleet_m2_per_evan"), "truck": 60.0},
    yard_rent_factor=0.6,         # fleet parking/charging at 60 % of hall rent (yard / underground car park) [ASSUMPTION]
    # --- funicular
    funicular_base_km=float(hm.SYSTEM["ref_distance_km"]),  # [CST] 50 km reference, consolidation hub -> city portal
    tunnel_factor=1.15,           # tunnel length = 1.15 x straight line portal -> hub [ASSUMPTION]
    dispatch_buffer_min=30.0,     # container arrives on average 30 min before its vehicle leaves [ASSUMPTION]
    # --- shuttle (satellite feed="shuttle")
    shuttle_box_eup=12.0,         # swap box / reefer body on an 18 t e-truck [ASSUMPTION]
    shuttle_handling_min=20.0,    # drop/pick swap box at each end
    # --- solver
    solver="ortools", time_limit_s=2.0, max_nodes_per_vrp=70,
    assign="nearest",             # customer -> hub: nearest by road km ("nearest"); satellites only within their radius
    satellite_radius_km=2.5,
    shippers=None,                # list of shippers to keep (bundling analysis); None = all flows
)


def hav(a, b, c, d):
    r = 6371.0
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _overlap(a0, a1, w0, w1):
    return rm._overlap(a0, a1, w0, w1)


def capacity_units(vkey, p):
    """Capacity in half-EUP units (1 unit = 1 roll container = 0.5 EUP). min(floor, payload/weight). [CALC]"""
    v = VEH[vkey]
    by_w = math.floor(v["payload_kg"] / (p["eup_weight_kg"] / 2) + 1e-9)
    return int(min(2 * v["floor_eup"], by_w))


# ------------------------------------------------------------------------------------------------
# 2. Customers: filtering by shipper, scaling
# ------------------------------------------------------------------------------------------------
def prepare_customers(customers, shippers=None):
    out = []
    for c in customers:
        flows = c.get("flows") or {"generic": {"eup": c["eup_per_day"], "chilled_share": c.get("chilled_share", 0.0)}}
        if shippers is not None:
            flows = {s: f for s, f in flows.items() if s in shippers}
        e = sum(f["eup"] for f in flows.values())
        if e <= 0:
            continue
        cc = dict(c)
        cc["flows"] = flows
        cc["eup_per_day"] = e
        cc["chilled_share"] = sum(f["eup"] * f["chilled_share"] for f in flows.values()) / e
        if "window" not in cc or cc["window"] not in WINDOWS:
            cc["window"] = "early"
        if shippers is not None and "cafe_chain" not in flows and cc["window"] == "pre07":
            cc["window"] = "early"   # a shop that only gets F&V keeps the F&V window
        out.append(cc)
    return out


def scale_customers(customers, target_eup, mode="more_customers", seed=7):
    """Scale a customer set to ~target EUP/day [ASSUMPTION]: 'more_customers' clones each customer at a deterministic
    offset of 300-900 m (same drop sizes -> denser network); 'bigger_drops' multiplies every drop (more shippers per address)."""
    base = sum(c["eup_per_day"] for c in customers)
    f = target_eup / base
    if mode == "bigger_drops" or f < 1:
        out = copy.deepcopy(customers)
        for c in out:
            c["flows"] = {s: {"eup": round(fl["eup"] * f * 2) / 2 or 0.5, "chilled_share": fl["chilled_share"]}
                          for s, fl in c["flows"].items()}
            c["eup_per_day"] = sum(fl["eup"] for fl in c["flows"].values())
        return out
    out = copy.deepcopy(customers)
    k, extra = 1, target_eup - base
    import random
    rnd = random.Random(seed)
    while extra > 0.25:
        for c in customers:
            if extra <= 0.25:
                break
            ang = rnd.uniform(0, 2 * math.pi)
            dist = rnd.uniform(0.3, 0.9)
            nc = copy.deepcopy(c)
            nc["name"] = f"{c['name']} #syn{k}"
            nc["lat"] = c["lat"] + dist / 111.2 * math.sin(ang)
            nc["lon"] = c["lon"] + dist / (111.2 * math.cos(math.radians(c["lat"]))) * math.cos(ang)
            nc["synthetic"] = True
            out.append(nc)
            extra -= c["eup_per_day"]
        k += 1
    return out


# ------------------------------------------------------------------------------------------------
# 3. Road benchmark (status quo: each shipper's own 18 t diesel from 50 km, road_model, same flows)
# ------------------------------------------------------------------------------------------------
_ROAD_CACHE = {}


def road_flow(eup, window, chilled, vehicle="truck18_diesel", max_tour_h=9.0, distance_km=50.0):
    """Cost/lead time per EUP of a direct road delivery of a drop of `eup` EUP in `window` (road_model, cached).
    Tour stops capped so the tour fits a 9 h driver day [ASSUMPTION]."""
    key = (round(eup, 2), window, chilled, vehicle, max_tour_h, distance_km)
    if key in _ROAD_CACHE:
        return _ROAD_CACHE[key]
    w0, w1 = WINDOWS[window]
    dl = {"deliver_before_h": w1, "earliest_drop_h": w0} if w1 <= 10.0 else {}
    r = rm.road_tour(vehicle, pallets_per_stop=eup, chilled=chilled, distance_km_one_way=distance_km, **dl)
    n = r["stops"]
    while (r["tour_h"] > max_tour_h or r["flags"]) and n > 1:
        n -= 1
        r = rm.road_tour(vehicle, pallets_per_stop=eup, stops_per_tour=n, chilled=chilled,
                         distance_km_one_way=distance_km, **dl)
    out = {"chf_per_eup": r["cost_per_eup"], "lead_avg_h": r["lead_time_avg_h"], "co2_kg_per_eup": r["co2_kg_per_eup"],
           "stops": r["stops"], "eup_tour": r["pallets"], "flags": r["flags"]}
    _ROAD_CACHE[key] = out
    return out


def road_benchmark(customers, **kw):
    tot = cost = lt = co2 = 0.0
    by = {}
    for c in customers:
        for s, f in c["flows"].items():
            win = SHIPPER_ROAD_WINDOW.get(s, c["window"])
            r = road_flow(f["eup"], win, f["chilled_share"] >= 0.5, **kw)
            tot += f["eup"]; cost += r["chf_per_eup"] * f["eup"]; lt += r["lead_avg_h"] * f["eup"]; co2 += r["co2_kg_per_eup"] * f["eup"]
            b = by.setdefault(s, [0.0, 0.0])
            b[0] += f["eup"]; b[1] += r["chf_per_eup"] * f["eup"]
    return {"chf_per_eup": cost / tot, "lead_avg_h": lt / tot, "co2_kg_per_eup": co2 / tot, "eup": tot,
            "by_shipper": {s: {"eup": v[0], "chf_per_eup": v[1] / v[0]} for s, v in by.items()}}


# ------------------------------------------------------------------------------------------------
# 4. Assignment
# ------------------------------------------------------------------------------------------------
def assign_customers(hubs, customers, p):
    roles = [h.get("role", "peer") for h in hubs]
    assign = {}
    for c in customers:
        d = [hav(h["lat"], h["lon"], c["lat"], c["lon"]) * p["detour_factor"] for h in hubs]
        cand = []
        for i, h in enumerate(hubs):
            if roles[i] == "satellite":
                rad = h.get("satellite_radius_km", p["satellite_radius_km"])
                big = c["eup_per_day"] > VEH["van"]["floor_eup"] and "van" not in h.get("allowed_vehicles", ["van"])
                if d[i] > rad or big:
                    continue
            cand.append((d[i], i))
        if not cand:
            cand = [(d[i], i) for i in range(len(hubs))]
        assign[c["name"]] = min(cand)[1]
    return assign


# ------------------------------------------------------------------------------------------------
# 5. Tour builder (OR-Tools CVRPTW, heterogeneous fleet, dispatch slots = delivery intervals; NN fallback)
# ------------------------------------------------------------------------------------------------
def _slots(vkey, wave, p):
    w0, w1 = WINDOWS[wave]
    L = p["slot_min"][vkey]
    s = w0 * 60 - (30 if vkey != "truck" else 40)
    if VEH[vkey]["over_3_5t"]:
        s = max(s, rm.NIGHT_BAN[1] * 60 - p["vehicle_load_min"])   # depart hub >= 05:00 (night ban)
    out = []
    while s <= w1 * 60 - 20:
        out.append(int(s))
        s += L
    return out


def _matrices(hub, nodes, p, speed_factor):
    pts = [(hub["lat"], hub["lon"])] + [(c["lat"], c["lon"]) for c in nodes]
    n = len(pts)
    st = [[hav(*pts[i], *pts[j]) for j in range(n)] for i in range(n)]
    out = {}
    for vk in VEH:
        det = p["bike_detour_factor"] if vk == "bike" else p["detour_factor"]
        km = [[st[i][j] * det for j in range(n)] for i in range(n)]
        sp = p["speed_kmh"][vk] * speed_factor
        svc = [p["vehicle_load_min"]] + [p["stop_fixed_min"][vk] + p["unload_min_per_t"] * c["eup_per_day"] * p["eup_weight_kg"] / 1000
                                        for c in nodes]
        tt = [[int(round(svc[i] + km[i][j] / sp * 60)) if i != j else 0 for j in range(n)] for i in range(n)]
        out[vk] = {"km": km, "t": tt, "svc": svc}
    return out


def _allowed(vk, c, km_from_hub, hub, p):
    if vk not in hub.get("allowed_vehicles", list(VEH)):
        return False
    if 2 * c["eup_per_day"] > capacity_units(vk, p):
        return False
    if vk == "bike" and km_from_hub > p["bike_max_radius_km"]:
        return False
    return True


def _solve_ortools(hub, nodes, wave, p, M, extra=0):
    """extra = additional vehicle copies per dispatch slot. Starting tight (copies = trips needed / slots) forces the
    solver to spread trips over the delivery intervals, so few physical vehicles do several trips each."""
    n = len(nodes) + 1
    demand = [0] + [int(round(2 * c["eup_per_day"])) for c in nodes]
    vehicles = []   # (vkey, slot_start)
    tot_units = sum(demand)
    for vk in VEH:
        if vk not in hub.get("allowed_vehicles", list(VEH)):
            continue
        cap = capacity_units(vk, p)
        if cap <= 0:
            continue
        sl = _slots(vk, wave, p)
        if not sl:
            continue
        ok_units = sum(demand[i + 1] for i, c in enumerate(nodes) if _allowed(vk, c, M[vk]["km"][0][i + 1], hub, p))
        if ok_units == 0:
            continue
        per_slot = min(30, math.ceil(ok_units / cap / len(sl)) + extra)
        per_slot = min(per_slot, sum(1 for i, c in enumerate(nodes) if _allowed(vk, c, M[vk]["km"][0][i + 1], hub, p)))
        for s in sl:
            vehicles += [(vk, s)] * per_slot
    nv = len(vehicles)
    man = pywrapcp.RoutingIndexManager(n, nv, 0)
    R = pywrapcp.RoutingModel(man)
    cb_t, cb_c = {}, {}
    for vk in set(v for v, _ in vehicles):
        t, km = M[vk]["t"], M[vk]["km"]
        var = VEH[vk]["var_chf_km"]
        cb_t[vk] = R.RegisterTransitCallback(lambda a, b, t=t: t[man.IndexToNode(a)][man.IndexToNode(b)])
        cb_c[vk] = R.RegisterTransitCallback(
            lambda a, b, km=km, var=var, t=t: int(100 * km[man.IndexToNode(a)][man.IndexToNode(b)] * var) + t[man.IndexToNode(a)][man.IndexToNode(b)])
    for v, (vk, s) in enumerate(vehicles):
        R.SetArcCostEvaluatorOfVehicle(cb_c[vk], v)
        R.SetFixedCostOfVehicle(int(100 * VEH[vk]["fixed_chf_h"] * p["slot_min"][vk] / 60), v)
    dem_cb = R.RegisterUnaryTransitCallback(lambda a: demand[man.IndexToNode(a)])
    R.AddDimensionWithVehicleCapacity(dem_cb, 0, [capacity_units(vk, p) for vk, _ in vehicles], True, "cap")
    R.AddDimensionWithVehicleTransits([cb_t[vk] for vk, _ in vehicles], 120, 24 * 60, False, "time")
    T = R.GetDimensionOrDie("time")
    w0, w1 = WINDOWS[wave]
    for i, c in enumerate(nodes):
        idx = man.NodeToIndex(i + 1)
        T.CumulVar(idx).SetRange(int(w0 * 60), int(w1 * 60))
        allowed = [v for v, (vk, s) in enumerate(vehicles) if _allowed(vk, c, M[vk]["km"][0][i + 1], hub, p)]
        R.VehicleVar(idx).SetValues([-1] + allowed)
        R.AddDisjunction([idx], 10_000_000)
    for v, (vk, s) in enumerate(vehicles):
        T.CumulVar(R.Start(v)).SetRange(s, s + 15)
        T.CumulVar(R.End(v)).SetRange(0, s + p["slot_min"][vk])
        R.AddVariableMaximizedByFinalizer(T.CumulVar(R.Start(v)))
        R.AddVariableMinimizedByFinalizer(T.CumulVar(R.End(v)))
    sp = pywrapcp.DefaultRoutingSearchParameters()
    sp.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    sp.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    sp.time_limit.FromMilliseconds(int(p["time_limit_s"] * 1000))
    sol = R.SolveWithParameters(sp)
    if sol is None:
        return None
    trips, unserved = [], []
    for v, (vk, s) in enumerate(vehicles):
        idx = R.Start(v)
        if R.IsEnd(sol.Value(R.NextVar(idx))):
            continue
        seq, arr = [], []
        start = sol.Value(T.CumulVar(idx))
        prev = 0
        km = 0.0
        idx = sol.Value(R.NextVar(idx))
        while not R.IsEnd(idx):
            node = man.IndexToNode(idx)
            km += M[vk]["km"][prev][node]
            seq.append(node - 1)
            arr.append(sol.Value(T.CumulVar(idx)))
            prev = node
            idx = sol.Value(R.NextVar(idx))
        km += M[vk]["km"][prev][0]
        end = sol.Value(T.CumulVar(idx))
        trips.append(_trip(vk, s, start, end, km, [nodes[i] for i in seq], arr, wave))
    served = {c["name"] for t in trips for c in t["customers"]}
    unserved = [c["name"] for c in nodes if c["name"] not in served]
    return trips, unserved


def _trip(vk, slot, start, end, km, custs, arr, wave):
    eup = sum(c["eup_per_day"] for c in custs)
    return {"vehicle": vk, "slot": slot, "start_min": start, "end_min": end, "km": km, "wave": wave,
            "customers": custs, "arrivals_min": arr, "eup": eup,
            "chilled_eup": sum(c["eup_per_day"] * c["chilled_share"] for c in custs)}


def _solve_nn(hub, nodes, wave, p, M):
    """Fallback: per customer choose the cheapest allowed vehicle type (bike > van > truck by unit cost),
    then nearest-neighbour tours per type and slot, checking capacity, windows and slot length."""
    w0, w1 = WINDOWS[wave]
    trips, unserved = [], []
    pref = ["bike", "van", "truck"]
    groups = {vk: [] for vk in pref}
    for i, c in enumerate(nodes):
        for vk in pref:
            if _allowed(vk, c, M[vk]["km"][0][i + 1], hub, p) and _slots(vk, wave, p):
                groups[vk].append(i + 1); break
        else:
            unserved.append(c["name"])
    for vk, todo in groups.items():
        cap = capacity_units(vk, p)
        sl = _slots(vk, wave, p)
        t, km = M[vk]["t"], M[vk]["km"]
        todo = sorted(todo, key=lambda i: km[0][i])
        si = 0
        while todo:
            s = sl[min(si, len(sl) - 1)]
            si = si + 1 if si + 1 < len(sl) else 0
            now, cur, load, seq, arr, dist = s, 0, 0, [], [], 0.0
            while True:
                best = None
                for i in todo:
                    u = int(round(2 * nodes[i - 1]["eup_per_day"]))
                    a = max(now + t[cur][i], w0 * 60)
                    if load + u <= cap and a <= w1 * 60 and a + t[i][0] <= s + p["slot_min"][vk]:
                        if best is None or km[cur][i] < km[cur][best[0]]:
                            best = (i, a, u)
                if best is None:
                    break
                i, a, u = best
                dist += km[cur][i]; seq.append(i - 1); arr.append(a); load += u; now = a; cur = i
                todo.remove(i)
            if not seq:   # cannot be served in any slot -> force one direct trip
                i = todo.pop(0); seq, arr = [i - 1], [max(s + t[0][i], w0 * 60)]; dist = km[0][i]; cur = i; now = arr[0]
            dist += km[cur][0]
            trips.append(_trip(vk, s, s, now + t[cur][0], dist, [nodes[j] for j in seq], arr, wave))
    return trips, unserved


def _sectors(hub, nodes, maxn):
    """Cluster-first: split a large wave into angular sectors around the hub (sweep) of <= maxn customers."""
    if len(nodes) <= maxn:
        return [nodes]
    ang = sorted(nodes, key=lambda c: math.atan2(c["lat"] - hub["lat"], c["lon"] - hub["lon"]))
    k = math.ceil(len(nodes) / maxn)
    sz = math.ceil(len(nodes) / k)
    return [ang[i:i + sz] for i in range(0, len(ang), sz)]


def build_tours(hub, customers, p):
    trips, unserved, method = [], [], set()
    for wave in WINDOWS:
        wn = [c for c in customers if c["window"] == wave]
        if not wn:
            continue
        sf = p["early_speed_factor"] if WINDOWS[wave][1] <= 7.0 else 1.0
        for part in _sectors(hub, wn, p["max_nodes_per_vrp"]):
            M = _matrices(hub, part, p, sf)
            res = None
            if p["solver"] == "ortools" and HAVE_ORTOOLS:
                for extra in (0, 1, 2, 4, 8):
                    res = _solve_ortools(hub, part, wave, p, M, extra)
                    if res is not None and not res[1]:
                        break
                if res is not None and res[1]:
                    res = None   # infeasible in some node -> fallback
                if res is not None:
                    method.add("ortools")
            if res is None:
                res = _solve_nn(hub, part, wave, p, M)
                method.add("nearest_neighbour")
            trips += res[0]; unserved += res[1]
    return trips, unserved, sorted(method)


def chain_trips(trips, p):
    """Assign trips (dispatch slots) to physical vehicles/drivers greedily (interval scheduling, max shift)."""
    fleet = []
    for t in sorted(trips, key=lambda x: (x["vehicle"], x["start_min"])):
        best = None
        for f in fleet:
            if f["vehicle"] != t["vehicle"] or f["end"] > t["start_min"]:
                continue
            if (t["end_min"] - f["start"]) / 60 + p["prep_h"] > p["max_shift_h"]:
                continue
            if best is None or f["end"] > best["end"]:
                best = f
        if best is None:
            best = {"vehicle": t["vehicle"], "start": t["start_min"], "end": t["end_min"], "trips": []}
            fleet.append(best)
        best["trips"].append(t)
        best["end"] = max(best["end"], t["end_min"])
    return fleet


def fleet_cost(fleet, p):
    """Daily cost of the last-mile fleet [CALC], same surcharge logic as road_model."""
    tot = {"time": 0.0, "distance": 0.0, "chilled": 0.0, "off_hours_or_night": 0.0, "congestion": 0.0}
    per_type = {}
    for f in fleet:
        v = VEH[f["vehicle"]]
        a0 = f["start"] / 60 - p["prep_h"]
        work_h = (f["end"] - f["start"]) / 60 + p["prep_h"]
        paid_h = max(work_h, p["min_paid_h"])
        km = sum(t["km"] for t in f["trips"])
        c_time = paid_h * v["fixed_chf_h"]
        c_km = km * v["var_chf_km"]
        c_ch = 0.0
        for t in f["trips"]:
            if t["chilled_eup"] > 1e-9:
                pct = p["chilled_vehicle_pct"] if v["motor"] else p["bike_chilled_pct"]
                c_ch += pct * ((t["end_min"] - t["start_min"]) / 60 * v["fixed_chf_h"] + t["km"] * v["var_chf_km"])
        if p["off_hours_mode"] == "citytrans":
            c_off = rm.OFF_HOURS_PCT * v["fixed_chf_h"] * _overlap(a0, a0 + work_h, 22.0, 7.0)
        else:
            c_off = rm.NIGHT_WORK_SUPPLEMENT * v["driver_share"] * v["fixed_chf_h"] * _overlap(a0, a0 + work_h, 23.0, 6.0)
        freight = c_time + c_km + c_ch + c_off
        c_cong = p["congestion_pct"] * freight if v["motor"] else 0.0
        for k, x in (("time", c_time), ("distance", c_km), ("chilled", c_ch), ("off_hours_or_night", c_off), ("congestion", c_cong)):
            tot[k] += x
        pt = per_type.setdefault(f["vehicle"], {"vehicles": 0, "trips": 0, "km": 0.0, "paid_h": 0.0, "eup": 0.0, "cost": 0.0, "co2_kg": 0.0})
        pt["vehicles"] += 1; pt["trips"] += len(f["trips"]); pt["km"] += km; pt["paid_h"] += paid_h
        pt["eup"] += sum(t["eup"] for t in f["trips"]); pt["cost"] += freight + c_cong; pt["co2_kg"] += km * v["ef_kg_km"]
        f.update({"paid_h": paid_h, "km": km, "cost": freight + c_cong})
    return tot, per_type


# ------------------------------------------------------------------------------------------------
# 6. Hub cost (hub_model) per hub
# ------------------------------------------------------------------------------------------------
def hub_day(hub, vol_by_wave, chilled_share, n_moves_extra, fleet_counts, trips, p, through_vol=None):
    """Daily hub cost and staffing for one hub. vol_by_wave: EUP handled per wave (incl. through-flow for a satellite
    fed by shuttle). Returns dict with CHF/day components."""
    V = sum(vol_by_wave.values())
    Vs = max(V, 1e-6)
    lvl = "base" if p["level"] == "mid" else p["level"]
    # staffing window: first inbound (2 h before first departure) -> last departure + 15 min
    if trips:
        first_dep = min(t["start_min"] for t in trips) / 60
        last_dep = max(t["start_min"] for t in trips) / 60
    else:
        first_dep, last_dep = 4.0, 9.0
    shift_start = first_dep - p["inbound_window_h"]
    shift_h = max(4.0, last_dep + 0.25 - shift_start)
    work_h = V * (p["unload_min"] + p["load_min"] * (1 + n_moves_extra)) / 60 / p["staff_utilisation"]
    peak = max(vol_by_wave.values()) / p["inbound_window_h"] if vol_by_wave else 0.0
    dock = hm.dock_capacity_check(max(peak, 1e-6), docks=1, min_per_eup=p["unload_min"], utilisation=p["staff_utilisation"])
    unload_points = max(1, dock["docks_needed"])
    workers = max(p["min_staff_per_hub"], math.ceil(2 * work_h / shift_h) / 2, unload_points)
    night_share = _overlap(shift_start, shift_start + shift_h, 23.0, 6.0) / shift_h
    fixed_m2 = p["satellite_fixed_m2"] if hub.get("role") == "satellite" else hm.A("fixed_m2", lvl)
    area = fixed_m2 + hm.A("m2_per_daily_eup", lvl) * V
    area = max(area, hub.get("min_lease_m2", 0.0))
    fleet_m2 = sum(fleet_counts.get(k, 0) * p["fleet_m2"][k] for k in VEH)
    area_eq = area + fleet_m2 * p["yard_rent_factor"]
    n_motor = fleet_counts.get("van", 0) + fleet_counts.get("truck", 0)
    infra, infra_parts = hm.infra_annual(n_docks=unload_points + math.ceil(n_motor / 3) if n_motor else unload_points,
                                         n_pallet_trucks=math.ceil(workers),
                                         n_evan_chargers=fleet_counts.get("van", 0) + 2 * fleet_counts.get("truck", 0),
                                         n_bike_chargers=fleet_counts.get("bike", 0), level=lvl)
    steps = ["unload_container", "movement"] + ["movement"] * n_moves_extra
    kw = {}
    staff_rate = p["staff_rate"]
    r = hm.hub_chain_cost_per_pallet(steps=steps, basis=p["basis"], level=p["level"], space_cost_per_m2=hub["rent_chf_m2"],
                                     m2=area_eq, daily_volume=Vs, operating_days=p["operating_days"], staff=workers,
                                     shift_hours=shift_h, night_share=night_share, chilled_share=chilled_share,
                                     extra_fixed_annual=infra + p["site_fixed_chf_yr"])
    bd = {k: v * Vs for k, v in r["breakdown"].items()}
    if staff_rate is not None:   # re-price bottom-up staff at another hourly rate (sensitivity)
        base_rate = hm.MARKET["staff_per_h"] if p["basis"] == "market" else hm.STAFF_COST_H
        bd["staff_bottom_up"] *= staff_rate / base_rate
    if V < 1e-9:
        bd["handling"] = bd["chilled_handling"] = 0.0
    return {"volume_eup": V, "workers": workers, "shift": (round(shift_start, 2), round(shift_start + shift_h, 2)),
            "shift_h": round(shift_h, 2), "paid_staff_h": workers * shift_h, "unloading_points": unload_points,
            "peak_inbound_eup_h": round(peak, 1), "area_m2": round(area, 0), "fleet_m2": fleet_m2,
            "night_share": round(night_share, 2), "steps": steps, "infra_chf_yr": round(infra, 0),
            "cost_day": {k: round(v, 2) for k, v in bd.items()}, "cost_day_total": round(sum(bd.values()), 2)}


# ------------------------------------------------------------------------------------------------
# 7. Main entry point
# ------------------------------------------------------------------------------------------------
def evaluate_location(hubs, customers, **overrides):
    p = copy.deepcopy(DEFAULTS)
    for k, v in overrides.items():
        if k not in p:
            raise KeyError(f"unknown override {k}")
        if isinstance(p[k], dict) and isinstance(v, dict):
            p[k].update(v)
        else:
            p[k] = v
    hubs = [dict(h) for h in hubs]
    for h in hubs:
        h.setdefault("role", "peer"); h.setdefault("feed", "funicular")
        h.setdefault("rent_chf_m2", 140.0); h.setdefault("allowed_vehicles", list(VEH))
        if h.get("funicular_km") is None:
            h["funicular_km"] = p["funicular_base_km"] + p["tunnel_factor"] * hav(*PORTAL, h["lat"], h["lon"])
    cust = prepare_customers(customers, p["shippers"])
    V = sum(c["eup_per_day"] for c in cust)
    road = road_benchmark(cust)
    assign = assign_customers(hubs, cust, p)
    main_idx = next((i for i, h in enumerate(hubs) if h["role"] in ("main", "peer", "single")), 0)

    res_hubs, all_trips, unserved, methods = [], [], [], set()
    day = {"hub_handling": 0.0, "hub_staff": 0.0, "hub_space": 0.0, "hub_infra_site_fixed": 0.0, "hub_chilled_handling": 0.0,
           "last_mile_vehicles": 0.0, "shuttle": 0.0}
    lm_components = {}
    through = {}   # shuttle-fed satellite volume handled at the main hub, by wave
    hub_info = []
    for i, h in enumerate(hubs):
        hc = [c for c in cust if assign[c["name"]] == i]
        trips, uns, meth = build_tours(h, hc, p)
        methods.update(meth); unserved += uns
        fleet = chain_trips(trips, p)
        lm, per_type = fleet_cost(fleet, p)
        for k, x in lm.items():
            lm_components[k] = lm_components.get(k, 0.0) + x
        day["last_mile_vehicles"] += sum(lm.values())
        vol_w = {}
        for c in hc:
            vol_w[c["window"]] = vol_w.get(c["window"], 0.0) + c["eup_per_day"]
        hub_info.append((h, hc, trips, fleet, per_type, vol_w))
        if h["feed"] == "shuttle":
            for w, x in vol_w.items():
                through[w] = through.get(w, 0.0) + x
        for t in trips:
            t["hub"] = h["name"]
        all_trips += trips

    # shuttle trips main -> satellite (feed="shuttle")
    shuttle = {"trips": 0, "km": 0.0, "cost": 0.0, "co2_kg": 0.0, "notes": []}
    for i, (h, hc, trips, fleet, per_type, vol_w) in enumerate(hub_info):
        if h["feed"] != "shuttle" or not hc:
            continue
        m = hubs[main_idx]
        d = hav(m["lat"], m["lon"], h["lat"], h["lon"]) * p["detour_factor"]
        v = VEH["truck"]
        for w, x in vol_w.items():
            n = math.ceil(x / p["shuttle_box_eup"])
            hrs = n * (2 * d / p["speed_kmh"]["truck"] + 2 * p["shuttle_handling_min"] / 60)
            c = n * 2 * d * v["var_chf_km"] + hrs * v["fixed_chf_h"]
            c *= (1 + p["chilled_vehicle_pct"])   # reefer swap box
            if WINDOWS[w][1] <= 7.0:   # HGV night ban 22-05: pre-07 box must be pre-positioned the evening before (21:00)
                shuttle["notes"].append(f"{w}: {x:.1f} EUP pre-positioned at satellite ~21:00 the day before (night ban), reefer box overnight")
            c *= (1 + p["congestion_pct"])
            shuttle["trips"] += n; shuttle["km"] += n * 2 * d; shuttle["cost"] += c; shuttle["co2_kg"] += n * 2 * d * v["ef_kg_km"]
    day["shuttle"] = shuttle["cost"]

    for i, (h, hc, trips, fleet, per_type, vol_w) in enumerate(hub_info):
        counts = {k: v["vehicles"] for k, v in per_type.items()}
        chs = (sum(c["eup_per_day"] * c["chilled_share"] for c in hc) / sum(c["eup_per_day"] for c in hc)) if hc else 0.0
        if h["feed"] == "shuttle":
            # satellite: no container unloading; riders/van drivers take roll containers out of the swap box = 1 movement
            Vh = sum(vol_w.values())
            mv = hm.hub_chain_cost_per_pallet(steps=["movement"], basis=p["basis"], level=p["level"],
                                              space_cost_per_m2=h["rent_chf_m2"],
                                              m2=max(h.get("min_lease_m2", 0), 2 * 20 + sum(counts.get(k, 0) * p["fleet_m2"][k] for k in VEH)),
                                              daily_volume=max(Vh, 1e-6), operating_days=p["operating_days"], chilled_share=chs,
                                              extra_fixed_annual=p["site_fixed_chf_yr"] * 0.5)
            hd = {"volume_eup": Vh, "workers": 0, "shift_h": 0, "paid_staff_h": 0, "steps": ["movement (swap box -> vehicle)"],
                  "cost_day": {k: round(x * max(Vh, 1e-6), 2) for k, x in mv["breakdown"].items()},
                  "note": "micro-depot: swap box on a parking space; no own staff (movement priced at section A incl. personnel)"}
            hd["cost_day_total"] = round(sum(hd["cost_day"].values()), 2)
        else:
            vw = dict(vol_w)
            extra = 0
            if i == main_idx and through:
                for w, x in through.items():
                    vw[w] = vw.get(w, 0.0) + x
            hd = hub_day(h, vw, chs, 0, counts, trips, p)
            if i == main_idx and through:
                # through-flow to the satellite: unload container + load swap box (2 steps at main) - already in vw volume
                hd["through_to_satellite_eup"] = sum(through.values())
        cd = hd["cost_day"]
        day["hub_handling"] += cd.get("handling", 0.0) + cd.get("goods_receipt_picking", 0.0)
        day["hub_staff"] += cd.get("staff_bottom_up", 0.0)
        day["hub_space"] += cd.get("space", 0.0)
        day["hub_infra_site_fixed"] += cd.get("fixed_extra", 0.0)
        day["hub_chilled_handling"] += cd.get("chilled_handling", 0.0)
        # lead time chain per EUP for this hub
        ft = hm.funicular_transit(h["funicular_km"] if h["feed"] == "funicular" else hubs[main_idx]["funicular_km"],
                                  unload_min=p["unload_min"])
        pre = (ft["total_min"] + p["dispatch_buffer_min"]) / 60
        if h["feed"] == "shuttle":
            m = hubs[main_idx]
            pre += (hav(m["lat"], m["lon"], h["lat"], h["lon"]) * p["detour_factor"] / p["speed_kmh"]["truck"]
                    + 2 * p["shuttle_handling_min"] / 60 + p["load_min"] / 60 + 0.25)
        lts = []
        for t in trips:
            for c, a in zip(t["customers"], t["arrivals_min"]):
                svc = p["stop_fixed_min"][t["vehicle"]] + p["unload_min_per_t"] * c["eup_per_day"] * p["eup_weight_kg"] / 1000
                lts.append((pre + (a + svc - t["start_min"]) / 60, c["eup_per_day"]))
        res_hubs.append({
            "name": h["name"], "role": h["role"], "feed": h["feed"], "rent_chf_m2": h["rent_chf_m2"],
            "funicular_km": round(h["funicular_km"], 1), "funicular_transit_min": ft["transit_min"],
            "customers": [c["name"] for c in hc], "n_customers": len(hc), "volume_eup": round(sum(c["eup_per_day"] for c in hc), 2),
            "volume_by_wave": vol_w, "hub": hd,
            "fleet": {k: {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in per_type.items()},
            "trips": [{"vehicle": t["vehicle"], "wave": t["wave"], "depart": _hm(t["start_min"] / 60), "back": _hm(t["end_min"] / 60),
                       "km": round(t["km"], 1), "eup": t["eup"], "stops": [c["name"] for c in t["customers"]]} for t in trips],
            "lead_time_avg_h": round(sum(a * w for a, w in lts) / max(1e-9, sum(w for _, w in lts)), 2) if lts else None,
            "lead_time_max_h": round(max(a for a, _ in lts), 2) if lts else None,
            "_lts": lts,
        })

    total_day = sum(day.values())
    per_eup = {k: round(v / V, 2) for k, v in day.items()}
    per_eup["total_excl_main_haul"] = round(total_day / V, 2)
    lts = [x for r in res_hubs for x in r.pop("_lts")]
    lt_avg = sum(a * w for a, w in lts) / sum(w for _, w in lts)
    km_lm = sum(t["km"] for t in all_trips) + shuttle["km"]
    co2 = sum(r_["co2_kg"] for r in res_hubs for r_ in r["fleet"].values()) + shuttle["co2_kg"]
    veh = {}
    for r in res_hubs:
        for k, x in r["fleet"].items():
            veh[k] = veh.get(k, 0) + x["vehicles"]
    staff = {"hub_workers": sum(r["hub"]["workers"] for r in res_hubs),
             "hub_paid_h": round(sum(r["hub"]["paid_staff_h"] for r in res_hubs), 1),
             "drivers_riders": sum(veh.values()),
             "driver_rider_paid_h": round(sum(x["paid_h"] for r in res_hubs for x in r["fleet"].values()), 1)}
    steps = {"road": 0, "per_hub": {r["name"]: (["unload CST container", "load last-mile vehicle"] if r["feed"] == "funicular"
                                               else ["unload CST container (main)", "load swap box (main)", "swap box -> last-mile vehicle (satellite)"])
                                     for r in res_hubs}}
    steps["eup_weighted_extra_steps_vs_road"] = round(sum((2 if r["feed"] == "funicular" else 3) * r["volume_eup"] for r in res_hubs) / V, 2)
    return {
        "volume_eup_day": round(V, 2), "n_customers": len(cust), "n_hubs": len(hubs),
        "cost_per_eup": per_eup, "cost_day": {k: round(v, 1) for k, v in day.items()},
        "last_mile_components_per_eup": {k: round(v / V, 2) for k, v in lm_components.items()},
        "road_benchmark": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in road.items()},
        "max_main_haul_per_eup": round(road["chf_per_eup"] - total_day / V, 2),
        "lead_time": {"chain_avg_h": round(lt_avg, 2), "chain_max_h": round(max(a for a, _ in lts), 2),
                      "road_avg_h": round(road["lead_avg_h"], 2),
                      "note": "chain: container leaves consolidation hub -> unloaded at customer (funicular transit + transfer + unload + "
                              f"{p['dispatch_buffer_min']:.0f} min dispatch buffer + load + tour); road: start of loading -> unloaded (road_model)"},
        "vehicles": veh, "staff": staff,
        "km": {"last_mile_day": round(km_lm, 1), "shuttle_day": round(shuttle["km"], 1),
               "per_eup": round(km_lm / V, 2), "road_truck_km_per_eup_est": None},
        "co2": {"last_mile_kg_per_eup": round(co2 / V, 3), "road_kg_per_eup": round(road["co2_kg_per_eup"], 2),
                "note": "life-cycle, mobitool v3.1 (road_model); funicular electricity excluded (main haul unknown)"},
        "assignment": {c["name"]: hubs[assign[c["name"]]]["name"] for c in cust},
        "handling_steps": steps, "shuttle": shuttle, "hubs": res_hubs,
        "unserved": unserved, "solver": sorted(methods),
        "params_used": {k: p[k] for k in ("eup_weight_kg", "min_paid_h", "off_hours_mode", "level", "staff_rate",
                                         "min_staff_per_hub", "site_fixed_chf_yr", "bike_max_radius_km", "shippers")},
    }


def _hm(h):
    return rm.hm(h)


# ------------------------------------------------------------------------------------------------
# 8. Convenience
# ------------------------------------------------------------------------------------------------
def load_inputs():
    cust = json.loads((HERE / "customers_base.json").read_text())["customers"]
    cand = json.loads((HERE / "candidates.json").read_text())
    return cust, cand


def summary_row(label, r):
    c = r["cost_per_eup"]
    return {"case": label, "EUP/d": r["volume_eup_day"], "hub": round(c["hub_handling"] + c["hub_staff"] + c["hub_space"]
                                                                       + c["hub_infra_site_fixed"] + c["hub_chilled_handling"], 2),
            "last_mile": c["last_mile_vehicles"], "shuttle": c["shuttle"], "chain_excl_MH": c["total_excl_main_haul"],
            "road": r["road_benchmark"]["chf_per_eup"], "max_MH": r["max_main_haul_per_eup"],
            "LT_chain_h": r["lead_time"]["chain_avg_h"], "LT_road_h": r["lead_time"]["road_avg_h"],
            "vehicles": r["vehicles"], "hub_workers": r["staff"]["hub_workers"], "km/EUP": r["km"]["per_eup"],
            "CO2_lm": r["co2"]["last_mile_kg_per_eup"], "CO2_road": r["co2"]["road_kg_per_eup"], "unserved": len(r["unserved"])}


if __name__ == "__main__":
    cust, cand = load_inputs()
    for pair in cand["pairs"]:
        r = evaluate_location(pair["hubs"], cust)
        print(pair["id"], json.dumps(summary_row(pair["id"], r)))
