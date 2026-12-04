"""S2 / P3_NORTH_SOUTH location test: runs s2_model.evaluate_location (imported, not modified) for
P3 (Leutschenbach + Giesshuebel) and the single-hub references, with measured road geometry (OSRM).

Geometry modes [see README]:
  s2      : S2 default, straight line x 1.3 (cars), x 1.2 (bikes)                       [ASSUMPTION, S2]
  osrmf   : measured OSRM detour factor 1.38 (km-weighted, 48 customers + hubs + portal) [OSRM]; bikes 1.2 x 1.38/1.3 = 1.27
  osrmm   : full OSRM driving distance matrix for the real (base) points; bikes = OSRM x 1.2/1.3;
            synthetic clones (scaled volumes) fall back to the 1.38 factor                [OSRM]
Speeds stay at the S2 urban speeds (van 20, truck 18, bike 14 km/h): OSRM demo durations are free-flow (median 31 km/h),
with no traffic lights/parking search, so they would flatter both chains [ASSUMPTION].

Monkeypatches (in this process only, s2_model.py file unchanged):
  - m._matrices / m.assign_customers for osrmm
  - m.build_tours + m._slots for the noise rule "no vehicle departure (outdoor loading) before 06:00" at selected hubs.

python p3_runs.py            -> results/runs.json, results/runs.csv
"""
from __future__ import annotations

import copy
import csv
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
sys.path.insert(0, str(S2))
import s2_model as m  # noqa: E402

OUT = HERE / "results"
TL = float(os.environ.get("TL", 1.0))   # OR-Tools time limit per sub-problem (s2_analysis.py: 1 s)
REPS = int(os.environ.get("REPS", 3))  # replicates (time limit TL, 2TL, 3TL); best plan kept
OSRM_FACTOR = 1.38              # [OSRM] km-weighted road/straight-line ratio, see osrm_detour.json
BIKE_OSRM_FACTOR = round(1.2 * OSRM_FACTOR / 1.3, 3)

# ---------------------------------------------------------------- OSRM matrix lookup
_T = json.loads((HERE / "osrm" / "table.json").read_text())
_IDX = {(round(la, 5), round(lo, 5)): i for i, (_, la, lo) in enumerate(_T["points"])}
_D = _T["distances_m"]


def road_km(a, b, factor):
    """OSRM driving km if both points are in the table, else straight line x factor."""
    i, j = _IDX.get((round(a[0], 5), round(a[1], 5))), _IDX.get((round(b[0], 5), round(b[1], 5)))
    if i is not None and j is not None and _D[i][j] is not None:
        return _D[i][j] / 1000.0
    return m.hav(*a, *b) * factor


_ORIG_MATRICES = m._matrices
_ORIG_ASSIGN = m.assign_customers
_ORIG_BUILD = m.build_tours
_ORIG_SLOTS = m._slots
STATE = {"mode": "s2", "noise_hubs": set(), "cur_hub": None}


def _matrices_osrm(hub, nodes, p, speed_factor):
    pts = [(hub["lat"], hub["lon"])] + [(c["lat"], c["lon"]) for c in nodes]
    n = len(pts)
    car = [[road_km(pts[i], pts[j], OSRM_FACTOR) if i != j else 0.0 for j in range(n)] for i in range(n)]
    out = {}
    for vk in m.VEH:
        km = [[x * (1.2 / 1.3 if vk == "bike" else 1.0) for x in row] for row in car]
        sp = p["speed_kmh"][vk] * speed_factor
        svc = [p["vehicle_load_min"]] + [p["stop_fixed_min"][vk] + p["unload_min_per_t"] * c["eup_per_day"] * p["eup_weight_kg"] / 1000
                                        for c in nodes]
        tt = [[int(round(svc[i] + km[i][j] / sp * 60)) if i != j else 0 for j in range(n)] for i in range(n)]
        out[vk] = {"km": km, "t": tt, "svc": svc}
    return out


