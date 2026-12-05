"""Sensitivita' una alla volta (handbook, regola 7). Base: 50 km, tutti i prodotti, 3 restock al giorno, hub fisso.
Ogni caso cambia UNA assunzione e ricalcola margine, pallet e CO2 per prodotto. I casi girano in parallelo.
Uso: python model/sensitivity.py  ->  out/sensitivity.csv (riscritto a ogni caso finito: un'interruzione non perde dati)"""
import csv
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import replace

import chain
import osm
import params
from chain import compare, food_on_shared_fleet
from demo_data import GASTRO, OUT, auto_restock_gain
from hub import locate
from params import SURCHARGES, VEHICLES, Params

RESTOCKS = 3
OWN_FLEET = ["parcels", "construction", "horeca", "institutions"]   # flotta propria, senza restock
PRODS = ["pharmacy", "food", "parcels", "construction", "auto_parts", "gastro"]
WORKERS = 8


def rc(x):
    """Arrotonda al roll container (0.5 EUP), minimo 1 RC."""
    return max(0.5, round(x * 2) / 2)


def scale_drop(p, f):
    prods = {k: dict(c, eup_per_stop=rc(c["eup_per_stop"] * f)) for k, c in p.products.items()}
    return replace(p, products=prods)


def scale_volume(p, f):
    """Volume x f: piu' (o meno) punti serviti; se sono gia' tutti serviti, piu' pallet per punto."""
    prods = {}
    for k, c in p.products.items():
        share = c["active_share"] * f
        prods[k] = dict(c, active_share=min(1.0, share),
                        eup_per_stop=c["eup_per_stop"] if share <= 1 else rc(c["eup_per_stop"] * share))
    return replace(p, products=prods)


def scale_cool_box(p, f):
    return replace(p, products={k: dict(c, cool_box_chf_eup=c["cool_box_chf_eup"] * f) for k, c in p.products.items()})


def restock_terms(p, prob, fee_ph, fee_auto):
    prods = {k: dict(c) for k, c in p.products.items()}
    prods["auto_parts"]["restock_fee_chf"] = fee_auto
    return replace(p, restock_prob=prob, restock_fee_chf=fee_ph, products=prods)


# shortcut: salario, tariffe veicoli e supplemento freddo sono costanti di modulo; il caso le sostituisce e poi
# le rimette. Funziona perche' ogni caso gira da solo nel suo processo.
@contextmanager
def staff_cost(f):
    old = params.STAFF_COST_H
    params.STAFF_COST_H = chain.STAFF_COST_H = old * f
    try:
        yield
    finally:
        params.STAFF_COST_H = chain.STAFF_COST_H = old


@contextmanager
def fleet_cost(f, diesel):
    """Tariffe km e ore x f dei veicoli diesel (solo strada) o elettrici (solo hub)."""
    old = {k: (v["c_km"], v["c_h"]) for k, v in VEHICLES.items() if v["diesel"] == diesel}
    for k, (km, h) in old.items():
        VEHICLES[k]["c_km"], VEHICLES[k]["c_h"] = km * f, h * f
    try:
        yield
    finally:
        for k, (km, h) in old.items():
            VEHICLES[k]["c_km"], VEHICLES[k]["c_h"] = km, h


@contextmanager
def chilled(x):
    old = SURCHARGES["chilled"]
    SURCHARGES["chilled"] = x
    try:
        yield
    finally:
        SURCHARGES["chilled"] = old


@contextmanager
def nothing():
    yield


def same(p):
    return p


def field(name):
    return lambda x: (lambda p: replace(p, **{name: x}), nothing)


