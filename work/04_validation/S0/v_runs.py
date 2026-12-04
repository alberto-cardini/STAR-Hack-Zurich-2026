"""S0 validation runs (checks 3, 4, 5, 6, 8, 9). Read-only on all project files; writes results/ here."""
import copy, json, sys, csv
from pathlib import Path
import v_common as V
m, rm, hm = V.m, V.rm, V.hm
OUT = V.HERE / "results"; OUT.mkdir(exist_ok=True)
R = {}
log = open(OUT / "v_runs.log", "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n")

# ---------------------------------------------------------------- 5. road comparator reconciliation (2 shippers)
c2 = V.CUST["2_shippers"]
P("=== 5. Road reconciliation, 2 shippers (road cost is portal-independent; only the basis differs)")
rec = {}
rec["model 1.3 x straight, 18 km/h (S0 README)"] = m.road_baseline(c2)["ref"]["cost_per_eup"]
rec["detour 1.52, 18 km/h (BINZ thread)"] = m.road_baseline(c2, detour_factor=1.52)["ref"]["cost_per_eup"]
with V.basis("osrm"):
    rec["OSRM km, 18 km/h (HB thread / this validation)"] = m.road_baseline(c2, detour_factor=1.0)["ref"]["cost_per_eup"]
    g = m.road_baseline(c2, detour_factor=1.0)["ref"]["groups"]
with V.basis("osrm", city_kmh=22.0):
    rec["OSRM km, 22 km/h (MUL calibrated, no rush)"] = m.road_baseline(c2, detour_factor=1.0)["ref"]["cost_per_eup"]
rec["model 1.3, traffic_time_factor 0.65 (HB 'OSRM speeds' - also speeds up the 50 km line-haul!)"] = \
    m.road_baseline(c2, traffic_time_factor=0.65)["ref"]["cost_per_eup"]
sys.path.insert(0, str(V.ROOT / "work/03_locations/S0_MUL"))
import mul_common as mc
with mc.mode("osrm", rush=1.3, rush_road=True):
    rec["MUL thread headline (OSRM km, 22 km/h, rush x1.3 >= 06:30)"] = mc.m.road_baseline(c2, detour_factor=1.3)["ref"]["cost_per_eup"]
for k, v in rec.items():
    P(f"  {v:7.2f}  {k}")
P("  hop km per road group (OSRM):", [(x["shipper"][:6], x["window"], x["inter_stop_km"], x["tours"]) for x in g])
R["road_reconciliation_2_shippers"] = rec

# ---------------------------------------------------------------- 8/5. consistent 3-site table, corrected points
P("\n=== 8. Consistent site table (OSRM km both chains, 18/20 km/h both chains, S0-P 2 steps, auto fleet)")
sets = ["1_shipper_20eup", "2_shippers", "3_shippers_100eup", "300_drops_x3", "300_addr_x3"]
site_tab = {}
for site in ("HB_c", "BINZ_c", "MUL_c", "HB_orig", "BINZ_orig", "MUL_orig"):
    for cs in sets:
        r = V.ev(site, V.CUST[cs])
        site_tab[f"{site}|{cs}"] = V.short(r)
        s = site_tab[f"{site}|{cs}"]
        P(f"  {site:9s} {cs:18s} S0 {s['s0']:6.2f} road {s['road_ref']:6.2f}/{s['road_best']:6.2f} "
          f"MH {s['mh_ref']:6.2f}/{s['mh_best']:6.2f} LT {s['lt_s0']}/{s['lt_road']} fleet {s['fleet']} late {s['late']}")
R["site_table_osrm18"] = site_tab
P("\n  speed sensitivity: 22 km/h city speed for BOTH chains")
for site in ("HB_c", "BINZ_c", "MUL_c"):
    for cs in ("2_shippers", "3_shippers_100eup", "300_drops_x3"):
        s = V.short(V.ev(site, V.CUST[cs], city_kmh=22.0))
        site_tab[f"{site}|{cs}|22kmh"] = s
        P(f"  {site:9s} {cs:18s} S0 {s['s0']:6.2f} road {s['road_ref']:6.2f}/{s['road_best']:6.2f} MH {s['mh_ref']:6.2f}/{s['mh_best']:6.2f} LT {s['lt_s0']}/{s['lt_road']} fleet {s['fleet']}")

