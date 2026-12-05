"""Demo "what-if": uno slider per ogni assunzione delle sensitivita', margine ed emissioni STIMATI.
Ogni assunzione ha 2-3 punti calcolati (out/sensitivity.csv, una alla volta). Nella pagina l'effetto di ogni slider
si interpola linearmente fra quei punti e gli effetti si SOMMANO (stima al primo ordine: niente interazioni).
I restock al giorno vengono invece dalla griglia esatta della demo (out/demo_data.json, 50 km, tutto attivo).
Uso: python model/whatif_data.py  (dopo sensitivity.py, demo_data.py e hubs.py) -> out/whatif.html, out/whatif_data.json"""
import csv
import json
from pathlib import Path

from demo_data import OPTIONAL, OUT

PRODS = ["pharmacy", "food", "parcels", "construction", "auto_parts", "gastro", "restock"]
# come mostrare il valore di ogni slider: niente "× base", il numero vero o la variazione in %
PCT = dict(t="pct")


def ab(unit, dec):
    return dict(t="abs", unit=unit, dec=dec)


def mp(*parts):   # livelli 0 / 0.5 / 1 -> valori reali, interpolati
    return dict(t="map", parts=[dict(ys=ys, unit=u, dec=d) for ys, u, d in parts])


DISPLAY = {"4": PCT, "17": PCT, "1": PCT, "2": PCT, "19": PCT,
           "5": ab("km", 0), "6": ab("km/h", 0), "13": ab("km/h", 0), "12": ab("", 2), "14": ab("h", 2),
           "10": ab("", 1), "7": ab("min", 1), "8": ab("min", 1), "15": ab("min", 1), "3": ab("CHF/h", 2),
           "21": ab("persone", 1), "18": ab("%", 0), "22": ab("min", 0), "23": ab("h", 1), "24": ab("h", 1),
           # forchetta A [CST 4] senza personale ed edificio: 1.75 - 4.80 CHF a movimento
           "16": mp(([1.75, 3.275, 4.80], "CHF a movimento", 2)),
           "9": mp(([110, 130, 150], "CHF/m²", 0), ([4, 5, 8], "m² a pallet", 1)),
           "20": mp(([30, 40, 60], "m² a veicolo", 0), ([1500, 2500, 5000], "CHF/anno ricarica", 0)),
           "11": mp(([15, 30, 45], "% richieste", 0), ([30, 50, 70], "CHF a consegna", 0))}
DAYS = dict(pharmacy=300, food=300, parcels=300, construction=250, auto_parts=250, gastro=300, restock=300)


def values(r):
    """Per prodotto: [margine CHF/g, pallet/g, CO2 strada kg/g, CO2 CST kg/g]."""
    return {k: [float(r[f"{c}_{k}"]) for c in ("margin", "eup", "co2_road", "co2_cst")] for k in PRODS}


def main():
    rows = list(csv.DictReader(open(OUT / "sensitivity.csv", encoding="utf-8")))
    base = values(rows[0])
    sliders = []
    for test in dict.fromkeys(r["test"] for r in rows[1:]):     # ordine dei casi, senza doppioni
        runs = [r for r in rows if r["test"] == test]
        m = runs[0]
        bx = float(m["base_x"])
        pts = sorted([(bx, base)] + [(float(r["x"]), values(r)) for r in runs], key=lambda t: t[0])
        sliders.append(dict(id=f"s{test}", group=m["group"], label=m["assumption"], base=bx, disp=DISPLAY[test],
                            xs=[x for x, _ in pts], v=[v for _, v in pts]))
    grid = json.loads((OUT / "demo_data.json").read_text(encoding="utf-8"))
    full = [r for r in grid["records"] if r["on"] == OPTIONAL]
    restock = {r["restocks"]: [r["margins"]["restock"], r["eups"]["restock"], *r["co2"]["restock"]] for r in full}
    hubs = json.loads((OUT / "hubs.json").read_text(encoding="utf-8"))
    data = dict(base=base, sliders=sliders, hubs=hubs, restock=[restock[n] for n in sorted(restock)], restock_base=3,
                days=DAYS, prods=PRODS, optional=OPTIONAL, hub=grid["hub"], km=grid["kms"][0])
    (OUT / "whatif_data.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    tpl = (Path(__file__).parent / "whatif_template.html").read_text(encoding="utf-8")
    (OUT / "whatif.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data)), encoding="utf-8")
    print(f"Scritto {OUT / 'whatif.html'} ({len(sliders)} slider)")


if __name__ == "__main__":
    main()
