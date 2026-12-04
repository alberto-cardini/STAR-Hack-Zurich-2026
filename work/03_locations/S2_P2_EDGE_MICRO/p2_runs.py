"""Location test S2 / P2_EDGE_MICRO (Altstetten main hub + HB/Sihlpost micro-hub), variants a1 (funicular-fed) and a2
(e-truck swap-box shuttle). Imports the S2 model unchanged and only monkey-patches, inside this process:

  1. distance matrices (_matrices) and customer->hub assignment use REAL road km from the OSRM table service
     [OSRM] (car profile for van/truck, FOSSGIS 'routed-bike' profile for cargo bikes) for every point pair present in
     osrm/table_*.json (4 hub points + 48 base customers). Pairs with a synthetic (scaled) customer fall back to
     straight line x the MEASURED distance-weighted detour factor (car 1.392, bike 1.347) instead of S2's 1.3 / 1.2.
     Travel TIMES still use the S2 urban speeds (van 20, truck 18, bike 14 km/h) [ASSUMPTION]: OSRM free-flow
     speeds (~31 km/h car) ignore loading-zone search, traffic lights and 30-zones.
  2. per-hub staffing minimum for the satellite (hub key "min_staff"), needed for the 'smallest satellite' test.
  3. the shuttle (a2) road distance = OSRM car km between the two hubs (5.12 km for the S2 coordinates).

python p2_runs.py  -> results/p2_rows.json, results/p2_full_base.json, prints tables
"""
from __future__ import annotations

import copy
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
TL = 2.0                         # OR-Tools seconds per sub-problem (S2 analysis used 1.0; 2.0 here to cut solver noise)
CAR_F, BIKE_F = 1.392, 1.347     # [OSRM] distance-weighted detour factors (osrm/osrm_stats.json)

# ---------------------------------------------------------------- OSRM lookup
_T = {}
for prof in ("car", "bike"):
    f = HERE / "osrm" / f"table_{prof}.json"
    if f.exists():
        d = json.loads(f.read_text())
        _T[prof] = ({(round(a, 5), round(b, 5)): i for i, (a, b) in enumerate(d["_coords"])}, d["distances"])


def road_km(prof, a, b, fallback=True):
    """Road km between (lat,lon) a and b: OSRM if both points are in the table, else straight line x measured factor."""
    if prof in _T:
        idx, D = _T[prof]
        i, j = idx.get((round(a[0], 5), round(a[1], 5))), idx.get((round(b[0], 5), round(b[1], 5)))
        if i is not None and j is not None:
            return D[i][j] / 1000.0
    if not fallback:
        return None
    return m.hav(*a, *b) * (CAR_F if prof == "car" else BIKE_F)


def _matrices_osrm(hub, nodes, p, speed_factor):
    pts = [(hub["lat"], hub["lon"])] + [(c["lat"], c["lon"]) for c in nodes]
    n = len(pts)
    out = {}
    km_car = [[0.0 if i == j else road_km("car", pts[i], pts[j]) for j in range(n)] for i in range(n)]
    km_bike = [[0.0 if i == j else road_km("bike", pts[i], pts[j]) for j in range(n)] for i in range(n)]
    for vk in m.VEH:
        km = km_bike if vk == "bike" else km_car
        sp = p["speed_kmh"][vk] * speed_factor
        svc = [p["vehicle_load_min"]] + [p["stop_fixed_min"][vk] + p["unload_min_per_t"] * c["eup_per_day"] * p["eup_weight_kg"] / 1000
                                        for c in nodes]
        tt = [[int(round(svc[i] + km[i][j] / sp * 60)) if i != j else 0 for j in range(n)] for i in range(n)]
        out[vk] = {"km": km, "t": tt, "svc": svc}
    return out


def _assign_osrm(hubs, customers, p):
    assign = {}
    for c in customers:
        d = [road_km("car", (h["lat"], h["lon"]), (c["lat"], c["lon"])) for h in hubs]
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


_orig_hub_day = m.hub_day


def _hub_day_min_staff(hub, *a, **k):
    p = a[5] if len(a) > 5 else k["p"]
    if hub.get("min_staff") is not None:
        old = p["min_staff_per_hub"]
        p["min_staff_per_hub"] = hub["min_staff"]
        try:
            return _orig_hub_day(hub, *a, **k)
        finally:
            p["min_staff_per_hub"] = old
    return _orig_hub_day(hub, *a, **k)


m.hub_day = _hub_day_min_staff


_ORIG = (m._matrices, m.assign_customers)


def use_osrm(on=True):
    """Switch distances (pool workers are reused, so always set both ways)."""
    m._matrices, m.assign_customers = (_matrices_osrm, _assign_osrm) if on else _ORIG


# ---------------------------------------------------------------- configurations
def load():
    cust, cand = m.load_inputs()
    pair = next(p for p in cand["pairs"] if p["id"] == "P2_EDGE_MICRO")
    return cust, cand, pair


