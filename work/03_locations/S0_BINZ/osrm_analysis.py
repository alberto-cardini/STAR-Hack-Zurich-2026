"""[OSRM]/[CALC] Measured detour factor and free-flow speed for S0-BINZ from the cached OSRM table."""
import json, sys, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

d = json.load(open(HERE / "osrm" / "table_base.json"))
pts = [tuple(p) for p in d["_points_latlon"]]
D, T = d["distances"], d["durations"]
rows_p, rows_cc = [], []
for i in range(len(pts)):
    for j in range(len(pts)):
        if i == j or D[i][j] is None:
            continue
        sl = m.hav_km(pts[i], pts[j])
        if sl < 0.3:      # very short pairs: ratio dominated by one-way streets / snapping
            continue
        rec = (D[i][j] / 1000, sl, T[i][j] / 60)
        (rows_p if i == 0 or j == 0 else rows_cc).append(rec)


def summ(rows):
    km = sum(r[0] for r in rows); sl = sum(r[1] for r in rows); mn = sum(r[2] for r in rows)
    return dict(pairs=len(rows), detour_weighted=round(km / sl, 3),
                detour_median=round(st.median(r[0] / r[1] for r in rows), 3),
                freeflow_kmh=round(km / (mn / 60), 1), mean_road_km=round(km / len(rows), 2),
                mean_min=round(mn / len(rows), 1))


out = dict(portal_to_from_customers=summ(rows_p), customer_to_customer=summ(rows_cc),
           all=summ(rows_p + rows_cc),
           portal_out=summ([(D[0][j] / 1000, m.hav_km(pts[0], pts[j]), T[0][j] / 60) for j in range(1, len(pts))]),
           portal_back=summ([(D[j][0] / 1000, m.hav_km(pts[0], pts[j]), T[j][0] / 60) for j in range(1, len(pts))]),
           model_detour_factor=m.P0["detour_factor"],
           model_urban_speed_kmh=m.rm.DEFAULTS["urban_speed_kmh"],
           note="OSRM demo = free-flow (no congestion, no turn/traffic-light delays beyond profile); model speeds are "
                "loaded urban speeds, so speed is NOT overridden, only the detour factor.")
json.dump(out, open(HERE / "osrm" / "osrm_stats.json", "w"), indent=1)
print(json.dumps(out, indent=1))