# ---------------------------------------------------------------- 3. handling steps strict vs lenient
P("\n=== 3. Handling steps (strict vs lenient) at BINZ_c, OSRM basis")
_orig_hc = hm.hub_chain_cost_per_pallet
def strict_hc(steps=("unload_container", "movement"), **kw):
    return _orig_hc(steps=["unload_container", "movement"], **kw)
hs = {}
for cs in sets[:4]:
    a = V.short(V.ev("BINZ_c", V.CUST[cs]))                                 # S0-P, 2 steps
    b = V.short(V.ev("BINZ_c", V.CUST[cs], handling_mode="roll"))           # S0-R lenient, 1 step
    hm.hub_chain_cost_per_pallet = strict_hc
    try:
        c = V.short(V.ev("BINZ_c", V.CUST[cs], handling_mode="roll"))       # S0-R strict: 2 rates, same time
        d = V.short(V.ev("BINZ_c", V.CUST[cs], handling_mode="roll", load_min_per_eup=4.0))  # + 2 extra min/EUP
    finally:
        hm.hub_chain_cost_per_pallet = _orig_hc
    hs[cs] = dict(pallet_2steps=a, roll_1step_lenient=b, roll_2steps_strict_cost=c, roll_2steps_strict_cost_time=d)
    P(f"  {cs:18s} S0-P(2) {a['s0']:6.2f}/MH {a['mh_ref']:6.2f}/{a['mh_best']:6.2f} | S0-R(1) {b['s0']:6.2f}/{b['mh_best']:6.2f}"
      f" | S0-R strict(2, cost) {c['s0']:6.2f}/{c['mh_best']:6.2f} | strict(2, cost+time) {d['s0']:6.2f}/{d['mh_best']:6.2f}")
R["handling"] = hs
# count steps in code
P("  steps list pallet:", V.ev("BINZ_c", c2)["handling_steps_list"], " roll:", V.ev("BINZ_c", c2, handling_mode="roll")["handling_steps_list"])

# ---------------------------------------------------------------- 4. data-pack vehicles only + 7.5 t checks
P("\n=== 4. Vehicles: data-pack only (e-van 3.5 t + 18 t e), at BINZ_c, OSRM")
veh = {}
for cs in sets[:4]:
    row = {}
    for name, ov in (("auto (incl. 7.5 t + bike)", {}),
                     ("CST only: evan + etruck18", dict(vehicles_allowed=("evan", "etruck18"))),
                     ("CST + bike", dict(vehicles_allowed=("bike", "evan", "etruck18"))),
                     ("7.5 t payload 2.5 t", dict(veh_etruck75_payload_kg=2500.0)),
                     ("7.5 t rates +15 % (fixed 87.4, var 0.76)", dict(veh_etruck75_fixed_h=87.4, veh_etruck75_var_km=0.76)),
                     ("7.5 t = 18 t e rates (upper bound)", dict(veh_etruck75_fixed_h=97.68, veh_etruck75_var_km=1.23))):
        s = V.short(V.ev("BINZ_c", V.CUST[cs], **ov)); row[name] = s
        P(f"  {cs:18s} {name:42s} S0 {s['s0']:6.2f} MH {s['mh_ref']:6.2f}/{s['mh_best']:6.2f} LT {s['lt_s0']} fleet {s['fleet']} late {s['late']}")
    veh[cs] = row
R["vehicles"] = veh

