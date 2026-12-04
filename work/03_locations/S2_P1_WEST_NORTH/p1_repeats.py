"""Solver-noise control: the 1 s OR-Tools limit gives different tours under CPU contention (same input: P1 straight
62.5 EUP gave 90.5 alone vs 85.2 in the 8-worker batch). Repeat the key comparisons 3x (4 workers) and report
mean / min / max. Also adds a north-heavy skew (70 %). Writes results/p1_repeats.csv|json."""
from __future__ import annotations

import csv
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import p1_runs as R

OUT = Path(__file__).resolve().parent / "results"
KEYS = ["chain_chf_eup", "max_main_haul_chf_eup", "last_mile_chf_eup", "hub_chf_eup", "km_per_eup", "bike_share_eup",
        "lead_chain_avg_h", "drivers_riders"]


def jobs():
    J = []
    for rep in range(3):
        for vol in (62.5, 100, 300, 1000):
            for cfg in ("P1", "P1_reloc", "SINGLE_ALT", "SINGLE_GIE"):
                J.append((f"rep{rep}|{vol}|{cfg}|osrm", cfg, vol, "osrm", {}))
            for cfg in ("P1", "SINGLE_GIE"):
                J.append((f"rep{rep}|{vol}|{cfg}|straight", cfg, vol, "straight", {}))
        for vol in (62.5, 300):
            J.append((f"rep{rep}|{vol}|P1|osrm|skew north 70 %", "P1", vol, "osrm", {"north_share": 0.70}))
    return J


def main():
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for row, _ in ex.map(R.run, jobs()):
            rows.append(row); print(row["case"], row["chain_chf_eup"], row["max_main_haul_chf_eup"], flush=True)
    groups = {}
    for r in rows:
        groups.setdefault(r["case"].split("|", 1)[1], []).append(r)
    agg = []
    for k, g in groups.items():
        a = {"case": k, "n": len(g), "eup_day": g[0]["eup_day"], "road_chf_eup": g[0]["road_chf_eup"],
             "split": json.dumps(g[0]["split"], ensure_ascii=False)}
        for key in KEYS:
            v = [x[key] for x in g]
            a[f"{key}_mean"] = round(st.mean(v), 2); a[f"{key}_min"] = min(v); a[f"{key}_max"] = max(v)
        agg.append(a)
    with open(OUT / "p1_repeats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(agg[0])); w.writeheader(); w.writerows(agg)
    (OUT / "p1_repeats.json").write_text(json.dumps({"aggregated": agg, "runs": rows}, indent=1, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
