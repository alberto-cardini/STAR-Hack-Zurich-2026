"""S1 location test C Leutschenbach: all model runs. Imports s1_model read-only; per-case patches of FLEET/road
defaults happen inside a fresh worker process (maxtasksperchild=1), so nothing leaks between cases or into S1 files.
Usage: python c_runs.py [group ...]   groups: base volumes sens
"""
import json, math, random, sys, pathlib, time
from multiprocessing import Pool
H = pathlib.Path(__file__).parent
sys.path.insert(0, str(H.parents[1] / "02_scenarios/S1"))
sys.path.insert(0, str(H.parents[1] / "01_data"))

C = (47.4142, 8.5519)          # candidates.json point (turns out: Thurgauerstrasse office/Messe strip) [OSM]
C3 = (47.4168, 8.5650)         # corrected point: Hagenholzstrasse 121 / Toggenburger industrial plot, east end [OSM]
A = (47.3839, 8.507); B = (47.3771, 8.5351)
DET_C = 1.35                   # [OSRM] km-weighted hub<->customer detour C 1.33 out / 1.23 in, C3 1.36/1.37; inter-customer legs ~1.4 -> 1.35
TS = 4                         # solver seconds per start (shared machine)


def north_shift(customers, share=0.30, seed=11):
    """[ASSUMPTION] move ~30 % of EUP (whole address groups) to Oerlikon / Schwamendingen (Kreis 11/12):
    random address groups re-placed around Oerlikon centre (47.4105, 8.5440) and Schwamendingen (47.4050, 8.5700), sd 0.4 km."""
    rnd = random.Random(seed)
    groups = {}
    for c in customers:
        groups.setdefault(c["site_id"], []).append(c)
    keys = sorted(groups); rnd.shuffle(keys)
    tot = sum(c["eup_per_day"] for c in customers); moved = 0; out = []
    centres = [(47.4105, 8.5440), (47.4050, 8.5700)]
    movekeys = []
    for k in keys:
        if moved >= share * tot - 1e-9: break
        movekeys.append(k); moved += sum(c["eup_per_day"] for c in groups[k])
    for i, k in enumerate(movekeys):
        cl = centres[i % 2]
        lat = cl[0] + rnd.gauss(0, 0.4) / 111.0; lon = cl[1] + rnd.gauss(0, 0.4) / 75.0
        for c in groups[k]:
            c.update(lat=lat, lon=lon, kreis=11 if i % 2 == 0 else 12, moved_north=True)
    return customers, moved / tot


def run(case):
    import s1_model as m, road_model as rm
    name, d = case
    t0 = time.time()
    for t, v in d.get("fleet_patch", {}).items():
        for tt in (m.FLEET if t == "*" else [t]):
            for k, val in v.items():
                m.FLEET[tt][k] = (m.FLEET[tt][k] + val) if k == "stop_fixed_min" else val
    if d.get("road_stop_plus"):
        rm.DEFAULTS["stop_fixed_min"] += d["road_stop_plus"]
    cs = m.load_customers()
    info = {}
    if d.get("north"):
        cs, info["moved_share"] = north_shift(cs, d["north"])
    if d.get("vol"):
        cs = m.scale_customers(cs, d["vol"], seed=d.get("seed", 7))
    lat, lon = d.get("hub", C)
    kw = dict(detour_factor=d.get("det", DET_C), solver_time_s=d.get("ts", TS))
    kw.update(d.get("ov", {}))
    r = m.evaluate_location(lat, lon, d.get("ltype", "city_edge"), d.get("rent", 130), cs, **kw)
    tl = r["trip_list"]
    # bike share of EUP, pre-07 wave
    eup_by = {}
    for t in tl:
        eup_by[t["type"]] = eup_by.get(t["type"], 0) + t["eup"]
    pre07 = [t for t in tl if t["last_drop"] < "07:00" or t["dep"] < "06:00"]
    out = dict(case=name, params=d, info=info, secs=round(time.time() - t0, 1),
               total=r["cost_per_eup"]["total_excl_main_haul"], hub=r["cost_per_eup"]["hub_subtotal"],
               lastmile=r["cost_per_eup"]["lastmile_subtotal"], road=r["road_chf_per_eup"],
               max_mh=r["max_main_haul_chf_per_eup"], vol=r["volume_eup_day"], stops=r["n_stops"],
               lt=r["lead_time_h"], vehicles=r["vehicles"], trips=r["trips_by_type"], drivers=r["staff"]["drivers"],
               driver_h=r["driver_hours"], hub_paid_h=r["staff"]["hub_paid_h"], km=r["km"],
               co2=r["co2"], eup_share=({k: round(v / r["volume_eup_day"], 3) for k, v in eup_by.items()}),
               late_flags=len(r["flags"]), flags=r["flags"][:6], solver=r["solver"],
               first_wave=[t for t in tl if t["dep"] < "06:30"], full=r)
    return out