# night-ban / window audit on the internal plan
P("\n=== 4/6. Night ban, Altstadt 05:00, driver span audit (BINZ_c, OSRM)")
aud = {}
for cs in sets[:4]:
    r, Pp, pool = V.plan("BINZ_c", V.CUST[cs])
    viol, before5, spans, pre07 = [], 0.0, [], []
    for vkey, vehicles in pool.items():
        v = m._veh(vkey, Pp)
        for vs in vehicles:
            if not vs["tours"]:
                continue
            spans.append(round(max(x["ret"] for x in vs["runs"]) - vs["first"], 2))
            for t, run in zip(vs["tours"], vs["runs"]):
                if v["over_3_5t"] and run["dep"] < 5.0 - 1e-9:
                    viol.append((vkey, run["dep"]))
                for s, d in zip(t["stops"], run["done"]):
                    if d > s["window"][1] + 1e-6:
                        viol.append(("late", vkey, d, s["window"]))
                    arr = d - (v["stop_fixed_min"] + v["unload_min_per_t"] * s["kg"] / 1000) / 60
                    if arr < 5.0 - 1e-9:
                        before5 += s["eup"]
                    if s["window"][1] <= 8.0:
                        pre07.append(round(d, 2))
    aud[cs] = dict(violations=viol, eup_dropped_before_0500=round(before5, 2), max_driver_span_h=max(spans),
                   last_pre07_drop=max(pre07) if pre07 else None, n_vehicles=len(spans),
                   fleet=r["vehicles"])
    P(f"  {cs:18s} {aud[cs]}")
R["night_ban_audit"] = aud

