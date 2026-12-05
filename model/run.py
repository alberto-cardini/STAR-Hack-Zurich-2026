"""Pipeline: POI OSM -> posizione hub -> VRPTW hub e road -> costo/EUP, max main haul, scenari.
Uso: python model/run.py [--quick] [--products pharmacy,parcels,construction]   (default: pharmacy,food; output in out/)"""
import csv
import json
import sys
from dataclasses import replace
from pathlib import Path

import osm
from chain import compare, food_on_shared_fleet
from hub import locate
from params import PRODUCTS, SURCHARGES, Params

OUT = Path(__file__).resolve().parent.parent / "out"
COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#9a6324", "#000075", "#808000"]


def write_csv(path, rows, keys=None):
    keys = keys or list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def write_map(path, pois, cands, hub, routes):
    data = dict(
        pois=[dict(p=k, lat=x["lat"], lon=x["lon"], n=x["name"]) for k, pts in pois.items() for x in pts],
        cands=[dict(lat=c["lat"], lon=c["lon"], n=c["name"] or c["id"], ok=c["eligible"],
                    t=f'{c["zone"]}, {c["rent_m2"]:.0f} CHF/m2, d_max {c["d_max_km"]:.1f} km, '
                      f'{c["annual_chf"] / 1000:.0f} kCHF/anno, lotto {c["site_m2"]} m2') for c in cands],
        hub=dict(lat=hub["lat"], lon=hub["lon"]),
        routes=[dict(c=COLORS[i % len(COLORS)], v=r["v"], pts=r["pts"]) for i, r in enumerate(routes)],
    )
    path.write_text("""<!DOCTYPE html><html><head><meta charset="utf-8"><title>CST Zurigo: hub e giri</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{height:100%;margin:0}</style></head><body><div id="m"></div><script>
const D=""" + json.dumps(data) + """;
const m=L.map('m').setView([D.hub.lat,D.hub.lon],13);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'&copy; OpenStreetMap'}).addTo(m);
D.cands.forEach(c=>L.circleMarker([c.lat,c.lon],{radius:4,color:c.ok?'#2a9d8f':'#aaa'}).bindTooltip(c.n+': '+c.t).addTo(m));
D.routes.forEach(r=>L.polyline(r.pts,{color:r.c,weight:3,opacity:.8}).bindTooltip(r.v).addTo(m));
D.pois.forEach(p=>L.circleMarker([p.lat,p.lon],{radius:5,color:p.p=='parcels'?'#f4a261':'#264653',fillOpacity:.9})
  .bindTooltip(p.p+': '+p.n).addTo(m));
L.marker([D.hub.lat,D.hub.lon]).bindPopup('Distribution hub').addTo(m);
</script></body></html>""", encoding="utf-8")


# scenari di sensitivita': (prodotto, etichetta, modifiche alla config del prodotto, n. mittenti)
SWEEPS = [
    ("pharmacy", "1 restock extra", {}, 1, 1),
    ("pharmacy", "2 restock extra", {}, 1, 2),
    ("pharmacy", "3 restock extra", {}, 1, 3),
    ("pharmacy", "4 restock extra", {}, 1, 4),
    ("pharmacy", "5 restock extra", {}, 1, 5),
    ("pharmacy", "2 grossisti", {}, 2),
    ("pharmacy", "3 grossisti", {}, 3),
    ("pharmacy", "freddo 5%", {"chilled_share": 0.05}, 1),
    ("pharmacy", "freddo 20%", {"chilled_share": 0.20}, 1),
    ("pharmacy", "senza GDP veicolo", {"temp_vehicle": False}, 1),
    ("pharmacy", "1 EUP/farmacia", {"eup_per_stop": 1.0}, 1),
    ("parcels", "3 mittenti", {}, 3),
    ("parcels", "road 40t", {"road_fleet": ["diesel truck 18t", "diesel semi 40t"]}, 1),
    ("construction", "3 mittenti", {}, 3),
    ("construction", "60% cantieri", {"active_share": 0.6}, 1),
    ("construction", "road 40t", {"road_fleet": ["diesel truck 18t", "diesel semi 40t"]}, 1),
]


