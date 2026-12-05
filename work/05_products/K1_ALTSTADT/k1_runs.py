"""
Product test in one neighbourhood: Zurich Kreis 1 (Altstadt), pharmacies + post + bakery chain.

Runs the team's own models UNCHANGED (imported read-only):
  - S1 "one hub"  : work/02_scenarios/S1/s1_model.py  (OR-Tools multi-trip VRPTW)
  - S0 "no hub"   : work/02_scenarios/S0/s0_model.py  (portal + direct cross-dock)
Road benchmark:
  - "ref"  = each shipper sends its own 18 t diesel from the consolidation hub 50 km out (CST reference)
  - "best" = per shipper, the cheapest of van diesel / van electric / 18 t diesel / 18 t electric
             (S1: computed here with s1_model.road_benchmark per shipper; S0: the model's own best-road)
Distances: straight line x detour factor 1.5 for every leg of both chains and of the road truck's city
hops (S0 model default 1.3 is overridden to 1.5 so all three use the same basis). No OSRM in this run.

ROAD BASIS (important): s1_model.road_benchmark assumes 2.5 km between stops (road_model default). In a compact
neighbourhood like Kreis 1 the real hop is ~0.3-0.5 km, so that default makes road far too expensive. The common
road benchmark used here is s0_model.road_baseline: real nearest-neighbour hops between the shipper's own
stops x 1.5, same 50 km line haul, same CST rates and surcharges. The S1 model's own road number is kept
in the output as "road_s1_default" for transparency only.

python k1_runs.py  -> results/runs.json, results/summary.md
"""
import copy
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0, str(WORK / "02_scenarios" / "S1"))
sys.path.insert(0, str(WORK / "02_scenarios" / "S0"))
sys.path.insert(0, str(WORK / "01_data"))

CUST = json.load(open(HERE / "customers_kreis1.json"))["customers"]

# hub / portal sites (coordinates from the team's candidate and validation files)
SITES_S1 = {
    "B_sihlpost_hb": (47.3771, 8.5351, "inner_city", 225),   # S1 candidate B (no 18 t at the hub)
    "A2_pfingstweid": (47.3893, 8.5060, "city_edge", 140),   # S1 location test, recommended
    "BINZ_c": (47.3620, 8.5132, "city_edge", 150),           # S0 validation, corrected Binz point
}
SITES_S0 = {
    "HB_c": (47.3805, 8.5325, "inner_city", 230),            # S0 validation, corrected HB point
    "BINZ_c": (47.3620, 8.5132, "industrial", 150),
}
CASES = {
    "1_PHARMA": ["PHARMA"],
    "2_PHARMA+POST": ["PHARMA", "POST"],
    "3_PHARMA+POST+CAFE": ["PHARMA", "POST", "CAFE"],
    "0_CAFE_only": ["CAFE"],
}
ROAD_VEH = ["van_diesel", "van_electric", "truck18_diesel", "truck18_electric"]


def subset(shippers, cust=None):
    return [c for c in (cust or CUST) if c["shipper"] in shippers]


def pharma_variant(cust, eup=None, window=None):
    out = copy.deepcopy(cust)
    for c in out:
        if c["shipper"] == "PHARMA":
            if eup is not None:
                c["eup_per_day"] = eup * (2 if c["eup_per_day"] >= 1.0 else 1)
            if window is not None:
                c["window"] = window
    return out


def best_road_s1(m, customers, p_over):
    """Per shipper: cheapest road vehicle; EUP-weighted average."""
    p = {**copy.deepcopy(m.P), **p_over}
    by = {}
    for c in customers:
        by.setdefault(c["shipper"], []).append(c)
    tot, eup, detail = 0.0, 0.0, {}
    for sh, cs in by.items():
        best = None
        for v in ROAD_VEH:
            try:
                r = m.road_benchmark(cs, {**p, "road_vehicle": v})
            except Exception as e:  # vehicle infeasible (payload etc.)
                continue
            if best is None or r["chf_per_eup"] < best[1]:
                best = (v, r["chf_per_eup"])
        e = sum(c["eup_per_day"] for c in cs)
        detail[sh] = dict(vehicle=best[0], chf_per_eup=round(best[1], 2))
        tot += best[1] * e; eup += e
    return tot / eup, detail


