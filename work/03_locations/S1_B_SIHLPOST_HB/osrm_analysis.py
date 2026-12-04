"""Detour factors from osrm/table.json [OSRM] vs straight line. Output osrm/detour_summary.json."""
import json, math, statistics as st, sys
sys.path.insert(0, "../../02_scenarios/S1"); import s1_model as m
d = json.load(open("osrm/table.json")); P = [tuple(p) for p in d["_points"]]; D = d["distances"]; T = d["durations"]
cs = m.load_customers(); w = {}
for c in cs:
    k = (round(c["lat"], 6), round(c["lon"], 6)); w[k] = w.get(k, 0) + c["eup_per_day"]
def stats(pairs):
    sl = sum(m.hav_km(P[i], P[j]) for i, j in pairs); rd = sum(D[i][j] / 1000 for i, j in pairs)
    f = [D[i][j] / 1000 / m.hav_km(P[i], P[j]) for i, j in pairs]
    return dict(n=len(pairs), dist_weighted=round(rd / sl, 3), median=round(st.median(f), 3),
                p10=round(sorted(f)[len(f)//10], 3), p90=round(sorted(f)[9*len(f)//10], 3),
                mean_straight_km=round(sl / len(pairs), 2), mean_road_km=round(rd / len(pairs), 2),
                mean_min=round(sum(T[i][j] for i, j in pairs) / 60 / len(pairs), 1))
cust = range(2, len(P))
out = {}
for h, name in ((0, "candidate_47.3771_8.5351"), (1, "ramp_47.3783_8.5340")):
    out[name] = dict(hub_to_cust=stats([(h, j) for j in cust]), cust_to_hub=stats([(j, h) for j in cust]),
                     eup_weighted_road_km_out=round(sum(D[h][j] / 1000 * w[P[j]] for j in cust) / sum(w.values()), 2),
                     eup_weighted_road_km_back=round(sum(D[j][h] / 1000 * w[P[j]] for j in cust) / sum(w.values()), 2),
                     eup_weighted_straight_km=round(sum(m.hav_km(P[h], P[j]) * w[P[j]] for j in cust) / sum(w.values()), 2))
cc = [(i, j) for i in cust for j in cust if i != j and m.hav_km(P[i], P[j]) > 0.3]
out["cust_to_cust_gt0.3km"] = stats(cc)
out["cust_to_cust_lt3km"] = stats([(i, j) for i, j in cc if m.hav_km(P[i], P[j]) < 3])
allp = [(0, j) for j in cust] + [(j, 0) for j in cust] + cc
out["all_legs_candidate"] = stats(allp)
out["osrm_speed_kmh_all"] = round(sum(D[i][j] for i, j in allp) / sum(T[i][j] for i, j in allp) * 3.6, 1)
json.dump(out, open("osrm/detour_summary.json", "w"), indent=1); print(json.dumps(out, indent=1))
