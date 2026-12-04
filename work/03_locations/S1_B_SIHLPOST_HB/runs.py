"""All model runs for S1 location B (HB/Sihlpost). Imports 02_scenarios/S1/s1_model.py UNCHANGED; patches only in memory:
  - mode "osrm": s1_model.hav_km -> real OSRM road km from osrm/table.json (asymmetric), detour_factor=1.0;
    points not in the matrix (synthetic customers) fall back to straight line x 1.5.
  - stop_add: + minutes on every last-mile stop (FLEET stop_fixed_min, our chain only; VRP cache cleared).
  - bike_radius_km: forced bike split: all customers within R km straight line of the hub go by cargo bike
    (stops split into <=1 EUP / <=250 kg roll-container chunks by split_stops), the rest by e-van; hub cost from the
    full-set run. Max 3 worker processes. Output results/summary.csv + results/results_full.json."""
import csv, json, math, sys, copy, time
from multiprocessing import Pool
HERE = "/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/work/03_locations/S1_B_SIHLPOST_HB"
sys.path.insert(0, HERE + "/../../02_scenarios/S1")
import s1_model as m

HUB = {"B": (47.3771, 8.5351), "ramp": (47.3783, 8.5340), "A": (47.3839, 8.5070)}
_ORIG_HAV = m.hav_km
_T = json.load(open(HERE + "/osrm/table.json")); _IDX = {tuple(p): i for i, p in enumerate(_T["_points"])}
def _osrm_km(a, b):
    i = _IDX.get((round(a[0], 6), round(a[1], 6))); j = _IDX.get((round(b[0], 6), round(b[1], 6)))
    if i is not None and j is not None:
        return _T["distances"][i][j] / 1000
    return _ORIG_HAV(a, b) * 1.5
_STOP0 = {t: f["stop_fixed_min"] for t, f in m.FLEET.items()}

def customers(key):
    base = m.load_customers()
    if key == "base": return base
    if key == "cafe20": return [c for c in base if c["shipper"] == "CAFE"]
    return m.scale_customers(base, float(key[1:]))

def _eval(hub, rent, cs, mode, ov):
    m._VRP_CACHE.clear()
    m.hav_km = _osrm_km if mode == "osrm" else _ORIG_HAV
    ov = dict(ov)
    if mode == "osrm": ov["detour_factor"] = 1.0
    return m.evaluate_location(hub[0], hub[1], "inner_city", rent, cs, **ov)

def run(case):
    t0 = time.time()
    hub = HUB[case.get("hub", "B")]; cs = customers(case.get("cust", "base")); ov = dict(solver_time_s=4, **case.get("ov", {}))
    for t in m.FLEET: m.FLEET[t]["stop_fixed_min"] = _STOP0[t] + case.get("stop_add", 0)
    mode = case.get("mode", "osrm"); rent = case.get("rent", 225)
    r = _eval(hub, rent, cs, mode, ov)
    if case.get("bike_radius_km"):
        R = case["bike_radius_km"]
        bike = [c for c in cs if _ORIG_HAV(hub, (c["lat"], c["lon"])) <= R]; van = [c for c in cs if c not in bike]
        rb = _eval(hub, rent, bike, mode, dict(ov, allowed_types=["cargobike"]))
        rv = _eval(hub, rent, van, mode, dict(ov, allowed_types=["evan"])) if van else None
        V = r["volume_eup_day"]; vb = rb["volume_eup_day"]; vv = V - vb
        lm = (rb["cost_per_eup"]["lastmile_subtotal"] * vb + (rv["cost_per_eup"]["lastmile_subtotal"] * vv if rv else 0)) / V
        r["bike_split"] = dict(radius_km=R, bike_customers=len(bike), all_customers=len(cs), bike_eup=vb,
                               bike_lastmile=rb["cost_per_eup"]["lastmile_subtotal"],
                               van_lastmile=rv["cost_per_eup"]["lastmile_subtotal"] if rv else None,
                               bike_trips=rb["trips"], bike_riders=rb["staff"]["drivers"], van_drivers=rv["staff"]["drivers"] if rv else 0,
                               bike_late=len(rb["flags"]), lead_bike=rb["lead_time_h"]["hub_chain_jit_avg"],
                               km_bike=rb["km"]["total"], km_van=rv["km"]["total"] if rv else 0,
                               co2=(rb["co2"]["lastmile_kg_per_eup"] * vb + (rv["co2"]["lastmile_kg_per_eup"] * vv if rv else 0)) / V)
        c = r["cost_per_eup"]; c["lastmile_subtotal"] = round(lm, 2)
        c["total_excl_main_haul"] = round(c["hub_subtotal"] + lm, 2)
        r["max_main_haul_chf_per_eup"] = round(r["road_chf_per_eup"] - c["total_excl_main_haul"], 2)
    for t in m.FLEET: m.FLEET[t]["stop_fixed_min"] = _STOP0[t]
    r["case"] = case; r["runtime_s"] = round(time.time() - t0, 1)
    return r

def run_seq(cases):   # same process -> same tours for cost-only sensitivities (VRP cache kept)
    out = []
    for c in cases:
        hub = HUB[c.get("hub", "B")]; cs = customers(c.get("cust", "base"))
        ov = dict(solver_time_s=4, detour_factor=1.0, **c.get("ov", {})); m.hav_km = _osrm_km
        r = m.evaluate_location(hub[0], hub[1], "inner_city", c.get("rent", 225), cs, **ov); r["case"] = c; out.append(r)
    return out

