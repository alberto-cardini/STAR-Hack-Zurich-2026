"""Precalcola gli scenari della demo e scrive out/demo.html con i dati incorporati (funziona offline).
Griglia: distanza consolidation hub -> citta' (30, 50 km) x restock extra (0-5) x ogni prodotto opzionale (si/no).
Uso: python model/demo_data.py [--quick]"""
import json
import sys
from itertools import product
from dataclasses import replace
from pathlib import Path

import osm
from chain import compare, food_on_shared_fleet
from hub import locate
from params import STAFF_COST_H, SYSTEM, Params

OUT = Path(__file__).resolve().parent.parent / "out"
KMS = [30, 50]
STANDALONE = ["parcels", "construction", "auto_parts", "horeca", "institutions"]   # flotta propria dall'hub
GASTRO = ("horeca", "institutions")                        # nella demo una sola voce: gastronomia
SHOWN = ["parcels", "construction", "auto_parts", "gastro"]
OPTIONAL = ["food", *SHOWN]                                # attivabili nella demo; farmacie sempre attive
CATS = ["pharmacy", "food", *SHOWN, "restock"]
RESTOCKS = range(0, 6)
BINS = 96   # quarti d'ora


def timeline(p, morning, waves):
    """Arrivi in hub dalla funicolare e pallet presenti in hub, per quarto d'ora.
    morning: [(partenza giro h, {categoria: EUP})]: il carico arriva distribuito fra l'apertura notturna dell'hub
    e la partenza del giro. waves: [(arrivo h, [(partenza h, EUP)])] = restock farmacie."""
    arr = {k: [0.0] * BINS for k in CATS}
    dep = [0.0] * BINS

    def b(h):
        return min(BINS - 1, max(0, int(h * 4)))

    for start, load in morning:
        slots = list(range(b(min(p.morning_ops_h[0], start)), b(start) + 1))
        for cat, eup in load.items():
            for k in slots:
                arr[cat][k] += eup / len(slots)
        dep[b(start)] += sum(load.values())
    for t_arr, routes in waves:
        for start, eup in routes:
            arr["restock"][b(t_arr)] += eup
            dep[b(max(start, t_arr))] += eup
    occ, level = [], 0.0
    for k in range(BINS):
        level = max(0.0, level + sum(a[k] for a in arr.values()) - dep[k])
        occ.append(round(level, 2))
    return {k: [round(x, 2) for x in v] for k, v in arr.items() if any(v)}, occ


