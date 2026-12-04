"""V2: independent re-run of the S2 main comparison with CORRECTED hub coordinates and cached OSRM distances,
with repeats to quantify OR-Tools noise. Imports s2_model read-only and monkeypatches in-process only.

Geometry [OSRM, cached]: one unified directed car matrix built from
  work/03_locations/S2_P3_NORTH_SOUTH/osrm/table.json   (Leutschenbach, Giesshuebel old, portal, 48 customers)
  work/03_locations/S2_P2_EDGE_MICRO/osrm/table_car.json (Altstetten old, micro-hub HB, Giesshuebel old, Altstetten corrected, 48 customers)
  (the 48 customers are identical in both tables; customer-customer distances agree to the metre)
Corrected sites [validation, from OSM evidence in the location folders]:
  ALT_N  47.3950/8.4840 (industrial land north of the tracks; exact OSRM rows in the P2 table)
  GIE_N  47.3606/8.5196 (Manessestrasse 160/162 industrial block next to the SZU yard; ~0.2 km W of the old point).
         Not in any cached table -> OSRM rows of the old Giesshuebel point x (straight-line ratio new/old) [APPROX, no web call]
Bikes: measured FOSSGIS bike/car ratio 1.35/1.39 = 0.97 of car km (P2 osrm_stats) instead of S2's 1.2/1.3 = 0.92.
Synthetic clones (scaled volumes): straight line x 1.38 (measured km-weighted factor, P3) for cars, x 1.34 bikes.
Speeds/stop times unchanged (S2 defaults).

usage: python v2_rerun.py <plan> [workers]   plan in {main, tl, window05, sens}
"""
from __future__ import annotations
import copy, json, math, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "work/02_scenarios/S2"))
import s2_model as m  # noqa: E402

CAR_F, BIKE_RATIO = 1.38, 0.97
P3T = json.loads((ROOT / "work/03_locations/S2_P3_NORTH_SOUTH/osrm/table.json").read_text())
P2T = json.loads((ROOT / "work/03_locations/S2_P2_EDGE_MICRO/osrm/table_car.json").read_text())

SITES = {
    "LEUT": (47.4150, 8.5580), "GIE_O": (47.3610, 8.5220), "GIE_N": (47.3606, 8.5196),
    "ALT_O": (47.3893, 8.4830), "ALT_N": (47.3950, 8.4840), "MICRO": (47.3775, 8.5330),
}
CUST = [(p[1], p[2]) for p in P3T["points"][3:]]
NODES = list(SITES) + [f"C{i}" for i in range(48)]
COORD = {**SITES, **{f"C{i}": c for i, c in enumerate(CUST)}}
P3IDX = {"LEUT": 0, "GIE_O": 1, **{f"C{i}": 3 + i for i in range(48)}}
P2IDX = {"ALT_O": 0, "MICRO": 1, "GIE_O": 2, "ALT_N": 3, **{f"C{i}": 4 + i for i in range(48)}}


def _d(a, b):
    """directed OSRM car km between named nodes, None if unknown"""
    if a == b:
        return 0.0
    if a in P3IDX and b in P3IDX:
        return P3T["distances_m"][P3IDX[a]][P3IDX[b]] / 1000
    if a in P2IDX and b in P2IDX:
        return P2T["distances"][P2IDX[a]][P2IDX[b]] / 1000
    if "GIE_N" in (a, b):
        o = "GIE_O"
        a2, b2 = (o if a == "GIE_N" else a), (o if b == "GIE_N" else b)
        base = _d(a2, b2)
        if base is None:
            return None
        h_new = m.hav(*COORD[a], *COORD[b]); h_old = m.hav(*COORD[a2], *COORD[b2])
        return base * h_new / h_old if h_old > 0.05 else base + h_new * CAR_F
    return None


KEY = {(round(c[0], 5), round(c[1], 5)): n for n, c in COORD.items()}


def car_km(p, q):
    a, b = KEY.get((round(p[0], 5), round(p[1], 5))), KEY.get((round(q[0], 5), round(q[1], 5)))
    if a and b:
        x = _d(a, b)
        if x is not None:
            return x
    return m.hav(*p, *q) * CAR_F


def _matrices(hub, nodes, p, speed_factor):
    pts = [(hub["lat"], hub["lon"])] + [(c["lat"], c["lon"]) for c in nodes]
    n = len(pts)
    car = [[car_km(pts[i], pts[j]) if i != j else 0.0 for j in range(n)] for i in range(n)]
    out = {}
    for vk in m.VEH:
        km = [[x * (BIKE_RATIO if vk == "bike" else 1.0) for x in row] for row in car]
        sp = p["speed_kmh"][vk] * speed_factor
        svc = [p["vehicle_load_min"]] + [p["stop_fixed_min"][vk] + p["unload_min_per_t"] * c["eup_per_day"] * p["eup_weight_kg"] / 1000
                                        for c in nodes]
        tt = [[int(round(svc[i] + km[i][j] / sp * 60)) if i != j else 0 for j in range(n)] for i in range(n)]
        out[vk] = {"km": km, "t": tt, "svc": svc}
    return out


