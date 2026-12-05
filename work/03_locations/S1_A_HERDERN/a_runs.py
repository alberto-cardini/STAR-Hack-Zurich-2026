"""S1 location test A_herdern. Imports s1_model unchanged; OSRM road distances are injected at runtime by
replacing s1_model._matrices in the worker process (files untouched). Run: python a_runs.py  -> results/*.json"""
import json, math, random, sys, time, copy
from pathlib import Path
from multiprocessing import Pool
HERE = Path(__file__).resolve().parent
S1 = HERE.parents[1] / "02_scenarios" / "S1"
sys.path.insert(0, str(S1))
import s1_model as m
import hub_model as hm

HUBS = {"A_orig": (47.3839, 8.5070), "A1_schlachthof": (47.3850, 8.5055), "A2_pfingstweid": (47.3893, 8.5060)}
OS = json.load(open(HERE / "osrm" / "table.json"))
IDX = {(round(p["lat"], 5), round(p["lon"], 5)): i for i, p in enumerate(OS["points"])}
F_HUB, F_CC = 1.43, 1.46      # [OSRM] weighted detour hub<->customer (A variants, out/back avg) and customer<->customer; fallback for synthetic clones
_orig_matrices = m._matrices
_orig_fun = hm.funicular_transit
TRANSFER = {"min": None}

def osrm_matrices(hub, stops, types, p):
    if p["detour_factor"] != "osrm":
        return _orig_matrices(hub, stops, types, p)
    pts = [hub] + [(s["lat"], s["lon"]) for s in stops]
    ids = [IDX.get((round(a, 5), round(b, 5))) for a, b in pts]
    n = len(pts); km = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j: continue
            if ids[i] is not None and ids[j] is not None:
                km[i][j] = OS["distances"][ids[i]][ids[j]] / 1000
            else:
                km[i][j] = m.hav_km(pts[i], pts[j]) * (F_HUB if 0 in (i, j) else F_CC)
    tmin = {t: [[km[i][j] / m.FLEET[t]["speed_kmh"] * 60 * p["congestion_time_factor"] for j in range(n)] for i in range(n)] for t in types}
    svc = {t: [0.0] + [m.FLEET[t]["stop_fixed_min"] + m.rm.UNLOAD_ALLOWANCE_MIN_PER_T * s["kg"] / 1000 for s in stops] for t in types}
    return km, tmin, svc
m._matrices = osrm_matrices

def fun_patch(*a, **k):
    if TRANSFER["min"] is not None: k["transfer_min"] = TRANSFER["min"]
    return _orig_fun(*a, **k)
hm.funicular_transit = fun_patch

def customers(spec):
    cust = m.load_customers()
    if spec == "cafe20": return [c for c in cust if c["shipper"] == "CAFE"]
    if spec == "base55": return cust
    if spec.startswith("scale:"): return m.scale_customers(cust, float(spec[6:]))
    if spec == "k78heavy":   # [ASSUMPTION] +20 EUP of clones of Kreis 7/8 customers (Seefeld, Hottingen, Riesbach), jitter 0.3 km
        rnd = random.Random(11); out = [dict(c) for c in cust]; k78 = [c for c in cust if c.get("kreis") in (7, 8)]
        vol = sum(c["eup_per_day"] for c in out); k = 0
        while vol < 75 - 1e-9:
            c = dict(rnd.choice(k78)); k += 1
            c["lat"] += rnd.gauss(0, 0.3) / 111.0; c["lon"] += rnd.gauss(0, 0.3) / 75.0
            c["site_id"] = f"k78_{k}"; c["name"] = f"K78SYN{k}-" + c["name"]; out.append(c); vol += c["eup_per_day"]
        return out
    raise ValueError(spec)

def summ(r):
    c = r["cost_per_eup"]; tl = r["trip_list"]
    eup_by = {}
    for t in tl: eup_by[t["type"]] = eup_by.get(t["type"], 0) + t["eup"]
    tot = sum(eup_by.values())
    return dict(vol=r["volume_eup_day"], stops=r["n_stops"], hub_cost=c["hub_subtotal"], lastmile=c["lastmile_subtotal"],
                chain=c["total_excl_main_haul"], road=r["road_chf_per_eup"], max_mh=r["max_main_haul_chf_per_eup"],
                lt_avg=r["lead_time_h"]["hub_chain_jit_avg"], lt_max=r["lead_time_h"]["hub_chain_jit_max"],
                lt_road=r["lead_time_h"]["road_avg"], cutoff=r["lead_time_h"]["latest_cutoff_consolidation_hub_first_wave"],
                vehicles=r["vehicles"], trips=r["trips_by_type"], bike_eup_share=round(eup_by.get("cargobike", 0) / tot, 3),
                km=r["km"]["total"], co2_lm=r["co2"]["lastmile_kg_per_eup"], co2_road=r["co2"]["road_kg_per_eup"],
                drivers=r["staff"]["drivers"], driver_h=r["driver_hours"], hub_paid_h=r["staff"]["hub_paid_h"],
                hub_workers=r["staff"]["hub_workers"], docks=r["docks"], area=r["area_m2"], late_flags=len(r["flags"]),
                solver=r["solver"], cost=c)

