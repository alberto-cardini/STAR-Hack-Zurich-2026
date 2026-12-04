"""Step 1: OSM site reality check (run once 2026-12-04; do not rerun needlessly - be polite to free APIs).
Nominatim reverse x2 + Overpass x2 (one small query per site; the combined query got 502/504 from overpass-api.de,
kumi.systems, private.coffee and mail.ru mirrors). Uses system curl: the venv's LibreSSL fails TLS with some servers.
Writes osm/nominatim_<site>.json, osm/overpass_<L|G>.json; summarised by osm_summary.py."""
import json, subprocess, time, urllib.parse
from pathlib import Path
OUT = Path(__file__).resolve().parent / "osm"; OUT.mkdir(exist_ok=True)
UA = "logistics-site-study/0.1 (generic client)"
SITES = {"leutschenbach": ("L", 47.4150, 8.5580), "giesshuebel": ("G", 47.3610, 8.5220)}
for k, (s, la, lo) in SITES.items():
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"format": "jsonv2", "lat": la, "lon": lo, "zoom": 18, "addressdetails": 1})
    (OUT / f"nominatim_{k}.json").write_text(subprocess.run(["curl", "-s", "-A", UA, url], capture_output=True, text=True).stdout)
    time.sleep(1.5)
    c = f"{la},{lo}"
    q = (f'[out:json][timeout:60];(way(around:300,{c})["landuse"];way(around:200,{c})["building"];way(around:500,{c})["railway"];'
         f'node(around:800,{c})["railway"~"station|halt"];node(around:4000,{c})["highway"="motorway_junction"];'
         f'way(around:120,{c})["highway"];);out tags center;')
    r = subprocess.run(["curl", "-s", "-m", "90", "-A", UA, "--data-urlencode", f"data={q}",
                        "https://overpass-api.de/api/interpreter"], capture_output=True, text=True).stdout
    (OUT / f"overpass_{s}.json").write_text(r)
    time.sleep(20)
