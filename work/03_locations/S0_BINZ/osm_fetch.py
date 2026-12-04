"""[OSM] Site reality check for S0-BINZ portal (47.3615, 8.5200). Few polite requests, cached to osm/."""
import json, time, sys
from pathlib import Path
import requests

HERE = Path(__file__).resolve().parent
OUT = HERE / "osm"
LAT, LON = 47.3615, 8.5200
UA = {"User-Agent": "hackathon-logistics-study/1.0 (generic client)"}
OVERPASS = ["https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter"]

Q = f"""[out:json][timeout:60];
(
  way(around:700,{LAT},{LON})[landuse];
  relation(around:700,{LAT},{LON})[landuse];
  way(around:900,{LAT},{LON})[railway];
  node(around:900,{LAT},{LON})[railway~"station|halt|yard"];
  way(around:2500,{LAT},{LON})[highway~"motorway|motorway_link|trunk|trunk_link|primary"];
  way(around:400,{LAT},{LON})[building];
  way(around:1200,{LAT},{LON})[highway][maxweight];
  way(around:1200,{LAT},{LON})[highway][hgv];
  node(around:2500,{LAT},{LON})[highway=motorway_junction];
);
out tags center;"""


def fetch(name, fn):
    p = OUT / name
    if p.exists():
        return json.loads(p.read_text())
    for attempt in range(2):
        try:
            d = fn()
            p.write_text(json.dumps(d, indent=1))
            return d
        except Exception as e:  # retry once, then fall back
            print("fail", name, e, file=sys.stderr)
            time.sleep(5)
    return None


def overpass():
    for url in OVERPASS:
        try:
            r = requests.post(url, data={"data": Q}, headers=UA, timeout=90)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print("overpass fail", url, e, file=sys.stderr)
    raise RuntimeError("overpass")


def nominatim():
    r = requests.get("https://nominatim.openstreetmap.org/reverse",
                     params=dict(lat=LAT, lon=LON, format="jsonv2", zoom=17, addressdetails=1), headers=UA, timeout=30)
    r.raise_for_status()
    return r.json()


if __name__ == "__main__":
    a = fetch("overpass_site.json", overpass)
    time.sleep(2)
    b = fetch("nominatim_reverse.json", nominatim)
    print(len(a["elements"]) if a else None, b.get("display_name") if b else None)