def task(t):
    label, hub, spec, rent, ov, patch = t
    m._VRP_CACHE.clear(); fl = copy.deepcopy(m.FLEET)
    try:
        for typ in m.FLEET:
            if "earliest_dep_h" in patch: m.FLEET[typ]["earliest_dep_h"] = max(m.FLEET[typ]["earliest_dep_h"], patch["earliest_dep_h"])
            if "stop_plus_min" in patch: m.FLEET[typ]["stop_fixed_min"] += patch["stop_plus_min"]
        TRANSFER["min"] = patch.get("transfer_min")
        t0 = time.time()
        r = m.evaluate_location(*HUBS[hub], "city_edge", rent, customers(spec), **ov)
        out = dict(label=label, hub=hub, spec=spec, rent=rent, overrides=ov, patch=patch, secs=round(time.time() - t0), **summ(r))
        out["trip_list"] = r["trip_list"]; out["flags"] = r["flags"]
        # cost-only variants on the SAME tours (route cache hit): rent and portal transfer
        if patch.get("cost_variants"):
            out["variants"] = {}
            for vl, vrent, vov, vtr in (("rent120", 120, {}, None), ("rent160", 160, {}, None),
                                        ("portal_at_grade_2min", rent, {}, 2.0),
                                        ("portal_lift_10min_unload4", rent, {"unload_min": 4.0}, 10.0)):
                TRANSFER["min"] = vtr
                rv = m.evaluate_location(*HUBS[hub], "city_edge", vrent, customers(spec), **{**ov, **vov})
                s = summ(rv); out["variants"][vl] = {k: s[k] for k in ("hub_cost", "lastmile", "chain", "max_mh", "lt_avg", "lt_max", "cutoff")}
                out["variants"][vl]["funicular_to_vehicle_ready_min"] = rv["lead_time_h"]["funicular_to_vehicle_ready_min"]
        return out
    finally:
        m.FLEET.clear(); m.FLEET.update(fl); TRANSFER["min"] = None

def build():
    T = []
    O = lambda s, **k: {"detour_factor": "osrm", "solver_time_s": s, **k}
    for hub in ("A_orig", "A1_schlachthof"):
        for spec, reps in (("cafe20", (3, 5)), ("base55", (3, 4, 5)), ("scale:62.5", (3, 4, 5)), ("scale:100", (3, 4, 5)), ("scale:300", (5,))):
            for s in reps:
                T.append((f"{spec} osrm t{s}", hub, spec, 140, O(s), {"cost_variants": hub == "A1_schlachthof" and spec in ("base55", "scale:100") and s == 5}))
    for s in (4, 5): T.append((f"base55 osrm t{s}", "A2_pfingstweid", "base55", 140, O(s), {}))
    T.append(("scale:100 osrm t5", "A2_pfingstweid", "scale:100", 140, O(5), {}))
    for s in (4, 5): T.append((f"base55 detour1.5 t{s}", "A_orig", "base55", 140, {"solver_time_s": s}, {}))
    for s in (4, 5):
        T.append((f"SENS no outdoor loading before 06:00 t{s}", "A1_schlachthof", "base55", 140, O(s), {"earliest_dep_h": 6.0}))
        T.append((f"SENS +5 min per stop t{s}", "A1_schlachthof", "base55", 140, O(s), {"stop_plus_min": 5.0}))
        T.append((f"SENS Kreis7-8 heavy (+20 EUP) t{s}", "A1_schlachthof", "k78heavy", 140, O(s), {}))
        T.append((f"SENS control: all-area clones to 75 EUP t{s}", "A1_schlachthof", "scale:75", 140, O(s), {}))
    return T

if __name__ == "__main__":
    T = build(); print(len(T), "tasks", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    out = HERE / "results" / "runs.json"
    res = json.load(open(out)) if out.exists() else []   # resume: skip (hub, label) already done
    done = {(r["hub"], r["label"]) for r in res}
    T = [t for t in T if (t[1], t[0]) not in done]; print(len(T), "remaining", flush=True)
    with Pool(3) as pool:
        for r in pool.imap_unordered(task, sorted(T, key=lambda t: "300" not in t[2])):
            res.append(r); print(r["hub"], r["label"], r["chain"], r["max_mh"], r["lt_avg"], r["vehicles"], f"{r['secs']}s", flush=True)
            json.dump(res, open(out, "w"), indent=1)
