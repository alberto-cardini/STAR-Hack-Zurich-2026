"""Aggregate results/runs.json -> results/summary.md (mean, min-max over solver repeats)."""
import json, statistics as st
from collections import defaultdict
from pathlib import Path
H = Path(__file__).resolve().parent
R = json.load(open(H / "results" / "runs.json"))
g = defaultdict(list)
for r in R:
    key = (r["hub"], r["label"].rsplit(" t", 1)[0])
    g[key].append(r)
def fmt(xs, d=1):
    if len(xs) == 1: return f"{xs[0]:.{d}f}"
    return f"{st.mean(xs):.{d}f} ({min(xs):.{d}f}–{max(xs):.{d}f})"
L = ["| Hub | Case | n | EUP/d | Stops | Hub | Last mile | **Chain excl. MH** | Road | **Max MH** | LT chain avg/max h | LT road | Cut-off | Fleet (bike/van/truck) | Trips b/v/t | Bike EUP % | km | CO2 LM/road kg/EUP | Drivers / drv-h | Hub paid h | Late |",
     "|" + "---|" * 21]
order = lambda k: (k[0], k[1])
for k in sorted(g, key=order):
    rs = g[k]; a = rs[0]
    veh = "/".join(fmt([r["vehicles"][t] for r in rs], 1) if len(rs) > 1 else str(a["vehicles"][t]) for t in ("cargobike", "evan", "etruck18"))
    trp = "/".join(str(round(st.mean([r["trips"][t] for r in rs]), 1)) for t in ("cargobike", "evan", "etruck18"))
    L.append(f"| {k[0]} | {k[1]} | {len(rs)} | {a['vol']} | {a['stops']} | {fmt([r['hub_cost'] for r in rs])} | {fmt([r['lastmile'] for r in rs])} | **{fmt([r['chain'] for r in rs])}** | {a['road']} | **{fmt([r['max_mh'] for r in rs])}** | {fmt([r['lt_avg'] for r in rs],2)} / {fmt([r['lt_max'] for r in rs],2)} | {a['lt_road']} | {min(r['cutoff'] for r in rs)} | {veh} | {trp} | {fmt([100*r['bike_eup_share'] for r in rs],0)} | {fmt([r['km'] for r in rs],0)} | {fmt([r['co2_lm'] for r in rs],2)} / {a['co2_road']} | {fmt([r['drivers'] for r in rs],1)} / {fmt([r['driver_h'] for r in rs],1)} | {fmt([r['hub_paid_h'] for r in rs],1)} | {max(r['late_flags'] for r in rs)} |")
V = ["", "Cost-only variants on identical tours (A1, t5):", "", "| Case | Variant | Hub | Last mile | Chain | Max MH | LT avg/max h | Cut-off | funicular→vehicle-ready min |", "|---|---|---|---|---|---|---|---|---|"]
for r in R:
    for vl, v in (r.get("variants") or {}).items():
        V.append(f"| {r['label']} | {vl} | {v['hub_cost']} | {v['lastmile']} | {v['chain']} | {v['max_mh']} | {v['lt_avg']}/{v['lt_max']} | {v['cutoff']} | {v['funicular_to_vehicle_ready_min']} |")
F = ["", "Late flags (examples):", ""] + [f"- {r['hub']} {r['label']}: {r['flags'][:3]}" for r in R if r["flags"]]
open(H / "results" / "summary.md", "w").write("\n".join(L + V + F) + "\n"); print("\n".join(L + V + F))