def hubs_for(variant, hub_mod=None, main_mod=None):
    cust, cand, pair = load()
    if variant.startswith("SINGLE_"):
        h = [dict(cand["single_hub_references"][int(variant.split("_")[1])])]
        if main_mod:
            h[0].update(main_mod)
        return h
    hubs = [dict(h) for h in pair["hubs"]]
    hubs[1]["feed"] = "funicular" if variant == "a1" else "shuttle"
    if hub_mod:
        hubs[1].update(hub_mod)
    if main_mod:
        hubs[0].update(main_mod)
    return hubs


def run(job):
    label, variant, scale, ov, osrm, hub_mod, main_mod, shippers = job
    use_osrm(osrm)
    cust, cand, pair = load()
    cust = m.prepare_customers(cust, shippers)
    if scale:
        cust = m.scale_customers(cust, scale)
    hubs = hubs_for(variant, hub_mod, main_mod)
    o = {"time_limit_s": TL, **ov}   # ov may override the time limit
    if osrm and len(hubs) == 2:
        # shuttle distance = OSRM road km between the hubs (model computes hav x detour_factor)
        o.setdefault("detour_factor", road_km("car", (hubs[0]["lat"], hubs[0]["lon"]), (hubs[1]["lat"], hubs[1]["lon"]))
                     / m.hav(hubs[0]["lat"], hubs[0]["lon"], hubs[1]["lat"], hubs[1]["lon"]))
    r = m.evaluate_location(hubs, cust, **o)
    row = m.summary_row(label, r)
    sat = next((h for h in r["hubs"] if h["role"] == "satellite"), None)
    bike_eup = sum(h["fleet"].get("bike", {}).get("eup", 0) for h in r["hubs"])
    row.update({
        "variant": variant, "scale": scale, "osrm": osrm, "overrides": ov, "hub_mod": hub_mod, "main_mod": main_mod,
        "bike_share_eup": round(bike_eup / r["volume_eup_day"], 3),
        "km_day": r["km"]["last_mile_day"], "shuttle_km_day": r["km"]["shuttle_day"],
        "co2_lm_kg_day": round(r["co2"]["last_mile_kg_per_eup"] * r["volume_eup_day"], 2),
        "staff": r["staff"], "solver": r["solver"], "lead_max_h": r["lead_time"]["chain_max_h"],
        "cost_per_eup": r["cost_per_eup"], "steps_extra": r["handling_steps"]["eup_weighted_extra_steps_vs_road"],
        "satellite": None if not sat else {
            "eup": sat["volume_eup"], "n_customers": sat["n_customers"], "workers": sat["hub"]["workers"],
            "area_m2": sat["hub"].get("area_m2"), "fleet": {k: v["vehicles"] for k, v in sat["fleet"].items()},
            "bike_eup": sat["fleet"].get("bike", {}).get("eup", 0), "hub_cost_day": sat["hub"]["cost_day_total"],
            "lead_avg_h": sat["lead_time_avg_h"], "funicular_km": sat["funicular_km"], "km": round(sum(t["km"] for t in sat["trips"]), 1),
            "volume_by_wave": sat["volume_by_wave"]},
        "main": {"eup": r["hubs"][0]["volume_eup"], "workers": r["hubs"][0]["hub"]["workers"],
                 "fleet": {k: v["vehicles"] for k, v in r["hubs"][0]["fleet"].items()},
                 "km": round(sum(t["km"] for t in r["hubs"][0]["trips"]), 1)},
        "shuttle": r["shuttle"],
    })
    return row, (r if label.startswith("base") else None)


