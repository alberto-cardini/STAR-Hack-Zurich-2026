"""ONE OSRM table call (public demo router.project-osrm.org, driving profile, free-flow car durations):
4 portals (MUL as given, MUL corrected onto the rail land, BINZ and HB for reference) + all unique customer
coordinates of customers_base.json (71). Cached in raw/osrm_table.json; points in raw/osrm_points.json.
Only coordinates are sent (no CST data)."""
import json, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
S0 = HERE.parents[1] / "02_scenarios" / "S0"
cust = json.loads((S0 / "customers_base.json").read_text())["customers"]
PORTALS = [("MUL_given", 47.3855, 8.4735), ("MUL_rail", 47.3945, 8.4745), ("BINZ", 47.3615, 8.5200), ("HB", 47.3812, 8.5355)]
pts, seen = [dict(id=i, lat=a, lon=b) for i, a, b in PORTALS], set()
for c in cust:
    k = (round(c["lat"], 6), round(c["lon"], 6))
    if k not in seen:
        seen.add(k); pts.append(dict(id=c["id"], lat=k[0], lon=k[1]))
(HERE / "raw" / "osrm_points.json").write_text(json.dumps(pts, indent=1))
cache = HERE / "raw" / "osrm_table.json"
if not cache.exists():
    coords = ";".join(f"{p['lon']:.6f},{p['lat']:.6f}" for p in pts)
    url = f"https://router.project-osrm.org/table/v1/driving/{coords}?annotations=distance,duration"
    for attempt in range(2):
        txt = subprocess.run(["curl", "-s", "--max-time", "120", "-A", "student-logistics-study/0.1", url],
                             capture_output=True, text=True).stdout
        try:
            d = json.loads(txt); assert d.get("code") == "Ok", d.get("code"); cache.write_text(json.dumps(d)); break
        except Exception as e:
            print("attempt", attempt, "failed", e, txt[:200])
d = json.loads(cache.read_text())
print(len(pts), "points;", len(d["distances"]), "x", len(d["distances"][0]))
for p, s in zip(pts, d["sources"]):
    if s.get("distance", 0) > 80: print("snap >80 m:", p["id"], round(s["distance"]), s.get("name"))
