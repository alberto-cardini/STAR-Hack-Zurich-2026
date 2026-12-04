"""Summarise osm/overpass_L.json and osm/overpass_G.json (Overpass, 2026-12-04) -> osm/site_summary.json"""
import json, math, collections
from pathlib import Path
D = Path(__file__).resolve().parent / "osm"
def hav(a, b, c, d):
    r = 6371; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*r*math.asin(math.sqrt(h))
S = {"L": ("Leutschenbach/Hagenholz", 47.4150, 8.5580), "G": ("Giesshuebel/Binz", 47.3610, 8.5220)}
RES = {"apartments", "residential", "house", "terrace", "detached", "dormitory"}
out = {}
for k, (nm, la, lo) in S.items():
    els = json.loads((D / f"overpass_{k}.json").read_text())["elements"]
    o = {"name": nm, "landuse": [], "railway": collections.Counter(), "stations": [], "junctions": [], "roads_120m": collections.Counter(),
         "buildings_by_type_200m": collections.Counter(), "nearest_residential_m": None, "residential_within_100m": 0, "residential_within_200m": 0,
         "industrial_buildings": []}
    for e in els:
        t = e.get("tags", {}); c = e.get("center") or {"lat": e.get("lat"), "lon": e.get("lon")}
        dm = round(hav(la, lo, c["lat"], c["lon"]) * 1000)
        if e["type"] == "node" and t.get("highway") == "motorway_junction":
            o["junctions"].append((dm, t.get("name", ""), t.get("ref", "")))
        elif e["type"] == "node":
            o["stations"].append((dm, t.get("name", ""), t.get("railway"), t.get("operator", "")))
        elif "landuse" in t:
            o["landuse"].append((dm, t["landuse"], t.get("name", "")))
        elif "building" in t:
            b = t["building"]; o["buildings_by_type_200m"][b] += 1
            if b in RES:
                o["residential_within_200m"] += 1
                o["residential_within_100m"] += dm <= 100
                o["nearest_residential_m"] = dm if o["nearest_residential_m"] is None else min(dm, o["nearest_residential_m"])
            if b in ("industrial", "warehouse", "commercial", "train_station", "service"):
                o["industrial_buildings"].append((dm, b, t.get("name", ""), t.get("addr:street", ""), t.get("addr:housenumber", "")))
        elif "railway" in t:
            o["railway"][f"{t['railway']}|{t.get('service', '')}|{t.get('name', '')}|{t.get('operator', '')}"] += 1
        elif "highway" in t:
            o["roads_120m"][f"{t['highway']}|{t.get('name', '')}|maxweight={t.get('maxweight', '')}|maxspeed={t.get('maxspeed', '')}"] += 1
    for x in ("landuse", "stations", "junctions", "industrial_buildings"):
        o[x] = sorted(set(map(tuple, o[x])))
    out[k] = {kk: (dict(v) if isinstance(v, collections.Counter) else v) for kk, v in o.items()}
(D / "site_summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