def _assign(hubs, customers, p):
    assign = {}
    for c in customers:
        d = [car_km((h["lat"], h["lon"]), (c["lat"], c["lon"])) for h in hubs]
        cand = []
        for i, h in enumerate(hubs):
            if h.get("role") == "satellite":
                rad = h.get("satellite_radius_km", p["satellite_radius_km"])
                big = c["eup_per_day"] > m.VEH["van"]["floor_eup"] and "van" not in h.get("allowed_vehicles", ["van"])
                if d[i] > rad or big:
                    continue
            cand.append((d[i], i))
        if not cand:
            cand = [(d[i], i) for i in range(len(hubs))]
        assign[c["name"]] = min(cand)[1]
    return assign


# ---- compliance capture (trip arrivals, shifts)
LOG = {"trips": [], "fleet": []}
_ORIG_TRIP, _ORIG_CHAIN = m._trip, m.chain_trips


def _trip(vk, slot, start, end, km, custs, arr, wave):
    t = _ORIG_TRIP(vk, slot, start, end, km, custs, arr, wave)
    LOG["trips"].append({"v": vk, "start": start, "end": end, "arr": list(arr), "lat": [c["lat"] for c in custs], "lon": [c["lon"] for c in custs]})
    return t


def _chain(trips, p):
    fl = _ORIG_CHAIN(trips, p)
    for f in fl:
        ts = sorted(f["trips"], key=lambda t: t["start_min"])
        gaps = [ts[i + 1]["start_min"] - ts[i]["end_min"] for i in range(len(ts) - 1)]
        LOG["fleet"].append({"v": f["vehicle"], "span_h": (f["end"] - f["start"]) / 60 + p["prep_h"], "max_gap_min": max(gaps) if gaps else 0})
    return fl


m._matrices, m.assign_customers, m._trip, m.chain_trips = _matrices, _assign, _trip, _chain


def hub(site, name, rent, role="peer", **kw):
    la, lo = SITES[site]
    h = {"name": name, "lat": la, "lon": lo, "rent_chf_m2": rent, "min_lease_m2": 300, "role": role, "feed": "funicular",
         "allowed_vehicles": ["bike", "van", "truck"], "location_type": "city_edge"}
    h.update(kw)
    return h


def micro():
    return hub("MICRO", "Micro HB", 230, role="satellite", min_lease_m2=100, allowed_vehicles=["bike", "van"], satellite_radius_km=2.5,
               location_type="inner_city")


CONFIGS = {
    "P3_corr": lambda: [hub("LEUT", "Leutschenbach", 130), hub("GIE_N", "Giesshuebel (Manessestr.)", 165)],
    "P3_orig": lambda: [hub("LEUT", "Leutschenbach", 130), hub("GIE_O", "Giesshuebel (Ruedigerstr.)", 165)],
    "P1_corr": lambda: [hub("ALT_N", "Altstetten N", 140), hub("LEUT", "Leutschenbach", 130)],
    "P2a1_corr": lambda: [hub("ALT_N", "Altstetten N", 140, role="main"), micro()],
    "G1_corr": lambda: [hub("GIE_N", "Giesshuebel single", 165, role="single")],
    "G1_orig": lambda: [hub("GIE_O", "Giesshuebel single (orig)", 165, role="single")],
    "A1_corr": lambda: [hub("ALT_N", "Altstetten N single", 140, role="single")],
}
PORTAL_N = SITES["ALT_N"]


