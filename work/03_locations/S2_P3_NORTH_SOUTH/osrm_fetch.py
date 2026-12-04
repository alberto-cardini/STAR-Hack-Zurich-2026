"""Step 2: one OSRM table call (public demo, driving): 2 hubs + Altstetten portal + 48 base customers.
Writes osrm/table.json (points, distances m, durations s)."""
import json, sys, requests
from pathlib import Path
HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
cust = json.loads((S2 / "customers_base.json").read_text())["customers"]
pts = [("HUB_LEUTSCHENBACH", 47.4150, 8.5580), ("HUB_GIESSHUEBEL", 47.3610, 8.5220), ("PORTAL_ALTSTETTEN", 47.3893, 8.4830)]
pts += [(c["name"], c["lat"], c["lon"]) for c in cust]
coords = ";".join(f"{lo:.6f},{la:.6f}" for _, la, lo in pts)
url = f"https://router.project-osrm.org/table/v1/driving/{coords}"
import subprocess  # system curl (venv LibreSSL fails the TLS handshake with the OSRM demo)
r_txt = subprocess.run(["curl", "-s", "-m", "60", "-A", "logistics-site-study/0.1", url + "?annotations=distance,duration"], capture_output=True, text=True).stdout
d = json.loads(r_txt)
print(d.get("code"))
(HERE / "osrm").mkdir(exist_ok=True)
(HERE / "osrm" / "table.json").write_text(json.dumps({"source": "router.project-osrm.org table/v1/driving, 2026-12-04", "points": pts,
    "distances_m": d.get("distances"), "durations_s": d.get("durations")}, indent=0))
