"""Caso base (50 km, 3 restock, tutti i prodotti) per tre siti dell'hub: quello scelto (city edge), uno in centro e
uno in periferia. Per ognuno: margine, pallet e CO2 per prodotto.
Uso: python model/hubs.py  ->  out/hubs.json"""
import json
from concurrent.futures import ProcessPoolExecutor

import osm
from demo_data import OUT
from hub import locate
from params import Params
from sensitivity import PRODS, RESTOCKS, evaluate

# (etichetta, come trovarlo fra i candidati OSM)
SITES = [("Schlachthofareal (city edge, scelto)", lambda r, rows: r is rows[0]),
         ("Swissmill (centro)", lambda r, rows: r["name"] == "Swissmill"),
         ("Periferia ovest (Dietikon)", lambda r, rows: r["id"] == "way/159322174")]


def run(i):
    p = Params(solver_seconds=4, road_haul_km=50, restocks=RESTOCKS)
    pts = {k: osm.load(c["osm"]) for k, c in p.products.items()}
    rows = locate(p, pts, osm.load("industrial"))[1]
    label, pick = SITES[i]
    site = next(r for r in rows if pick(r, rows))
    r = evaluate(p, pts, site)
    vals = {k: [r[f"margin_{k}"], r[f"eup_{k}"], r[f"co2_road_{k}"], r[f"co2_cst_{k}"]] for k in [*PRODS, "restock"]}
    print(f"{label}: margine {r['margin_day']:.0f} CHF/g", flush=True)
    return dict(label=label, name=site["name"] or site["id"], zone=site["zone"], lat=site["lat"], lon=site["lon"],
                rent_m2=site["rent_m2"], site_m2=site["site_m2"], d_max_km=site["d_max_km"], base=vals)


def main():
    with ProcessPoolExecutor(len(SITES)) as ex:
        hubs = list(ex.map(run, range(len(SITES))))
    (OUT / "hubs.json").write_text(json.dumps(hubs), encoding="utf-8")
    print(f"Scritto {OUT / 'hubs.json'}")


if __name__ == "__main__":
    main()
