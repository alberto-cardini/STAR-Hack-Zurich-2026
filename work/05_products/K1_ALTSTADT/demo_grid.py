"""
Pre-compute the scenario grid for the interactive demo (S0 portal at HB, Kreis 1 customers).
Every cell is one call of the team's s0_model.evaluate_location (unchanged), road = its own road_baseline
(real hops x 1.5). Output: demo_grid.json (compact arrays) used by the demo page.
"""
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0, str(WORK / "02_scenarios" / "S0"))
sys.path.insert(0, str(WORK / "01_data"))

CUST = json.load(open(HERE / "customers_kreis1.json"))["customers"]
PORTAL = (47.3805, 8.5325, "inner_city", 230)   # HB_c, S0 validation corrected point (SBB yard strip)

AXES = dict(
    mix=[1, 2, 3, 4, 5, 6, 7],                 # bitmask PHARMA=1, POST=2, CAFE=4
    pharma=[0.25, 0.5, 0.75, 1.0],             # EUP per normal pharmacy (high-turnover sites x2)
    km=[20, 30, 40, 50, 60, 75],               # consolidation hub -> city (main haul AND road truck)
    roll=[0, 1],                               # 0 = Euro-pallet, 2 handling steps; 1 = roll containers, 1 step
    passive=[0, 1],                            # 0 = +20 % chilled vehicle; 1 = insulated covers
    level=["low", "mid", "high"],              # CST handling cost range
    staff=[0, 1],                              # 0 = cost 36.51 CHF/h [CST]; 1 = market 94 CHF/h [CST Citytrans]
    permit=[0, 1],                             # road trucks exempt from the 22-05 night ban
    truck75=[0, 1],                            # 0 = CST vehicles only (bike, e-van, 18 t e); 1 = + own 7.5 t e-truck
)
SH = {1: "PHARMA", 2: "POST", 4: "CAFE"}
KEYS = ["chain", "road_ref", "road_best", "h_rate", "h_staff", "h_chill", "h_space", "h_bays", "lm_time",
        "lm_dist", "lm_chill", "lm_night", "lm_cong", "cool", "lt_chain", "lt_road", "co2_chain", "co2_road",
        "eup", "drivers", "workers", "bikes", "vans", "trucks", "road_tours", "late"]


def customers(mix, pharma):
    out = []
    for c in CUST:
        bit = {v: k for k, v in SH.items()}[c["shipper"]]
        if not mix & bit:
            continue
        c = dict(c, kg_per_eup=c["eup_weight_kg"])
        if c["shipper"] == "PHARMA":
            c["eup_per_day"] = pharma * (2 if c["eup_per_day"] >= 1.0 else 1)
        out.append(c)
    return out


def cell(args):
    import s0_model as m
    mix, pharma, km, roll, passive, level, staff, permit, truck75 = args
    over = dict(detour_factor=1.5, main_haul_km=km, road_distance_km=km,
                handling_mode="roll" if roll else "pallet", chilled_mode="passive" if passive else "vehicle",
                handling_level=level, staff_rate_h=94.0 if staff else m.P0["staff_rate_h"],
                road_night_ban_exempt=bool(permit))
    if not truck75:
        over["vehicles_allowed"] = ("bike", "evan", "etruck18")
    cs = customers(mix, pharma)
    r = m.evaluate_location(PORTAL[0], PORTAL[1], PORTAL[2], PORTAL[3], cs, **over)
    c = r["cost_per_eup"]; lm = r["last_mile_breakdown_per_eup"]
    g = lambda suffix: sum(v for k, v in lm.items() if k.endswith(suffix))
    veh = r["vehicles"]
    vals = [r["s0_total_excl_main_haul"], r["road_ref_per_eup"], r["road_best_per_eup"],
            c["portal_handling_rate (equipment, energy, IT, admin, reserve)"], c["portal_staff (bottom-up)"],
            c["portal_chilled_handling"], c["portal_space (loading area)"], c["portal_bays_chargers_fleet_parking"],
            g(": time"), g(": distance"), g(": chilled"), g(": night"), g(": congestion"), c["passive_cooling_boxes"],
            r["lead_time"]["s0_avg_h"], r["lead_time"]["road_avg_h"], r["co2_kg_per_eup"]["s0"], r["co2_kg_per_eup"]["road"],
            sum(x["eup_per_day"] for x in cs), r["staff"]["drivers_riders"], r["staff"]["portal_peak_workers"],
            veh.get("bike", 0), veh.get("evan", 0), veh.get("etruck75", 0) + veh.get("etruck18", 0),
            r["km"]["road_truck_tours"], r["late_eup_in_plan"]]
    return [round(float(v), 2) for v in vals]


if __name__ == "__main__":
    grid = list(itertools.product(*AXES.values()))
    t = time.time()
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(cell, grid, chunksize=64))
    print(len(res), "cells in", round(time.time() - t), "s")
    json.dump(dict(axes=AXES, keys=KEYS, rows=res), open(HERE / "demo_grid.json", "w"), separators=(",", ":"))
