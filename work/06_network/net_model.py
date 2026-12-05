"""
CST network layer: per-product road vs CST cost per EUP, hourly funicular occupancy (both directions),
return flows / backhaul, last-mile fill rates. Engine = the team's modello1 (work/modello1/model), imported
read-only; nothing in modello1 is edited. Food flows (bakery chain, F&V wholesaler, gastro supplies) are added as
extra product configs on modello1, with the customer points of work/02_scenarios/S0/customers_base.json.

Basis: modello1 COST basis everywhere (ASTAG rates incl. driver, legal +25 % night on the driver share,
congestion 7.28 %, fuel 8 % diesel, +20 % temperature-controlled vehicles, handling section A excl. building with
staff 36.52 CHF/h, rent, chargers). Two road comparators per product:
  ref  = CST reference: diesel 18 t trucks only, from the consolidation hub 50 km out
  best = cheapest road fleet the solver finds among diesel van 3.5 t, e-van 3.5 t, diesel 18 t
Tags: [CST] data pack, [ASS] our assumption, [CALC] model output.

python net_model.py  -> results/network.json (used by the demo) + results/products.csv + console tables
"""
import copy
import csv
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                                     # repo root (merge-modelli layout)
M1_MODEL = REPO / "model"                                  # modello1 engine (params, vrp, chain)
M1_DATA = REPO / "data"                                    # OSM caches of modello1 + zh_pois.json
M1 = M1_MODEL
S0C = REPO / "work/02_scenarios/S0/customers_base.json"
sys.path.insert(0, str(M1))

import osm                                        # noqa: E402
from chain import active_stops, compare, run_chain, freight, funicular_min   # noqa: E402
from hub import locate                            # noqa: E402
from params import PRODUCTS, SYSTEM, Params, capacity_eup      # noqa: E402

CAP_H = SYSTEM["per_hour_dir"]                    # [CST 5] 1,800 containers per hour per direction
SOLVER_S = 5

# ------------------------------------------------------------------ extra products (food) [ASS], same keys as modello1
FOOD = {
    "bakery": dict(osm=None, eup_per_stop=2.0, unit_eup=0.5, t_per_eup=0.20, window=(5.0, 7.0),
                   service_fixed_min=6, service_min_per_eup=4, active_share=1.0, days_per_year=300,
                   hub_fleet=["e-cargo bike", "e-van 3.5t", "e-truck 18t"],
                   road_fleet=["diesel van 3.5t", "diesel truck 18t"],
                   chilled_share=0.30, temp_vehicle=False, cool_box_chf_eup=8.0, dangerous_share=0.0,
                   pallet_exchange=False, floor_share=0.0, picks_per_eup=0, services=["by_0800"], hub_night_share=1.0),
    "fv": dict(osm=None, eup_per_stop=1.0, unit_eup=0.5, t_per_eup=0.35, window=(6.0, 10.0),
               service_fixed_min=6, service_min_per_eup=4, active_share=1.0, days_per_year=300,
               hub_fleet=["e-cargo bike", "e-van 3.5t", "e-truck 18t"],
               road_fleet=["diesel van 3.5t", "diesel truck 18t"],
               chilled_share=0.80, temp_vehicle=True, cool_box_chf_eup=8.0, dangerous_share=0.0,
               pallet_exchange=False, floor_share=0.0, picks_per_eup=0, services=["by_1000"], hub_night_share=0.6),
    "gastro": dict(osm=None, eup_per_stop=1.0, unit_eup=0.5, t_per_eup=0.40, window=(8.0, 12.0),
                   service_fixed_min=6, service_min_per_eup=4, active_share=1.0, days_per_year=300,
                   hub_fleet=["e-cargo bike", "e-van 3.5t", "e-truck 18t"],
                   road_fleet=["diesel van 3.5t", "diesel truck 18t"],
                   chilled_share=0.0, temp_vehicle=False, cool_box_chf_eup=0.0, dangerous_share=0.0,
                   pallet_exchange=False, floor_share=0.0, picks_per_eup=0, services=["by_1200"], hub_night_share=0.0),
}
S0_SHIPPER = {"bakery": "A_cafe_bakery_chain", "fv": "B_fruit_veg_wholesaler", "gastro": "C_gastro_supplies"}

LABEL = {"pharmacy": "Pharmacies", "parcels": "Post offices (parcels)", "construction": "Construction sites",
         "bakery": "Bakery chain", "fv": "Fruit & veg wholesaler", "gastro": "Gastro supplies"}
# Return flow per delivered EUP [ASS], collected at the same stops on the delivery tour (backhaul)
RETURNS = {
    "pharmacy": (0.80, "totes, cool boxes, returns and expired medicines (mentor brief: ~80 % of volume comes back)"),
    "parcels": (0.30, "customer returns (~10-15 % of parcels) plus nested empty roll containers"),
    "construction": (0.40, "empty pallets, packaging waste, rented tools and formwork going back"),
    "bakery": (0.50, "empty bread crates and nested roll containers"),
    "fv": (0.40, "empty crates and deposit packaging"),
    "gastro": (0.30, "empty kegs, crates and deposit bottles"),
}
# Extra stop time for a pickup [ASS]: scan + load returns, minutes fixed + per EUP collected
PICK_FIXED_MIN, PICK_MIN_PER_EUP = 2.0, 4.0