def main(quick=False):
    base = Params(solver_seconds=2 if quick else 4)
    base.products = {k: base.products[k] for k in ("pharmacy", "food", *STANDALONE)}
    pts = {k: osm.load(c["osm"]) for k, c in base.products.items()}
    hub = locate(base, pts, osm.load("industrial"))[0]
    kms = KMS
    restocks = [0, 2] if quick else RESTOCKS
    m2 = base.m2_per_eup_day

    records = []
    for km in kms:
        p = replace(base, road_haul_km=km)
        runs = {n: compare(replace(p, restocks=n), "pharmacy", pts["pharmacy"], hub) for n in restocks}
        ph0, h0, _ = runs[0]
        food = food_on_shared_fleet(p, pts["pharmacy"], pts["food"], hub, h0)
        # prodotti con flotta propria: margine, costi per pallet e giri del mattino
        # ricambi auto: stesso meccanismo dei restock extra delle farmacie (consegne in giornata che oggi non si fanno)
        auto_runs = {n: compare(replace(p, restocks=n), "auto_parts", pts["auto_parts"], hub) for n in restocks}
        alone = {}
        for prod in STANDALONE:
            res, h, _ = auto_runs[0] if prod == "auto_parts" else compare(p, prod, pts[prod], hub)
            alone[prod] = dict(margin=res["morning_margin_day_chf"], eup=res["eup_day"], road=res["road_eup"],
                               cst=res["road_eup"] - res["max_main_haul_eup"], trucks=res["road_trucks"],
                               routes=[(rt["start_s"] / 3600, {"gastro" if prod in GASTRO else prod: rt["eup"]}) for rt in h["routes"]])
        alone["food"] = dict(margin=food["max_main_haul_eup"] * food["food_eup_day"], eup=food["food_eup_day"],
                             road=food["road_eup"], cst=food["road_eup"] - food["max_main_haul_eup"],
                             trucks=food["road_trucks"], routes=[])
        g = [alone.pop(k) for k in GASTRO]   # ristoranti/bar + ospedali/mense: somme, costi per pallet pesati sugli EUP
        eup = sum(x["eup"] for x in g)
        alone["gastro"] = dict(margin=sum(x["margin"] for x in g), eup=eup, trucks=sum(x["trucks"] for x in g),
                               routes=[r for x in g for r in x["routes"]],
                               **{c: sum(x[c] * x["eup"] for x in g) / eup for c in ("road", "cst")})
        for n in restocks:
            ph, h, _ = runs[n]
            ar, ah, _ = auto_runs[n]
            # crew in hub durante i restock: una sola persona per farmacie e ricambi, aperta sull'unione delle due
            # fasce; il lavoro di entrambi la occupa, si paga solo il tempo vuoto che resta
            def window(h):
                return p.hub_min_crew * (h[1] + p.restock_ops_extra_h - h[0]) * STAFF_COST_H
            ph_h = p.restock_hours
            au_h = p.products["auto_parts"].get("restock_hours", ph_h)
            ph_work = window(ph_h) - ph["restock_crew_extra_day"]      # lavoro in hub dei restock (CHF)
            au_work = window(au_h) - ar["restock_crew_extra_day"]
            both_idle = max(0.0, window((min(ph_h[0], au_h[0]), max(ph_h[1], au_h[1]))) - ph_work - au_work)
            auto_rs_gain = (ar["restock_gain_day"] + ar["restock_crew_extra_day"] + ph["restock_crew_extra_day"]
                            - both_idle) if n else 0.0
            for flags in product((False, True), repeat=len(OPTIONAL)):
                on = [k for k, f in zip(OPTIONAL, flags) if f]
                morning = [(s, {"pharmacy": a, "food": b}) for s, a, b in food["profile"]] if "food" in on else                     [(rt["start_s"] / 3600, {"pharmacy": rt["eup"]}) for rt in h0["routes"]]
                for k in on:
                    morning += alone[k]["routes"]
                auto = "auto_parts" in on
                waves = h["waves"] + (ah["waves"] if auto else [])
                arr, occ = timeline(p, morning, waves)
                extra = max((len(rts) for _, rts in waves), default=0)   # van dei restock oltre ai giri
                rec = dict(
                    km=km, restocks=n, on=on,
                    margins=dict(pharmacy=ph0["morning_margin_day_chf"], restock=ph["restock_gain_day"] + (auto_rs_gain if auto else 0.0),
                                 **{k: alone[k]["margin"] for k in on}),
                    eups=dict(pharmacy=ph0["eup_day"], restock=ph["restock_eup_day"] + (ar["restock_eup_day"] if auto else 0.0), **{k: alone[k]["eup"] for k in on}),
                    # costo per pallet: camion diretto vs catena CST senza funicolare
                    cost=dict(pharmacy=[ph0["road_eup"], ph0["road_eup"] - ph0["max_main_haul_eup"]],
                              **{k: [alone[k]["road"], alone[k]["cst"]] for k in on}),
                    trucks_avoided=ph0["road_trucks"] + sum(alone[k]["trucks"] for k in on),
                    restock_deliveries=ph["restock_ships_day"] + (ar["restock_ships_day"] if auto else 0),
                    arrivals=arr, occupancy=occ,
                    # magazzino: dimensionato sul picco (max la capacita' oraria della funicolare) + parcheggi
                    storage_m2=round(min(max(occ), SYSTEM["per_hour_dir"]) * m2),
                    parking_m2=round(base.m2_per_vehicle * (len(morning) + extra)),
                )
                rec["margin_day"] = sum(rec["margins"].values())
                # restock come farmacie; edilizia e ricambi lavorano 250 giorni, gli altri 300
                rec["margin_year"] = sum(v * base.products["pharmacy" if k == "restock" else GASTRO[0] if k == "gastro" else k]["days_per_year"]
                                         for k, v in rec["margins"].items())
                rec["eup_day"] = sum(rec["eups"].values())
                records.append(rec)
        print(f"{km} km fatto", flush=True)

    data = dict(records=records, hub=hub["name"] or hub["id"], hub_zone=hub["zone"], m2_per_eup=m2,
                funicular_per_day=SYSTEM["per_day"], funicular_per_hour=SYSTEM["per_hour_dir"],
                optional=OPTIONAL, poi={k: len(v) for k, v in pts.items()}, kms=kms, restocks=list(restocks))
    OUT.mkdir(exist_ok=True)
    tpl = (Path(__file__).parent / "demo_template.html").read_text(encoding="utf-8")
    (OUT / "demo.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data)), encoding="utf-8")
    print(f"Scritto {OUT / 'demo.html'} ({len(records)} scenari)")


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