# prova -> (gruppo, assunzione, unita', x base, decimali, [x calcolati], x -> (funzione su Params, contesto))
TESTS = {
    "4": ("Mercato e rete", "Costo reale del camion diretto", "× ASTAG", 1.0, 2, [0.8, 1.2],
          lambda x: (same, lambda: fleet_cost(x, True))),
    "5": ("Mercato e rete", "Distanza stazione di partenza", "km", 50, 0, [30, 70], field("road_haul_km")),
    "17": ("Mercato e rete", "Costo flotta elettrica dell'hub", "× base", 1.0, 2, [0.8, 1.2],
           lambda x: (same, lambda: fleet_cost(x, False))),
    "6": ("Mercato e rete", "Velocità in città", "km/h", 20, 0, [15, 25], field("v_urban_kmh")),
    "13": ("Mercato e rete", "Velocità del camion in autostrada", "km/h", 70, 0, [60, 80], field("v_highway_kmh")),
    "12": ("Mercato e rete", "Tortuosità delle strade", "× linea d'aria", 1.3, 2, [1.2, 1.4], field("circuity")),
    "14": ("Mercato e rete", "Preparazione veicolo per giro", "h", 0.75, 2, [0.5, 1.0], field("vehicle_prep_h")),
    "1": ("Domanda", "Pallet per fermata", "× base", 1.0, 2, [0.5, 1.5], lambda x: (lambda p: scale_drop(p, x), nothing)),
    "2": ("Domanda", "Volume giornaliero", "× base", 1.0, 2, [0.5, 1.5], lambda x: (lambda p: scale_volume(p, x), nothing)),
    "10": ("Domanda", "Mittenti negli stessi giri", "", 1, 0, [2, 3], field("shippers")),
    "7": ("Hub e manipolazioni", "Manipolazione alla stazione di partenza", "min", 0.0, 1, [3.0], field("origin_handling_min")),
    "8": ("Hub e manipolazioni", "Minuti per movimento in hub", "min", 3.0, 1, [2.0, 6.0], field("min_per_move")),
    "15": ("Hub e manipolazioni", "Minuti per scaricare un container", "min", 2.0, 1, [1.0, 4.0],
           field("unload_min_per_container")),
    "16": ("Hub e manipolazioni", "Costi di manipolazione non di personale", "livello CST", 0.5, 2, [0.0, 1.0],
           field("handling_level")),
    "3": ("Hub e manipolazioni", "Salario orario hub", "CHF/h", 36.52, 2, [25.56, 47.48],
          lambda x: (same, lambda: staff_cost(x / 36.52))),
    "21": ("Hub e manipolazioni", "Personale minimo in hub", "persone", 1, 0, [2], field("hub_min_crew")),
    "9": ("Hub e manipolazioni", "Affitto e spazio hub", "livello", 0.5, 2, [0.0, 1.0],
          lambda x: (lambda p: replace(p, rent_level=x, m2_per_eup_day=4.0 if x < 0.5 else 8.0), nothing)),
    "20": ("Hub e manipolazioni", "Parcheggi e ricarica per veicolo", "livello", 0.5, 2, [0.0, 1.0],
           lambda x: (lambda p: replace(p, m2_per_vehicle=30.0 if x < 0.5 else 60.0,
                                        charger_chf_year=1500.0 if x < 0.5 else 5000.0), nothing)),
    "18": ("Catena del freddo", "Supplemento veicolo refrigerato", "%", 20, 0, [10, 30],
           lambda x: (same, lambda: chilled(x / 100))),
    "19": ("Catena del freddo", "Costo box isotermici", "× base", 1.0, 2, [0.5, 2.0],
           lambda x: (lambda p: scale_cool_box(p, x), nothing)),
    "11": ("Restock", "Domanda e ricavo dei restock", "livello", 0.5, 2, [0.0, 1.0],
           lambda x: (lambda p: restock_terms(p, *((0.15, 30.0, 40.0) if x < 0.5 else (0.45, 70.0, 80.0))), nothing)),
    "22": ("Restock", "Sosta in hub prima del giro", "min", 30, 0, [15, 60], field("hub_dwell_min")),
    "23": ("Restock", "Tempo massimo di consegna", "h", 3.0, 1, [2.0, 4.0], field("restock_deadline_h")),
    "24": ("Restock", "Apertura hub dopo l'ultima richiesta", "h", 2.0, 1, [1.0, 3.0], field("restock_ops_extra_h")),
}
# livelli 0 / 1 dei casi composti: 9 = 110 CHF/m2 e 4 m2/pallet / 150 CHF/m2 e 8 m2/pallet;
# 20 = 30 m2 e 1'500 CHF/anno / 60 m2 e 5'000 CHF/anno; 11 = 15%, 30/40 CHF / 45%, 70/80 CHF
CASES = [("0", None)] + [(t, x) for t, spec in TESTS.items() for x in spec[5]]