def _assign_osrm(hubs, customers, p):
    assign = {}
    for c in customers:
        d = [road_km((h["lat"], h["lon"]), (c["lat"], c["lon"]), OSRM_FACTOR) for h in hubs]
        assign[c["name"]] = min(range(len(hubs)), key=lambda i: d[i])
    return assign


def _build_noise(hub, customers, p):
    STATE["cur_hub"] = hub["name"]
    try:
        return _ORIG_BUILD(hub, customers, p)
    finally:
        STATE["cur_hub"] = None


def _slots_noise(vkey, wave, p):
    s = _ORIG_SLOTS(vkey, wave, p)
    if STATE["cur_hub"] in STATE["noise_hubs"]:
        first = int(6 * 60 - p["vehicle_load_min"])          # loading in the yard may start 05:50 -> depart >= 06:00
        if not s or s[0] >= first:
            return s
        s2 = [first] + [x for x in s if x >= first + p["slot_min"][vkey] / 2]
        if first > m.WINDOWS[wave][1] * 60 - 20:
            s2 = s2[1:]
        return s2
    return s


def set_mode(mode, noise_hubs=()):
    STATE["mode"] = mode
    STATE["noise_hubs"] = set(noise_hubs)
    m._matrices = _matrices_osrm if mode == "osrmm" else _ORIG_MATRICES
    m.assign_customers = _assign_osrm if mode == "osrmm" else _ORIG_ASSIGN
    m.build_tours = _build_noise if noise_hubs else _ORIG_BUILD
    m._slots = _slots_noise if noise_hubs else _ORIG_SLOTS


def geom_overrides(mode):
    if mode == "s2":
        return {}
    return {"detour_factor": OSRM_FACTOR, "bike_detour_factor": BIKE_OSRM_FACTOR}


# ---------------------------------------------------------------- hubs
CUST, CAND = m.load_inputs()
P3 = next(p for p in CAND["pairs"] if p["id"] == "P3_NORTH_SOUTH")["hubs"]
LEUT, GIES = P3
SINGLE = {"SINGLE_ALTSTETTEN": CAND["single_hub_references"][0], "SINGLE_GIESSHUEBEL": CAND["single_hub_references"][1],
          "SINGLE_LEUTSCHENBACH": {**LEUT, "role": "single"}}


def hubs_for(key, rent=None):
    if key == "P3":
        hs = [dict(LEUT), dict(GIES)]
    else:
        hs = [dict(SINGLE[key])]
    if rent:
        for h in hs:
            if "Leutschenbach" in h["name"] and "L" in rent:
                h["rent_chf_m2"] = rent["L"]
            if "Giesshuebel" in h["name"] and "G" in rent:
                h["rent_chf_m2"] = rent["G"]
    return hs


# ---------------------------------------------------------------- customers
def north_south_split(cust):
    """Split base customers by the hub they are nearest to (OSRM road km)."""
    N, S = [], []
    for c in cust:
        dl = road_km((LEUT["lat"], LEUT["lon"]), (c["lat"], c["lon"]), OSRM_FACTOR)
        dg = road_km((GIES["lat"], GIES["lon"]), (c["lat"], c["lon"]), OSRM_FACTOR)
        (N if dl < dg else S).append(c)
    return N, S


def customers_for(spec):
    """spec: {'shippers': [...]} | {'scale': V} | {'skew': (V_total, north_share)}  [ASSUMPTION scaling = S2 method]"""
    cust = m.prepare_customers(CUST, spec.get("shippers"))
    if spec.get("scale"):
        cust = m.scale_customers(cust, spec["scale"])
    if spec.get("skew"):
        V, s = spec["skew"]
        N, S = north_south_split(cust)
        cust = m.scale_customers(N, V * s, seed=11) + m.scale_customers(S, V * (1 - s), seed=13)
    return cust


