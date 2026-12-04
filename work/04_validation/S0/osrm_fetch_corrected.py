"""ONE OSRM table call (public demo server, driving profile) for the CORRECTED S0 portal points + the 71 unique
customer coordinates (same list/order as 03_locations/S0_MUL/raw/osrm_points.json, minus its 4 old portals).
Only coordinates are sent. Cached in osrm/table_corrected.json."""
import json, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
MULPTS = HERE.parents[1] / "03_locations" / "S0_MUL" / "raw" / "osrm_points.json"
PORTALS = [("HB_c", 47.3805, 8.5325),     # [ASSUMPTION] SBB yard strip SW of Sihlquai, centre of OSM service=yard tracks
           ("BINZ_c", 47.3620, 8.5132),   # Binz industrial core fallback (S0_BINZ README)
           ("MUL_c", 47.3945, 8.4745)]    # Muelligen rail-yard south edge (S0_MUL README)
cust = [p for p in json.loads(MULPTS.read_text()) if p["id"] not in ("MUL_given", "MUL_rail", "BINZ", "HB")]
pts = [dict(id=i, lat=a, lon=b) for i, a, b in PORTALS] + cust
(HERE / "osrm" / "points_corrected.json").write_text(json.dumps(pts, indent=1))
cache = HERE / "osrm" / "table_corrected.json"
if not cache.exists():
    coords = ";".join(f"{p['lon']:.6f},{p['lat']:.6f}" for p in pts)
    url = f"https://router.project-osrm.org/table/v1/driving/{coords}?annotations=distance,duration"
    txt = subprocess.run(["curl", "-s", "--max-time", "120", "-A", "student-logistics-study/0.1", url],
                         capture_output=True, text=True).stdout
    d = json.loads(txt); assert d.get("code") == "Ok", txt[:300]
    cache.write_text(json.dumps(d))
d = json.loads(cache.read_text())
print(len(pts), "points", len(d["distances"]))
for p, s in zip(pts[:3], d["sources"][:3]):
    print(p["id"], "snapped", round(s["distance"]), "m to", s.get("name"), s["location"])
