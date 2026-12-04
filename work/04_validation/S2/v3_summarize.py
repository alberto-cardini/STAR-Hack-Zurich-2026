"""V3: summarise v2_*.json -> v3_summary.md (median / min / max across repeats + perturbations, crossover)."""
import json, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent
rows = []
for f in ("v2_main.json", "v2_tl.json", "v2_perturb.json"):
    p = HERE / f
    if p.exists():
        for r in json.loads(p.read_text()):
            r["src"] = f
            rows.append(r)
out = []
def grp(cfg, vol, src=None):
    return [r for r in rows if r["cfg"] == cfg and r["vol"] == vol and (src is None or r["src"] == src)]
cfgs = ["P3_corr", "G1_corr", "P1_corr", "P2a1_corr", "A1_corr", "P3_orig", "G1_orig"]
vols = [62.5, 100, 150, 200, 250, 300, 1000]
out.append("## Chain excl. main haul, CHF/EUP: median [min-max] over all runs (repeats, TL 0.5-5 s, clone seeds 7-10); n\n")
out.append("| cfg | " + " | ".join(str(v) for v in vols) + " |")
out.append("|---|" + "---|" * len(vols))
med = {}
for c in cfgs:
    cells = []
    for v in vols:
        g = grp(c, v)
        if not g:
            cells.append("–"); continue
        x = [r["chain"] for r in g]
        med[(c, v)] = st.median(x)
        cells.append(f"{st.median(x):.1f} [{min(x):.1f}–{max(x):.1f}] n{len(x)}")
    out.append(f"| {c} | " + " | ".join(cells) + " |")
out.append("\n## Road, max MH (median), lead time chain/road (median), vehicles, staff (first run)\n")
for c in cfgs:
    for v in vols:
        g = grp(c, v)
        if not g:
            continue
        r0 = g[0]
        out.append(f"- {c} @{v}: road {r0['road']:.1f}, maxMH {st.median([r['maxMH'] for r in g]):.1f}, LT {st.median([r['lt_chain'] for r in g]):.2f}/{r0['lt_road']:.2f} h "
                   f"(max {max(r['lt_chain_max'] for r in g):.2f}), hub {st.median([r['hub'] for r in g]):.1f}, LM {st.median([r['lm'] for r in g]):.1f}, veh {r0['veh']}, "
                   f"staff {r0['staff']['hub_workers']}+{r0['staff']['drivers_riders']}, split {r0['split']}, unserved {max(r['unserved'] for r in g)}, "
                   f"trucks<05 {max(r['trucks_dep_pre05'] for r in g)}, motor Altstadt arr<05 {max(r['motor_altstadt_arr_pre05'] for r in g)}, "
                   f"stops<05 {max(r['stops_pre05'] for r in g)}, shifts>5.5h w/o 15-min gap {max(r['shifts_gt5.5h_no15min_break'] for r in g)}, max shift {max(r['max_shift_h'] for r in g)} h")
out.append("\n## Pair minus single (median chain), CHF/EUP\n")
for pair, ref in (("P3_corr", "G1_corr"), ("P1_corr", "G1_corr"), ("P2a1_corr", "G1_corr"), ("P3_orig", "G1_orig"), ("P1_corr", "A1_corr")):
    out.append(f"- {pair} − {ref}: " + ", ".join(f"{v}: {med[(pair, v)] - med[(ref, v)]:+.1f}" for v in vols if (pair, v) in med and (ref, v) in med))
# within-run-type spreads
out.append("\n## Noise decomposition (P3_corr / G1_corr)\n")
for c in ("P3_corr", "G1_corr"):
    for v in vols:
        g = grp(c, v)
        if not g:
            continue
        rep = [r["chain"] for r in g if r["src"] == "v2_main.json"]
        tl = [r["chain"] for r in g if r["src"] != "v2_main.json" and "_seed" not in r["ov"]]
        sd = [r["chain"] for r in g if "_seed" in r["ov"]]
        out.append(f"- {c} @{v}: identical-input repeats {sorted(rep)}; other time limits {sorted(tl)}; other clone seeds {sorted(sd)}")
(HERE / "v3_summary.md").write_text("\n".join(out))
print("\n".join(out))
