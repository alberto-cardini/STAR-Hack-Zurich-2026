"""One OSRM table call (52 points) (public demo server, driving profile): 2 candidate hubs + 1 alternative Altstetten site
(Vulkanstrasse north of the tracks, Nominatim) + single-hub reference Giesshuebel + 48 base customers. Writes raw/osrm_table.json and osrm_points.json."""
import json, sys, requests
from pathlib import Path
HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
cust = json.loads((S2/"customers_base.json").read_text())["customers"]
pts = [{"id": "HUB_ALTSTETTEN", "lat": 47.3893, "lon": 8.4830},
       {"id": "HUB_LEUTSCHENBACH", "lat": 47.4150, "lon": 8.5580},
       {"id": "ALT_VULKANSTRASSE_N", "lat": 47.3960, "lon": 8.4737},
       {"id": "REF_GIESSHUEBEL", "lat": 47.3610, "lon": 8.5220}]   # best single-hub reference (candidates.json)
pts += [{"id": c["name"], "lat": c["lat"], "lon": c["lon"]} for c in cust]
(HERE/"raw"/"osrm_points.json").write_text(json.dumps(pts, indent=1, ensure_ascii=False))
cache = HERE/"raw"/"osrm_table52.json"   # call 2 (call 1 = 51 points without Giesshuebel, kept as raw/osrm_table.json)
if not cache.exists():
    coords = ";".join(f"{p['lon']:.6f},{p['lat']:.6f}" for p in pts)
    url = f"https://router.project-osrm.org/table/v1/driving/{coords}"
    import subprocess   # python's LibreSSL fails the TLS handshake with this server -> system curl
    txt = subprocess.run(["curl", "-s", "--max-time", "120", "-A", "hackathon-logistics-study/0.1", url + "?annotations=distance,duration"],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(txt)
    assert d.get("code") == "Ok", d.get("code")
    cache.write_text(json.dumps(d))
d = json.loads(cache.read_text())
print(len(d["distances"]), "x", len(d["distances"][0]), "snapped max offset m:",
      max(s.get("distance", 0) for s in d["sources"]))
for p, s in zip(pts, d["sources"]):
    if s.get("distance", 0) > 80: print("  snap >80 m:", p["id"], round(s["distance"]), s.get("name"))
