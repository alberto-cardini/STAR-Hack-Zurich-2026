"""Extra repeats of the A reference (same solver budget as C) to size solver noise."""
import json, sys, pathlib
from multiprocessing import Pool
H = pathlib.Path(__file__).parent; sys.path.insert(0, str(H))
from c_runs import run, A
CASES = [("A_ref_base55_det1.4_ts3", dict(hub=A, det=1.4, rent=140, ts=3)),
         ("A_ref_base55_det1.4_ts5", dict(hub=A, det=1.4, rent=140, ts=5)),
         ("A_ref_vol100_s8", dict(hub=A, det=1.4, rent=140, vol=100, seed=8))]
if __name__ == "__main__":
    with Pool(3, maxtasksperchild=1) as pool:
        for o in pool.imap_unordered(run, CASES):
            json.dump(o, open(H / "results" / f"{o['case']}.json", "w"), indent=1, default=str)
            print(o["case"], o["total"], o["hub"], o["lastmile"], o["max_mh"], o["vehicles"], flush=True)