def pois_for(prod):
    if prod in S0_SHIPPER:
        cs = json.load(open(S0C))["customers"]
        out, seen = [], set()
        for c in cs:
            if c["shipper"] != S0_SHIPPER[prod]:
                continue
            k = (round(c["lat"], 5), round(c["lon"], 5))
            if k in seen:
                continue
            seen.add(k)
            out.append(dict(id=c.get("id", ""), name=c.get("name", ""), lat=c["lat"], lon=c["lon"]))
        return out
    return osm.load(PRODUCTS[prod]["osm"])


def base_params():
    products = {k: dict(v) for k, v in PRODUCTS.items()}
    for k, v in FOOD.items():
        products[k] = dict(v)
    return Params(solver_seconds=SOLVER_S, products=products)


def hourly(routes, eup_of, when):
    """Spread each route's EUP uniformly over a 1-h slot [t-1, t] (t from `when`) and bucket by clock hour."""
    prof = [0.0] * 24
    for r in routes:
        e = eup_of(r)
        t1 = when(r)
        t0 = t1 - 1.0
        h = math.floor(t0)
        while h < t1:
            a, b = max(t0, h), min(t1, h + 1)
            if b > a:
                prof[h % 24] += e * (b - a)
            h += 1
    return prof


def evaluate(prod):
    p = base_params()
    pts = pois_for(prod)
    hub = json.load(open(HERE / "results" / "hub.json"))
    cfg = p.products[prod]
    # ---- best road (solver chooses among vans and 18 t) and CST chain
    q_best = replace(p, products={**p.products, prod: dict(cfg, road_fleet=["diesel van 3.5t", "e-van 3.5t", "diesel truck 18t"])})
    res, h, r = compare(q_best, prod, pts, hub)
    # ---- CST reference road: 18 t diesel only
    q_ref = replace(p, products={**p.products, prod: dict(cfg, road_fleet=["diesel truck 18t"])})
    r_ref = run_chain(q_ref, prod, pts, (hub["lat"], hub["lon"]), road=True)
    road_ref = freight(q_ref, r_ref, q_ref.products[prod], "cost") / r_ref["eup"]
    cst = res["lastmile_eup"] + res["handling_eup"] + res["hub_space_eup"] + res["cool_box_eup"]
    ret_share, ret_why = RETURNS[prod]

    # ---- backhaul: same delivery tours, longer stops (pickups). Feasible on capacity because each stop's pickup
    # (<= 80 % of its drop) is loaded after the drop, so the load never exceeds the departure load.
    pick_cfg = dict(cfg, service_fixed_min=cfg["service_fixed_min"] + PICK_FIXED_MIN,
                    service_min_per_eup=cfg["service_min_per_eup"] + PICK_MIN_PER_EUP * ret_share)
    q_pick = replace(p, products={**p.products, prod: pick_cfg})
    hb = run_chain(q_pick, prod, pts, (hub["lat"], hub["lon"]), road=False)
    lm_pick = freight(q_pick, hb, pick_cfg, "cost") / hb["eup"]
    q_pick_r = replace(q_best, products={**q_best.products, prod: dict(pick_cfg, road_fleet=q_best.products[prod]["road_fleet"])})
    rb = run_chain(q_pick_r, prod, pts, (hub["lat"], hub["lon"]), road=True)
    road_pick = freight(q_pick_r, rb, q_pick_r.products[prod], "cost") / rb["eup"]
    # returns handled twice at the hub (unload van, load CST container) [rule 5 applied to the reverse flow]
    ret_handling = (p.handling_cost_move(0, p.unload_min_per_container) + p.handling_cost_move(0, p.min_per_move))
    eup = res["eup_day"]
    ret_eup = ret_share * eup
    # incremental cost per RETURN EUP
    cst_ret_incr = (lm_pick - res["lastmile_eup"]) * eup / ret_eup + ret_handling
    road_ret_incr = (road_pick - res["road_eup"]) * eup / ret_eup     # road truck carries them home on its empty leg
    # no backhaul: a separate afternoon collection tour from the hub (same stops, pickups only)
    sep_stops = [(x, min(cfg["eup_per_stop"] * ret_share, 4.0)) for x in active_stops(p, prod, pts)]
    sep_stops = [(x, max(cfg["unit_eup"], round(q * 2) / 2)) for x, q in sep_stops]
    q_sep = replace(p, restock_deadline_h=4.0, products={**p.products, prod: dict(cfg, service_fixed_min=cfg["service_fixed_min"] + PICK_FIXED_MIN)})
    hs = run_chain(q_sep, prod, [x for x, _ in sep_stops], (hub["lat"], hub["lon"]), road=False,
                   wave=dict(t_h=12.0, stops=sep_stops))
    sep_cost = freight(q_sep, hs, q_sep.products[prod], "cost") / max(1e-9, hs["eup"]) + ret_handling

    # ---- fill rates (per trip): out = load / capacity at departure; back = returns / capacity
    def fills(routes, fleet_cfg, back_share):
        caps = [capacity_eup(rt["vehicle"], fleet_cfg) for rt in routes]
        out = sum(rt["eup"] for rt in routes) / max(1e-9, sum(caps))
        return round(out, 3), round(out * back_share, 3)
    hub_out, hub_back = fills(h["routes"], cfg, ret_share)
    road_out, road_back = fills(r["routes"], cfg, ret_share)

    # ---- hourly funicular demand (containers = EUP: 1 container = 1 EUP or 2 roll containers [CST 5])
    fun_h = funicular_min(p) / 60
    dwell_h = p.hub_dwell_min / 60
    # inbound: depart consolidation hub so containers are at the hub `dwell` before the vehicle leaves
    inbound = hourly(h["routes"], lambda rt: rt["eup"], lambda rt: rt["start_s"] / 3600 - dwell_h - fun_h)
    # outbound returns: vehicle back at hub, dwell, then up the funicular within the next hour
    outbound = hourly(h["routes"], lambda rt: rt["eup"] * ret_share,
                      lambda rt: rt["start_s"] / 3600 + rt["span_h"] + dwell_h + 1.0)

    row = dict(
        product=prod, label=LABEL[prod], stops=res["stops"], eup_day=round(eup, 1), eup_per_stop=res["eup_per_stop"],
        road_best=round(res["road_eup"], 2), road_ref=round(road_ref, 2), cst=round(cst, 2),
        cst_lastmile=round(res["lastmile_eup"], 2), cst_handling=round(res["handling_eup"], 2),
        cst_space=round(res["hub_space_eup"], 2), cst_coolbox=round(res["cool_box_eup"], 2),
        delta_best=round(res["road_eup"] - cst, 2), delta_ref=round(road_ref - cst, 2),
        road_best_vehicles=res["road_vehicles"], road_ref_vehicles=str(r_ref["vehicles"]), hub_vehicles=res["hub_vehicles"],
        lead_road_min=round(res["road_lead_min"]), lead_cst_min=round(res["hub_lead_min"]),
        co2_road=round(res["road_co2_kg_eup"], 2), co2_cst=round(res["hub_co2_kg_eup"], 3),
        ret_share=ret_share, ret_why=ret_why, ret_eup_day=round(ret_eup, 1),
        ret_cost_cst_backhaul=round(cst_ret_incr, 2), ret_cost_road_backhaul=round(road_ret_incr, 2),
        ret_cost_cst_separate=round(sep_cost, 2), ret_handling=round(ret_handling, 2),
        fill_hub_out=hub_out, fill_hub_back=hub_back, fill_road_out=road_out, fill_road_back=road_back,
        hub_trips=len(h["routes"]), road_trips=len(r["routes"]),
        inbound=[round(x, 2) for x in inbound], outbound=[round(x, 2) for x in outbound],
        unserved=res["unserved"], window=list(cfg["window"]),
    )
    return row


