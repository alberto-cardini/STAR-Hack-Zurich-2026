"""Runs all S2 analyses with s2_model.evaluate_location and writes results/*.json|csv (+ prints markdown tables).

python s2_analysis.py            # everything (a few minutes, parallel)
"""
from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s2_model as m  # noqa: E402

OUT = HERE / "results"
TL = 1.0   # OR-Tools time limit per sub-problem (s)


def _hubs(cand, key):
    if key.startswith("SINGLE_"):
        i = int(key.split("_")[1])
        return [cand["single_hub_references"][i]]
    pid, _, feed = key.partition(":")
    pair = next(p for p in cand["pairs"] if p["id"] == pid)
    hubs = [dict(h) for h in pair["hubs"]]
    if feed:
        for h in hubs:
            if h["role"] == "satellite":
                h["feed"] = feed
    return hubs


def run(job):
    label, key, scale, overrides = job
    cust, cand = m.load_inputs()
    cust = m.prepare_customers(cust, overrides.get("shippers"))
    if scale:
        cust = m.scale_customers(cust, scale, mode=overrides.pop("_scale_mode", "more_customers"))
    else:
        overrides.pop("_scale_mode", None)
    ov = {"time_limit_s": TL, **overrides}
    r = m.evaluate_location(_hubs(cand, key), cust, **ov)
    row = m.summary_row(label, r)
    row.update({"key": key, "scale": scale, "overrides": {k: v for k, v in overrides.items()}})
    return row, r


CONFIGS = ["P1_WEST_NORTH", "P2_EDGE_MICRO", "P2_EDGE_MICRO:shuttle", "P3_NORTH_SOUTH", "SINGLE_0", "SINGLE_1"]
SHIP = {"1 shipper (cafe)": ["cafe_chain"], "2 shippers (+F&V)": ["cafe_chain", "fv_wholesaler"],
        "3 shippers (+gastro)": ["cafe_chain", "fv_wholesaler", "gastro_supplier"]}
VOLUMES = [100, 300, 1000]
SENS = [
    ("base", {}),
    ("EUP weight 200 kg", {"eup_weight_kg": 200.0}), ("EUP weight 400 kg", {"eup_weight_kg": 400.0}),
    ("min paid 2 h/vehicle-day", {"min_paid_h": 2.0}), ("min paid 6.67 h (full day, no reuse)", {"min_paid_h": 6.67}),
    ("off-hours: cost basis 10 % night", {"off_hours_mode": "cost"}),
    ("hub staff 29 CHF/h (-20 %)", {"staff_rate": 29.2}), ("hub staff 44 CHF/h (+20 %)", {"staff_rate": 43.8}),
    ("hub handling level low", {"level": "low"}), ("hub handling level high", {"level": "high"}),
    ("min staff 2 per hub", {"min_staff_per_hub": 2.0}),
    ("site fixed 0", {"site_fixed_chf_yr": 0.0}), ("site fixed 50k/hub", {"site_fixed_chf_yr": 50_000.0}),
    ("bike radius 3 km", {"bike_max_radius_km": 3.0}), ("bike radius 8 km", {"bike_max_radius_km": 8.0}),
    ("container unload 1 min (automated)", {"unload_min": 1.0}), ("container unload 4 min (manual)", {"unload_min": 4.0}),
    ("urban speeds x0.8 (congestion)", {"speed_kmh": {"bike": 14.0 * 0.8, "van": 20 * 0.8, "truck": 18 * 0.8}}),
    ("stop time +5 min", {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}),
    ("drops x2 (bigger drops, same stops)", {"_scale_mode": "bigger_drops", "_scale": 2.0}),
]


def jobs():
    J = []
    for k in CONFIGS:
        J.append((f"base|{k}", k, None, {}))
    for name, sh in SHIP.items():
        for k in ("P3_NORTH_SOUTH", "P1_WEST_NORTH", "P2_EDGE_MICRO", "SINGLE_0", "SINGLE_1"):
            J.append((f"bundle|{name}|{k}", k, None, {"shippers": sh}))
    for v in VOLUMES:
        for k in CONFIGS:
            J.append((f"volume|{v}|{k}", k, v, {}))
    for name, ov in SENS:
        for k in ("P3_NORTH_SOUTH", "SINGLE_1"):
            ov2 = dict(ov)
            sc = ov2.pop("_scale", None)
            J.append((f"sens|{name}|{k}", k, (62.5 * sc if sc else None), ov2))
    return J


def main():
    OUT.mkdir(exist_ok=True)
    J = jobs()
    rows, full = [], {}
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as ex:
        for row, r in ex.map(run, J):
            rows.append(row)
            full[row["case"]] = r
            print(row["case"], row["chain_excl_MH"], row["road"], row["max_MH"], flush=True)
    with open(OUT / "s2_results.csv", "w", newline="") as f:
        cols = ["case", "EUP/d", "hub", "last_mile", "shuttle", "chain_excl_MH", "road", "max_MH", "LT_chain_h", "LT_road_h",
                "vehicles", "hub_workers", "km/EUP", "CO2_lm", "CO2_road", "unserved"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    keep = {k: v for k, v in full.items() if k.startswith("base|") or k.startswith("volume|300")}
    (OUT / "s2_results_full.json").write_text(json.dumps(keep, indent=1, default=str))
    (OUT / "s2_rows.json").write_text(json.dumps(rows, indent=1, default=str))


if __name__ == "__main__":
    main()
