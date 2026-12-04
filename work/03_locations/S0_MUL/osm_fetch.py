"""Overpass reality check around the S0-MUL portal (47.3855, 8.4735). One query, cached in raw/osm_mul.json.
Uses system curl (python LibreSSL handshake issue with some public servers)."""
import json, math, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
LAT, LON = 47.3855, 8.4735
cache = HERE / "raw" / "osm_mul.json"
Q = f"""[out:json][timeout:60];
(
  way(around:700,{LAT},{LON})[landuse];
  relation(around:700,{LAT},{LON})[landuse];
  way(around:700,{LAT},{LON})[railway~"rail|siding|spur|yard"];
  nwr(around:900,{LAT},{LON})[name~"Post|Mülligen|Muelligen",i];
  nwr(around:900,{LAT},{LON})[building~"industrial|warehouse|commercial|residential|apartments|house"][name];
  way(around:1200,{LAT},{LON})[highway~"motorway|motorway_link|trunk|primary"];
  node(around:3000,{LAT},{LON})[highway=motorway_junction];
  way(around:700,{LAT},{LON})[maxweight];
  way(around:700,{LAT},{LON})[hgv];
);
out tags center;"""
if not cache.exists():
    for ep in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        r = subprocess.run(["curl", "-s", "--max-time", "90", "-A", "student-logistics-study/0.1",
                            "--data-urlencode", f"data={Q}", ep], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout); cache.write_text(json.dumps(d)); break
        except Exception:
            print("failed", ep, r.stdout[:200])
d = json.loads(cache.read_text())
def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371*math.asin(math.sqrt(h))
out = {"landuse": {}, "rail": {}, "named": [], "roads": {}, "junctions": [], "restrictions": []}
for e in d["elements"]:
    t = e.get("tags", {}); c = e.get("center") or {"lat": e.get("lat"), "lon": e.get("lon")}
    if c["lat"] is None: continue
    dist = round(hav((LAT, LON), (c["lat"], c["lon"])), 3)
    if "landuse" in t:
        out["landuse"].setdefault(t["landuse"], []).append(dict(name=t.get("name"), km=dist))
    if t.get("railway") in ("rail", "siding", "spur", "yard"):
        k = f"{t.get('railway')}/{t.get('service', '-')}/{t.get('usage', '-')}"
        out["rail"].setdefault(k, []).append(dict(name=t.get("name"), operator=t.get("operator"), km=dist))
    if "highway" in t and t["highway"] != "motorway_junction":
        out["roads"].setdefault(t.get("name") or t.get("ref") or t["highway"], dict(type=t["highway"], ref=t.get("ref"), km=dist))
        if dist < out["roads"][t.get("name") or t.get("ref") or t["highway"]]["km"]:
            out["roads"][t.get("name") or t.get("ref") or t["highway"]]["km"] = dist
    if t.get("highway") == "motorway_junction":
        out["junctions"].append(dict(name=t.get("name"), ref=t.get("ref"), km=dist, lat=c["lat"], lon=c["lon"]))
    if "maxweight" in t or "hgv" in t:
        out["restrictions"].append(dict(name=t.get("name"), maxweight=t.get("maxweight"), hgv=t.get("hgv"), km=dist))
    if "name" in t and ("Post" in t["name"] or "lligen" in t["name"] or "building" in t):
        out["named"].append(dict(name=t["name"], kind={k: t[k] for k in ("building", "amenity", "operator", "landuse", "railway", "office", "industrial") if k in t}, km=dist))
for k in out["landuse"]: out["landuse"][k].sort(key=lambda x: x["km"])
for k in out["rail"]: out["rail"][k].sort(key=lambda x: x["km"])
out["named"].sort(key=lambda x: x["km"]); out["junctions"].sort(key=lambda x: x["km"])
(HERE / "results" / "osm_summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print("elements", len(d["elements"]))
print("LANDUSE nearest:", {k: (len(v), v[0]["km"]) for k, v in out["landuse"].items()})
print("RAIL:", {k: (len(v), v[0]["km"], v[0]["operator"]) for k, v in out["rail"].items()})
print("NAMED:", out["named"][:30])
print("ROADS:", sorted(out["roads"].items(), key=lambda x: x[1]["km"])[:25])
print("JUNCTIONS:", out["junctions"][:8])
print("RESTR:", out["restrictions"][:15])