# ---------------------------------------------------------------- one run
def summarise(label, r):
    V = r["volume_eup_day"]
    bike_eup = sum(h["fleet"].get("bike", {}).get("eup", 0.0) for h in r["hubs"])
    c = r["cost_per_eup"]
    hub = c["hub_handling"] + c["hub_staff"] + c["hub_space"] + c["hub_infra_site_fixed"] + c["hub_chilled_handling"]
    return {
        "case": label, "EUP_d": V, "n_cust": r["n_customers"],
        "hub_chf_eup": round(hub, 2), "last_mile_chf_eup": c["last_mile_vehicles"], "chain_chf_eup": c["total_excl_main_haul"],
        "road_chf_eup": r["road_benchmark"]["chf_per_eup"], "max_MH_chf_eup": r["max_main_haul_per_eup"],
        "LT_chain_h": r["lead_time"]["chain_avg_h"], "LT_chain_max_h": r["lead_time"]["chain_max_h"], "LT_road_h": r["lead_time"]["road_avg_h"],
        "bike_share_eup": round(bike_eup / V, 3), "km_day": r["km"]["last_mile_day"], "km_per_eup": r["km"]["per_eup"],
        "co2_lm_kg_eup": r["co2"]["last_mile_kg_per_eup"], "co2_road_kg_eup": r["co2"]["road_kg_per_eup"],
        "vehicles": r["vehicles"], "hub_workers": r["staff"]["hub_workers"], "drivers_riders": r["staff"]["drivers_riders"],
        "driver_paid_h": r["staff"]["driver_rider_paid_h"], "hub_paid_h": r["staff"]["hub_paid_h"],
        "per_hub": [{"hub": h["name"].split(" ")[0].split(",")[0][:22], "EUP": h["volume_eup"], "n": h["n_customers"],
                     "workers": h["hub"]["workers"], "funicular_km": h["funicular_km"], "LT_avg_h": h["lead_time_avg_h"],
                     "fleet": {k: v["vehicles"] for k, v in h["fleet"].items()}} for h in r["hubs"]],
        "unserved": len(r["unserved"]), "solver": r["solver"],
    }


def run(job):
    label, mode, hubkey, cspec, ov, extra = job
    set_mode(mode, extra.get("noise_hubs", ()))
    cust = customers_for(cspec)
    hs = hubs_for(hubkey, extra.get("rent"))
    if extra.get("north_extra_km"):   # longer north spur (e.g. detour around the Kaeferberg / switching station location)
        for h in hs:
            if "Leutschenbach" in h["name"]:
                h["funicular_km"] = (m.DEFAULTS["funicular_base_km"] + m.DEFAULTS["tunnel_factor"] * m.hav(*m.PORTAL, h["lat"], h["lon"])
                                     + extra["north_extra_km"])
    if extra.get("noise_hubs") == ["ALL"]:
        set_mode(mode, [h["name"] for h in hs])
    elif extra.get("noise_hubs") == ["GIES"]:
        set_mode(mode, [h["name"] for h in hs if "Giesshuebel" in h["name"]])
    best, vals = None, []
    for rep in range(REPS):   # solver-noise control: REPS runs with growing time limit, keep the cheapest plan [CALC]
        r = m.evaluate_location(hs, cust, **{"time_limit_s": TL * (1 + rep) / (1 + 0.5 * (len(cust) > 150)), **geom_overrides(mode), **ov})
        vals.append(r["cost_per_eup"]["total_excl_main_haul"])
        if best is None or vals[-1] < best["cost_per_eup"]["total_excl_main_haul"]:
            best = r
    r = best
    row = summarise(label, r)
    row["chain_all_reps"] = vals
    row.update({"mode": mode, "hubs": hubkey, "cspec": cspec, "overrides": ov, "extra": extra})
    return row


STOP5 = {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}


