"""Exports every number of the pitch page to pitch/data.js (window.DATA = {...}).

Nothing is typed by hand: all values come from the team engine through demo/engine.py, on the precomputed solves
(demo/cache/solves.json, strict: never solves live). Street geometry comes from demo/cache/roads.json (OpenRouteService,
fetched earlier by the demo); the ORS key is never read here. The team grid with the other products is read from
out/demo_scenarios.csv (model/demo_data.py) and labelled as such on the page.

Run: .venv/bin/python pitch/build.py    (after demo/precompute.py whenever model/ changes)
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "demo"))
import engine  # noqa: E402
import roads   # noqa: E402  (cache reader only: prefetch is never called)
import twin    # noqa: E402

D = engine.DEFAULTS
CACHE = engine.SolveCache(strict=True)
V = engine.params.VEHICLES


def r1(x, n=2):
    return round(float(x), n)


def run(**kw):
    return engine.scenario(dict(D, **kw), CACHE)


def paths(ch, origin):
    """One entry per tour: vehicle, pallets, start, stops and the street polyline (straight hops if not cached)."""
    out = []
    for rt in ch["routes"]:
        stops = [ch["xy"][n] for n in rt["nodes"]]
        lonlat = [[q[1], q[0]] for q in [origin] + stops + [origin]]
        geo = roads.cached(roads.profile_for(rt["vehicle"]), lonlat)
        line = geo if geo else lonlat
        out.append(dict(vehicle=rt["vehicle"], eup=r1(rt["eup"]), km=r1(rt["km"], 1),
                        start=r1(rt["start_s"] / 3600, 3), span=r1(rt["span_h"], 3),
                        arrivals=[r1(a / 3600, 3) for a in rt["arrivals_s"]],
                        stops=[[r1(q[0], 5), r1(q[1], 5)] for q in stops],
                        lon=[r1(g[0], 5) for g in line], lat=[r1(g[1], 5) for g in line], street=bool(geo)))
    return out


def replay(h, p, hub, crew, **kw):
    """Vehicle positions every 2 minutes for the scroll-driven digital twin."""
    sim = twin.simulate(h, p, crew, **kw)
    legs = []
    for rt, t in zip(h["routes"], sim["tours"]):
        wps = [hub] + [tuple(h["xy"][n]) for n in rt["nodes"]] + [hub]
        lonlat = [[q[1], q[0]] for q in wps]
        geo = roads.cached(roads.profile_for(rt["vehicle"]), lonlat)
        legs.append(twin.legs_along(geo, wps))
    t0, t1 = 3.0, 9.5
    times = [t0 + k / 30 for k in range(int((t1 - t0) * 30) + 1)]
    frames = []
    for t in times:
        pos = [twin.position(t, tour, lg, hub) for tour, lg in zip(sim["tours"], legs)]
        done = sum(1 for tour in sim["tours"] for a, _ in tour["arrivals"] if a <= t)
        frames.append(dict(t=r1(t, 3), lat=[r1(q[0], 5) for q in pos], lon=[r1(q[1], 5) for q in pos], done=done))
    k = sim["kpi"]
    return dict(frames=frames, kpi=dict(on_time=k["on_time"], stops=k["stops"], last=r1(k["last"], 3),
                                        late_tours=k["late_tours"], queue_max=k["queue_max"]),
                queue=[[r1(s["t"], 3), s["queue"]] for s in sim["series"]],
                departures=[[r1(t["planned"], 3), r1(t["departure"] or 0, 3)] for t in sim["tours"]])


def main():
    base = run()
    res, h, r, row, p = base["res"], base["h"], base["r"], base["row"], base["p"]
    b = engine.breakdown(base)
    hub = (row["lat"], row["lon"])
    entry = tuple(p.city_entry)

    # ---- the money: truck cost per pallet minus every CST cost = highest funicular price that still wins
    steps = [("City tours (e-trucks)", sum(b["hub"].values())), ("Hub handling", b["handling"]),
             ("Hub space", b["space"]), ("Cool boxes", b["cool_box"]), ("Night crew", b["crew"])]
    money = dict(truck=r1(res["road_eup"]), steps=[[k, r1(v)] for k, v in steps], max=r1(res["max_main_haul_eup"]),
                 cst=r1(res["road_eup"] - res["max_main_haul_eup"]),
                 truck_parts=[[k, r1(v)] for k, v in b["road"].items()],
                 margin_day=r1(res["morning_margin_day_chf"], 0), eup_day=res["eup_day"],
                 days=p.products["pharmacy"]["days_per_year"])

    curve = []
    for km in range(10, 125, 5):
        try:
            x = run(road_km=float(km))["res"]
        except Exception:  # noqa: BLE001  not precomputed: no point
            continue
        curve.append([km, r1(x["max_main_haul_eup"]), r1(x["road_eup"]), r1(x["road_eup"] - x["max_main_haul_eup"])])

    shippers = []
    for n in (1, 2, 3):
        x = run(shippers=n)["res"]
        shippers.append([n, r1(x["road_eup"]), r1(x["road_eup"] - x["max_main_haul_eup"]), r1(x["max_main_haul_eup"])])

    restocks = []
    for n in range(0, 6):
        x = run(restocks=n)["res"]
        restocks.append(dict(n=n, eup=r1(x["funicular_eup_day"], 1), ships=x["restock_ships_day"],
                             gain=r1(x["restock_gain_day"], 0), margin=r1(x["margin_day_chf"], 0),
                             cost_ship=r1(x["restock_cost_ship"], 1)))

    fd_run = run(food=True)
    food = fd_run["food"]
    food_out = dict(eup=r1(food["food_eup_day"], 1), stops=food["food_stops"], road=r1(food["road_eup"]),
                    cst=r1(food["road_eup"] - food["max_main_haul_eup"]), max=r1(food["max_main_haul_eup"]),
                    on_pharmacy=r1(food["food_on_pharmacy_fleet_eup"], 1), trucks=food["road_trucks"],
                    co2_road=r1(food["road_co2_kg_day"], 0), co2_hub=r1(food["hub_co2_kg_day"], 0))

    # ---- environment
    def km_split(routes):
        d = sum(rt["km"] for rt in routes if V[rt["vehicle"]]["diesel"])
        return r1(d, 0), r1(sum(rt["km"] for rt in routes) - d, 0)

    env = dict(road_day=r1(res["road_co2_kg_day"], 0), hub_day=r1(res["hub_co2_kg_day"], 0),
               road_eup=r1(res["road_co2_kg_eup"], 1), hub_eup=r1(res["hub_co2_kg_eup"], 1),
               year_t=r1((res["road_co2_kg_day"] - res["hub_co2_kg_day"]) * money["days"] / 1000, 0),
               truck_km=km_split(r["routes"]), cst_km=km_split(h["routes"]),
               co2_km=[[v, V[v]["co2_km"], V[v]["diesel"]] for v in ("diesel truck 18t", "diesel van 3.5t",
                                                                    "e-truck 18t", "e-van 3.5t", "e-cargo bike")])

    # ---- digital twin: normal morning with 1 and 2 people, and stress tests with 2
    tw = dict(crew1=replay(h, p, hub, 1), crew2=replay(h, p, hub, 2))
    stress = []
    for label, kw in [("Normal morning", {}), ("Funicular stops 60 min", dict(outage=(3.5, 60))),
                      ("Demand +40 %", dict(peak=0.4)), ("Traffic −30 % speed", dict(traffic=0.3))]:
        k2 = twin.simulate(h, p, 2, **kw)["kpi"]
        k3 = twin.simulate(h, p, 3, **kw)["kpi"]
        stress.append(dict(label=label, crew2=k2["on_time"], crew3=k3["on_time"], stops=k2["stops"],
                           last2=r1(k2["last"], 3)))

    # ---- the team grid (model/demo_data.py): all products, 50 km, 0 restocks
    grid = {}
    csv_path = ROOT.parents[1] / "out" / "demo_scenarios.csv"
    if csv_path.exists():
        rows = {(x["restocks"], x["on"]): x for x in csv.DictReader(csv_path.open()) if x["km"] == "50"}
        for label, on in [("Pharmacies", "-"), ("+ fresh food", "food"), ("+ Swiss Post", "food+parcels"),
                          ("+ construction", "food+parcels+construction"),
                          ("+ auto parts", "food+parcels+construction+auto_parts"),
                          ("+ gastronomy", "food+parcels+construction+auto_parts+gastro")]:
            x = rows.get(("0", on))
            if x:
                grid.setdefault("steps", []).append(dict(label=label, margin=r1(x["margin_day"], 0),
                                                         eup=r1(x["eup_day"], 0),
                                                         co2_road=r1(x["co2_road_kg_day"], 0),
                                                         co2_cst=r1(x["co2_cst_kg_day"], 0)))
        grid["capacity_day"] = engine.params.SYSTEM["per_day"]

    pts = engine.osm.load("pharmacies")
    data = dict(
        hub=dict(name=row["name"], lat=hub[0], lon=hub[1], zone=row["zone"], area=r1(res["hub_area_m2"], 0)),
        entry=dict(lat=entry[0], lon=entry[1]),
        pharmacies=[[r1(q["lat"], 5), r1(q["lon"], 5)] for q in pts],
        km=D["road_km"], stops=res["stops"],
        truck_tours=paths(r, entry), cst_tours=paths(h, hub),
        lead=dict(truck=r1(res["road_lead_min"], 0), cst=r1(res["hub_lead_min"], 0)),
        window=[D["window_start"], D["window_end"]], ban_end=D["night_ban_end"],
        money=money, curve=curve, shippers=shippers, restocks=restocks, food=food_out, env=env,
        twin=tw, stress=stress, grid=grid,
        funicular=dict(per_day=engine.params.SYSTEM["per_day"], speed=engine.params.SYSTEM["speed_ms"]),
        line_eup=r1(res["eup_day"] + food["food_eup_day"], 1),
        fleet=dict(truck=r["vehicles"], cst=h["vehicles"]),
    )
    out = HERE / "data.js"
    out.write_text("// generated by pitch/build.py from the team engine; do not edit\nwindow.DATA = "
                   + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n")
    print(f"{out}: {out.stat().st_size / 1e3:.0f} kB, max price {money['max']:+.2f} CHF/EUP, "
          f"street geometry {sum(t['street'] for t in data['cst_tours'] + data['truck_tours'])}/"
          f"{len(data['cst_tours']) + len(data['truck_tours'])} tours")
    return data


if __name__ == "__main__":
    main()
