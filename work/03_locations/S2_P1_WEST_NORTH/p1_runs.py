"""P1_WEST_NORTH location test: volume runs (straight x1.3 vs OSRM) + site-specific sensitivities.
Writes results/p1_rows.csv, results/p1_rows.json, results/p1_full_base.json.

python p1_runs.py
"""
from __future__ import annotations

import copy
import csv
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
TL = 1.0   # OR-Tools time limit per sub-problem, same as s2_analysis.py


def _customers(vol):
    import p1_common as pc
    m = pc.m
    cust, _ = m.load_inputs()
    if vol == 20:   # S2 convention: 20 EUP/day = café chain only (1 shipper) [ASSUMPTION, as S2 README §5]
        cust = m.prepare_customers(cust, ["cafe_chain"])
    else:
        cust = m.prepare_customers(cust)
        if vol and abs(vol - 62.5) > 0.1:
            cust = m.scale_customers(cust, vol)   # S2 scaling: clones 0.3-0.9 km away [ASSUMPTION]
    return cust


def _skew(cust, hubs, north_share):
    """Re-weight drops so that the north hub (index 1) gets `north_share` of the volume (total kept) [ASSUMPTION]."""
    import p1_common as pc
    m = pc.m
    p = copy.deepcopy(m.DEFAULTS)
    a = m.assign_customers(hubs, cust, p)
    V = sum(c["eup_per_day"] for c in cust)
    Vn = sum(c["eup_per_day"] for c in cust if a[c["name"]] == 1)
    kn, kw = north_share * V / Vn, (1 - north_share) * V / (V - Vn)
    out = copy.deepcopy(cust)
    for c in out:
        k = kn if a[c["name"]] == 1 else kw
        c["flows"] = {s: {"eup": max(0.5, round(f["eup"] * k * 2) / 2), "chilled_share": f["chilled_share"]}
                      for s, f in c["flows"].items()}
        c["eup_per_day"] = sum(f["eup"] for f in c["flows"].values())
    return out


def run(job):
    label, cfg, vol, dist, opts = job
    import p1_common as pc
    m = pc.m
    pc.use_osrm(dist == "osrm")
    hubs = copy.deepcopy(pc.configs()[cfg])
    cust = _customers(vol)
    pc.register_customers(cust)
    ov = {"time_limit_s": TL, **opts.get("overrides", {})}
    for i, upd in opts.get("hub_updates", {}).items():
        hubs[int(i)].update(upd)
    if "north_share" in opts:
        cust = _skew(cust, hubs, opts["north_share"])
        pc.register_customers(cust)
    if opts.get("noise_no_loading_before_6"):
        # chain side only: no vehicle leaves before 06:00, café drops slip into 06:00-08:00 (service breach!)
        m.road_benchmark(cust)   # fill road cache with the ORIGINAL windows first (road side unchanged)
        m.WINDOWS["pre07"] = (6.0, 8.0)
        m._slots = lambda vk, wave, p: [s for s in pc.ORIG_SLOTS(vk, wave, p) if s >= 360] or [360]
    r = m.evaluate_location(hubs, cust, **ov)
    m.WINDOWS.update(copy.deepcopy(pc.ORIG_WINDOWS)); m._slots = pc.ORIG_SLOTS
    r["_kreis"] = {c["name"]: c.get("kreis") for c in cust}
    row = pc.summarize(label, r)
    row.update({"config": cfg, "distances": dist, "volume_target": vol, "opts": json.dumps(opts)})
    # bike-reachable share of drops (<= 5 km bike road distance from assigned hub) [CALC]
    p = copy.deepcopy(m.DEFAULTS)
    a = m.assign_customers(hubs, m.prepare_customers(cust), p)
    nb = sum(1 for c in cust if m.hav(hubs[a[c["name"]]]["lat"], hubs[a[c["name"]]]["lon"], c["lat"], c["lon"]) * p["bike_detour_factor"] <= 5.0)
    row["drops_within_bike_radius"] = round(nb / len(cust), 3)
    r.pop("_kreis")
    return row, (r if (vol in (62.5, 300) and not opts) else None)


