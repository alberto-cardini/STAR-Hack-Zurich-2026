"""Dati della pagina-racconto (out/story.html): handling, tempi, norme ed emissioni, veicoli e turni.
Caso base: 50 km, giro del mattino, hub Schlachthofareal; piu' le distanze 20-70 km per i tempi. I casi girano in
parallelo (~3 min). Il margine con gli slider e' la pagina what-if, incorporata nella sezione 2.
Uso: python model/story_data.py [--html | --hubs]  ->  out/story_data.json, out/story.html (template model/story_template.html)
--html rigenera solo la pagina dai casi gia' calcolati; --hubs ricalcola solo i giri degli altri due hub."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import osm
from chain import active_stops, compare, food_on_shared_fleet, funicular_min
from demo_data import GASTRO, OUT
from hub import locate
from road_geometry import key as road_key
from sensitivity import scale_volume
from params import HANDLING_A, NIGHT_SUPPLEMENT_COST, SURCHARGES, SYSTEM, STAFF_COST_H, VEHICLES, Params

PRODS = ["pharmacy", "food", "parcels", "construction", "auto_parts", "gastro"]
OWN = ["pharmacy", "parcels", "construction", "auto_parts", *GASTRO]
FIELDS = ["road", "lastmile", "handling", "space", "cool", "crew"]   # voci del costo per pallet
CASES = [("base", 50)] + [("km", x) for x in (20, 30, 40, 60, 70)]
# altri due siti della sezione 2 (hubs.py), per la mappa: solo i giri CST, il camion diretto non cambia
HUBS = ["Swissmill", "way/159322174"]
PEAK = 1.5   # digital twin: picco di domanda, il massimo della sensitivita' sul volume (sensitivity.py)


def routes(chain, names):
    """Giri per turni e mappa: [veicolo, partenza h, durata h, EUP, km, [[lat, lon, nome, arrivo h, ripartenza h], ...]]."""
    return [[r["vehicle"], r["start_s"] / 3600, r["span_h"], r["eup"], r["km"],
             [[*chain["xy"][nd], names.get(chain["xy"][nd], ""), a / 3600, (a + 60 * s) / 3600]
              for nd, a, s in zip(r["nodes"], r["arrivals_s"], r["service_min"])]]
            for r in chain["routes"]]


def row(r, h=None, rd=None, names=None):
    out = dict(eup=r["eup_day"], stops=r["stops"], road=r["road_eup"], lastmile=r["lastmile_eup"],
               handling=r["handling_eup"], space=r["hub_space_eup"], cool=r["cool_box_eup"],
               crew=r["hub_crew_extra_eup"], trucks=r["road_trucks"], hub_vehicles=r["hub_vehicles"],
               road_vehicles=r["road_vehicles"], co2=[r["road_co2_kg_day"], r["hub_co2_kg_day"]],
               lead=[r["road_lead_min"], r["hub_lead_min"]], staff_fte=r["hub_staff_fte"])
    if h is not None:
        out.update(routes_cst=routes(h, names), routes_road=routes(rd, names), unserved_cst=h["unserved"])
    return out


def evaluate(p, pts, hub, detail):
    res, h = {}, None
    names = {(q["lat"], q["lon"]): q.get("name") or "" for v in pts.values() for q in v}
    for k in OWN:
        r, hk, rk = compare(p, k, pts[k], hub)
        res[k] = row(r, hk, rk, names) if detail else row(r)
        h = hk if k == "pharmacy" else h
    f = food_on_shared_fleet(p, pts["pharmacy"], pts["food"], hub, h)
    # tempi e giri degli alimenti: giro dedicato (sulla flotta condivisa il tempo e' quello delle farmacie)
    fr, fh, frd = compare(p, "food", pts["food"], hub)
    res["food"] = dict(row(fr, fh, frd, names) if detail else row(fr), eup=f["food_eup_day"], stops=f["food_stops"],
                       road=f["road_eup"], lastmile=f["lastmile_incr_eup"], handling=f["handling_eup"],
                       space=f["cold_space_eup"], cool=f["cover_eup"], crew=0.0, trucks=f["road_trucks"],
                       hub_vehicles=str(f["dedicated_fleet"]), co2=[f["road_co2_kg_day"], f["hub_co2_kg_day"]])
    g = [res[k] for k in GASTRO]   # gastronomia = locali + strutture, voci per pallet pesate sugli EUP
    e = sum(x["eup"] for x in g)
    res["gastro"] = dict({c: sum(x[c] * x["eup"] for x in g) / e for c in FIELDS}, eup=e,
                         stops=sum(x["stops"] for x in g), trucks=sum(x["trucks"] for x in g),
                         hub_vehicles=" + ".join(x["hub_vehicles"] for x in g),
                         co2=[sum(x["co2"][j] for x in g) for j in (0, 1)],
                         lead=[sum(x["lead"][j] * x["eup"] for x in g) / e for j in (0, 1)],
                         staff_fte=sum(x["staff_fte"] for x in g))
    for r in res.values():
        r["cst"] = sum(r[c] for c in FIELDS[1:])
        r["mh"] = r["road"] - r["cst"]
    if detail:   # fermate non servite oggi (grigie sulla mappa)
        for k in [*OWN, "food"]:
            on = {id(q) for q in active_stops(p, k, pts[k])}
            res[k]["idle"] = [[q["lat"], q["lon"], q.get("name") or ""] for q in pts[k] if id(q) not in on]
    if detail:   # restock: consegne in giornata che oggi non si fanno, 3 al giorno come nella demo
        res["restock"] = {}
        for k in ("pharmacy", "auto_parts"):
            r = compare(replace(p, restocks=3), k, pts[k], hub)[0]
            res["restock"][k] = dict(lead=r["restock_lead_min"], ships=r["restock_ships_day"],
                                     unserved=r["restock_unserved"], gain=r["restock_gain_day"])
    return res


_W = {}


def _init():
    base = Params(solver_seconds=4, road_haul_km=50, restocks=0)
    pts = {k: osm.load(c["osm"]) for k, c in base.products.items()}
    rows = locate(base, pts, osm.load("industrial"))[1]
    _W.update(base=base, pts=pts, hub=rows[0], rows=rows)


def run_case(case):
    kind, km = case
    p = replace(_W["base"], road_haul_km=km)
    res = evaluate(p, _W["pts"], _W["hub"], detail=kind == "base")
    print(f"{kind:5s} {km:3d} km " + " ".join(f"{k[:5]} {res[k]['lead'][0]:4.0f}/{res[k]['lead'][1]:4.0f}" for k in PRODS),
          flush=True)
    h = _W["hub"]
    return dict(kind=kind, x=km, funicular_min=funicular_min(p),
                hub=dict(name=h["name"] or h["id"], zone=h["zone"], rent=h["rent_m2"], lat=h["lat"], lon=h["lon"]), res=res)


def run_hub(x):
    """Giri CST del mattino dallo stesso hub della sezione 2 (hubs.py): Swissmill (centro) o Dietikon (periferia)."""
    p, pts = _W["base"], _W["pts"]
    h = next(r for r in _W["rows"] if x in (r["name"], r["id"]))
    names = {(q["lat"], q["lon"]): q.get("name") or "" for v in pts.values() for q in v}
    res = {k: dict(routes_cst=routes(compare(p, k, pts[k], h)[1], names)) for k in [*OWN, "food"]}
    print(f"hub {x}: " + " ".join(f"{k[:5]} {len(r['routes_cst'])}" for k, r in res.items()), flush=True)
    return dict(name=h["name"] or h["id"], zone=h["zone"], rent=h["rent_m2"], lat=h["lat"], lon=h["lon"], res=res)


def run_twin(f=PEAK):
    """Digital twin (out/twin.html): giri CST del mattino con il volume x f, risolti di nuovo dal VRP, hub del caso base."""
    p, pts = scale_volume(_W["base"], f), _W["pts"]
    names = {(q["lat"], q["lon"]): q.get("name") or "" for v in pts.values() for q in v}
    res = {}
    for k in [*OWN, "food"]:
        h = compare(p, k, pts[k], _W["hub"])[1]
        res[k] = dict(routes_cst=routes(h, names), unserved=h["unserved"], stops=len(active_stops(p, k, pts[k])))
    print("twin x" + str(f) + ": " + " ".join(f"{k[:5]} {len(r['routes_cst'])}/{r['unserved']}" for k, r in res.items()),
          flush=True)
    return dict(factor=f, res=res)


def handling_check(p, cfg, handling_eup):
    """La formula che la pagina usa per gli slider deve dare lo stesso handling del modello."""
    night, chill = cfg["hub_night_share"], 1 + SURCHARGES["chilled"] * cfg["chilled_share"]
    move = lambda m: STAFF_COST_H * m / 60 * (1 + NIGHT_SUPPLEMENT_COST * night) + p.handling_cost_move(0, 0)
    mine = (move(p.unload_min_per_container) / SYSTEM["eup_per_container"] + move(p.min_per_move)) * chill
    assert abs(mine - handling_eup) < 1e-6, (mine, handling_eup)


def root_geom():
    f = Path(__file__).resolve().parent.parent / "data" / "road_geometry.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def main(html_only=False, hubs_only=False):
    old = json.loads((OUT / "story_data.json").read_text(encoding="utf-8")) if html_only or hubs_only else {}
    with ProcessPoolExecutor(len(CASES) + len(HUBS) + 1, initializer=_init) as ex:
        twin = None if html_only else ex.submit(run_twin)
        cases = old["cases"] if old else list(ex.map(run_case, CASES))
        hub_tours = old["hub_tours"] if html_only else list(ex.map(run_hub, HUBS))
        twin = old["twin"] if html_only else twin.result()
    p = Params(restocks=0)
    B = cases[0]["res"]
    for k in OWN:
        handling_check(p, p.products[k], B[k]["handling"])
    products = {k: dict(night=c["hub_night_share"], chill=c["chilled_share"], window=c["window"],
                        days=c["days_per_year"], exempt=bool(c.get("night_ban_exempt")),
                        restock_hours=c.get("restock_hours", p.restock_hours))
                for k, c in p.products.items()}
    consts = dict(staff_h=STAFF_COST_H, night=NIGHT_SUPPLEMENT_COST, chilled=SURCHARGES["chilled"],
                  other=[sum(lo for k, (lo, hi) in HANDLING_A.items() if k not in ("personnel", "building")),
                         sum(hi for k, (lo, hi) in HANDLING_A.items() if k not in ("personnel", "building"))],
                  handling_level=p.handling_level, unload_min=p.unload_min_per_container, min_per_move=p.min_per_move,
                  eup_per_container=SYSTEM["eup_per_container"], dwell_min=p.hub_dwell_min,
                  per_hour=SYSTEM["per_hour_dir"], morning_ops=p.morning_ops_h, restock_hours=p.restock_hours,
                  ops_extra_h=p.restock_ops_extra_h, deadline_h=p.restock_deadline_h, max_shift_h=p.max_shift_h,
                  prep_h=p.vehicle_prep_h, v_urban=p.v_urban_kmh, city_entry=list(p.city_entry), heavy_earliest_h=p.heavy_earliest_h, hub_min_crew=p.hub_min_crew,
                  vehicles={k: dict(heavy=v["heavy"], diesel=v["diesel"], co2_km=v["co2_km"]) for k, v in VEHICLES.items()})
    # percorsi sulle strade (model/road_geometry.py): settimo elemento di ogni giro, se gia' scaricato
    roads = root_geom()
    hub, exit_ = (cases[0]["hub"]["lat"], cases[0]["hub"]["lon"]), tuple(p.city_entry)
    chains = [(B, hub, exit_), (twin["res"], hub, None)] + [(h["res"], (h["lat"], h["lon"]), None) for h in hub_tours]
    for res, hub_xy, exit_xy in chains:
        for r in res.values():
            for key_, depot in (("routes_cst", hub_xy), ("routes_road", exit_xy)):
                for route in r.get(key_, []) if isinstance(r, dict) else []:
                    seq = [depot, *[(s[0], s[1]) for s in route[5]], depot]
                    route[6:] = [roads.get(road_key(seq))]
    data = dict(cases=cases, hub_tours=hub_tours, twin=twin, products=products, consts=consts)
    (OUT / "story_data.json").write_text(json.dumps(data), encoding="utf-8")
    root = Path(__file__).resolve().parent.parent
    html = (Path(__file__).parent / "story_template.html").read_text(encoding="utf-8")
    # mappa dei giri: stile del kit di Davide (design/, branch davide/setup); il disegno e' Leaflet, nel template
    for mark, path in (("/*TOURMAP_CSS*/", "design/tourmap.css"),):
        html = html.replace(mark, (root / path).read_text(encoding="utf-8").replace("</script>", "<\\/script>"))
    (OUT / "story.html").write_text(html.replace("/*DATA*/null", json.dumps(data)), encoding="utf-8")
    # digital twin: solo i dati che anima (caso base, picco, giri su strada per il blocco CST)
    tw = dict(hub=cases[0]["hub"], twin=twin, products=products, consts=consts,
              base={k: dict(routes_cst=B[k]["routes_cst"], routes_road=B[k]["routes_road"],
                                   unserved=B[k]["unserved_cst"], stops=B[k]["stops"]) for k in [*OWN, "food"]})
    html = (Path(__file__).parent / "twin_template.html").read_text(encoding="utf-8")
    (OUT / "twin.html").write_text(html.replace("/*DATA*/null", json.dumps(tw)), encoding="utf-8")
    print(f"Scritto {OUT / 'story.html'}, {OUT / 'twin.html'}")


if __name__ == "__main__":
    main(html_only="--html" in sys.argv, hubs_only="--hubs" in sys.argv)
