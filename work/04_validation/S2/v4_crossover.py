"""V4: paired P3_corr - G1_corr differences pooled over time limits and clone seeds; best-of-N estimator; crossover."""
import json, statistics as st
from collections import defaultdict
from pathlib import Path
rows = []
for f in ("v2_main.json", "v2_tl.json", "v2_perturb.json", "v2_extra.json"):
    rows += json.loads(Path(f).read_text())
d = defaultdict(dict)
for r in rows:
    d[(r["vol"], r["tl"], r["ov"].get("_seed", 7))].setdefault(r["cfg"], r)
res = {}
for vol in (62.5, 100, 150, 200, 250, 300, 1000):
    diffs = [x["P3_corr"]["chain"] - x["G1_corr"]["chain"] for k, x in d.items() if k[0] == vol and "P3_corr" in x and "G1_corr" in x]
    p3 = [r["chain"] for r in rows if r["cfg"] == "P3_corr" and r["vol"] == vol]
    g1 = [r["chain"] for r in rows if r["cfg"] == "G1_corr" and r["vol"] == vol]
    road = next(r["road"] for r in rows if r["vol"] == vol)
    res[vol] = {"n_pairs": len(diffs), "diff_median": round(st.median(diffs), 1), "diff_min": round(min(diffs), 1), "diff_max": round(max(diffs), 1),
                "share_pair_cheaper": round(sum(x < 0 for x in diffs) / len(diffs), 2),
                "P3_median": round(st.median(p3), 1), "P3_best": round(min(p3), 1), "G1_median": round(st.median(g1), 1), "G1_best": round(min(g1), 1),
                "road": road, "P3_maxMH_median": round(road - st.median(p3), 1), "G1_maxMH_median": round(road - st.median(g1), 1)}
    print(vol, res[vol])
Path("v4_crossover.json").write_text(json.dumps(res, indent=1))
