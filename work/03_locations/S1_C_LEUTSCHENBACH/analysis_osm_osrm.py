"""Summarise Overpass [OSM] around C / C2 and OSRM detour factors [OSRM]."""
import json, math, pathlib
H = pathlib.Path(__file__).parent
def hav(a, b):
    R = 6371.0; la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(h))
osm = json.load(open(H/"osm/overpass_C.json"))["elements"]
T = json.load(open(H/"osrm/table.json"))
out = {}
for hk, hub in T["hubs"].items():
    if hk not in ("C", "C2", "C3"): continue
    res = {"landuse_within_250m": [], "residential_buildings": {}, "nearest_residential_m": None, "junctions": [], "named_nonres_buildings_150m": []}
    near_res = 1e9
    rb = {100: 0, 200: 0, 300: 0}
    for e in osm:
        c = e.get("center") or ({"lat": e["lat"], "lon": e["lon"]} if "lat" in e else None)
        if not c: continue
        d = hav(hub, (c["lat"], c["lon"])) * 1000; t = e.get("tags", {})
        if "landuse" in t and d < 250 and t["landuse"] not in ("grass",):
            res["landuse_within_250m"].append((round(d), t["landuse"], t.get("name", "")))
        b = t.get("building")
        if b in ("apartments", "residential", "house", "terrace", "dormitory") or (t.get("landuse") == "residential"):
            near_res = min(near_res, d)
            for r in rb:
                if d <= r and b: rb[r] += 1
        if b and b not in ("apartments", "residential", "house", "yes") and d < 150:
            res["named_nonres_buildings_150m"].append((round(d), b, t.get("name", ""), t.get("addr:street", "") + " " + t.get("addr:housenumber", "")))
        if b == "yes" and d < 60:
            res["named_nonres_buildings_150m"].append((round(d), "yes", t.get("name", ""), t.get("addr:street", "") + " " + t.get("addr:housenumber", "")))
        if t.get("highway") == "motorway_junction":
            res["junctions"].append((round(d), t.get("name", ""), t.get("ref", "")))
    res["landuse_within_250m"].sort(); res["named_nonres_buildings_150m"].sort(); res["junctions"].sort()
    res["nearest_residential_m"] = round(near_res); res["residential_buildings_within_m"] = rb
    out[hk] = res
# OSRM detour factors
hubs = list(T["hubs"].keys()); sites = list(T["sites"].values())
det = {}
for i, hk in enumerate(hubs):
    hub = T["hubs"][hk]
    dout = T["out"]["distances"][i][len(hubs):]
    din = [row[i] for row in T["in"]["distances"][len(hubs):]]
    tout = T["out"]["durations"][i][len(hubs):]
    sl = [hav(hub, s) for s in sites]
    det[hk] = dict(km_weighted_out=round(sum(dout)/1000/sum(sl), 3), km_weighted_in=round(sum(din)/1000/sum(sl), 3),
                   mean_straight_km=round(sum(sl)/len(sl), 2), mean_road_km_out=round(sum(dout)/1000/len(sl), 2),
                   mean_road_km_in=round(sum(din)/1000/len(sl), 2),
                   mean_freeflow_min_out=round(sum(tout)/60/len(sl), 1),
                   median_ratio=round(sorted(d/1000/s for d, s in zip(dout, sl))[len(sl)//2], 3))
# customer-to-customer detour for reference (not available: only hub rows fetched)
out["osrm_detour"] = det
json.dump(out, open(H/"osm/site_summary.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:6000])
