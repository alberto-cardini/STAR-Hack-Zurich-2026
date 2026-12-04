"""Site reality check via Overpass (one query per site, polite). Writes raw/osm_<site>.json and osm_summary.json."""
import json, math, time, requests
from pathlib import Path
HERE = Path(__file__).resolve().parent
SITES = {"altstetten": (47.3893, 8.4830), "leutschenbach": (47.4150, 8.5580)}
URL = "https://overpass-api.de/api/interpreter"
H = {"User-Agent": "hackathon-logistics-study/0.1 (generic client)"}

def hav(a, b, c, d):
    r = 6371.0; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*r*math.asin(math.sqrt(h))

def q(lat, lon):
    return f"""[out:json][timeout:60];
(
  way(around:400,{lat},{lon})[landuse];
  relation(around:400,{lat},{lon})[landuse];
  way(around:250,{lat},{lon})[building];
  way(around:300,{lat},{lon})[highway~"^(primary|secondary|tertiary|trunk|motorway|motorway_link|trunk_link|unclassified|service)$"];
  node(around:4000,{lat},{lon})[highway=motorway_junction];
  way(around:600,{lat},{lon})[railway~"^(rail|siding|yard|spur)$"];
  node(around:1500,{lat},{lon})[railway~"^(station|halt)$"];
);
out tags center;"""

summary = {}
for name, (lat, lon) in SITES.items():
    d = None
    cache = HERE/'raw'/f'osm_{name}.json'
    if cache.exists():
        d = json.loads(cache.read_text())
    for attempt in range(0 if d else 3):
        for url in ("https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter", URL):
            try:
                r = requests.post(url, data={"data": q(lat, lon)}, headers=H, timeout=150); r.raise_for_status(); d = r.json(); print("ok", url); break
            except Exception as ex:
                print("overpass fail", url, str(ex)[:120]); time.sleep(10)
        if d: break
        time.sleep(30)
    (HERE/"raw"/f"osm_{name}.json").write_text(json.dumps(d, indent=1))
    els = d["elements"]
    def pos(e):
        if "lat" in e: return e["lat"], e["lon"]
        c = e.get("center"); return (c["lat"], c["lon"]) if c else (lat, lon)
    lu = {}
    for e in els:
        t = e.get("tags", {})
        if "landuse" in t:
            dd = round(hav(lat, lon, *pos(e)), 3)
            lu.setdefault(t["landuse"], []).append({"name": t.get("name"), "dist_center_km": dd})
    bld = {}
    for e in els:
        t = e.get("tags", {})
        if "building" in t and "landuse" not in t:
            bld[t["building"]] = bld.get(t["building"], 0) + 1
    res_b = [(round(hav(lat, lon, *pos(e))*1000), t.get("building"), t.get("addr:street")) for e in els for t in [e.get("tags", {})]
             if t.get("building") in ("residential", "apartments", "house", "detached", "terrace")]
    roads = sorted({(e["tags"].get("highway"), e["tags"].get("name"), e["tags"].get("maxweight"), e["tags"].get("hgv"))
                    for e in els if "highway" in e.get("tags", {}) and e["type"] == "way"}, key=str)
    junc = sorted([(round(hav(lat, lon, e["lat"], e["lon"]), 2), e["tags"].get("name"), e["tags"].get("ref"))
                   for e in els if e.get("tags", {}).get("highway") == "motorway_junction"])
    rail = {}
    for e in els:
        t = e.get("tags", {})
        if t.get("railway") in ("rail", "siding", "yard", "spur"):
            k = t.get("service") or t["railway"]
            rail.setdefault(k, []).append(round(hav(lat, lon, *pos(e))*1000))
    st = sorted([(round(hav(lat, lon, e["lat"], e["lon"])*1000), e["tags"].get("name")) for e in els
                 if e.get("tags", {}).get("railway") in ("station", "halt")])
    summary[name] = {"coord": [lat, lon], "landuse_within_400m": {k: sorted(v, key=lambda x: x["dist_center_km"])[:6] for k, v in lu.items()},
                     "building_types_250m": bld, "residential_buildings_250m": sorted(res_b, key=str)[:15],
                     "roads_300m": roads[:40], "motorway_junctions_4km": junc[:8],
                     "rail_600m_min_dist_m": {k: min(v) for k, v in rail.items()}, "stations_1500m": st[:6]}
(HERE/"osm_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
print(json.dumps(summary, indent=1, ensure_ascii=False))
