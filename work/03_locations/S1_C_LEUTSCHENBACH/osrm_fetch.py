"""OSRM demo table: C hub (and corrected point) <-> 44 S1 customer sites. 2 requests. [OSRM]"""
import json, subprocess, pathlib, sys
H = pathlib.Path(__file__).parent
sys.path.insert(0, str(H.parents[1] / "02_scenarios/S1"))
import s1_model as m
cs = m.load_customers()
sites = {}
for c in cs:
    sites.setdefault(c["site_id"], (c["lat"], c["lon"]))
hubs = {"C": (47.4142, 8.5519), "C2": (47.4165, 8.5600), "C3": (47.4168, 8.5650), "A": (47.3839, 8.507), "B": (47.3771, 8.5351)}
pts = list(hubs.values()) + list(sites.values())
coords = ";".join(f"{lo},{la}" for la, lo in pts)
nh = len(hubs)
out = {"hubs": hubs, "sites": sites}
for name, qs in (("out", f"sources={';'.join(map(str,range(nh)))}"),
                 ("in", f"destinations={';'.join(map(str,range(nh)))}")):
    u = f"https://router.project-osrm.org/table/v1/driving/{coords}?{qs}&annotations=distance,duration"
    # curl instead of requests: the venv's LibreSSL fails the TLS handshake with the OSRM demo server
    out[name] = json.loads(subprocess.run(["curl", "-s", "-A", "hackathon-student-study/1.0", u], capture_output=True, text=True, check=True).stdout)
json.dump(out, open(H / "osrm/table.json", "w"))
print("ok")