DETOUR = 1.5


def common_road(cust, over=None):
    """Same road benchmark for S0 and S1: s0_model.road_baseline with real hops x DETOUR."""
    import s0_model as m0
    over = over or {}
    kw = dict(detour_factor=DETOUR)
    if over.get("main_haul_km"):
        kw["road_distance_km"] = over["main_haul_km"]
    if over.get("road_night_ban_exempt"):
        kw["road_night_ban_exempt"] = True
    if over.get("offhours_mode") == "legal":
        kw["night_mode"] = "cost"
    c0 = [dict(c, kg_per_eup=c["eup_weight_kg"]) for c in cust]
    r = m0.road_baseline(c0, **kw)
    return r


def run_s1(task):
    import s1_model as m
    key, site, case, cust, over = task
    over = dict(over); over.setdefault("detour_factor", DETOUR)
    lat, lon, typ, rent = SITES_S1[site]
    t0 = time.time()
    r = m.evaluate_location(lat, lon, typ, rent, cust, **over)
    road = common_road(cust, over)
    ref, best = road["ref"]["cost_per_eup"], road["best"]["cost_per_eup"]
    chain = r["cost_per_eup"]["total_excl_main_haul"]
    return dict(key=key, design="S1", site=site, case=case, overrides=over,
                eup=r["volume_eup_day"], stops=r["n_stops"], eup_per_stop=r["avg_eup_per_stop"],
                hub=r["cost_per_eup"]["hub_subtotal"], last_mile=r["cost_per_eup"]["lastmile_subtotal"],
                chain=chain, road_ref=round(ref, 2), road_best=round(best, 2),
                mh_ref=round(ref - chain, 2), mh_best=round(best - chain, 2),
                road_s1_default=r["road_chf_per_eup"],
                road_ref_groups=[{k: g[k] for k in ("shipper", "window", "vehicle", "tours", "inter_stop_km", "cost_per_eup", "lead_time_avg_h")} for g in road["ref"]["groups"]],
                road_best_groups=[{k: g[k] for k in ("shipper", "window", "vehicle", "tours", "inter_stop_km", "cost_per_eup", "lead_time_avg_h")} for g in road["best"]["groups"]],
                lt_road_common=round(road["ref"]["lead_time_avg_h"], 2), road_trucks_ref=road["ref"]["tours"],
                lt_chain=r["lead_time_h"]["hub_chain_jit_avg"], lt_chain_max=r["lead_time_h"]["hub_chain_jit_max"],
                lt_road=r["lead_time_h"]["road_avg"], cutoff=r["lead_time_h"]["latest_cutoff_consolidation_hub_first_wave"],
                vehicles=r["vehicles"], trips=r["trips"], driver_h=r["driver_hours"], staff=r["staff"],
                km=r["km"]["total"], co2_lm=r["co2"]["lastmile_kg_per_eup"], co2_road=r["co2"]["road_kg_per_eup"],
                cost_detail=r["cost_per_eup"], trip_list=r["trip_list"], solver=r["solver"], flags=r["flags"],
                secs=round(time.time() - t0, 1))


def run_s0(task):
    import s0_model as m
    key, site, case, cust, over = task
    over = dict(over); over.setdefault("detour_factor", DETOUR)
    lat, lon, typ, rent = SITES_S0[site]
    c0 = [dict(c, kg_per_eup=c["eup_weight_kg"]) for c in cust]
    t0 = time.time()
    r = m.evaluate_location(lat, lon, typ, rent, c0, **over)
    return dict(key=key, design="S0", site=site, case=case, overrides=over,
                eup=sum(c["eup_per_day"] for c in cust), chain=r["s0_total_excl_main_haul"],
                road_ref=r["road_ref_per_eup"], road_best=r["road_best_per_eup"],
                mh_ref=r["max_main_haul_per_eup"], mh_best=r["max_main_haul_vs_best_road"],
                road_best_groups=r["road_best_groups"], lt_chain=r["lead_time"]["s0_avg_h"],
                lt_road=r["lead_time"]["road_avg_h"], vehicles=r["vehicles"], staff=r["staff"],
                co2=r["co2_kg_per_eup"], fleet_plan=r["fleet_plan"], late_eup=r["late_eup_in_plan"],
                secs=round(time.time() - t0, 1))


