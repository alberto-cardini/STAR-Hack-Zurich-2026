"""Site reality check via Overpass (OSM, ODbL). Few polite requests; results cached in osm/*.json."""
import json, math, sys, time, requests
from pathlib import Path
OUT = Path(__file__).resolve().parent / "osm"; OUT.mkdir(exist_ok=True)
EP = ["https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
      "https://overpass-api.de/api/interpreter"]
UA = {"User-Agent": "hackathon-logistics-study/0.1"}
A = (47.3893, 8.4830); M = (47.3775, 8.5330)

def hav(a, b, c, d):
    r = 6371; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*r*math.asin(h**.5)

def q(name, ql):
    f = OUT / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text())
    for wait in (0, 5, 15, 30):
        time.sleep(wait)
        for ep in EP:
            try:
                r = requests.post(ep, data={"data": ql}, headers=UA, timeout=90)
                if r.status_code == 200 and r.text.lstrip().startswith("{"):
                    f.write_text(r.text); return r.json()
            except Exception as e:
                print("err", ep, e, file=sys.stderr)
    raise SystemExit("overpass failed " + name)

QUERIES = {
 "landuse": f"""[out:json][timeout:60];
(way(around:350,{A[0]},{A[1]})[landuse]; way(around:350,{M[0]},{M[1]})[landuse];
 way(around:350,{A[0]},{A[1]})[railway~"rail|yard"]; );
out tags center;""",
 "micro_detail": f"""[out:json][timeout:60];
(way(around:300,{M[0]},{M[1]})[amenity=parking]; node(around:300,{M[0]},{M[1]})[amenity=parking];
 way(around:250,{M[0]},{M[1]})[building][name];
 way(around:1500,{M[0]},{M[1]})[highway=pedestrian];
 way(around:1500,{M[0]},{M[1]})[highway][motor_vehicle~"no|delivery|destination"];
 way(around:1500,{M[0]},{M[1]})[highway][access~"no|delivery"];
 way(around:200,{M[0]},{M[1]})[highway~"primary|secondary|tertiary|unclassified|residential|service"][name]; );
out tags center;""",
 "edge_detail": f"""[out:json][timeout:60];
(way(around:400,{A[0]},{A[1]})[building][name]; way(around:400,{A[0]},{A[1]})[building~"industrial|warehouse|commercial"];
 way(around:200,{A[0]},{A[1]})[highway][name]; node(around:600,{A[0]},{A[1]})[railway=station];
 way(around:400,{A[0]},{A[1]})[landuse=residential]; );
out tags center;""",
 "junctions": f"""[out:json][timeout:60];
(node(around:5000,{A[0]},{A[1]})[highway=motorway_junction]; node(around:5000,{M[0]},{M[1]})[highway=motorway_junction];);
out;""",
}

if __name__ == "__main__" and "--second" not in sys.argv:
    summary = {}
    for k, ql in QUERIES.items():
        d = q(k, ql); time.sleep(2)
        rows = []
        for el in d["elements"]:
            c = el.get("center") or ({"lat": el["lat"], "lon": el["lon"]} if "lat" in el else None)
            t = el.get("tags", {})
            rows.append({"type": el["type"], "id": el["id"], "tags": t,
                         "d_altstetten_km": round(hav(*A, c["lat"], c["lon"]), 3) if c else None,
                         "d_micro_km": round(hav(*M, c["lat"], c["lon"]), 3) if c else None})
        summary[k] = rows
        print(k, len(rows))
    (OUT / "osm_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))

# second, follow-up query (run once): where is the actual industrial land around Altstetten, and what sits next to the micro-hub
QUERIES2 = {
 "altstetten_industrial": f"""[out:json][timeout:60];
(way(around:1300,{A[0]},{A[1]})[landuse~"industrial|railway|commercial"]; way(around:1300,{A[0]},{A[1]})[highway][name~"Vulkanstrasse|Hohlstrasse|Mülligerstrasse|Rautistrasse|Flurstrasse"];);
out tags center;""",
 "micro_neighbours": f"""[out:json][timeout:60];
(way(around:150,{M[0]},{M[1]})[building]; way(around:150,{M[0]},{M[1]})[landuse];);
out tags center;""",
}
if __name__ == "__main__" and "--second" in sys.argv:
    for k, ql in QUERIES2.items():
        d = q(k, ql); time.sleep(2)
        print(k, len(d["elements"]))
        for el in d["elements"]:
            c = el.get("center"); t = el.get("tags", {})
            keep = {a: b for a, b in t.items() if a in ("landuse", "name", "building", "highway", "building:levels")}
            print("  ", el["id"], keep, round(hav(*A, c["lat"], c["lon"]), 2), round(hav(*M, c["lat"], c["lon"]), 3), (round(c["lat"], 4), round(c["lon"], 4)))