def main():
    (HERE / "results").mkdir(exist_ok=True)
    p = base_params()
    order = ["pharmacy", "parcels", "construction", "bakery", "fv", "gastro"]
    pois = {k: pois_for(k) for k in order}
    # one network hub for all six flows (modello1 locate: equity filter + lot size + rent + Daganzo haul)
    hub, rows, area = locate(p, pois, osm.load("industrial"))
    hub = {k: hub[k] for k in ("id", "name", "lat", "lon", "zone", "rent_m2")}
    hub["area_m2_all_products"] = round(area)
    json.dump(hub, open(HERE / "results" / "hub.json", "w"), indent=1)
    print("hub", hub)
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(evaluate, order))
    for r in res:
        print(f"{r['label']:24} EUP/d {r['eup_day']:6.1f}  road best {r['road_best']:6.1f}  ref {r['road_ref']:6.1f}  "
              f"CST {r['cst']:6.1f}  delta {r['delta_best']:6.1f}/{r['delta_ref']:6.1f}  ret {r['ret_eup_day']:5.1f} "
              f"ret cost cst {r['ret_cost_cst_backhaul']:5.1f} road {r['ret_cost_road_backhaul']:5.1f} sep {r['ret_cost_cst_separate']:5.1f} "
              f"fill hub {r['fill_hub_out']}/{r['fill_hub_back']} road {r['fill_road_out']}/{r['fill_road_back']} "
              f"hub {r['hub_vehicles']} road {r['road_best_vehicles']} unserved {r['unserved']}")
    json.dump(dict(hub=hub, products=res, cap_h=CAP_H, per_day_system=SYSTEM["per_day"],
                   funicular_min=round(funicular_min(p), 1)), open(HERE / "results" / "network.json", "w"), indent=1)
    keys = [k for k in res[0] if k not in ("inbound", "outbound")]
    with open(HERE / "results" / "products.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore"); w.writeheader(); w.writerows(res)


if __name__ == "__main__":
    main()
