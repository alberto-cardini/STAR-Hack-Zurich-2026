"""Solver-noise check: re-run the S1 base cases with different OR-Tools time limits (3/5/8 s per start)
and report the median (the validation threads found +-3-6 CHF/EUP chaotic solver response)."""
import json, statistics
from concurrent.futures import ProcessPoolExecutor
import k1_runs as k

if __name__ == "__main__":
    tasks = []
    for site in k.SITES_S1:
        for case, sh in k.CASES.items():
            for t in (3, 5, 8):
                tasks.append((f"S1|{site}|{case}|t{t}", site, case, k.subset(sh), dict(solver_time_s=t)))
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(k.run_s1, tasks))
    json.dump(res, open(k.HERE / "results" / "repeats.json", "w"), indent=1, default=str)
    for site in k.SITES_S1:
        for case in k.CASES:
            rs = [r for r in res if r["site"] == site and r["case"] == case]
            ch = [r["chain"] for r in rs]
            print(f"{site:15} {case:20} chain {[round(c,1) for c in ch]} median {statistics.median(ch):.1f}  "
                  f"MH ref {statistics.median(r['mh_ref'] for r in rs):.1f} best {statistics.median(r['mh_best'] for r in rs):.1f}")
