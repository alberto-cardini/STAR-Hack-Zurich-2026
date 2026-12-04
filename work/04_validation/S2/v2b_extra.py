"""V2b: extra perturbation runs at 100/200/250 EUP/day (clone seeds 8-10, TL 0.5/2/3 s) for P3_corr vs G1_corr."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import v2_rerun as v
if __name__ == "__main__":
    J = []
    for cfg in ("P3_corr", "G1_corr"):
        for vol in (100, 200, 250):
            for tl in (0.5, 2.0, 3.0):
                J.append((cfg, vol, 0, tl, {}))
            for sd in (8, 9, 10):
                J.append((cfg, vol, 0, 1.0, {"_seed": sd}))
    with ProcessPoolExecutor(7) as ex:
        out = list(ex.map(v.run, J))
    Path("v2_extra.json").write_text(json.dumps(out, indent=1))
    for r in out: print(r["cfg"], r["vol"], r["tl"], r["ov"], r["chain"])
