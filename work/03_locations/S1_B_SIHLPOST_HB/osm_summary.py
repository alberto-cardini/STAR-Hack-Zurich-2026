"""Summarise CACHED Overpass extracts (Overpass was unavailable from this thread: 502/empty on 3 mirrors) relative to
the candidate 47.3771/8.5351. Sources: S2_P2_EDGE_MICRO/osm/*.json (centre 47.3775/8.5330), S0_HB/osm/hb_250m.json
(centre 47.3812/8.5355), S1/_osm/osm.json. Output osm/summary.json [OSM]."""
import json, math, glob
LAT, LON = 47.3771, 8.5351
def d(a, b, c, e):
    R = 6371000; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(e-b)/2)**2
    return 2*R*math.asin(math.sqrt(h))
files = glob.glob("../S2_P2_EDGE_MICRO/osm/*.json") + ["../S0_HB/osm/hb_250m.json", "../../02_scenarios/S1/_osm/osm.json"]
seen, rows = set(), []
for f in files:
    try: els = json.load(open(f)).get("elements", [])
    except Exception: continue
    for e in els:
        k = (e["type"], e["id"])
        if k in seen: continue
        seen.add(k)
        la = e.get("lat") or e.get("center", {}).get("lat"); lo = e.get("lon") or e.get("center", {}).get("lon")
        if la is None: continue
        dist = d(LAT, LON, la, lo)
        if dist > 400: continue
        rows.append(dict(dist_m=round(dist), id=f"{e['type']}/{e['id']}", tags=e.get("tags", {}), src=f.split("/")[-1]))
rows.sort(key=lambda r: r["dist_m"])
def pick(fn): return [dict(dist_m=r["dist_m"], id=r["id"], **{k: v for k, v in r["tags"].items() if k in (
    "name", "building", "building:levels", "addr:street", "addr:housenumber", "amenity", "maxheight", "highway",
    "oneway", "railway", "layer", "parking", "landuse", "maxweight", "motor_vehicle:conditional", "access", "service", "operator")})
    for r in rows if fn(r["tags"])]
res = {
 "residential_buildings": pick(lambda t: t.get("building") in ("residential", "apartments", "house") or "residential" in t.get("landuse", "")),
 "schools_education": pick(lambda t: t.get("amenity") in ("school", "college", "university", "kindergarten") or t.get("building") in ("school", "university")),
 "named_buildings": pick(lambda t: "building" in t and ("name" in t or "addr:street" in t)),
 "parking_and_heights": pick(lambda t: "maxheight" in t or t.get("amenity") in ("parking", "parking_entrance")),
 "rail": pick(lambda t: "railway" in t or t.get("landuse") == "railway"),
 "roads_access": pick(lambda t: "highway" in t and (t.get("highway") in ("service", "pedestrian", "living_street") or "oneway" in t or "maxweight" in t or "motor_vehicle:conditional" in t)),
}
json.dump(res, open("osm/summary.json", "w"), indent=1, ensure_ascii=False)
for k, v in res.items():
    print(f"== {k} ({len(v)})")
    for r in v[:18]: print("  ", r)