def flat(r):
    c = r["cost_per_eup"]; k = r["case"]; trips = r["trip_list"]
    drops = sum(t["stops"] for t in trips); bike_drops = sum(t["stops"] for t in trips if t["type"] == "cargobike")
    bs = r.get("bike_split")
    return dict(name=k["name"], rep=k.get("rep", 0), mode=k.get("mode", "osrm"), hub=k.get("hub", "B"), eup=r["volume_eup_day"],
                stops=r["n_stops"], rent=r["location"]["rent_chf_m2"], hub_cost=c["hub_subtotal"], lastmile=c["lastmile_subtotal"],
                chain=c["total_excl_main_haul"], road=r["road_chf_per_eup"], max_mh=r["max_main_haul_chf_per_eup"],
                lt_hub=r["lead_time_h"]["hub_chain_jit_avg"], lt_hub_max=r["lead_time_h"]["hub_chain_jit_max"], lt_road=r["lead_time_h"]["road_avg"],
                cutoff=r["lead_time_h"]["latest_cutoff_consolidation_hub_first_wave"],
                evans=r["vehicles"]["evan"], etruck18=r["vehicles"]["etruck18"], bikes=r["vehicles"]["cargobike"],
                bike_drop_share=round((bs["bike_customers"] / bs["all_customers"]) if bs else bike_drops / max(1, drops), 2),
                trips=r["trips"], km=r["km"]["total"] if not bs else round(bs["km_bike"] + bs["km_van"], 1),
                co2_lm=round(r["co2"]["lastmile_kg_per_eup"] if not bs else bs["co2"], 2), co2_road=r["co2"]["road_kg_per_eup"],
                drivers=r["staff"]["drivers"] if not bs else bs["bike_riders"] + bs["van_drivers"],
                driver_h=r["driver_hours"], hub_workers=r["staff"]["hub_workers"], hub_paid_h=r["staff"]["hub_paid_h"],
                unload_pts=r["docks"]["unloading_points"], load_pts=r["docks"]["loading_points"],
                peak_in=r["docks"]["peak_inbound_eup_h"], peak_out=r["docks"]["peak_outbound_eup_h"],
                m2=r["area_m2"]["staging"] + r["area_m2"]["fleet"], space=c["hub_space_staging"], infra=c["hub_infra_and_fleet_parking"],
                staff=c["hub_staff_bottom_up"], late=len(r["flags"]), solver=r["solver"][:40])

if __name__ == "__main__":
    C = []
    for rep in range(3):
        C += [dict(name="base OSRM", rep=rep), dict(name="base x1.5", mode="scalar", rep=rep)]
    for rep in range(2):
        C += [dict(name="base OSRM ramp", hub="ramp", rep=rep), dict(name="site A x1.5 (compare)", hub="A", mode="scalar", rep=rep)]
    for key, n in (("cafe20", 3), ("s62.5", 3), ("s100", 3), ("s300", 2)):
        C += [dict(name=f"vol {key}", cust=key, rep=rep) for rep in range(n)]
    C += [dict(name="vol s100 site A x1.5", hub="A", cust="s100", mode="scalar"),
          dict(name="vol s300 site A x1.5", hub="A", cust="s300", mode="scalar")]
    for rep in range(2):
        C += [dict(name="18t allowed (4.1 m ramp)", ov=dict(allow_truck18=True), rep=rep),
              dict(name="+5 min per stop", stop_add=5, rep=rep),
              dict(name="vans only", ov=dict(allowed_types=["evan"]), rep=rep)]
    C += [dict(name="bikes forced <=1.5 km", bike_radius_km=1.5), dict(name="bikes forced <=2.5 km", bike_radius_km=2.5),
          dict(name="bikes forced <=1.5 km, 100 EUP", cust="s100", bike_radius_km=1.5),
          dict(name="18t allowed, 300 EUP", cust="s300", ov=dict(allow_truck18=True))]
    SEQ = [dict(name="seq base"), dict(name="rent 190", rent=190), dict(name="rent 260", rent=260)] + \
          [dict(name=f"vertical {x} min/container", ov=dict(unload_min=x)) for x in (5, 10, 15)] + \
          [dict(name="vertical 10 min, rent 260", rent=260, ov=dict(unload_min=10)),
           dict(name="vans charged full day", ov=dict(vehicle_fixed_basis="full_day")),
           dict(name="staff 94 CHF/h (market)", ov=dict(staff_rate_chf_h=94))]
    SEQ100 = [dict(name="seq 100", cust="s100")] + [dict(name=f"100: vertical {x} min", cust="s100", ov=dict(unload_min=x)) for x in (5, 10, 15)]
    SEQ300 = [dict(name="seq 300", cust="s300")] + [dict(name=f"300: vertical {x} min", cust="s300", ov=dict(unload_min=x)) for x in (5, 10, 15)] + \
             [dict(name="300: rent 260", cust="s300", rent=260)]
    with Pool(3) as pool:
        seq_jobs = [pool.apply_async(run_seq, (s,)) for s in (SEQ, SEQ100, SEQ300)]
        res = pool.map(run, C, chunksize=1)
        for j in seq_jobs: res += j.get()
    rows = [flat(r) for r in res]
    with open(HERE + "/results/summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    json.dump(res, open(HERE + "/results/results_full.json", "w"), indent=1, default=str)
    for r in rows: print({k: r[k] for k in ("name", "rep", "eup", "hub_cost", "lastmile", "chain", "road", "max_mh", "lt_hub", "lt_road", "evans", "etruck18", "bikes", "bike_drop_share", "km", "drivers", "unload_pts", "late")})