def jobs():
    J = []
    SH = ["cafe_chain", "fv_wholesaler", "gastro_supplier"]
    # 1. base: S2 straight-line reproduction vs OSRM
    for v in ("a1", "a2", "SINGLE_1", "SINGLE_0"):
        J.append((f"base|S2_factor1.3|{v}", v, None, {}, False, None, None, None))
        J.append((f"base|OSRM|{v}", v, None, {}, True, None, None, None))
    # 1b. solver-noise check: base OSRM repeated with 1 s and 4 s time limits
    for tl in (1.0, 4.0):
        for v in ("a1", "a2", "SINGLE_1"):
            J.append((f"noise|TL{tl}|{v}", v, None, {"time_limit_s": tl}, True, None, None, None))
    # 2. volumes (OSRM + measured fallback factor for synthetic clones); 20 EUP = café chain only (as S2)
    for vol in (20, 100, 300, 1000):
        for v in ("a1", "a2", "SINGLE_1", "SINGLE_0"):
            if vol == 20:
                J.append((f"volume|20|{v}", v, None, {}, True, None, None, ["cafe_chain"]))
            else:
                J.append((f"volume|{vol}|{v}", v, vol, {}, True, None, None, None))
    # 3. site-specific sensitivities at base volume (OSRM)
    for v in ("a1", "a2"):
        for rent in (150, 190, 260):
            J.append((f"sens|micro rent {rent}|{v}", v, None, {}, True, {"rent_chf_m2": rent}, None, None))
        for rad in (1.5, 3.5):
            J.append((f"sens|satellite radius {rad} km|{v}", v, None, {}, True, {"satellite_radius_km": rad}, None, None))
        J.append((f"sens|stop time +5 min|{v}", v, None, {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}, True, None, None, None))
        J.append((f"sens|Altstetten moved to OSM industrial land (47.3950,8.4840)|{v}", v, None, {}, True, None,
                  {"lat": 47.3950, "lon": 8.4840}, None))
    J.append(("sens|Altstetten moved to OSM industrial land (47.3950,8.4840)|SINGLE_0", "SINGLE_0", None, {}, True, None,
              {"lat": 47.3950, "lon": 8.4840}, None))
    # smallest viable satellite (a1): staff minimum and lease minimum
    for ms, lease, fx, tag in ((0.5, 100, 60, "0.5 FTE-shift, 100 m2 lease"), (0.5, 50, 30, "0.5 shift, 50 m2 (car-park bay/arch)"),
                               (1.0, 50, 30, "1 worker, 50 m2"), (2.0, 100, 60, "2 workers (no lone work)"),
                               (1.0, 200, 60, "1 worker, 200 m2 lease")):
        J.append((f"sens|satellite {tag}|a1", "a1", None, {"satellite_fixed_m2": fx}, True, {"min_staff": ms, "min_lease_m2": lease}, None, None))
    # funicular: longer tunnel to the terminal (rail-corridor curvature) -> lead time only (cost sits in main haul)
    for tf in (1.5, 2.0):
        J.append((f"sens|tunnel factor {tf}|a1", "a1", None, {"tunnel_factor": tf}, True, None, None, None))
    # speeds: OSRM durations would imply faster vans; congestion case slower
    J.append(("sens|urban speeds x0.8|a1", "a1", None, {"speed_kmh": {"bike": 11.2, "van": 16.0, "truck": 14.4}}, True, None, None, None))
    J.append(("sens|urban speeds x0.8|SINGLE_1", "SINGLE_1", None, {"speed_kmh": {"bike": 11.2, "van": 16.0, "truck": 14.4}}, True, None, None, None))
    J.append(("sens|stop time +5 min|SINGLE_1", "SINGLE_1", None, {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}, True, None, None, None))
    # volume-level sensitivities for the 300 EUP crossover with micro rent / radius
    for v in ("a1",):
        J.append((f"vsens|300|micro rent 260|{v}", v, 300, {}, True, {"rent_chf_m2": 260}, None, None))
        J.append((f"vsens|300|satellite radius 3.5 km|{v}", v, 300, {}, True, {"satellite_radius_km": 3.5}, None, None))
        J.append((f"vsens|300|satellite radius 1.5 km|{v}", v, 300, {}, True, {"satellite_radius_km": 1.5}, None, None))
    # extra: threshold fragility (60-min dispatch slots) and the OSM-corrected Altstetten site at volume
    C = {"lat": 47.3950, "lon": 8.4840}
    for v in ("a1", "a2", "SINGLE_0"):
        J.append((f"extra|300|Altstetten moved to OSM industrial land|{v}", v, 300, {}, True, None, C, None))
    for v, mm in (("a1", None), ("a1", C), ("SINGLE_1", None)):
        tag = " (moved Altstetten)" if mm else ""
        J.append((f"extra|van/bike slots 75 min{tag}|{v}", v, None, {"slot_min": {"bike": 75, "van": 75}}, True, None, mm, None))
    for v in ("a1", "SINGLE_1"):
        J.append((f"extra|min paid 6.67 h (no vehicle reuse)|{v}", v, None, {"min_paid_h": 6.67}, True, None, None, None))
        J.append((f"extra|min staff 2 per hub|{v}", v, None, {"min_staff_per_hub": 2.0}, True, None, None, None))
    return J


def main():
    OUT.mkdir(exist_ok=True)
    J = jobs()
    only = sys.argv[1] if len(sys.argv) > 1 else None
    if only:
        J = [j for j in J if j[0].startswith(only)]
    rows, full = [], {}
    with ProcessPoolExecutor(max_workers=min(9, os.cpu_count() or 4)) as ex:
        for row, r in ex.map(run, J):
            rows.append(row)
            if r is not None:
                full[row["case"]] = r
            print(f"{row['case']:<75} chain {row['chain_excl_MH']:7.2f} road {row['road']:7.2f} maxMH {row['max_MH']:7.2f} "
                  f"bike {row['bike_share_eup']:.2f} veh {row['vehicles']} sat {row['satellite'] and row['satellite']['eup']}", flush=True)
    suffix = f"_{only.strip('|').replace('|', '_')}" if only else ""
    (OUT / f"p2_rows{suffix}.json").write_text(json.dumps(rows, indent=1, default=str))
    if full:
        (OUT / f"p2_full_base{suffix}.json").write_text(json.dumps(full, indent=1, default=str))


if __name__ == "__main__":
    main()
