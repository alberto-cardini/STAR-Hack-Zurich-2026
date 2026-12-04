"""Shared helpers for the P1_WEST_NORTH location test. Imports the S2 model read-only.

Real road distances: s2_model has no distance-matrix argument, so `use_osrm(...)` replaces s2_model.hav at runtime
(the S2 files are NOT modified). For any two points in the OSRM table it returns osrm_km / detour_factor, so that the
model's own `hav x detour_factor` gives exactly the OSRM road km [OSRM]. Bikes get osrm_km x 1.2/1.3 (model's
bike/van detour ratio kept: bikes may use contraflow lanes and short cuts) [ASSUMPTION].
Synthetic clones (volume scaling) are mapped to their parent address and use the parent's directed OSRM/straight-line
ratio to the other point; clone<->parent and points outside the table use the measured global factor [CALC].
Funicular km are set explicitly from the original straight-line formula (tunnel, not road).
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
sys.path.insert(0, str(S2))
import s2_model as m  # noqa: E402

ORIG_HAV = m.hav
ORIG_SLOTS = m._slots
ORIG_WINDOWS = copy.deepcopy(m.WINDOWS)

PTS = json.loads((HERE / "raw" / "osrm_points.json").read_text())
TAB = json.loads((HERE / "raw" / "osrm_table52.json").read_text())
DKM = [[x / 1000.0 if x is not None else None for x in row] for row in TAB["distances"]]
DUR = [[x / 60.0 if x is not None else None for x in row] for row in TAB["durations"]]
KEY = {(round(p["lat"], 6), round(p["lon"], 6)): i for i, p in enumerate(PTS)}
IDX = {p["id"]: i for i, p in enumerate(PTS)}

SITES = {
    "ALT": {"name": "Zurich-Altstetten (candidate coord, Badenerstrasse)", "lat": 47.3893, "lon": 8.4830},
    "LEU": {"name": "Zurich-Leutschenbach/Hagenholz", "lat": 47.4150, "lon": 8.5580},
    "ALT_N": {"name": "Zurich-Altstetten Vulkanstrasse N (industrial, relocated)", "lat": 47.3960, "lon": 8.4737},
    "GIE": {"name": "Single hub Giesshuebel/Binz (S1 reference)", "lat": 47.3610, "lon": 8.5220},
}


def detour_stats(pairs):
    r = [DKM[i][j] / ORIG_HAV(PTS[i]["lat"], PTS[i]["lon"], PTS[j]["lat"], PTS[j]["lon"]) for i, j in pairs
         if i != j and ORIG_HAV(PTS[i]["lat"], PTS[i]["lon"], PTS[j]["lat"], PTS[j]["lon"]) > 0.2]
    sk = sum(DKM[i][j] for i, j in pairs if i != j)
    sh = sum(ORIG_HAV(PTS[i]["lat"], PTS[i]["lon"], PTS[j]["lat"], PTS[j]["lon"]) for i, j in pairs if i != j)
    r.sort()
    return {"n": len(r), "median": round(r[len(r) // 2], 3), "mean": round(sum(r) / len(r), 3),
            "km_weighted": round(sk / sh, 3), "p10": round(r[len(r) // 10], 3), "p90": round(r[9 * len(r) // 10], 3)}


CUST_IDX = [i for i, p in enumerate(PTS) if not p["id"].startswith(("HUB_", "ALT_", "REF_"))]
GLOBAL_F = detour_stats([(i, j) for i in CUST_IDX for j in CUST_IDX] + [(h, j) for h in range(4) for j in CUST_IDX])["km_weighted"]

_PARENT = {}   # coord key -> table index (clones -> parent)


def register_customers(customers):
    """Map every (possibly synthetic) customer coordinate to its table point (clone -> parent by name)."""
    _PARENT.clear()
    for c in customers:
        base = c["name"].split(" #syn")[0]
        if base in IDX:
            _PARENT[(round(c["lat"], 6), round(c["lon"], 6))] = IDX[base]


def _lookup(lat, lon):
    k = (round(lat, 6), round(lon, 6))
    return KEY.get(k, _PARENT.get(k))


def osrm_hav(a, b, c, d, _p=None):
    det = _p if _p else m.DEFAULTS["detour_factor"]
    i, j = _lookup(a, b), _lookup(c, d)
    st = ORIG_HAV(a, b, c, d)
    if i is None or j is None or i == j:
        return st * GLOBAL_F / det
    hij = ORIG_HAV(PTS[i]["lat"], PTS[i]["lon"], PTS[j]["lat"], PTS[j]["lon"])
    exact = (round(a, 6), round(b, 6)) in KEY and (round(c, 6), round(d, 6)) in KEY
    if exact or hij < 0.3:
        return DKM[i][j] / det if exact else st * GLOBAL_F / det
    return st * (DKM[i][j] / hij) / det


def use_osrm(on=True):
    m.hav = osrm_hav if on else ORIG_HAV


def funicular_km(lat, lon, portal=m.PORTAL):
    return m.DEFAULTS["funicular_base_km"] + m.DEFAULTS["tunnel_factor"] * ORIG_HAV(*portal, lat, lon)


def hub(site, rent, role="peer", portal=m.PORTAL, min_lease=300, **kw):
    s = SITES[site]
    h = {"name": s["name"], "lat": s["lat"], "lon": s["lon"], "location_type": "city_edge", "rent_chf_m2": rent,
         "min_lease_m2": min_lease, "role": role, "feed": "funicular", "allowed_vehicles": ["bike", "van", "truck"],
         "funicular_km": funicular_km(s["lat"], s["lon"], portal)}
    h.update(kw)
    return h


def configs():
    """[ASSUMPTION] rents from candidates.json (Altstetten 140, Leutschenbach 130, Giesshuebel 165 CHF/m2/yr)."""
    alt_n = (SITES["ALT_N"]["lat"], SITES["ALT_N"]["lon"])
    return {
        "P1": [hub("ALT", 140), hub("LEU", 130)],
        "P1_reloc": [hub("ALT_N", 140, portal=alt_n), hub("LEU", 130, portal=alt_n)],
        "SINGLE_ALT": [hub("ALT", 140, role="single")],
        "SINGLE_GIE": [hub("GIE", 165, role="single")],
    }


def summarize(label, r):
    """Flat row + per-hub detail [CALC from s2_model output]."""
    c = r["cost_per_eup"]
    hubc = c["hub_handling"] + c["hub_staff"] + c["hub_space"] + c["hub_infra_site_fixed"] + c["hub_chilled_handling"]
    eup_by_v, k78 = {}, {"bike": 0.0, "van": 0.0, "truck": 0.0}
    kreis = r.get("_kreis", {})
    for h in r["hubs"]:
        for vk, f in h["fleet"].items():
            eup_by_v[vk] = eup_by_v.get(vk, 0.0) + f["eup"]
    for h in r["hubs"]:
        for t in h["trips"]:
            for s in t["stops"]:
                if kreis.get(s) in (7, 8):
                    k78[t["vehicle"]] += 1
    tot = sum(eup_by_v.values()) or 1
    n78 = sum(k78.values())
    return {
        "case": label, "eup_day": r["volume_eup_day"], "n_customers": r["n_customers"],
        "hub_chf_eup": round(hubc, 2), "last_mile_chf_eup": c["last_mile_vehicles"], "chain_chf_eup": c["total_excl_main_haul"],
        "road_chf_eup": r["road_benchmark"]["chf_per_eup"], "max_main_haul_chf_eup": r["max_main_haul_per_eup"],
        "lead_chain_avg_h": r["lead_time"]["chain_avg_h"], "lead_chain_max_h": r["lead_time"]["chain_max_h"],
        "lead_road_avg_h": r["lead_time"]["road_avg_h"],
        "bike_share_eup": round(eup_by_v.get("bike", 0) / tot, 3), "van_share_eup": round(eup_by_v.get("van", 0) / tot, 3),
        "truck_share_eup": round(eup_by_v.get("truck", 0) / tot, 3),
        "k78_drops": n78, "k78_van_share_drops": round(k78["van"] / n78, 2) if n78 else None,
        "k78_bike_share_drops": round(k78["bike"] / n78, 2) if n78 else None,
        "km_day": r["km"]["last_mile_day"], "km_per_eup": r["km"]["per_eup"],
        "co2_lm_kg_eup": r["co2"]["last_mile_kg_per_eup"], "co2_road_kg_eup": r["co2"]["road_kg_per_eup"],
        "vehicles": r["vehicles"], "hub_workers": r["staff"]["hub_workers"], "hub_paid_h": r["staff"]["hub_paid_h"],
        "drivers_riders": r["staff"]["drivers_riders"], "driver_paid_h": r["staff"]["driver_rider_paid_h"],
        "split": {h["name"].split(" (")[0]: {"eup": h["volume_eup"], "n": h["n_customers"], "fun_km": h["funicular_km"],
                                          "workers": h["hub"]["workers"]} for h in r["hubs"]},
        "unserved": len(r["unserved"]), "solver": r["solver"],
    }
