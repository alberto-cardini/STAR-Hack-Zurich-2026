"""Detour factors and implied speeds from the OSRM table (raw/osrm_table.json). Writes results/osrm_analysis.json."""
import json, math, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent
pts = json.loads((HERE / "raw" / "osrm_points.json").read_text())
d = json.loads((HERE / "raw" / "osrm_table.json").read_text())
D, T = d["distances"], d["durations"]
def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371*math.asin(math.sqrt(h))
NP = 4
cust_idx = range(NP, len(pts))
out = {}
for i in range(NP):
    rows = [(hav(pts[i], pts[j]), D[i][j]/1000, T[i][j]/60, D[j][i]/1000, T[j][i]/60) for j in cust_idx]
    sl = sum(r[0] for r in rows); rd = sum(r[1] for r in rows); rb = sum(r[3] for r in rows)
    out[pts[i]["id"]] = dict(
        mean_straight_km=round(sl/len(rows), 2), mean_road_km_out=round(rd/len(rows), 2), mean_road_km_back=round(rb/len(rows), 2),
        detour_out=round(rd/sl, 3), detour_back=round(rb/sl, 3),
        median_detour_out=round(st.median(r[1]/r[0] for r in rows if r[0] > 0.3), 3),
        mean_min_out=round(sum(r[2] for r in rows)/len(rows), 1),
        osrm_speed_kmh_out=round(rd/(sum(r[2] for r in rows)/60), 1),
        model_min_out_truck=round(sl/len(rows)*1.3/18*60, 1),
        min_road_km=round(min(r[1] for r in rows), 2), max_road_km=round(max(r[1] for r in rows), 2))
# customer <-> customer (nearest-neighbour hops as in the tours, and all pairs < 3 km straight)
cc_sl, cc_rd, cc_t, nn = 0, 0, 0, []
for a in cust_idx:
    best = None
    for b in cust_idx:
        if a == b: continue
        s = hav(pts[a], pts[b])
        if s < 0.05: continue
        if s < 3.0:
            cc_sl += s; cc_rd += D[a][b]/1000; cc_t += T[a][b]/60
        if best is None or s < best[0]: best = (s, D[a][b]/1000, T[a][b]/60)
    nn.append(best)
out["customer_pairs_lt3km"] = dict(detour=round(cc_rd/cc_sl, 3), osrm_speed_kmh=round(cc_rd/(cc_t/60), 1))
out["customer_nearest_neighbour_hops"] = dict(detour=round(sum(x[1] for x in nn)/sum(x[0] for x in nn), 3),
                                               mean_straight_km=round(st.mean(x[0] for x in nn), 2),
                                               osrm_speed_kmh=round(sum(x[1] for x in nn)/(sum(x[2] for x in nn)/60), 1))
(HERE / "results" / "osrm_analysis.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
