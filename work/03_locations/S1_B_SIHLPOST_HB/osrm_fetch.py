"""One OSRM table call (driving, router.project-osrm.org) via curl (python ssl too old): hub B + corrected point +
44 unique S1 customer sites. Writes osrm/table.json [OSRM]."""
import json, sys, subprocess
sys.path.insert(0, "../../02_scenarios/S1"); import s1_model as m
HUBS = [(47.3771, 8.5351), (47.3783, 8.5340)]   # candidate; corrected = 4.1 m underground ramp, Lagerstrasse (OSM node 3628302721)
cs = m.load_customers(); pts = list(HUBS)
for c in cs:
    k = (round(c["lat"], 6), round(c["lon"], 6))
    if k not in pts: pts.append(k)
coords = ";".join(f"{lo},{la}" for la, lo in pts)
url = f"https://router.project-osrm.org/table/v1/driving/{coords}?annotations=distance,duration"
out = subprocess.run(["curl", "-s", "-A", "hackathon-logistics-study/0.1", url], capture_output=True, text=True).stdout
d = json.loads(out); d["_points"] = pts; json.dump(d, open("osrm/table.json", "w"))
print(d["code"], len(pts))