def main(quick=False, only=("pharmacy",)):
    OUT.mkdir(exist_ok=True)
    p = Params(solver_seconds=3 if quick else 10)
    p.products = {k: v for k, v in p.products.items() if k in only}
    pois = {prod: osm.load(cfg["osm"]) for prod, cfg in p.products.items()}
    cands = osm.load("industrial")
    hub, rows, area = locate(p, pois, cands)
    write_csv(OUT / "hub_candidates.csv", rows,
              ["id", "name", "lat", "lon", "zone", "rent_m2", "market_rent_m2", "build_m2", "site_m2", "d_max_km",
               "d_mean_km", "rent_chf", "haul_chf", "annual_chf", "fair", "big_enough", "eligible"])
    center = min(rows, key=lambda r: r["d_max_km"])
    median = min(rows, key=lambda r: r["haul_chf"])
    print(f"POI: {', '.join(f'{k} {len(v)}' for k, v in pois.items())}; siti candidati {len(cands)}")
    print(f"Superficie hub richiesta: {area:.0f} m2")
    for label, r in [("SCELTO", hub), ("piu' equo (1-center)", center), ("tragitti minimi (1-median)", median)]:
        print(f"  {label:28s} {r['name'] or r['id']:28s} {r['zone']:10s} d_max {r['d_max_km']:4.1f} km  "
              f"affitto {r['rent_chf'] / 1e3:6.0f} k + tragitti {r['haul_chf'] / 1e3:6.0f} k = "
              f"{r['annual_chf'] / 1e3:6.0f} kCHF/anno")

    results, routes, morning = [], [], {}
    for prod in p.products:
        if p.products[prod].get("shared_with"):
            continue   # gli alimenti si calcolano insieme alle farmacie, sotto
        res, h, _ = compare(p, prod, pois[prod], hub)
        morning[prod] = h
        results.append(dict(res, scenario="base"))
        routes += [dict(v=f'{prod} {r["vehicle"]}', pts=[[hub["lat"], hub["lon"]]] +
                        [list(h["xy"][n]) for n in r["nodes"]] + [[hub["lat"], hub["lon"]]]) for r in h["routes"]]
    write_map(OUT / "map.html", pois, rows, hub, routes)

    food = None
    if "food" in p.products and "pharmacy" in morning:
        food = food_on_shared_fleet(p, pois["pharmacy"], pois["food"], hub, morning["pharmacy"])
        write_csv(OUT / "food.csv", [{k: v for k, v in food.items() if k not in ("profile", "routes", "xy", "node_prod")}])

    sweeps = [s for s in SWEEPS if s[0] in p.products]
    for prod, label, override, shippers, *restocks in (sweeps[:2] if quick else sweeps):
        products = {k: dict(v) for k, v in p.products.items()}
        products[prod].update(override)
        q = replace(p, shippers=shippers, products=products, restocks=restocks[0] if restocks else 0)
        res, _, _ = compare(q, prod, pois[prod], hub)
        results.append(dict(res, scenario=label))
    results.sort(key=lambda r: (r["product"], r["scenario"] != "base", -r["max_main_haul_eup"]))
    write_csv(OUT / "scenarios.csv", results)

    print("\nCOST = costi pieni (max main haul ufficiale)  |  PRICE = prezzi di mercato (quanto CST puo' chiedere)")
    print(f"{'scenario':18s} {'prodotto':12s} {'mitt':>4s} {'EUP/st':>6s} {'ferm':>5s} {'EUP/g':>6s} | "
          f"{'road':>5s} {'u.m.':>5s} {'hand':>5s} {'spaz':>5s} {'MAXMH':>6s} | {'road':>5s} {'MAXMH':>6s} {'prem':>5s} | "
          f"{'lead r/h':>9s} {'CO2 r/h kg':>10s}")
    for r in results:
        print(f"{r['scenario']:18s} {r['product']:12s} {r['shippers']:4d} {r['eup_per_stop']:6.1f} {r['stops']:5d} "
              f"{r['eup_day']:6.0f} | {r['road_eup']:5.1f} {r['lastmile_eup']:5.1f} {r['handling_eup']:5.1f} "
              f"{r['hub_space_eup']:5.1f} {r['max_main_haul_eup']:6.1f} | {r['road_price_eup']:5.1f} "
              f"{r['max_main_haul_price_eup']:6.1f} {r['service_premium_eup']:5.1f} | "
              f"{r['road_lead_min']:4.0f}/{r['hub_lead_min']:<4.0f} {r['road_co2_kg_eup']:5.1f}/{r['hub_co2_kg_eup']:<4.2f}"
              + ("  !non serviti " + str(r["unserved"]) if r["unserved"] else ""))
    base = [r for r in results if r["scenario"] == "base"]
    for r in base:
        print(f"  {r['product']}: hub {r['hub_vehicles']} vs road {r['road_vehicles']}; personale hub "
              f"{r['hub_staff_fte']:.1f} FTE; flotta {r['fleet_capex_chf'] / 1e6:.2f} MCHF; "
              f"funicolare {r['funicular_share_pct']:.2f}% della capacita' giornaliera")
    print("\nMargine giornaliero = risparmio giro del mattino + guadagno netto restock extra (budget per la funicolare)")
    print(f"{'scenario':20s} {'restock/g':>9s} {'consegne':>8s} {'ricavo':>7s} {'costo':>7s} {'guadagno':>8s} "
          f"{'CHF/cons':>8s} {'lead min':>8s} {'mattino':>8s} {'TOTALE':>8s} {'MH/EUP':>7s} {'funic EUP/g':>11s}")
    for r in results:
        if r["product"] == "pharmacy" and (r["scenario"] == "base" or r["restocks"]):
            print(f"{r['scenario']:20s} {r['restocks']:9d} {r['restock_ships_day']:8d} {r['restock_revenue_day']:7.0f} "
                  f"{r['restock_cost_day']:7.0f} {r['restock_gain_day']:8.0f} {r['restock_cost_ship']:8.1f} "
                  f"{r['restock_lead_min']:8.0f} {r['morning_margin_day_chf']:8.0f} {r['margin_day_chf']:8.0f} "
                  f"{r['max_main_haul_all_eup']:7.1f} {r['funicular_eup_day']:11.1f}" + (f"  !non serviti {r['restock_unserved']}" if r["restock_unserved"] else "")
                  + f"  flotta {r['hub_vehicles']}")

    if food:
        ph = next(r for r in results if r["product"] == "pharmacy" and r["scenario"] == "base")
        print(f"\nALIMENTI FRESCHI (volume per la funicolare, sulla flotta farmacie + flotta dedicata)")
        print(f"  {food['food_stops']} supermercati e mercati, {food['food_eup_day']:.0f} EUP/g: "
              f"{food['food_on_pharmacy_fleet_eup']:.0f} sulla flotta farmacie, "
              f"{food['food_on_dedicated_fleet_eup']:.0f} sulla flotta dedicata {food['dedicated_fleet']}"
              + (f"  !non serviti {food['unserved']}" if food["unserved"] else ""))
        print(f"  costo/EUP: ultimo miglio incrementale {food['lastmile_incr_eup']:.1f} + handling "
              f"{food['handling_eup']:.1f} + cella fredda {food['cold_space_eup']:.1f} + coperture "
              f"{food['cover_eup']:.1f}  vs road {food['road_eup']:.1f}  -> max main haul {food['max_main_haul_eup']:.1f}")
        print(f"  camion road evitati {food['road_trucks']}; CO2 road {food['road_co2_kg_day']:.0f} vs CST "
              f"{food['hub_co2_kg_day']:.0f} kg/g")
        print(f"  FUNICOLARE: farmacie {ph['funicular_eup_day']:.0f} + alimenti {food['food_eup_day']:.0f} = "
              f"{ph['funicular_eup_day'] + food['food_eup_day']:.0f} EUP/g (restock esclusi)")

    # matrice WTP [CST 1]: quanto paga oggi il mittente per ciascun servizio, per EUP, alla drop size base
    per_ship = ["advance_notice", "appointment", "slot_booking", "by_0800", "by_1000", "by_1200",
                "fixed_time_30min", "window_2h"]
    wtp = [dict(product=k, eup_per_shipment=c["eup_per_stop"], used_in_model=",".join(c["services"]),
                **{s: round(SURCHARGES[s] / c["eup_per_stop"], 2) for s in per_ship},
                floor_chf_eup=max(SURCHARGES["floor_min"], SURCHARGES["floor_per_100kg"] * c["t_per_eup"] * 10))
           for k, c in PRODUCTS.items()]
    write_csv(OUT / "wtp_matrix.csv", wtp)
    # fogli 6 e 7 del Data Pack compilati con le nostre scelte
    write_csv(OUT / "data_pack_6_7.csv",
              [dict(sheet="6_Hub_and_Area", city="Zurich", location=f"{hub['name'] or hub['id']} "
                    f"({hub['lat']:.5f}, {hub['lon']:.5f})", type=hub["zone"],
                    catchment="Stadt Zuerich (POI OSM)", floor_m2=round(area))] +
              [dict(sheet="7_Volumes", product=r["product"], pallets_day=r["eup_day"],
                    chilled_share=PRODUCTS[r["product"]]["chilled_share"], drop_eup=r["eup_per_stop"],
                    window=PRODUCTS[r["product"]]["window"], segment=r["product"]) for r in base],
              ["sheet", "city", "location", "type", "catchment", "floor_m2", "product", "pallets_day",
               "chilled_share", "drop_eup", "window", "segment"])
    print(f"\nFile in {OUT}: hub_candidates.csv, scenarios.csv, wtp_matrix.csv, data_pack_6_7.csv, map.html")


if __name__ == "__main__":
    args = sys.argv[1:]
    only = args[args.index("--products") + 1].split(",") if "--products" in args else ["pharmacy", "food"]
    main(quick="--quick" in args, only=only)