def evaluate(p, pts, hub):
    """Tutti i prodotti attivi, come la demo: per prodotto margine al giorno, EUP e CO2 [strada, CST] in kg/giorno."""
    hub = dict(hub, rent_m2=p.space_m2_cost(hub["zone"]))      # stesso sito, affitto del caso
    ph, h, _ = compare(p, "pharmacy", pts["pharmacy"], hub)
    ar, ah, _ = compare(p, "auto_parts", pts["auto_parts"], hub)
    food = food_on_shared_fleet(p, pts["pharmacy"], pts["food"], hub, h)
    p0 = replace(p, restocks=0)
    own_h = {k: compare(p0, k, pts[k], hub)[:2] for k in OWN_FLEET}
    own = {k: v[0] for k, v in own_h.items()}
    res = dict(pharmacy=ph, auto_parts=ar, **{k: own[k] for k in ("parcels", "construction")})
    margin = {k: r["morning_margin_day_chf"] for k, r in res.items()}
    eup = {k: r["eup_day"] for k, r in res.items()}
    co2 = {k: [r["road_co2_kg_day"], r["hub_co2_kg_day"]] for k, r in res.items()}
    margin["food"], eup["food"] = food["max_main_haul_eup"] * food["food_eup_day"], food["food_eup_day"]
    co2["food"] = [food["road_co2_kg_day"], food["hub_co2_kg_day"]]
    margin["gastro"] = sum(own[k]["morning_margin_day_chf"] for k in GASTRO)
    eup["gastro"] = sum(own[k]["eup_day"] for k in GASTRO)
    co2["gastro"] = [sum(own[k]["road_co2_kg_day"] for k in GASTRO), sum(own[k]["hub_co2_kg_day"] for k in GASTRO)]
    margin["restock"] = ph["restock_gain_day"] + auto_restock_gain(p, ph, ar, p.restocks, params.STAFF_COST_H)
    eup["restock"] = ph["restock_eup_day"] + ar["restock_eup_day"]
    co2["restock"] = [0.0, ph["restock_co2_kg_day"] + ar["restock_co2_kg_day"]]   # oggi non esistono su strada
    row = dict(margin_day=sum(margin.values()), eup_day=sum(eup.values()),
               co2_road_kg_day=sum(v[0] for v in co2.values()), co2_cst_kg_day=sum(v[1] for v in co2.values()))
    for k in PRODS:
        row[f"mh_eup_{k}"] = margin[k] / eup[k] if eup[k] else 0.0   # margine massimo per pallet del giro del mattino
    for k in [*PRODS, "restock"]:
        row[f"margin_{k}"], row[f"eup_{k}"] = margin[k], eup[k]
        row[f"co2_road_{k}"], row[f"co2_cst_{k}"] = co2[k]
    return row


_W = {}


def _init():
    base = Params(solver_seconds=4, road_haul_km=50, restocks=RESTOCKS)
    pts = {k: osm.load(c["osm"]) for k, c in base.products.items()}
    _W.update(base=base, pts=pts, hub=locate(base, pts, osm.load("industrial"))[0])


def run_case(i):
    test, x = CASES[i]
    t = time.time()
    if test == "0":
        fn, ctx = same, nothing
    else:
        fn, ctx = TESTS[test][6](x)
    with ctx():
        r = evaluate(fn(_W["base"]), _W["pts"], _W["hub"])
    if test == "0":
        meta = dict(group="", assumption="base", unit="", base_x="", dec="", x="")
    else:
        g, what, unit, bx, dec, _, _ = TESTS[test]
        meta = dict(group=g, assumption=what, unit=unit, base_x=bx, dec=dec, x=x)
    return i, dict(test=test, **meta, **r, seconds=round(time.time() - t))


def write(rows, path):
    done = [rows[i] for i in sorted(rows)]
    base = rows.get(0)
    for r in done:
        r["delta_pct"] = 100 * (r["margin_day"] / base["margin_day"] - 1) if base else ""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(done[0]))
        w.writeheader()
        w.writerows(done)


def main():
    path, rows = OUT / "sensitivity.csv", {}
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(WORKERS, initializer=_init) as ex:
        futs = [ex.submit(run_case, i) for i in range(len(CASES))]
        for f in as_completed(futs):
            i, r = f.result()
            rows[i] = r
            write(rows, path)
            print(f"[{len(rows):2d}/{len(CASES)}] {r['test']:>2} {r['assumption'][:38]:38s} {r['x']!s:6s} "
                  f"margine {r['margin_day']:8.0f} CHF/g  CO2 {r['co2_road_kg_day']:6.0f} -> {r['co2_cst_kg_day']:4.0f} kg/g "
                  f"({r['seconds']}s)", flush=True)
    print(f"Scritto {path}")


if __name__ == "__main__":
    main()