def cases(groups):
    L = []
    if "base" in groups:
        for s in (1, 2, 3):
            L.append((f"base55_det1.35_r{s}", dict(ts=TS + s - 2)))       # solver time 3/4/5 s = repeat with different search
        for s in (1, 2):
            L.append((f"base55_det1.5_r{s}", dict(det=1.5, ts=TS + s - 1)))
        for s in (1, 2):
            L.append((f"C3_base55_det1.36_r{s}", dict(hub=C3, det=1.36, ts=TS + s - 1)))
        L.append(("A_ref_base55_det1.4", dict(hub=A, det=1.4, rent=140)))
        L.append(("B_ref_base55_det1.5", dict(hub=B, det=1.5, rent=225, ltype="inner_city")))
    if "volumes" in groups:
        for v in (20, 62.5, 100):
            for s in (7, 8):
                L.append((f"vol{v}_s{s}", dict(vol=v, seed=s)))
        L.append(("vol300_s7", dict(vol=300, ts=5)))
        L.append(("A_ref_vol62.5", dict(hub=A, det=1.4, rent=140, vol=62.5)))
    if "sens" in groups:
        S = [("rent110", dict(rent=110)), ("rent150", dict(rent=150)),
             ("cong1.3_all_day", dict(ov=dict(congestion_time_factor=1.3))),
             ("cong1.5_all_day", dict(ov=dict(congestion_time_factor=1.5))),
             ("vans_bikes_only", dict(ov=dict(allow_truck18=False))),
             ("vans_only", dict(ov=dict(allowed_types=["evan"]))),
             ("truck_forced_no_fleetsearch", dict(ov=dict(fleet_search=False, allowed_types=["etruck18", "evan"]))),
             ("north30", dict(north=0.30)), ("north30_A_ref", dict(north=0.30, hub=A, det=1.4, rent=140)),
             ("stop+5_hub_only", dict(fleet_patch={"*": dict(stop_fixed_min=5)})),
             ("stop+5_both", dict(fleet_patch={"*": dict(stop_fixed_min=5)}, road_stop_plus=5)),
             ("no_loading_before_06", dict(fleet_patch={"*": dict(earliest_dep_h=6.0)})),
             ("C3_cong1.3", dict(hub=C3, det=1.36, ov=dict(congestion_time_factor=1.3))),
             ("C3_vol100", dict(hub=C3, det=1.36, vol=100)),
             ]
        L += S
    return L


if __name__ == "__main__":
    groups = sys.argv[1:] or ["base", "volumes", "sens"]
    L = cases(groups)
    with Pool(3, maxtasksperchild=1) as pool:
        for o in pool.imap_unordered(run, L):
            json.dump(o, open(H / "results" / f"{o['case']}.json", "w"), indent=1, default=str)
            print(f"{o['case']:32s} vol {o['vol']:6.1f} total {o['total']:6.1f} hub {o['hub']:5.1f} lm {o['lastmile']:5.1f} "
                  f"road {o['road']:6.1f} maxMH {o['max_mh']:6.1f} LT {o['lt']['hub_chain_jit_avg']}/{o['lt']['road_avg']} "
                  f"veh {o['vehicles']} late {o['late_flags']} {o['secs']}s", flush=True)