def run(job):
    cfg, vol, rep, tl, ov = job
    LOG["trips"].clear(); LOG["fleet"].clear()
    old_win = dict(m.WINDOWS)
    if ov.get("_pre07_from") is not None:
        m.WINDOWS["pre07"] = (ov["_pre07_from"], 7.0); m._ROAD_CACHE.clear()
    m.PORTAL = PORTAL_N if cfg.endswith("_corr") else (47.3893, 8.4830)
    cust, _ = m.load_inputs()
    cust = m.prepare_customers(cust)
    if vol and vol != 62.5:
        cust = m.scale_customers(cust, vol, seed=ov.get("_seed", 7))
    o = {k: v for k, v in ov.items() if not k.startswith("_")}
    t0 = time.time()
    r = m.evaluate_location(CONFIGS[cfg](), cust, time_limit_s=tl, **o)
    m.WINDOWS.clear(); m.WINDOWS.update(old_win); m._ROAD_CACHE.clear()
    c = r["cost_per_eup"]
    hubc = c["hub_handling"] + c["hub_staff"] + c["hub_space"] + c["hub_infra_site_fixed"] + c["hub_chilled_handling"]
    # compliance
    trucks_pre05 = sum(1 for t in LOG["trips"] if t["v"] == "truck" and t["start"] + 10 < 300 - 1e-9)   # leaves hub door before 05:00
    altstadt = lambda la, lo: 47.366 <= la <= 47.3785 and 8.537 <= lo <= 8.5485   # Kreis 1 Altstadt box [approx]
    motor_altstadt_pre05 = sum(1 for t in LOG["trips"] if t["v"] != "bike" for a, la, lo in zip(t["arr"], t["lat"], t["lon"])
                               if a < 300 and altstadt(la, lo))
    stops_pre05 = sum(1 for t in LOG["trips"] for a in t["arr"] if a < 300)
    long_shift_nobreak = sum(1 for f in LOG["fleet"] if f["span_h"] > 5.5 and f["max_gap_min"] < 15)
    max_span = max((f["span_h"] for f in LOG["fleet"]), default=0)
    return {"cfg": cfg, "vol": vol, "rep": rep, "tl": tl, "ov": {k: v for k, v in ov.items()}, "secs": round(time.time() - t0, 1),
            "chain": c["total_excl_main_haul"], "hub": round(hubc, 2), "lm": c["last_mile_vehicles"], "road": r["road_benchmark"]["chf_per_eup"],
            "maxMH": r["max_main_haul_per_eup"], "lt_chain": r["lead_time"]["chain_avg_h"], "lt_chain_max": r["lead_time"]["chain_max_h"],
            "lt_road": r["lead_time"]["road_avg_h"], "veh": r["vehicles"], "staff": r["staff"], "km_eup": r["km"]["per_eup"],
            "split": {h["name"]: h["volume_eup"] for h in r["hubs"]}, "unserved": len(r["unserved"]), "solver": r["solver"],
            "trucks_dep_pre05": trucks_pre05, "motor_altstadt_arr_pre05": motor_altstadt_pre05, "stops_pre05": stops_pre05,
            "shifts_gt5.5h_no15min_break": long_shift_nobreak, "max_shift_h": round(max_span, 2),
            "steps": r["handling_steps"]["eup_weighted_extra_steps_vs_road"]}


def plan(name):
    J = []
    if name == "main":
        for cfg in ["P3_corr", "G1_corr", "P1_corr", "P2a1_corr", "A1_corr", "P3_orig", "G1_orig"]:
            for vol in [62.5, 100, 150, 200, 250, 300, 1000]:
                if cfg in ("P3_orig", "G1_orig", "A1_corr", "P1_corr", "P2a1_corr") and vol in (200, 250):
                    continue
                for rep in range(4):
                    J.append((cfg, vol, rep, 1.0, {}))
    elif name == "tl":
        for cfg in ["P3_corr", "G1_corr"]:
            for vol in [62.5, 150, 300]:
                for rep in range(2):
                    J.append((cfg, vol, rep, 5.0, {}))
    elif name == "window05":
        for cfg in ["P3_corr", "G1_corr"]:
            for vol in [62.5, 300]:
                for rep in range(3):
                    J.append((cfg, vol, rep, 1.0, {"_pre07_from": 5.0}))
    elif name == "perturb":
        for cfg in ["P3_corr", "G1_corr"]:
            for vol in [62.5, 150, 300, 1000]:
                for tl in (0.5, 2.0, 3.0):
                    J.append((cfg, vol, 0, tl, {}))
                if vol != 62.5:
                    for sd in (8, 9, 10):
                        J.append((cfg, vol, 0, 1.0, {"_seed": sd}))
        for cfg in ["P1_corr", "P2a1_corr", "A1_corr"]:
            for vol in [62.5, 300]:
                for tl in (0.5, 2.0):
                    J.append((cfg, vol, 0, tl, {}))
    elif name == "sens":
        for cfg in ["P3_corr", "G1_corr"]:
            for rep in range(3):
                J.append((cfg, 62.5, rep, 1.0, {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}))
                J.append((cfg, 62.5, rep, 1.0, {"min_staff_per_hub": 2.0}))
    return J


if __name__ == "__main__":
    name = sys.argv[1]
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    jobs = plan(name)
    jobs.sort(key=lambda j: -j[1])
    out = []
    with ProcessPoolExecutor(w) as ex:
        for r in ex.map(run, jobs):
            out.append(r)
            print(r["cfg"], r["vol"], r["rep"], r["tl"], r["chain"], r["maxMH"], r["secs"], flush=True)
    (HERE / f"v2_{name}.json").write_text(json.dumps(out, indent=1))
