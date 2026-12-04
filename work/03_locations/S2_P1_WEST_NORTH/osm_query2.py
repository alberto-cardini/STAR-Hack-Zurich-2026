"""Follow-up: the candidate Altstetten coordinate falls in a residential block (osm_summary.json). Geocode Vulkanstrasse
(Nominatim, 1 request) and list industrial/railway landuse polygons within 1.5 km of both sites (Overpass, 1 request)."""
import json, math, time, requests
from pathlib import Path
HERE = Path(__file__).resolve().parent
H = {"User-Agent": "hackathon-logistics-study/0.1 (generic client)"}
def hav(a, b, c, d):
    r = 6371.0; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*r*math.asin(math.sqrt(h))
cache = HERE/"raw"/"nominatim_vulkanstrasse.json"
if not cache.exists():
    r = requests.get("https://nominatim.openstreetmap.org/search", params={"q": "Vulkanstrasse, Zürich", "format": "json", "limit": 3}, headers=H, timeout=60)
    cache.write_text(r.text)
nom = json.loads(cache.read_text())
print("Nominatim Vulkanstrasse:", [(x["lat"], x["lon"], x["display_name"][:80]) for x in nom])
q = """[out:json][timeout:90];
( way(around:1200,47.3893,8.4830)[landuse~"^(industrial|railway|commercial)$"];
  way(around:1000,47.4150,8.5580)[landuse~"^(industrial|railway|commercial)$"]; );
out tags center;"""  # radii 1200 m (Altstetten) / 1000 m (Leutschenbach)
cache2 = HERE/"raw"/"osm_landuse_1500m.json"
if not cache2.exists():
    for url in ("https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass-api.de/api/interpreter"):
        try:
            r = requests.post(url, data={"data": q}, headers=H, timeout=150); r.raise_for_status(); cache2.write_text(json.dumps(r.json())); break
        except Exception as ex:
            print("fail", url, ex); time.sleep(10)
d = json.loads(cache2.read_text())
out = {}
for site, (la, lo) in {"altstetten": (47.3893, 8.4830), "leutschenbach": (47.4150, 8.5580)}.items():
    rows = []
    for e in d["elements"]:
        c = e.get("center");
        if not c: continue
        dist = hav(la, lo, c["lat"], c["lon"])
        if dist <= 1.5:
            rows.append({"landuse": e["tags"]["landuse"], "name": e["tags"].get("name"), "dist_km": round(dist, 2),
                         "center": [round(c["lat"], 5), round(c["lon"], 5)]})
    out[site] = sorted([r for r in rows if r["landuse"] in ("industrial", "railway")], key=lambda r: r["dist_km"])[:15]
out["nominatim_vulkanstrasse"] = [{"lat": x["lat"], "lon": x["lon"], "name": x["display_name"]} for x in nom]
(HERE/"osm_summary2.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
