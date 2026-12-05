"""Sensitivita' una alla volta (handbook, regola 7). Base: 50 km, tutti i prodotti, 3 restock al giorno, hub fisso.
Ogni caso cambia UNA assunzione e ricalcola margine al giorno e margine massimo per pallet per prodotto.
Uso: python model/sensitivity.py  ->  out/sensitivity.csv (scritto dopo ogni run: un'interruzione non perde i dati)"""
import csv
import time
from contextlib import contextmanager
from dataclasses import replace

import chain
import osm
import params
from chain import compare, food_on_shared_fleet
from demo_data import GASTRO, OUT, auto_restock_gain
from hub import locate
from params import VEHICLES, Params

RESTOCKS = 3
OWN_FLEET = ["parcels", "construction", "horeca", "institutions"]   # flotta propria, senza restock
PRODS = ["pharmacy", "food", "parcels", "construction", "auto_parts", "gastro"]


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


def restock_terms(p, prob, fee_ph, fee_auto):
    prods = {k: dict(c) for k, c in p.products.items()}
    prods["auto_parts"]["restock_fee_chf"] = fee_auto
    return replace(p, restock_prob=prob, restock_fee_chf=fee_ph, products=prods)


@contextmanager
def staff_cost(f):
    # shortcut: il salario e' una costante di modulo; la si sostituisce per la durata del caso
    old = params.STAFF_COST_H
    params.STAFF_COST_H = chain.STAFF_COST_H = old * f
    try:
        yield
    finally:
        params.STAFF_COST_H = chain.STAFF_COST_H = old


@contextmanager
def road_cost(f):
    """Tariffe dei veicoli diesel x f: sono solo sul lato strada (la flotta hub e' elettrica)."""
    old = {k: (v["c_km"], v["c_h"]) for k, v in VEHICLES.items() if v["diesel"]}
    for k, (km, h) in old.items():
        VEHICLES[k]["c_km"], VEHICLES[k]["c_h"] = km * f, h * f
    try:
        yield
    finally:
        for k, (km, h) in old.items():
            VEHICLES[k]["c_km"], VEHICLES[k]["c_h"] = km, h


@contextmanager
def nothing():
    yield


def same(p):
    return p


# (prova, assunzione, valore, funzione su Params, contesto)
CASES = [("0", "base", "50 km, 20 km/h, 3 restock", same, nothing)]
CASES += [("1", "pallet per fermata", f"x{f}", lambda p, f=f: scale_drop(p, f), nothing) for f in (0.5, 1.5)]
CASES += [("2", "volume giornaliero", f"x{f}", lambda p, f=f: scale_volume(p, f), nothing) for f in (0.5, 1.5)]
CASES += [("3", "salario orario hub", f"{36.52 * f:.2f} CHF/h", same, lambda f=f: staff_cost(f)) for f in (0.7, 1.3)]
CASES += [("4", "costo camion diretto (diesel)", f"x{f}", same, lambda f=f: road_cost(f)) for f in (0.8, 1.2)]
CASES += [("5", "distanza stazione di partenza", f"{km} km", lambda p, km=km: replace(p, road_haul_km=km), nothing)
          for km in (30, 70)]
CASES += [("6", "velocita' in citta'", f"{v} km/h", lambda p, v=v: replace(p, v_urban_kmh=v), nothing) for v in (15, 25)]
CASES += [("7", "manipolazione alla partenza", "+1 movimento (3 min)",
           lambda p: replace(p, origin_handling_min=3.0), nothing)]
CASES += [("8", "minuti per movimento", f"{m} min", lambda p, m=m: replace(p, min_per_move=m), nothing) for m in (2, 6)]
CASES += [("9", "affitto e spazio hub", lab, lambda p, lv=lv, m=m: replace(p, rent_level=lv, m2_per_eup_day=m), nothing)
          for lab, lv, m in (("110 CHF/m2, 4 m2/pallet", 0.0, 4.0), ("150 CHF/m2, 8 m2/pallet", 1.0, 8.0))]
CASES += [("10", "mittenti negli stessi giri", f"{n}", lambda p, n=n: replace(p, shippers=n), nothing) for n in (2, 3)]
CASES += [("11", "restock: probabilita' e ricavo", lab, lambda p, a=a: restock_terms(p, *a), nothing)
          for lab, a in (("15%, 30/40 CHF", (0.15, 30.0, 40.0)), ("45%, 70/80 CHF", (0.45, 70.0, 80.0)))]


def evaluate(p, pts, hub):
    """Tutti i prodotti attivi, come la demo: margini al giorno, EUP e margine massimo per pallet per prodotto."""
    hub = dict(hub, rent_m2=p.space_m2_cost(hub["zone"]))      # stesso sito, affitto del caso
    ph, h, _ = compare(p, "pharmacy", pts["pharmacy"], hub)
    ar, _, _ = compare(p, "auto_parts", pts["auto_parts"], hub)
    food = food_on_shared_fleet(p, pts["pharmacy"], pts["food"], hub, h)
    p0 = replace(p, restocks=0)
    own = {k: compare(p0, k, pts[k], hub)[0] for k in OWN_FLEET}
    res = dict(pharmacy=ph, auto_parts=ar, **{k: own[k] for k in ("parcels", "construction")})
    margin = {k: r["morning_margin_day_chf"] for k, r in res.items()}
    eup = {k: r["eup_day"] for k, r in res.items()}
    margin["food"], eup["food"] = food["max_main_haul_eup"] * food["food_eup_day"], food["food_eup_day"]
    margin["gastro"] = sum(own[k]["morning_margin_day_chf"] for k in GASTRO)
    eup["gastro"] = sum(own[k]["eup_day"] for k in GASTRO)
    margin["restock"] = ph["restock_gain_day"] + auto_restock_gain(p, ph, ar, p.restocks, params.STAFF_COST_H)
    eup["restock"] = ph["restock_eup_day"] + ar["restock_eup_day"]
    row = dict(margin_day=sum(margin.values()), eup_day=sum(eup.values()))
    row["margin_eup_avg"] = row["margin_day"] / row["eup_day"]
    for k in PRODS:
        row[f"mh_eup_{k}"] = margin[k] / eup[k] if eup[k] else 0.0   # margine massimo per pallet del giro del mattino
    for k in [*PRODS, "restock"]:
        row[f"margin_{k}"], row[f"eup_{k}"] = margin[k], eup[k]
    return row


def main():
    base = Params(solver_seconds=4, road_haul_km=50, restocks=RESTOCKS)
    pts = {k: osm.load(c["osm"]) for k, c in base.products.items()}
    hub = locate(base, pts, osm.load("industrial"))[0]
    rows, path = [], OUT / "sensitivity.csv"
    OUT.mkdir(exist_ok=True)
    for test, what, value, fn, ctx in CASES:
        t = time.time()
        with ctx():
            r = evaluate(fn(base), pts, hub)
        r = dict(test=test, assumption=what, value=value, **r)
        if rows:
            r["delta_margin_day"] = r["margin_day"] - rows[0]["margin_day"]
            r["delta_pct"] = 100 * r["delta_margin_day"] / rows[0]["margin_day"]
        else:
            r["delta_margin_day"] = r["delta_pct"] = 0.0
        rows.append(r)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"[{test:>2}] {what:32s} {value:26s} margine {r['margin_day']:8.0f} CHF/g ({r['delta_pct']:+5.1f}%)  "
              f"media {r['margin_eup_avg']:5.1f} CHF/pallet  EUP {r['eup_day']:5.0f}  ({time.time() - t:.0f}s)", flush=True)
    print(f"Scritto {path}")


if __name__ == "__main__":
    main()
