"""Measured detour factor and free-flow speeds from osrm/table.json [OSRM] -> osrm/osrm_detour.json"""
import json, math, statistics as st
from pathlib import Path
H = Path(__file__).resolve().parent
d = json.loads((H / "osrm" / "table.json").read_text())
P, D, T = d["points"], d["distances_m"], d["durations_s"]
def hav(a, b, c, e):
    r = 6371; p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(e-b)/2)**2
    return 2*r*math.asin(math.sqrt(h))
def stats(pairs):
    r = [D[i][j] / 1000 / hav(*P[i][1:], *P[j][1:]) for i, j in pairs]
    kmw = sum(D[i][j] for i, j in pairs) / 1000 / sum(hav(*P[i][1:], *P[j][1:]) for i, j in pairs)
    sp = [D[i][j] / T[i][j] * 3.6 for i, j in pairs]
    return {"n": len(pairs), "detour_median": round(st.median(r), 3), "detour_km_weighted": round(kmw, 3),
            "detour_p10_p90": [round(sorted(r)[len(r)//10], 3), round(sorted(r)[9*len(r)//10], 3)], "freeflow_kmh_median": round(st.median(sp), 1)}
n = len(P)
allp = [(i, j) for i in range(n) for j in range(n) if i != j and hav(*P[i][1:], *P[j][1:]) >= 0.3]
out = {"source": d["source"], "all_pairs_ge_300m": stats(allp),
       "from_leutschenbach": stats([(0, j) for j in range(3, n)]), "from_giesshuebel": stats([(1, j) for j in range(3, n)]),
       "leutschenbach_to_giesshuebel": {"road_km": round(D[0][1] / 1000, 2), "min_freeflow": round(T[0][1] / 60, 1),
                                         "straight_km": round(hav(*P[0][1:], *P[1][1:]), 2)},
       "portal_to_hubs_road_km": {"L": round(D[2][0] / 1000, 2), "G": round(D[2][1] / 1000, 2)}}
(H / "osrm" / "osrm_detour.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
