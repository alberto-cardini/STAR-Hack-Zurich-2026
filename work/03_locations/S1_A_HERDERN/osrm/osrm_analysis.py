"""Detour factors and stems from the OSRM table (car). [OSRM] vs straight line [CALC]."""
import json, math, statistics as st, sys
D = json.load(open(sys.argv[1])); pts = D["points"]; dist = D["distances"]; dur = D["durations"]
def hav(a, b):
    R=6371.0; la1,lo1,la2,lo2=map(math.radians,(a["lat"],a["lon"],b["lat"],b["lon"]))
    h=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2; return 2*R*math.asin(math.sqrt(h))
H = [i for i,p in enumerate(pts) if p["id"].startswith("A")]; C = [i for i in range(len(pts)) if i not in H]
out = {}
def stats(pairs):
    s = [(hav(pts[i],pts[j]), dist[i][j]/1000, dur[i][j]/60) for i,j in pairs if hav(pts[i],pts[j]) > 0.2]
    return dict(pairs=len(s), detour_weighted=round(sum(b for a,b,c in s)/sum(a for a,b,c in s),3),
                detour_median=round(st.median(b/a for a,b,c in s),3), mean_crow_km=round(st.mean(a for a,b,c in s),2),
                mean_road_km=round(st.mean(b for a,b,c in s),2), mean_freeflow_min=round(st.mean(c for a,b,c in s),1),
                max_road_km=round(max(b for a,b,c in s),2))
for h in H:
    o = stats([(h,j) for j in C]); b = stats([(j,h) for j in C])
    k78 = [j for j in C if pts[j].get("kreis") in (7,8)]
    o["kreis78_out_mean_road_km"] = round(st.mean(dist[h][j]/1000 for j in k78),2)
    o["kreis78_out_mean_min_freeflow"] = round(st.mean(dur[h][j]/60 for j in k78),1)
    o["kreis78_out_max_road_km"] = round(max(dist[h][j]/1000 for j in k78),2)
    o["kreis78_crow_mean_km"] = round(st.mean(hav(pts[h],pts[j]) for j in k78),2)
    o["to_HB_area"] = None
    out[pts[h]["id"]] = {"out": o, "back": b}
out["customer_to_customer"] = stats([(i,j) for i in C for j in C if i!=j])
json.dump(out, open(sys.argv[2], "w"), indent=1); print(json.dumps(out, indent=1))