def jobs():
    J = []
    for cfg in ("P1", "P1_reloc", "SINGLE_ALT", "SINGLE_GIE"):
        for dist in ("straight", "osrm"):
            for vol in (20, 62.5, 100, 300, 1000):
                J.append((f"vol|{vol}|{cfg}|{dist}", cfg, vol, dist, {}))
    sens = [
        ("rent low 110/110", "P1", {"hub_updates": {"0": {"rent_chf_m2": 110}, "1": {"rent_chf_m2": 110}}}),
        ("rent high 150/150", "P1", {"hub_updates": {"0": {"rent_chf_m2": 150}, "1": {"rent_chf_m2": 150}}}),
        ("stop time +5 min", "P1", {"overrides": {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}}),
        ("stop time +5 min", "SINGLE_GIE", {"overrides": {"stop_fixed_min": {"bike": 10.0, "van": 13.0, "truck": 15.0}}}),
        ("skew: north hub 50 %", "P1", {"north_share": 0.50}),
        ("skew: north hub 10 %", "P1", {"north_share": 0.10}),
        ("noise A: enclosed loading bay (+200 m2, +15k/yr per hub)", "P1",
         {"hub_updates": {"0": {"min_lease_m2": 500}, "1": {"min_lease_m2": 500}}, "overrides": {"site_fixed_chf_yr": 40_000.0}}),
        ("noise A: enclosed loading bay (+200 m2, +15k/yr per hub)", "SINGLE_GIE",
         {"hub_updates": {"0": {"min_lease_m2": 500}}, "overrides": {"site_fixed_chf_yr": 40_000.0}}),
        ("noise B: no loading before 06:00 (cafe drops slip to 06-08)", "P1", {"noise_no_loading_before_6": True}),
        ("noise B: no loading before 06:00 (cafe drops slip to 06-08)", "SINGLE_GIE", {"noise_no_loading_before_6": True}),
        ("tunnel factor 1.4 to Leutschenbach (lead time)", "P1",
         {"hub_updates": {"1": {"funicular_km": 50.0 + 1.4 * 7.3 / 1.15 * 1.0}}}),
        ("min staff 2 per hub (lone-work ban at night)", "P1", {"overrides": {"min_staff_per_hub": 2.0}}),
        ("min staff 2 per hub (lone-work ban at night)", "SINGLE_GIE", {"overrides": {"min_staff_per_hub": 2.0}}),
    ]
    for name, cfg, o in sens:
        for vol in (62.5, 300):
            J.append((f"sens|{name}|{vol}|{cfg}|osrm", cfg, vol, "osrm", o))
    return J


def main():
    OUT.mkdir(exist_ok=True)
    rows, full = [], {}
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as ex:
        for row, r in ex.map(run, jobs()):
            rows.append(row)
            if r is not None:
                full[row["case"]] = r
            print(row["case"], row["chain_chf_eup"], row["road_chf_eup"], row["max_main_haul_chf_eup"], row["unserved"], flush=True)
    cols = ["case", "config", "distances", "volume_target", "eup_day", "n_customers", "hub_chf_eup", "last_mile_chf_eup",
            "chain_chf_eup", "road_chf_eup", "max_main_haul_chf_eup", "lead_chain_avg_h", "lead_chain_max_h", "lead_road_avg_h",
            "bike_share_eup", "van_share_eup", "truck_share_eup", "drops_within_bike_radius", "k78_drops", "k78_van_share_drops",
            "k78_bike_share_drops", "km_day", "km_per_eup", "co2_lm_kg_eup", "co2_road_kg_eup", "vehicles", "hub_workers",
            "hub_paid_h", "drivers_riders", "driver_paid_h", "split", "unserved", "solver", "opts"]
    with open(OUT / "p1_rows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    (OUT / "p1_rows.json").write_text(json.dumps(rows, indent=1, default=str, ensure_ascii=False))
    (OUT / "p1_full_base.json").write_text(json.dumps(full, indent=1, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
