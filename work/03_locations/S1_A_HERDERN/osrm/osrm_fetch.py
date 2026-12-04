"""One OSRM demo table call (car profile): 3 hub variants + 44 unique S1 customer sites. [OSRM]"""
import json, sys, subprocess
sys.path.insert(0, "/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/work/02_scenarios/S1")
import s1_model as m
HUBS = {"A_orig": (47.3839, 8.5070),          # candidates.json point (lands on apartment block Herdernstrasse 70)
        "A1_schlachthof": (47.3850, 8.5055),  # north part of Schlachthofareal, next to Hohlstrasse / SBB yard
        "A2_pfingstweid": (47.3893, 8.5060)}  # north of the SBB yard, Pfingstweidstrasse industrial strip
cs = m.load_customers()
pts, seen = [], set()
for k, v in HUBS.items():
    pts.append({"id": k, "lat": v[0], "lon": v[1]})
for c in cs:
    key = (round(c["lat"], 6), round(c["lon"], 6))
    if key in seen: continue
    seen.add(key); pts.append({"id": c["site_id"], "lat": c["lat"], "lon": c["lon"], "kreis": c.get("kreis")})
coords = ";".join(f"{p['lon']:.6f},{p['lat']:.6f}" for p in pts)
url = f"https://router.project-osrm.org/table/v1/driving/{coords}?annotations=distance,duration"
out = subprocess.run(["curl", "-s", "-m", "90", "-A", "hackathon-logistics-study/1.0", url], capture_output=True, text=True).stdout  # curl: venv LibreSSL fails TLS
d = json.loads(out); d["points"] = pts
json.dump(d, open(sys.argv[1], "w"))
print(d.get("code"), len(pts))
