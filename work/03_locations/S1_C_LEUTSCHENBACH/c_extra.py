"""Extra cases: café-only 20 EUP (down-scaling = shipper subset), A ref at 300, and the 18 t stem + inner transfer concept."""
import json, sys, pathlib
from multiprocessing import Pool
H = pathlib.Path(__file__).parent
sys.path.insert(0, str(H))
from c_runs import run, C, A, DET_C

def cafe(d):
    import s1_model as m
    return d

CASES = [
    ("vol20_cafe_only_r1", dict(shipper="CAFE", ts=3)), ("vol20_cafe_only_r2", dict(shipper="CAFE", ts=5)),
    ("A_ref_vol20_cafe_only", dict(shipper="CAFE", hub=A, det=1.4, rent=140)),
    ("A_ref_vol300", dict(hub=A, det=1.4, rent=140, vol=300, ts=5)),
    ("vol300_s8", dict(vol=300, ts=5, seed=8)),
    # transfer concept: last mile from an inner-city transfer bay near Central (vans+bikes only)
    ("transfer_bay_central_lastmile", dict(hub=(47.3775, 8.5440), det=1.5, rent=225, ltype="inner_city",
                                           ov=dict(allow_truck18=False))),
]

def run2(case):
    import s1_model as m
    name, d = case
    if d.get("shipper"):
        orig = m.load_customers
        m.load_customers = lambda: [c for c in orig() if c["shipper"] == d["shipper"]]
    import c_runs
    c_runs.m = m
    return run(case)

if __name__ == "__main__":
    with Pool(3, maxtasksperchild=1) as pool:
        for o in pool.imap_unordered(run2, CASES):
            json.dump(o, open(H / "results" / f"{o['case']}.json", "w"), indent=1, default=str)
            print(f"{o['case']:32s} vol {o['vol']:6.1f} total {o['total']:6.1f} hub {o['hub']:5.1f} lm {o['lastmile']:5.1f} "
                  f"road {o['road']:6.1f} maxMH {o['max_mh']:6.1f} LT {o['lt']['hub_chain_jit_avg']}/{o['lt']['road_avg']} "
                  f"veh {o['vehicles']} late {o['late_flags']} {o['secs']}s", flush=True)
