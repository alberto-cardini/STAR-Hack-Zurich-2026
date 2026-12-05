"""Precalcola gli scenari della demo e scrive out/demo.html con i dati incorporati (funziona offline).
Griglia: distanza consolidation hub -> citta' (10-50 km) x restock extra (0-5) x alimenti (si/no).
Uso: python model/demo_data.py [--quick]"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import osm
from chain import compare, food_on_shared_fleet
from hub import locate
from params import SYSTEM, Params

OUT = Path(__file__).resolve().parent.parent / "out"
KMS = [10, 20, 30, 40, 50]
RESTOCKS = range(0, 6)
BINS = 96   # quarti d'ora


def timeline(p, morning, waves):
    """Arrivi in hub dalla funicolare e pallet presenti in hub, per quarto d'ora.
    morning: [(partenza giro h, EUP farmacie, EUP alimenti)]: il carico arriva distribuito fra l'apertura
    notturna dell'hub e la partenza del giro. waves: [(arrivo h, [(partenza h, EUP)])]."""
    arr = {"pharmacy": [0.0] * BINS, "food": [0.0] * BINS, "restock": [0.0] * BINS}
    dep = [0.0] * BINS

    def b(h):
        return min(BINS - 1, max(0, int(h * 4)))

    for start, ph, fd in morning:
        lo = min(p.morning_ops_h[0], start)
        slots = list(range(b(lo), b(start) + 1))
        for k in slots:
            arr["pharmacy"][k] += ph / len(slots)
            arr["food"][k] += fd / len(slots)
        dep[b(start)] += ph + fd
    for t_arr, routes in waves:
        for start, eup in routes:
            arr["restock"][b(t_arr)] += eup
            dep[b(max(start, t_arr))] += eup
    occ, level = [], 0.0
    for k in range(BINS):
        level = max(0.0, level + arr["pharmacy"][k] + arr["food"][k] + arr["restock"][k] - dep[k])
        occ.append(round(level, 2))
    return {k: [round(x, 2) for x in v] for k, v in arr.items()}, occ


def main(quick=False):
    base = Params(solver_seconds=2 if quick else 4)
    base.products = {k: base.products[k] for k in ("pharmacy", "food")}
    pts = {k: osm.load(c["osm"]) for k, c in base.products.items()}
    hub = locate(base, pts, osm.load("industrial"))[0]
    kms = [10, 50] if quick else KMS
    restocks = [0, 2] if quick else RESTOCKS
    m2 = base.m2_per_eup_day

    records = []
    for km in kms:
        p = replace(base, road_haul_km=km)
        runs = {n: compare(replace(p, restocks=n), "pharmacy", pts["pharmacy"], hub) for n in restocks}
        ph0, h0, _ = runs[0]
        food = food_on_shared_fleet(p, pts["pharmacy"], pts["food"], hub, h0)
        food_margin = food["max_main_haul_eup"] * food["food_eup_day"]
        for n in restocks:
            ph, h, _ = runs[n]
            for with_food in (False, True):
                morning = food["profile"] if with_food else [(rt["start_s"] / 3600, rt["eup"], 0.0) for rt in h0["routes"]]
                arr, occ = timeline(p, morning, h["waves"])
                peak = max(occ)
                # veicoli ricoverati in hub: giri del mattino + van/bici in piu' dei restock [m2_per_vehicle]
                extra = max((len(rts) for _, rts in h["waves"]), default=0)
                parking = round(base.m2_per_vehicle * (len(morning) + extra))
                rec = dict(
                    km=km, restocks=n, food=with_food,
                    pharmacy_margin=ph0["morning_margin_day_chf"], restock_gain=ph["restock_gain_day"],
                    food_margin=food_margin if with_food else 0.0,
                    eup_pharmacy=ph0["eup_day"], eup_restock=ph["restock_eup_day"],
                    eup_food=food["food_eup_day"] if with_food else 0.0,
                    ph_road_eup=ph0["road_eup"],
                    ph_cst_eup=ph0["road_eup"] - ph0["max_main_haul_eup"],
                    food_road_eup=food["road_eup"] if with_food else None,
                    food_cst_eup=(food["road_eup"] - food["max_main_haul_eup"]) if with_food else None,
                    trucks_avoided=ph0["road_trucks"] + (food["road_trucks"] if with_food else 0),
                    restock_deliveries=ph["restock_ships_day"],
                    arrivals=arr, occupancy=occ,
                    # magazzino: dimensionato sul picco (max la capacita' oraria della funicolare) + parcheggi
                    storage_m2=round(min(peak, SYSTEM["per_hour_dir"]) * m2), parking_m2=parking,
                )
                rec["margin_day"] = rec["pharmacy_margin"] + rec["restock_gain"] + rec["food_margin"]
                rec["eup_day"] = rec["eup_pharmacy"] + rec["eup_restock"] + rec["eup_food"]
                records.append(rec)
        print(f"{km} km fatto", flush=True)

    data = dict(records=records, hub=hub["name"] or hub["id"], hub_zone=hub["zone"], m2_per_eup=m2,
                funicular_per_day=SYSTEM["per_day"], funicular_per_hour=SYSTEM["per_hour_dir"],
                days=base.products["pharmacy"]["days_per_year"], kms=kms, restocks=list(restocks))
    OUT.mkdir(exist_ok=True)
    tpl = (Path(__file__).parent / "demo_template.html").read_text(encoding="utf-8")
    (OUT / "demo.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data)), encoding="utf-8")
    print(f"Scritto {OUT / 'demo.html'} ({len(records)} scenari)")


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
