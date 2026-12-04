"""2nd Overpass query: the candidate coordinate (47.3855, 8.4735) lies ~1 km SOUTH of the actual rail land
(Nominatim: Rangierbahnhof Muelligen landuse=railway centroid 47.3954, 8.4740; Postzentrum Muelligen 47.3960, 8.4695).
This query checks the corrected site at the south edge of the yard (47.3945, 8.4745). Cached in raw/osm_mul2.json."""
import json, math, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
LAT, LON = 47.3945, 8.4745
cache = HERE / "raw" / "osm_mul2.json"
Q = f"""[out:json][timeout:60];
(
  way(around:600,{LAT},{LON})[landuse];
  relation(around:600,{LAT},{LON})[landuse];
  way(around:500,{LAT},{LON})[railway~"rail|siding|spur|yard"];
  way(around:1500,{LAT},{LON})[highway~"motorway|motorway_link|trunk|trunk_link|primary|secondary"];
  way(around:500,{LAT},{LON})[highway~"tertiary|unclassified|service|residential"][name];
  way(around:500,{LAT},{LON})[building][name];
  way(around:800,{LAT},{LON})[~"maxweight|hgv|maxheight"~"."];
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
rows = []
for e in d["elements"]:
    t = e.get("tags", {}); c = e.get("center") or {}
    if not c: continue
    rows.append(dict(km=round(hav((LAT, LON), (c["lat"], c["lon"])), 3), lat=round(c["lat"], 5), lon=round(c["lon"], 5),
                     tags={k: v for k, v in t.items() if k in ("landuse", "name", "railway", "service", "usage", "operator",
                           "highway", "ref", "building", "maxweight", "hgv", "maxheight", "industrial", "maxspeed")}))
rows.sort(key=lambda r: r["km"])
summ = {}
for r in rows:
    t = r["tags"]
    key = ("landuse:" + t["landuse"]) if "landuse" in t else ("railway:" + t["railway"] + "/" + t.get("service", "-")) if "railway" in t \
        else ("road:" + t["highway"]) if "highway" in t else ("building:" + t.get("building", "?"))
    summ.setdefault(key, []).append(r)
(HERE / "results" / "osm_summary2.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
for k, v in sorted(summ.items()):
    names = sorted({(x["tags"].get("name") or x["tags"].get("ref") or "-") for x in v})[:8]
    print(f"{k:28s} n={len(v):3d} nearest={v[0]['km']:.2f} km  {names}")
for r in rows:
    if any(k in r["tags"] for k in ("maxweight", "hgv", "maxheight")): print("RESTR", r)
