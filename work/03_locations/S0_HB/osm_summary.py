"""Summarise the Overpass extract (250 m around S0-HB 47.3812, 8.5355) -> osm/summary.json."""
import json, math, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
P = (47.3812, 8.5355)
js = json.loads((HERE / "osm" / "hb_250m.json").read_text())
def dist(e):
    c = e.get("center") or {"lat": e.get("lat"), "lon": e.get("lon")}
    if c["lat"] is None: return None
    dy = (c["lat"] - P[0]) * 111.2; dx = (c["lon"] - P[1]) * 111.2 * math.cos(math.radians(P[0]))
    return round(math.hypot(dx, dy) * 1000)
out = collections.defaultdict(list)
for e in js["elements"]:
    t = e.get("tags", {}); d = dist(e)
    rec = dict(id=f"{e['type']}/{e['id']}", d_m=d, **{k: t[k] for k in ("name", "building", "landuse", "highway", "railway",
               "amenity", "access", "maxweight", "maxheight", "parking", "service", "addr:street", "addr:housenumber",
               "building:levels", "motor_vehicle", "zone:traffic", "maxspeed") if k in t})
    if "landuse" in t: out["landuse"].append(rec)
    elif "building" in t: out["building_" + t["building"]].append(rec)
    elif "railway" in t: out["railway"].append(rec)
    elif "highway" in t: out["highway_" + t["highway"]].append(rec)
    elif "amenity" in t: out["amenity_" + t["amenity"]].append(rec)
for k in out: out[k].sort(key=lambda r: r["d_m"] or 9e9)
counts = {k: len(v) for k, v in sorted(out.items())}
(HERE / "osm" / "summary.json").write_text(json.dumps(dict(counts=counts, items=out), indent=1, ensure_ascii=False))
print(json.dumps(counts, indent=0))
for k in sorted(out):
    if k.startswith(("landuse", "building_res", "building_apart", "building_house", "highway_ped", "highway_res",
                     "highway_pri", "highway_sec", "highway_ter", "highway_living", "amenity_park", "building_comm",
                     "building_retail", "building_train", "building_office", "building_yes", "building_hotel",
                     "building_school", "building_university", "building_parking", "railway")):
        print("==", k)
        for r in out[k][:14]: print("  ", r)
