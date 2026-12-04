"""Real road distances: OSRM table service (public demo, driving) + FOSSGIS routed-bike (bike profile).
Points: [Altstetten hub, micro-hub HB/Sihlpost, 48 customers of customers_base.json]. One batched call per profile.
Only coordinates are sent (no CST data). Cached to osrm/*.json."""
import json, math, subprocess, sys, urllib.parse
from pathlib import Path
HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
OUT = HERE / "osrm"; OUT.mkdir(exist_ok=True)
UA = {"User-Agent": "hackathon-logistics-study/0.1"}
HUBS = [("ALTSTETTEN", 47.3893, 8.4830), ("MICRO_HB", 47.3775, 8.5330),
        ("GIESSHUEBEL_SINGLE_REF", 47.3610, 8.5220), ("ALTSTETTEN_OSM_CORRECTED_industrial", 47.3950, 8.4840)]
NH = len(HUBS)

def hav(a, b, c, d):
    r = 6371; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2
    return 2*r*math.asin(h**.5)

def points():
    cust = json.loads((S2 / "customers_base.json").read_text())["customers"]
    return HUBS + [(c["name"], c["lat"], c["lon"]) for c in cust]

URLS = {"car": "https://router.project-osrm.org/table/v1/driving/",
        "bike": "https://routing.openstreetmap.de/routed-bike/table/v1/driving/"}

def fetch(profile):
    f = OUT / f"table_{profile}.json"
    if f.exists():
        return json.loads(f.read_text())
    pts = points()
    coords = ";".join(f"{lon:.6f},{lat:.6f}" for _, lat, lon in pts)
    # system curl (the venv's LibreSSL fails the TLS handshake with these servers)
    url = URLS[profile] + coords + "?annotations=distance,duration"
    txt = subprocess.run(["curl", "-s", "-m", "120", "-A", UA["User-Agent"], url], capture_output=True, text=True).stdout
    d = json.loads(txt)
    if d.get("code") != "Ok":
        raise RuntimeError(f"{profile}: {d.get('code')} {d.get('message')}")
    d["_names"] = [n for n, _, _ in pts]; d["_coords"] = [(la, lo) for _, la, lo in pts]
    f.write_text(json.dumps(d))
    return d

def stats(d):
    C = d["_coords"]; n = len(C)
    rat_all, rat_hub = [], {0: [], 1: []}
    spd = []
    for i in range(n):
        for j in range(n):
            if i == j: continue
            s = hav(*C[i], *C[j])
            if s < 0.3: continue
            km = d["distances"][i][j] / 1000
            rat_all.append(km / s)
            if i in (0, 1) and j >= NH: rat_hub[i].append(km / s)
            if d["durations"][i][j]: spd.append(km / (d["durations"][i][j] / 3600))
    # distance-weighted detour (sum road km / sum straight km), hub->customer and customer->customer
    def wsum(sel):
        a = b = 0.0
        for i in range(n):
            for j in range(n):
                if i != j and sel(i, j):
                    a += d["distances"][i][j] / 1000; b += hav(*C[i], *C[j])
        return round(a / b, 3)
    w_hub = wsum(lambda i, j: i < NH and j >= NH); w_cc = wsum(lambda i, j: i >= NH and j >= NH)
    med = lambda x: sorted(x)[len(x)//2]
    mean = lambda x: sum(x)/len(x)
    return {"pairs": len(rat_all), "detour_mean_all": round(mean(rat_all), 3), "detour_median_all": round(med(rat_all), 3),
            "detour_mean_from_altstetten": round(mean(rat_hub[0]), 3), "detour_mean_from_micro": round(mean(rat_hub[1]), 3),
            "hub_to_hub_km": round(d["distances"][0][1]/1000, 2), "hub_to_hub_straight_km": round(hav(*C[0], *C[1]), 2),
            "hub_to_hub_min": round(d["durations"][0][1]/60, 1),
            "freeflow_speed_kmh_mean": round(mean(spd), 1),
            "detour_weighted_hub_to_customer": w_hub, "detour_weighted_customer_to_customer": w_cc}

if __name__ == "__main__":
    res = {}
    for prof in ("car", "bike"):
        try:
            res[prof] = stats(fetch(prof))
        except Exception as e:
            res[prof] = {"error": str(e)}
        print(prof, res[prof])
    (OUT / "osrm_stats.json").write_text(json.dumps(res, indent=1))
