"""One OSRM demo table call (driving): portal S0-HB + all unique customer coordinates (3-shipper set).
Writes osrm/table.json and osrm/detour_summary.json. Only coordinates are sent [public data rule]."""
import json, sys, math, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m
PORTAL = (47.3812, 8.5355)
cust = m.load_customers("3_shippers_100eup")
pts = [PORTAL] + sorted({(round(c["lat"], 6), round(c["lon"], 6)) for c in cust})
out = HERE / "osrm" / "table.json"
if not out.exists():
    coords = ";".join(f"{lon},{lat}" for lat, lon in pts)
    # system curl (python's LibreSSL fails the TLS handshake with the demo server)
    raw = subprocess.run(["curl", "-s", "-m", "90", "-A", "hackathon-location-study/1.0",
                          f"https://router.project-osrm.org/table/v1/driving/{coords}?annotations=distance,duration"],
                         capture_output=True, text=True, check=True).stdout
    js = json.loads(raw); js["_points"] = pts
    out.write_text(json.dumps(js))
js = json.loads(out.read_text())
D, T = js["distances"], js["durations"]
def stats(pairs):
    f = [D[i][j] / 1000 / m.hav_km(pts[i], pts[j]) for i, j in pairs if m.hav_km(pts[i], pts[j]) > 0.3]
    sp = [D[i][j] / T[i][j] * 3.6 for i, j in pairs if T[i][j] > 0 and m.hav_km(pts[i], pts[j]) > 0.3]
    f.sort(); sp.sort()
    return dict(n=len(f), detour_mean=round(sum(f)/len(f), 3), detour_median=round(f[len(f)//2], 3),
                detour_p10=round(f[len(f)//10], 3), detour_p90=round(f[9*len(f)//10], 3),
                osrm_speed_kmh_median=round(sp[len(sp)//2], 1))
n = len(pts)
portal_out = [(0, j) for j in range(1, n)]
portal_in = [(j, 0) for j in range(1, n)]
# inter-customer: only pairs < 3 km straight line (typical tour hops)
inter = [(i, j) for i in range(1, n) for j in range(1, n) if i != j and m.hav_km(pts[i], pts[j]) < 3.0]
# distance-weighted factor portal<->customers (sum of road km / sum of straight km)
sw = lambda pr: round(sum(D[i][j] for i, j in pr) / 1000 / sum(m.hav_km(pts[i], pts[j]) for i, j in pr), 3)
summ = dict(points=n, code=js.get("code"),
            portal_to_customers=stats(portal_out), customers_to_portal=stats(portal_in),
            inter_customer_lt3km=stats(inter),
            weighted_factor_portal_out=sw(portal_out), weighted_factor_portal_in=sw(portal_in),
            weighted_factor_inter=sw(inter),
            straight_km_portal_to_customers_mean=round(sum(m.hav_km(PORTAL, p) for p in pts[1:]) / (n - 1), 2),
            road_km_portal_to_customers_mean=round(sum(D[0][j] for j in range(1, n)) / 1000 / (n - 1), 2),
            road_min_portal_to_customers_mean=round(sum(T[0][j] for j in range(1, n)) / 60 / (n - 1), 1))
(HERE / "osrm" / "detour_summary.json").write_text(json.dumps(summ, indent=1))
print(json.dumps(summ, indent=1))