# ---------------------------------------------------------------- 6. noise: no outdoor loading before 06:00 vs enclosed hall
P("\n=== 6. Noise: portal opens 06:00 (no outdoor loading) vs enclosed hall cost")
noise = {}
for cs in sets[:4]:
    base = V.ev("BINZ_c", V.CUST[cs])
    late6 = V.short(V.ev("BINZ_c", V.CUST[cs], portal_open_h=6.0))
    area = base["portal"]["area_m2"] + base["portal"]["fleet_parking_m2"] * 0.0   # hall covers loading strip only
    bays = sum(base["portal"]["bays"].values())
    vol = base["volume_eup_per_day"] * 300
    # [ASSUMPTION] insulated steel hall + acoustic doors: 1,800-2,500 CHF/m2 (CH light industrial, incl. fire/ventilation)
    #   + 1 high-speed acoustic door per 2 bays at CHF 35k; 25 y, 4 %; opex 2 % of capex + lighting/vent 15 CHF/m2/yr
    af = 0.04 / (1 - 1.04 ** -25)
    res = {}
    for lbl, chf_m2 in (("low", 1800), ("high", 2500)):
        capex = area * chf_m2 + max(1, -(-bays // 2)) * 35_000
        annual = capex * af + capex * 0.02 + area * 15
        res[lbl] = dict(capex=round(capex), annual=round(annual), chf_per_eup=round(annual / vol, 2))
    noise[cs] = dict(area_m2=area, bays=bays, no_loading_before_6=late6, hall=res,
                     base_s0=base["s0_total_excl_main_haul"])
    P(f"  {cs:18s} base S0 {base['s0_total_excl_main_haul']:6.2f} | open 06:00: S0 {late6['s0']:6.2f} MH best {late6['mh_best']:6.2f} late {late6['late']} | hall {area:.0f} m2, {bays} bays -> {res}")
R["noise"] = noise

# ---------------------------------------------------------------- 9. sensitivity hand check (+5 min per stop)
P("\n=== 9. +5 min per stop: hand check on fixed tours (BINZ_c, 2 shippers)")
r, Pp, pool = V.plan("BINZ_c", c2)
vc0, rows0 = m._vehicle_costs(pool, Pp)
pool5 = copy.deepcopy(pool)
hand = []
for vkey, vehicles in pool5.items():
    v = m._veh(vkey, Pp)
    for vs in vehicles:
        st = dict(free=None, first=None, tours=[], runs=[])
        newruns = []
        for t in vs["tours"]:
            t["stop_h"] = [h + 5 / 60 for h in t["stop_h"]]
            t["dur_h"] += len(t["stops"]) * 5 / 60
            run = m._run_tour(t, st, v, Pp)
            st["first"] = run["load_start"] if st["first"] is None else st["first"]
            st["free"] = run["ret"]
            newruns.append(run)
        vs["runs"] = newruns
vc5, rows5 = m._vehicle_costs(pool5, Pp)
for a, b in zip(rows0, rows5):
    v = m._veh(a["type"], Pp)
    dh = b["paid_h"] - a["paid_h"]
    hand.append(dict(vehicle=a["vehicle"], stops=a["stops"], paid_h=(a["paid_h"], b["paid_h"]), d_paid_h=round(dh, 3),
                     expected_dh=round(a["stops"] * 5 / 60, 3), d_cost_model=round(b["cost_chf"] - a["cost_chf"], 1),
                     d_cost_hand_upper=round(dh * v["fixed_h"] * (1 + 0.2) * (1 + 0.0728), 1),
                     d_cost_hand_lower=round(dh * v["fixed_h"] * (1 + 0.0728), 1)))
    P("  ", hand[-1])
tot0 = sum(d["total"] for d in vc0.values()); tot5 = sum(d["total"] for d in vc5.values())
V0 = r["volume_eup_per_day"]
full5 = V.short(V.ev("BINZ_c", c2, veh_etruck75_stop_fixed_min=15.0, veh_evan_stop_fixed_min=15.0,
                    veh_etruck18_stop_fixed_min=15.0, veh_bike_stop_fixed_min=11.0))
P(f"  fixed tours: vehicle cost {tot0/V0:.2f} -> {tot5/V0:.2f} CHF/EUP (+{(tot5-tot0)/V0:.2f}); "
  f"re-optimised model: S0 {V.short(V.ev('BINZ_c', c2))['s0']} -> {full5['s0']} late {full5['late']}")
# road hand check: one pre-07 18 t tour
t10 = rm.road_tour("truck18_diesel", pallets_per_stop=2, stops_per_tour=3, deliver_before_h=7.0)
t15 = rm.road_tour("truck18_diesel", pallets_per_stop=2, stops_per_tour=3, deliver_before_h=7.0, stop_fixed_min=15.0)
dh = 3 * 5 / 60
hand_road = dh * 90.92 * (1 + 0.5 * 1.0) * 1.0728 * 1.08    # whole extra time falls before 07:00 -> +50 % off-hours
P(f"  road 18 t pre-07, 3 stops: {t10['cost_tour_chf']:.1f} -> {t15['cost_tour_chf']:.1f} (model d={t15['cost_tour_chf']-t10['cost_tour_chf']:.1f}; "
  f"hand d=0.25 h x 90.92 x (1+0.5 off-hours share) x 1.0728 x 1.08 = up to {hand_road:.1f}); off-h {t10['off_hours_h']:.2f}->{t15['off_hours_h']:.2f}")
R["sens_hand_check"] = dict(rows=hand, s0_fixed_tours=(round(tot0 / V0, 2), round(tot5 / V0, 2)), s0_reopt=full5["s0"],
                            road=(t10["cost_tour_chf"], t15["cost_tour_chf"], hand_road))

# ---------------------------------------------------------------- night mode cost basis (rule 6)
P("\n=== 2. Cost basis: legal 10 % night supplement (night_mode=cost) vs +50 % Citytrans off-hours, BINZ_c")
nm = {}
for cs in sets[:4]:
    a = V.short(V.ev("BINZ_c", V.CUST[cs])); b = V.short(V.ev("BINZ_c", V.CUST[cs], night_mode="cost"))
    nm[cs] = dict(benchmark=a, cost=b)
    P(f"  {cs:18s} benchmark S0 {a['s0']:6.2f} road {a['road_ref']:6.2f}/{a['road_best']:6.2f} MH {a['mh_ref']:6.2f}/{a['mh_best']:6.2f}"
      f" | cost S0 {b['s0']:6.2f} road {b['road_ref']:6.2f}/{b['road_best']:6.2f} MH {b['mh_ref']:6.2f}/{b['mh_best']:6.2f}")
R["night_mode"] = nm
P("\nOSRM lookups:", V.STATS)
(OUT / "v_runs.json").write_text(json.dumps(R, indent=1, default=str))