def tasks():
    t1, t0 = [], []
    for site in SITES_S1:
        for case, sh in CASES.items():
            t1.append((f"S1|{site}|{case}|base", site, case, subset(sh), {}))
    for site in SITES_S0:
        for case, sh in CASES.items():
            t0.append((f"S0|{site}|{case}|base", site, case, subset(sh), {}))
    # sensitivities on the bundled case at the inner-city hub (and pharma alone where it matters)
    S, C3 = "B_sihlpost_hb", "3_PHARMA+POST+CAFE"
    full = subset(CASES[C3])
    sens = {
        "chilled passive covers": (full, dict(chilled_mode="passive")),
        "staff 94 CHF/h (market)": (full, dict(staff_rate_chf_h=94.0)),
        "off-hours legal 10% (both sides)": (full, dict(offhours_mode="legal")),
        "handling level high": (full, dict(level="high")),
        "detour 1.7": (full, dict(detour_factor=1.7)),
        "main haul 30 km": (full, dict(main_haul_km=30.0)),
        "pharma 1 EUP per pharmacy (x2)": (pharma_variant(full, eup=1.0), {}),
        "pharma 0.25 EUP per pharmacy (/2)": (pharma_variant(full, eup=0.25), {}),
        "pharma daytime wave 11:00-14:00": (pharma_variant(full, window="11:00-14:00"), {}),
        "vehicles charged full day": (full, dict(vehicle_fixed_basis="full_day")),
        "road trucks exempt from night ban": (full, dict(road_night_ban_exempt=True)),
    }
    for name, (cust, over) in sens.items():
        t1.append((f"S1|{S}|{C3}|SENS {name}", S, C3, cust, over))
    ph = subset(["PHARMA"])
    t1.append((f"S1|{S}|1_PHARMA|SENS pharma 1 EUP per pharmacy (x2)", S, "1_PHARMA", pharma_variant(ph, eup=1.0), {}))
    t1.append((f"S1|{S}|1_PHARMA|SENS pharma daytime wave 11:00-14:00", S, "1_PHARMA", pharma_variant(ph, window="11:00-14:00"), {}))
    t1.append((f"S1|{S}|1_PHARMA|SENS chilled passive covers", S, "1_PHARMA", ph, dict(chilled_mode="passive")))
    t1.append((f"S1|{S}|1_PHARMA|SENS road trucks exempt from night ban", S, "1_PHARMA", ph, dict(road_night_ban_exempt=True)))
    # S0 roll-container (1 step, needs mentor confirmation) on the bundled case
    t0.append((f"S0|HB_c|{C3}|SENS roll containers 1 step", "HB_c", C3, full, dict(handling_mode="roll")))
    t0.append((f"S0|HB_c|1_PHARMA|SENS roll containers 1 step", "HB_c", "1_PHARMA", ph, dict(handling_mode="roll")))
    return t1, t0


if __name__ == "__main__":
    out_dir = HERE / "results"; out_dir.mkdir(exist_ok=True)
    t1, t0 = tasks()
    res = []
    with ProcessPoolExecutor(4) as ex:
        futs = [ex.submit(run_s1, t) for t in t1] + [ex.submit(run_s0, t) for t in t0]
        for f in futs:
            try:
                r = f.result(); res.append(r)
                print(f"{r['key']:<70} chain {r['chain']:7.2f}  ref {r['road_ref']:7.2f}  best {r['road_best']:7.2f}"
                      f"  MH {r['mh_ref']:7.2f}/{r['mh_best']:7.2f}  ({r['secs']} s)", flush=True)
            except Exception as e:
                print("FAILED", e, flush=True)
    json.dump(res, open(out_dir / "runs.json", "w"), indent=1, default=str)