def jobs():
    J = []
    # 1. base, three geometry modes
    for mode in ("s2", "osrmf", "osrmm"):
        for k in ("P3", "SINGLE_GIESSHUEBEL", "SINGLE_ALTSTETTEN", "SINGLE_LEUTSCHENBACH"):
            J.append((f"base|{mode}|{k}", mode, k, {}, {}, {}))
    # 2. volumes (20 = cafe chain only, 45 = cafe + F&V, as in S2; others scaled by cloning [ASSUMPTION])
    vols = [("20", {"shippers": ["cafe_chain"]}), ("45", {"shippers": ["cafe_chain", "fv_wholesaler"]}), ("62.5", {}),
            ("100", {"scale": 100}), ("150", {"scale": 150}), ("200", {"scale": 200}), ("250", {"scale": 250}),
            ("300", {"scale": 300}), ("1000", {"scale": 1000})]
    for v, cs in vols:
        for k in ("P3", "SINGLE_GIESSHUEBEL"):
            for mode in ("osrmm",) if v not in ("62.5",) else ():
                J.append((f"volume|{v}|{mode}|{k}", mode, k, cs, {}, {}))
    for v, cs in [("62.5", {}), ("300", {"scale": 300}), ("1000", {"scale": 1000})]:
        J.append((f"volume|{v}|osrmm|SINGLE_ALTSTETTEN", "osrmm", "SINGLE_ALTSTETTEN", cs, {}, {}))
    # 3. sensitivities at 62.5 and 300 (OSRM matrix mode)
    for v, cs in [("62.5", {}), ("300", {"scale": 300})]:
        for k in ("P3", "SINGLE_GIESSHUEBEL"):
            J.append((f"sens|{v}|rent low|{k}", "osrmm", k, cs, {}, {"rent": {"L": 110, "G": 140}}))
            J.append((f"sens|{v}|rent high|{k}", "osrmm", k, cs, {}, {"rent": {"L": 150, "G": 190}}))
            J.append((f"sens|{v}|stop +5 min|{k}", "osrmm", k, cs, STOP5, {}))
            J.append((f"sens|{v}|min staff 2/hub|{k}", "osrmm", k, cs, {"min_staff_per_hub": 2.0}, {}))
            J.append((f"sens|{v}|noise: no departure <06:00 at Giesshuebel|{k}", "osrmm", k, cs, {}, {"noise_hubs": ["GIES"]}))
            J.append((f"sens|{v}|noise: no departure <06:00 at both|{k}", "osrmm", k, cs, {}, {"noise_hubs": ["ALL"]}))
        J.append((f"sens|{v}|north spur +5 km funicular|P3", "osrmm", "P3", cs, {}, {"north_extra_km": 5}))
    # 4. demand skew (north share of total volume)
    for V in (100, 300):
        for s in (0.35, 0.5):
            for k in ("P3", "SINGLE_GIESSHUEBEL"):
                J.append((f"skew|{V}|north {int(s*100)}%|{k}", "osrmm", k, {"skew": (V, s)}, {}, {}))
    return J


def _run_wrapper(job):
    try:
        return run(job)
    except Exception as e:  # keep the batch alive, report the failure
        return {"case": job[0], "error": repr(e), "chain_all_reps": [], "chain_chf_eup": None, "road_chf_eup": None,
                "max_MH_chf_eup": None, "bike_share_eup": None, "per_hub": [], "unserved": None}


def main(only=None):
    OUT.mkdir(exist_ok=True)
    J = jobs()
    if only:
        J = [j for j in J if j[0].startswith(only)]
    rows = []
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as ex:
        for row in ex.map(_run_wrapper, J):
            rows.append(row)
            print(row["case"], row["chain_all_reps"], row["chain_chf_eup"], row["road_chf_eup"], row["max_MH_chf_eup"], row["bike_share_eup"],
                  [(h["EUP"], h["workers"]) for h in row["per_hub"]], "unserved", row["unserved"], flush=True)
    fn = "runs.json" if not only else f"runs_{only.strip('|')}.json"
    (OUT / fn).write_text(json.dumps(rows, indent=1, default=str))
    cols = ["case", "EUP_d", "hub_chf_eup", "last_mile_chf_eup", "chain_chf_eup", "road_chf_eup", "max_MH_chf_eup", "LT_chain_h",
            "LT_chain_max_h", "LT_road_h", "bike_share_eup", "km_day", "km_per_eup", "co2_lm_kg_eup", "co2_road_kg_eup", "vehicles",
            "hub_workers", "drivers_riders", "unserved"]
    with open(OUT / fn.replace(".json", ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
