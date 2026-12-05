"""Fill-rate lever: the 2 h pharmacy window (one trip per vehicle) leaves vehicles 40 % full.
Re-run modello1 with wider windows / small vehicles only, same customers and hub. [CALC]"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import net_model as nm
from chain import compare
from params import capacity_eup

VARS = [("pharmacy", "base 06:00-08:00", {}),
        ("pharmacy", "window 05:00-08:00", {"window": (5.0, 8.0)}),
        ("pharmacy", "window 04:30-08:30", {"window": (4.5, 8.5)}),
        ("pharmacy", "e-vans + bikes only, 05:00-08:00", {"window": (5.0, 8.0), "hub_fleet": ["e-cargo bike", "e-van 3.5t"]}),
        ("parcels", "window 04:30-09:00", {"window": (4.5, 9.0)})]

def run(v):
    prod, label, ov = v
    p = nm.base_params(); hub = json.load(open(nm.HERE / "results" / "hub.json"))
    cfg = dict(p.products[prod], **ov, road_fleet=["diesel van 3.5t", "e-van 3.5t", "diesel truck 18t"])
    q = replace(p, products={**p.products, prod: cfg})
    res, h, r = compare(q, prod, nm.pois_for(prod), hub)
    caps = sum(capacity_eup(rt["vehicle"], cfg) for rt in h["routes"])
    cst = res["lastmile_eup"] + res["handling_eup"] + res["hub_space_eup"] + res["cool_box_eup"]
    return dict(product=prod, variant=label, cst=round(cst, 1), road=round(res["road_eup"], 1),
                delta=round(res["road_eup"] - cst, 1), fill_out=round(res["eup_day"] / caps, 2),
                hub_vehicles=res["hub_vehicles"], road_vehicles=res["road_vehicles"], lead_cst=round(res["hub_lead_min"]))

if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        out = list(ex.map(run, VARS))
    for o in out: print(o)
    json.dump(out, open(nm.HERE / "results" / "fill_variants.json", "w"), indent=1)
