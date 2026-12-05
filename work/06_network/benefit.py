"""Public benefit in numbers, whole City of Zurich, base case (pharmacy fp = 2; road c where a platform path exists,
else a). One command:  python3 benefit.py  ->  results/benefit.json, results/benefit.png

Vehicle-km come from the engine, not typed by hand:
  - CST: benefit_engine_snapshot.pattern_runs is wrapped, so every last-mile run that system() keeps is recorded
    (vehicle class, run km, start time, EUP).  system() itself is the engine's.
  - Road: road_seg_traced() repeats the engine's road_seg loop step by step, only recording the chosen vehicle and
    km per sector; it is checked against the engine's own road_seg (road_day must match exactly), and the trunk
    trips of road (c) come from the engine's trunk_per_eup.
Emission factors: FINDINGS digest section W06_emissions only (tagged per value).
Tags: [CST] CST pack via engine params, [OURS] our assumption, [src mobitool v3.1] official factor, [CALC] computed.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import benefit_engine_snapshot as E  # noqa: E402  (frozen copy of citymodel.py; imports loops + modello1 the same way)

L, VEH, S = E.L, E.VEHICLES, E.S
DAYS = 300                                   # [OURS] operating days per year
FP = 2                                       # pharmacy passes, base case (headline.json)
HEAD = json.load(open(HERE / "results" / "headline.json"))
HUBS3 = json.load(open(HERE / "results" / "city_hubs.json"))["3"]

# ---- emission factors, kg CO2-eq per vehicle-km [FINDINGS W06_emissions] (zurich mix, swiss mix)
EF = {
    "diesel truck 18t": dict(zh=0.990, ch=0.990, src="[src mobitool v3.1]"),
    "diesel semi 40t": dict(zh=1.685, ch=1.685, src="[src mobitool v3.1]"),
    "diesel van 3.5t": dict(zh=0.380, ch=0.380, src="[CST pack van ICE, via W06]"),
    "e-truck 18t": dict(zh=0.221, ch=0.345, src="[src mobitool v3.1; Zurich mix rescaled OURS in W06]"),
    "e-van 3.5t": dict(zh=0.143, ch=0.181, src="[src mobitool v3.1; Zurich mix rescaled OURS in W06]"),
    "e-cargo bike": dict(zh=0.013, ch=0.013, src="[src mobitool v3.1]"),
}
FUN_KWH_EUP_KM = 0.10       # [OURS, W06, wide 0.02-0.55] funicular energy per EUP-km
FUN_KWH_HIGH = 0.55         # [OURS, W06] upper end, sensitivity
FUN_KM = 50.0               # [CST] consolidation hub ~50 km outside
KWH_ZH = 0.017              # [CST pack via W06] kg CO2-eq per kWh, Zurich electricity
CHF_PER_T_CO2 = 452.0       # [src ARE 2023 via W06] climate cost
# local external cost proxy [CALC from W06 bakery case]: 9.1 CHF local per EUP for 10.37 kg diesel-truck CO2-eq per EUP
# removed (net of the vans that replace the truck). Applied per kg of diesel CO2-eq removed. Rough proxy.
LOCAL_CHF_PER_KG_DIESEL = 9.1 / 10.37
LSVA_NET = 11.4 / 13.5      # [CALC from W06] share of the external saving left net of the heavy-vehicle charge
EARLY_H = 7.0               # "before 07:00"


# ---------------------------------------------------------------- CST: wrap pattern_runs
CST_RUNS = []
_orig_pattern_runs = E.pattern_runs


def _pattern_runs_rec(pts, hubxy, seg, waves, share):
    rr = _orig_pattern_runs(pts, hubxy, seg, waves, share)
    for r in rr:
        CST_RUNS.append(dict(seg=seg, veh=r["veh"], km=r["km"], t=r["t"], eup=r["eup"], back=r["back"]))
    return rr


E.pattern_runs = _pattern_runs_rec


# ---------------------------------------------------------------- road: traced replica of road_seg
def road_seg_traced(pts, seg, f, origin=None):
    """Same loop as E.road_seg; returns the cost and, for the chosen partition, one record per sector vehicle."""
    cfg = E.SEG[seg]
    origin = cfg["road_km"] if origin is None else origin
    chilled = cfg["gdp"] or cfg["chill"] >= 0.25
    n = len(pts)
    tot_e = sum(q["eup"] for q in pts) / f
    svc_tot = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] / f + L.PICK_MIN_PER_EUP * q["eup"] / f * cfg["ret"] for q in pts) / 60
    win_len = E.ROAD_WIN[seg][1] - E.ROAD_WIN[seg][0]
    k0 = max(1, math.ceil(tot_e / 15), math.ceil(svc_tot / (win_len * 0.8)))
    best, k, after = None, k0, 0
    while k <= n and after < 8:
        cost, ok, recs = 0.0, True, []
        for sec in L.sweep(L.ENTRY, pts, k):
            if not sec:
                continue
            km_city, _ = L.tour(L.ENTRY, [dict(lat=q["lat"], lon=q["lon"]) for q in sec])
            e_w = sum(q["eup"] for q in sec) / f
            kg_w = e_w * cfg["kg"]
            svc = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] / f + L.PICK_MIN_PER_EUP * q["eup"] / f * cfg["ret"] for q in sec) / 60
            choice = None
            for v in E.ROAD_VEH:
                if seg == "construction" and v == "diesel van 3.5t":
                    continue
                if not L.cap_ok(v, max(e_w, e_w * cfg["ret"]), kg_w):
                    continue
                city_h = km_city / L.SPEED[v] + svc
                if city_h > E.road_avail_h(seg, v, origin):
                    continue
                route_h = 2 * origin / L.HW_KMH + city_h
                paid = max(L.MIN_PAID_H, f * route_h + f * L.PREP_H) if f * route_h <= 9 else f * (route_h + L.PREP_H)
                V = VEH[v]
                c = (V["c_km"] * f * (2 * origin + km_city) + V["c_h"] * paid) * (1 + S["chilled"] * chilled) \
                    * (1 + S["congestion"] + S["fuel_diesel"])
                if choice is None or c < choice[0]:
                    choice = (c, v, city_h)
            if choice is None:
                ok = False
                break
            cost += choice[0]
            recs.append(dict(veh=choice[1], km_city=km_city, km_haul=2 * origin, f=f, city_h=city_h_of(choice),
                             eup_wave=e_w))
        if ok:
            if best is None or cost < best[0]:
                best = (cost, recs)
            after += 1
        k += 1 if n < 200 else max(1, k // 25)
    return best[0], best[1]


def city_h_of(choice):
    return choice[2]


def early_entry(seg, rec, origin):
    """[CALC] first road wave: earliest city entry = window opening, pushed to 05:00 + origin/highway speed for heavy
    vehicles without the fresh-food exemption (engine's road_avail_h logic); latest entry = window end - city hours.
    'planned' = earliest entry < 07:00 (the engine plans the wave from the window opening); 'forced' = latest < 07:00.
    Only the first wave is counted (later waves of f = 2 segments are later in the day) [OURS]."""
    a, b = E.ROAD_WIN[seg]
    if VEH[rec["veh"]]["heavy"] and not E.NIGHT_EXEMPT.get(seg, False):
        a = max(a, E.BAN_END_H + origin / L.HW_KMH)
    return a < EARLY_H, (b - rec["city_h"]) < EARLY_H


def main():
    pts, _ = E.load_points()
    segs = sorted(HEAD["segments"])
    # ---- CST: the engine's system() with K = 3 hubs, fp = 2
    E.HUBS[3] = HUBS3
    sysr = E.system(pts, HUBS3, FP)
    out, checks = {}, {}
    tot = defaultdict(float)
    for s in segs:
        H = HEAD["segments"][s]
        sp = [q for q in pts if q["seg"] == s]
        eday = sum(q["eup"] for q in sp)
        rday = eday * E.SEG[s]["ret"]
        f = H["f"]
        var = H["road_base_variant"]
        origin = E.PLATFORM_KM if var == "c" else E.SEG[s]["road_km"]
        # ---- road
        cost, recs = road_seg_traced(sp, s, f, origin)
        eng = E.road_seg(sp, s, f, origin)
        rkm = defaultdict(lambda: dict(city=0.0, haul=0.0, trips=0, vehicles=0))
        for r in recs:
            d = rkm[r["veh"]]
            d["city"] += r["km_city"] * f; d["haul"] += r["km_haul"] * f; d["trips"] += f; d["vehicles"] += 1
        trunk_trips = 0
        if var == "c":
            _, trunk_trips = E.trunk_per_eup(s, f, eday)
            km1 = 50.0 - E.PLATFORM_KM          # engine's trunk leg (default _TRUNK_KM 50) [CST/OURS in engine]
            rkm["diesel semi 40t"] = dict(city=0.0, haul=2 * km1 * trunk_trips, trips=trunk_trips, vehicles=None)
        heavy_early_planned = sum(1 for r in recs if VEH[r["veh"]]["heavy"] and early_entry(s, r, origin)[0])
        heavy_early_forced = sum(1 for r in recs if VEH[r["veh"]]["heavy"] and early_entry(s, r, origin)[1])
        # ---- CST
        cr = [r for r in CST_RUNS if r["seg"] == s]
        ckm = defaultdict(lambda: dict(city=0.0, runs=0))
        for r in cr:
            ckm[r["veh"]]["city"] += r["km"]; ckm[r["veh"]]["runs"] += 1
        cst_heavy_early = sum(1 for r in cr if VEH[r["veh"]]["heavy"] and r["t"] < EARLY_H)
        fun_kwh = (eday + rday) * FUN_KM * FUN_KWH_EUP_KM       # loaded containers down + returns up
        fun_kwh_hi = (eday + rday) * FUN_KM * FUN_KWH_HIGH

        def co2(km_by, mix, part):
            return sum(EF[v][mix] * d[part] for v, d in km_by.items() if part in d)
        res = {}
        for mix in ("zh", "ch"):
            r_city, r_haul = co2(rkm, mix, "city"), co2(rkm, mix, "haul")
            c_city = co2(ckm, mix, "city")
            c_fun = fun_kwh * KWH_ZH      # no Swiss-mix kWh factor in W06: Zurich mix kept for the funicular
            res[mix] = dict(road_city=r_city, road_corridor=r_haul, cst_city=c_city, cst_corridor=c_fun)
        z = res["zh"]
        road_t, cst_t = z["road_city"] + z["road_corridor"], z["cst_city"] + z["cst_corridor"]
        diesel_co2_city = sum(EF[v]["zh"] * d["city"] for v, d in rkm.items() if VEH[v]["diesel"])
        diesel_co2_corr = sum(EF[v]["zh"] * d["haul"] for v, d in rkm.items() if VEH[v]["diesel"])
        clim = (road_t - cst_t) / 1000 * CHF_PER_T_CO2
        clim_city = (z["road_city"] - z["cst_city"]) / 1000 * CHF_PER_T_CO2
        loc_city = diesel_co2_city * LOCAL_CHF_PER_KG_DIESEL
        loc = (diesel_co2_city + diesel_co2_corr) * LOCAL_CHF_PER_KG_DIESEL
        small = ("diesel van 3.5t", "e-van 3.5t", "e-cargo bike")
        o = dict(
            label=H["label"], eup_day=round(eday, 1), ret_day=round(rday, 1), f=f, road_variant=var, road_origin_km=origin,
            check=dict(eup_day_headline=H["eup_day"], eup_ok=abs(round(eday, 1) - H["eup_day"]) < 0.05,
                       road_trace_day=round(cost), road_engine_day=round(eng["road"] * eday),
                       road_trace_ok=abs(cost - eng["road"] * eday) <= 0.01 * eday and len(recs) == eng["road_vehicles"],
                       cst_engine=sysr["seg"][s]["cst"], cst_headline=H["cst"],
                       cst_ok=abs(sysr["seg"][s]["cst"] - H["cst"]) < 0.015,
                       cst_runs=len(cr), cst_runs_headline=H["cst_runs"]),
            road_vkm={v: dict(city=round(d["city"], 1), corridor=round(d["haul"], 1), trips=d["trips"], vehicles=d["vehicles"])
                      for v, d in rkm.items()},
            cst_vkm={v: dict(city=round(d["city"], 1), runs=d["runs"]) for v, d in ckm.items()},
            funicular_kwh_day=round(fun_kwh, 1), funicular_eup_km_day=round((eday + rday) * FUN_KM),
            co2_kg_day={m: {k: round(v, 1) for k, v in r.items()} for m, r in res.items()},
            co2_kg_per_eup={m: dict(road=round((r["road_city"] + r["road_corridor"]) / eday, 2),
                                    cst=round((r["cst_city"] + r["cst_corridor"]) / eday, 2),
                                    saving=round((r["road_city"] + r["road_corridor"] - r["cst_city"] - r["cst_corridor"]) / eday, 2))
                            for m, r in res.items()},
            co2_t_year_saving={m: round((r["road_city"] + r["road_corridor"] - r["cst_city"] - r["cst_corridor"]) * DAYS / 1000, 1)
                               for m, r in res.items()},
            cst_co2_per_eup_funicular_high=round((z["cst_city"] + fun_kwh_hi * KWH_ZH) / eday, 2),
            heavy_entries_before_7=dict(road_planned=heavy_early_planned, road_forced=heavy_early_forced,
                                        cst_heavy_runs_before_7=cst_heavy_early),
            small_vehicle_trips=dict(road=sum(d["trips"] for v, d in rkm.items() if v in small),
                                     cst=sum(d["runs"] for v, d in ckm.items() if v in small)),
            city_vkm=dict(road=round(sum(d["city"] for d in rkm.values()), 1), cst=round(sum(d["city"] for d in ckm.values()), 1)),
            corridor_vkm_road=round(sum(d["haul"] for d in rkm.values()), 1),
            ext_cost_chf_per_eup=dict(climate=round(clim / eday, 2), local_proxy=round(loc / eday, 2),
                                      total=round((clim + loc) / eday, 2), net_of_lsva=round((clim + loc) * LSVA_NET / eday, 2),
                                      in_city=round((clim_city + loc_city) / eday, 2)),
        )
        o["city_share_co2_saving"] = round((z["road_city"] - z["cst_city"]) / max(1e-9, road_t - cst_t), 3)
        out[s] = o
        checks[s] = o["check"]
        for k_, v_ in (("eup", eday), ("ret", rday), ("road_zh", road_t), ("cst_zh", cst_t),
                       ("road_ch", res["ch"]["road_city"] + res["ch"]["road_corridor"]),
                       ("cst_ch", res["ch"]["cst_city"] + res["ch"]["cst_corridor"]),
                       ("road_city_zh", z["road_city"]), ("cst_city_zh", z["cst_city"]),
                       ("heavy_planned", heavy_early_planned), ("heavy_forced", heavy_early_forced),
                       ("cst_heavy_early", cst_heavy_early),
                       ("small_road", o["small_vehicle_trips"]["road"]), ("small_cst", o["small_vehicle_trips"]["cst"]),
                       ("city_vkm_road", o["city_vkm"]["road"]), ("city_vkm_cst", o["city_vkm"]["cst"]),
                       ("corr_vkm_road", o["corridor_vkm_road"]), ("clim", clim), ("loc", loc),
                       ("clim_city", clim_city), ("loc_city", loc_city), ("fun_kwh", fun_kwh), ("fun_kwh_hi", fun_kwh_hi)):
            tot[k_] += v_
    # vehicles by type, both chains
    road_by, cst_by = defaultdict(lambda: Counter()), defaultdict(lambda: Counter())
    for s in segs:
        for v, d in out[s]["road_vkm"].items():
            road_by[v]["city"] += d["city"]; road_by[v]["corridor"] += d["corridor"]; road_by[v]["trips"] += d["trips"]
        for v, d in out[s]["cst_vkm"].items():
            cst_by[v]["city"] += d["city"]; cst_by[v]["runs"] += d["runs"]
    fleet = Counter()
    for h in sysr["hubs"]:
        fleet.update(h["vehicles"])
    e = tot["eup"]
    total = dict(
        eup_day=round(e, 1), eup_day_sum_of_rounded_segments=round(sum(out[s]["eup_day"] for s in segs), 1),
        eup_day_headline=HEAD["city"]["eup_day"],
        eup_ok=abs(round(sum(out[s]["eup_day"] for s in segs), 1) - HEAD["city"]["eup_day"]) < 0.05,
        road_vkm_by_type={v: {k: round(x, 1) for k, x in c.items()} for v, c in road_by.items()},
        cst_vkm_by_type={v: {k: round(x, 1) for k, x in c.items()} for v, c in cst_by.items()},
        cst_fleet_engine=dict(fleet), cst_vehicles_engine=sysr["vehicles"], cst_vehicles_headline=HEAD["city"]["cst_vehicles"],
        funicular=dict(kwh_day=round(tot["fun_kwh"]), eup_km_day=round((tot["eup"] + tot["ret"]) * FUN_KM),
                       co2_kg_day=round(tot["fun_kwh"] * KWH_ZH, 1), co2_kg_day_high=round(tot["fun_kwh_hi"] * KWH_ZH, 1)),
        co2_kg_per_eup=dict(zh=dict(road=round(tot["road_zh"] / e, 2), cst=round(tot["cst_zh"] / e, 2),
                                    saving=round((tot["road_zh"] - tot["cst_zh"]) / e, 2)),
                            ch=dict(road=round(tot["road_ch"] / e, 2), cst=round(tot["cst_ch"] / e, 2),
                                    saving=round((tot["road_ch"] - tot["cst_ch"]) / e, 2))),
        co2_kg_day=dict(zh=dict(road=round(tot["road_zh"]), cst=round(tot["cst_zh"])),
                        ch=dict(road=round(tot["road_ch"]), cst=round(tot["cst_ch"]))),
        co2_t_year_saving=dict(zh=round((tot["road_zh"] - tot["cst_zh"]) * DAYS / 1000), ch=round((tot["road_ch"] - tot["cst_ch"]) * DAYS / 1000)),
        co2_saving_pct=dict(zh=round(100 * (1 - tot["cst_zh"] / tot["road_zh"]), 1), ch=round(100 * (1 - tot["cst_ch"] / tot["road_ch"]), 1)),
        heavy_entries_before_7=dict(road_planned=int(tot["heavy_planned"]), road_forced=int(tot["heavy_forced"]),
                                    cst_heavy_runs_before_7=int(tot["cst_heavy_early"])),
        small_vehicle_trips=dict(road=int(tot["small_road"]), cst=int(tot["small_cst"]), added=int(tot["small_cst"] - tot["small_road"])),
        small_vehicles_fleet=dict(road=sum(out[s]["road_vkm"].get("diesel van 3.5t", {}).get("vehicles", 0) or 0 for s in segs),
                                  cst=sum(n for v, n in fleet.items() if not VEH[v]["heavy"])),
        heavy_vehicles_fleet=dict(road=sum(out[s]["road_vkm"].get("diesel truck 18t", {}).get("vehicles", 0) or 0 for s in segs),
                                  cst=sum(n for v, n in fleet.items() if VEH[v]["heavy"])),
        city_vkm=dict(road=round(tot["city_vkm_road"]), cst=round(tot["city_vkm_cst"]),
                      ratio_cst_to_road=round(tot["city_vkm_cst"] / tot["city_vkm_road"], 2)),
        corridor_vkm=dict(road=round(tot["corr_vkm_road"]), cst=0),
        city_share_co2_saving=round((tot["road_city_zh"] - tot["cst_city_zh"]) / (tot["road_zh"] - tot["cst_zh"]), 3),
        ext_cost_chf_per_eup=dict(climate=round(tot["clim"] / e, 2), local_proxy=round(tot["loc"] / e, 2),
                                  total=round((tot["clim"] + tot["loc"]) / e, 2),
                                  net_of_lsva=round((tot["clim"] + tot["loc"]) * LSVA_NET / e, 2),
                                  in_city=round((tot["clim_city"] + tot["loc_city"]) / e, 2),
                                  in_city_share=round((tot["clim_city"] + tot["loc_city"]) / (tot["clim"] + tot["loc"]), 3),
                                  per_year_chf=round((tot["clim"] + tot["loc"]) * DAYS, -3)),
    )
    doc = dict(
        about="Public benefit, City of Zurich, base case (K = 3 hubs, pharmacy fp = 2; road c for pharmacy/post/nonfood, "
              "else a). Vehicle-km per day from the engine (benefit_engine_snapshot = frozen copy of citymodel.py). "
              "Per EUP delivered (outbound EUP/day), excl. VAT.",
        tags={"vehicle classes, rates, km, runs, trunk trips": "[CST] via engine/modello1 params + [CALC] engine routing",
              "emission factors": {v: d["src"] for v, d in EF.items()},
              "funicular_kwh_per_eup_km": "[OURS, W06] 0.10 (0.02-0.55); applied to outbound + return EUP over 50 km",
              "kwh_factor": "[CST pack via W06] 0.017 kg/kWh Zurich mix; no Swiss-mix kWh factor in W06, Zurich mix kept for the funicular in the 'ch' variant",
              "climate_cost": "[src ARE 2023 via W06] CHF 452 per t CO2-eq",
              "local_external_cost": "[CALC proxy from W06 bakery case] 9.1 CHF / 10.37 kg diesel CO2-eq = CHF %.3f per kg of diesel CO2-eq removed; "
                                     "in_city local = proxy on diesel km inside the city, added e-van km not charged (upper bound)" % LOCAL_CHF_PER_KG_DIESEL,
              "net_of_lsva": "[CALC from W06] x 11.4/13.5",
              "year": "[OURS] 300 days",
              "before_7": "[CALC] first road wave only; planned = window opening (after 05:00 + haul for heavy non-exempt) < 07:00; "
                          "forced = window end - city hours < 07:00",
              "city_vs_corridor": "[CALC] road: city = engine km_city from the city entry L.ENTRY, corridor = 2 x origin per wave "
                                  "+ trunk semi; CST: all last-mile run km are city, funicular is corridor"},
        factors_kg_per_vkm={v: dict(zh=d["zh"], ch=d["ch"]) for v, d in EF.items()},
        total=total, segments=out,
        checks=dict(all_eup_ok=all(c["eup_ok"] for c in checks.values()) and total["eup_ok"],
                    all_road_trace_ok=all(c["road_trace_ok"] for c in checks.values()),
                    all_cst_ok=all(c["cst_ok"] for c in checks.values()),
                    cst_vehicles_ok=sysr["vehicles"] == HEAD["city"]["cst_vehicles"], per_segment=checks),
        caveats=[
            "Pre-haul to the consolidation hub is excluded on both chains (same for a/c; food_chain road starts at its own DC 30 km).",
            "Factors are per vehicle-km regardless of load; part-loaded vans and trucks get the full factor.",
            "Funicular energy is our wide assumption (no published figure; ask CST); infrastructure emissions not included.",
            "Road vehicles: CST-pack diesel van 3.5 t / diesel 18 t; an electric road benchmark shrinks the saving strongly (W06: about -80 %).",
            "CST adds small electric vehicles and city vehicle-km: say 'fewer heavy vehicles before 07:00', not 'fewer vehicles'.",
            "Local external cost is a proxy scaled from the W06 bakery case; NOx and noise are qualitative only.",
        ],
        notes_nox_noise="[W06] electric vs diesel truck -4 dB(A) at 30 km/h, -12 dB(A) accelerating (src MAN / Peutz 2023); "
                        "all CST last-mile vehicles are electric, so tailpipe NOx and PM in the city go to zero for these flows, "
                        "the road chain's diesel NOx is spread over the corridor (most km) and the city part.",
    )
    (HERE / "results").mkdir(exist_ok=True)
    json.dump(doc, open(HERE / "results" / "benefit.json", "w"), indent=1)
    plot(doc, segs)
    t = total
    print(json.dumps(dict(co2_per_eup=t["co2_kg_per_eup"], t_year=t["co2_t_year_saving"], heavy7=t["heavy_entries_before_7"],
                          small=t["small_vehicle_trips"], city_vkm=t["city_vkm"], corridor=t["corridor_vkm"],
                          city_share=t["city_share_co2_saving"], ext=t["ext_cost_chf_per_eup"], checks={k: v for k, v in doc["checks"].items() if k != "per_segment"},
                          fleet=dict(cst=t["cst_fleet_engine"], heavy=t["heavy_vehicles_fleet"], small=t["small_vehicles_fleet"]),
                          road_types=t["road_vkm_by_type"], cst_types=t["cst_vkm_by_type"]), indent=1))


def plot(doc, segs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ROAD, CST, INK, INK2 = "#f47230", "#257de0", "#191919", "#666666"
    seg_sorted = sorted(segs, key=lambda s: -doc["segments"][s]["co2_kg_per_eup"]["zh"]["road"])
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw=dict(width_ratios=[3.2, 1.2]))
    x = range(len(seg_sorted))
    w = 0.38
    rv = [doc["segments"][s]["co2_kg_per_eup"]["zh"]["road"] for s in seg_sorted]
    cv = [doc["segments"][s]["co2_kg_per_eup"]["zh"]["cst"] for s in seg_sorted]
    ax.bar([i - w / 2 - 0.01 for i in x], rv, w, color=ROAD, label="Road (base variant, diesel)")
    ax.bar([i + w / 2 + 0.01 for i in x], cv, w, color=CST, label="CST (funicular + e-last-mile)")
    for i, (a, b) in enumerate(zip(rv, cv)):
        ax.text(i - w / 2, a, f"{a:.1f}", ha="center", va="bottom", fontsize=8, color=INK)
        ax.text(i + w / 2, b, f"{b:.1f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(list(x))
    ax.set_xticklabels([s.replace("_", "\n") + f"\n({doc['segments'][s]['road_variant']})" for s in seg_sorted], fontsize=8, color=INK2)
    ax.set_ylabel("kg CO2-eq per EUP (Zurich mix)", color=INK2)
    t = doc["total"]
    ax.set_title(f"CO2-eq per EUP by segment - city total road {t['co2_kg_per_eup']['zh']['road']} vs CST "
                 f"{t['co2_kg_per_eup']['zh']['cst']} kg/EUP, saving {t['co2_t_year_saving']['zh']:,} t/yr", fontsize=10, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=8)
    h = t["heavy_entries_before_7"]
    sm = t["small_vehicle_trips"]
    labels = ["Diesel >3.5 t\nentries <07:00\nremoved", "CST e-18 t\nruns <07:00\nfrom hubs", "Small-vehicle\ntrips added\n(e-van/bike)"]
    vals = [h["road_planned"], h["cst_heavy_runs_before_7"], sm["added"]]
    cols = [ROAD, CST, CST]
    bx.bar(range(3), vals, 0.6, color=cols)
    for i, v in enumerate(vals):
        bx.text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=9, color=INK)
    bx.set_xticks(range(3)); bx.set_xticklabels(labels, fontsize=8, color=INK2)
    bx.set_ylabel("per day", color=INK2)
    bx.set_title("Before 07:00 and small trips, per day\n(heavy runs move to electric, not away)", fontsize=10, color=INK, loc="left")
    for a in (ax, bx):
        for sp_ in ("top", "right"):
            a.spines[sp_].set_visible(False)
        a.spines["left"].set_color("#cccccc"); a.spines["bottom"].set_color("#cccccc")
        a.tick_params(colors=INK2)
        a.yaxis.grid(True, color="#eeeeee"); a.set_axisbelow(True)
    fig.text(0.01, 0.01, "Base case, K = 3 hubs, 300 days/yr [OURS]; factors mobitool v3.1 / CST pack via FINDINGS W06; "
             "road variant in brackets (a = from 50 km hub, c = semi to 12 km platform + vans/18 t). Confidential CST data.",
             fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(HERE / "results" / "benefit.png", dpi=150)


if __name__ == "__main__":
    main()
