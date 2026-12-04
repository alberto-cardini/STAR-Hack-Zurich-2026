"""Answers 'does the middle position give the lowest total cost?': same model, same OSRM detour (1.52), the three
S0 candidates (candidates.json, base rents) + an alternative point in the Binz industrial core [OSM landuse=industrial,
~500 m west, further from housing] + a 1 km grid around Binz. Writes results/compare.csv."""
import csv, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

DET = json.load(open(HERE / "osrm" / "osrm_stats.json"))["all"]["detour_weighted"]
K67 = json.load(open(HERE / "results" / "customers_k67_shift.json"))
cands = json.load(open(m.HERE / "candidates.json"))["candidates"]
sites = [(c["id"], c["lat"], c["lon"], c["location_type"], c["rent_chf_m2_base"]) for c in cands]
sites.append(("S0-BINZ-W (industrial core, [OSM])", 47.36196, 8.51319, "industrial", 150))
for dlat, dlon, lab in ((0.009, 0, "1 km N"), (-0.009, 0, "1 km S"), (0, 0.0133, "1 km E"), (0, -0.0133, "1 km W")):
    sites.append((f"grid BINZ {lab}", 47.3615 + dlat, 8.52 + dlon, "industrial", 150))

rows = []
for sid, la, lo, typ, rent in sites:
    for sc in ("2_shippers", "3_shippers_100eup"):
        for var, cust in (("base", m.load_customers(sc)), ("K6/7 shift", K67[sc]["customers"])):
            r = m.evaluate_location(la, lo, typ, rent, cust, detour_factor=DET)
            bike = sum(x["eup"] for x in r["shift_plan"] if x["type"] == "bike") / r["volume_eup_per_day"]
            rows.append(dict(site=sid, lat=la, lon=lo, rent=rent, customers=sc, variant=var,
                             s0=r["s0_total_excl_main_haul"], lm=r["cost_per_eup"]["last_mile_vehicles"],
                             space=r["cost_per_eup"]["portal_space (loading area)"],
                             road=r["road_ref_per_eup"], mmh=r["max_main_haul_per_eup"],
                             mmh_best=r["max_main_haul_vs_best_road"], km=r["km"]["s0_last_mile"],
                             lt=r["lead_time"]["s0_avg_h"], bike_share=round(bike, 3), veh=json.dumps(r["vehicles"])))
            x = rows[-1]
            print(f"{sid:38s} {sc:18s} {var:10s} S0 {x['s0']:6.1f} LM {x['lm']:5.1f} space {x['space']:4.1f} km {x['km']:6.1f} "
                  f"maxMH {x['mmh']:5.1f} LT {x['lt']} bike {x['bike_share']} {x['veh']}", flush=True)
with open(HERE / "results" / "compare.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
