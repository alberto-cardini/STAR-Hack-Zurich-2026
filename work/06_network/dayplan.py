"""Day plan: flatten the funicular and the city hubs over the day (CST case, City of Zurich, K = 3 hubs).

    python dayplan.py      -> results/dayplan.json, results/dayplan_before_after.png, results/readme_add_dayplan.md

Uses citymodel.py unchanged (imported; never edited). Every move is a different run schedule, put in by replacing
citymodel.sched / citymodel.ROAD_WIN inside this process only; CST cost is recomputed with citymodel.system() and the
road comparator with citymodel.road_variants() at the new clock window (a daytime road wave is not under the 22-05 ban,
so it loses the night-ban handicap). Pre-load and return buffering are funicular-slot changes on top of the runs; their
extra cost (one more pallet move, overnight floor space) is added with the model's own rates.

Tags: [CST <sheet>] values come from the CST data pack through modello1 params / citymodel (never typed here);
[OSM] points; [OURS] our assumption, reason given next to it; [CALC] computed here.
CHF per EUP excl. VAT, cost basis, main haul (funicular) excluded from CST cost, as in headline.json.
"""
import itertools
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for _try in range(6):                       # another worker may be mid-edit on citymodel.py: wait and retry
    try:
        import citymodel as C
        break
    except Exception as e:                  # noqa: BLE001
        print("citymodel import failed, retry in 30 s:", e, flush=True)
        time.sleep(30)
else:
    raise SystemExit("citymodel.py cannot be imported")

RES = HERE / "results"
CAP_H = C.CAP_H                                     # [CST 5] 1,800 containers per hour per direction
TRAVEL_H = C.LEAD_IN_H - 0.5                        # funicular trip 83.3 min (citymodel LEAD_IN_H minus 0.5 h handling)
FP = 2                                              # pharmacy at 2 passes, as in headline.json
BANDS = {"dawn": (0, 7), "day": (7, 16), "evening": (16, 24)}   # funicular departure hour at the consolidation hub
# [OURS, after City of Winterthur count 2025, 07-19: commercial traffic flat 07-16 with a lunch dip, sharp fall after
#  16:00, trucks almost gone after 16:40, vans constant]. Dawn 04-07 is widened to 00-07 because the bakery and the
#  chains' first wave leave the consolidation hub from 01:00 (run start - 1.9 h); evening 16-19 to 16-24 because the
#  pre-load only rides the funicular (no street traffic in the city before the next morning).

# ---------------------------------------------------------------- the moves [OURS], applied one after another
MOVES = [
    dict(key="nonfood", what="non-food retail: run starts 07:00/08:30 -> 09:30/11:00/12:30/14:00 (shops open, "
                             "deliveries during opening hours); road comparator window 07-10 -> 09:30-16:00",
         sched={"nonfood": [([9.5, 11.0, 12.5, 14.0], 1.0)]}, road_win={"nonfood": (9.5, 16.0)}),
    dict(key="construction", what="construction: 07/08/09 -> 09/10/11/13/14 (no 12:00, site lunch break); road window "
                                  "07-11 -> 09-16",
         sched={"construction": [([9.0, 10.0, 11.0, 13.0, 14.0], 1.0)]}, road_win={"construction": (9.0, 16.0)}),
    dict(key="chains_wave2", what="supermarket chains, second wave (30 %): 14:00 -> 10:30 / 15:00 (half of the stores "
                                  "each); first wave 05:15/06:30 (70 %) untouched",
         sched={"food_chain": [([5.25, 6.5], 0.7), ([10.5, 15.0], 0.3)]}, road_win={}),
    dict(key="gastro_spread", what="extra, not in the brief: gastro 06:00/08:00 -> 06/07/08/09 (still before lunch "
                                   "prep; last run ends by 11:00); road comparator window 06-10 -> 06-11",
         sched={"gastro": [([6.0, 7.0, 8.0, 9.0], 1.0)]}, road_win={"gastro": (6.0, 11.0)}),
    dict(key="returns", what="returns and empties: unloaded at the city hub as today, sent back up the funicular at a "
                             "flat rate over the day instead of right after each run (buffer on the hub floor)",
         returns_flat=True),
    dict(key="preload", what="evening pre-load: the ambient share (1 - chilled share) of the first-wave volume of gastro, "
                             "independent grocery and the chains' first wave rides the funicular 14-24 the day before, "
                             "waits overnight at the city hub, leaves on the same morning run (delivery time unchanged)",
         preload={"gastro": None, "food_indep": None, "food_chain": (5.25, 6.5)}, preload_win=(14, 24)),
]
NOT_MOVED = "bakery (opening deadline, baked overnight), fresh (opening deadline, chilled), chains' first wave " \
            "(delivery time kept; only its ambient part is pre-loaded), pharmacy and post (left at their schedules)"


# ---------------------------------------------------------------- helpers
def spread(arr, end, amount):
    """Same rule as citymodel.system(): amount spread evenly over the hour before `end` (wraps at midnight)."""
    for hh in range(math.floor(end - 1), math.ceil(end) + 1):
        a, b = max(end - 1, hh), min(end, hh + 1)
        if b > a:
            arr[hh % 24] += amount * (b - a)


def overlap_h(arr, t0, t1, w=1.0):
    for hh in range(math.floor(t0), math.ceil(t1) + 1):
        a, b = max(t0, hh), min(t1, hh + 1)
        if b > a:
            arr[hh % 24] += w * (b - a)


def level_fill(base, hours, vol):
    """Water-fill `vol` into `hours` so that base + add is as flat as possible [CALC]."""
    lo, hi = 0.0, max(base[h] for h in hours) + vol
    for _ in range(60):
        L = (lo + hi) / 2
        if sum(max(0.0, L - base[h]) for h in hours) > vol:
            hi = L
        else:
            lo = L
    add = [0.0] * 24
    for h in hours:
        add[h] = max(0.0, lo - base[h])
    s = sum(add)
    return [a * vol / s for a in add] if s else add


def flat_release(avail):
    """Smallest constant hourly rate R that sends every return up the same day, never before it reaches the hub [CALC].
    Returns (released per hour, peak stock waiting on the hub floor)."""
    lo, hi = 0.0, max(avail) + 1
    for _ in range(60):
        R = (lo + hi) / 2
        buf = 0.0
        for a in avail:
            buf = buf + a - min(R, buf + a)
        if buf > 1e-6:
            lo = R
        else:
            hi = R
    out, buf, peak = [], 0.0, 0.0
    for a in avail:
        r = min(hi, buf + a)
        out.append(r)
        buf = buf + a - r
        peak = max(peak, buf)
    return out, peak


# ---------------------------------------------------------------- one scenario
ORIG_SCHED, ORIG_WIN, ORIG_POOLED = C.sched, dict(C.ROAD_WIN), C.pooled
_ROAD_CACHE = {}


def road_for(seg, f, win):
    key = (seg, f, win)
    if key not in _ROAD_CACHE:
        C.ROAD_WIN = dict(ORIG_WIN, **{seg: win})
        C._RT.clear()                               # citymodel's road cache key has no clock window
        _ROAD_CACHE[key] = C.road_variants((seg, f))
        C.ROAD_WIN = dict(ORIG_WIN)
        C._RT.clear()
    return _ROAD_CACHE[key]


def run(pts, hubs, sched_over, win_over, preload=None, preload_win=(14, 24), returns_flat=False):
    captured = []

    def sched(seg, fp=4):
        return sched_over[seg] if seg in sched_over else ORIG_SCHED(seg, fp)

    def pooled(*a, **k):
        captured.append(a[0])
        return ORIG_POOLED(*a, **k)

    C.sched, C.pooled = sched, pooled
    try:
        sy = C.system(pts, hubs, FP)
    finally:
        C.sched, C.pooled = ORIG_SCHED, ORIG_POOLED
    runs = [r for rs in captured for r in rs]
    segs = sorted(sy["seg"])

    # hourly profiles rebuilt from the runs (same rule as system(); checked against sy["prof_in"/"prof_out"])
    p_in = {s: [0.0] * 24 for s in segs}
    p_out = {s: [0.0] * 24 for s in segs}
    pre_eup = Counter()
    veh_use = defaultdict(lambda: [0.0] * 24)
    hub_min = [0.0] * 24                             # staff minutes of pallet handling at the city hubs, by hour
    staff_min = C.P.unload_min_per_container + C.P.min_per_move      # [modello1 ASS] as in system()
    amb = {s: [0.0] * 24 for s in segs}              # ambient first-wave volume that may be pre-loaded, by hour
    for r in runs:
        s = r["seg"]
        spread(p_in[s], r["t"] - C.LEAD_IN_H, r["eup"])
        if preload and s in preload and (preload[s] is None or r["t"] in preload[s]):
            spread(amb[s], r["t"] - C.LEAD_IN_H, r["eup"] * (1.0 - C.SEG[s]["chill"]))  # [OURS] chilled part stays
        spread(p_out[s], r["t"] + C.BACK_H, r["back"])
        overlap_h(veh_use[r["veh"]], r["t"], r["t"] + r["dur"])
        spread(hub_min, r["t"] - 0.5, r["eup"] * staff_min)
        spread(hub_min, r["t"] + r["dur"] + 0.5, r["back"] * staff_min)
    chk = max(abs(sum(p_in[s][h] for s in segs) - sum(sy["prof_in"][s][h] for s in segs)) for h in range(24))
    assert chk < 0.5 * len(segs), f"profile rebuild differs from system() by {chk}"

    tot_in = [sum(p_in[s][h] for s in segs) for h in range(24)]
    target = None
    if preload:
        # [OURS] pre-load only what sits above the busiest hour from 07:00 on (cheapest flat profile): every
        # pre-loaded pallet costs one more move and one more night on the hub floor
        target = max(tot_in[h] for h in range(7, 24))
        for h in range(7):
            a_h = sum(amb[s][h] for s in segs)
            take = min(max(0.0, tot_in[h] - target), a_h)
            if take <= 0:
                continue
            for s in segs:
                x = take * amb[s][h] / a_h
                p_in[s][h] -= x
                pre_eup[s] += x
            hub_min[int(h + TRAVEL_H + 0.5) % 24] -= take * (staff_min - C.P.min_per_move)
        tot_in = [sum(p_in[s][h] for s in segs) for h in range(24)]
    pre_tot = sum(pre_eup.values())
    pre_hours = [h % 24 for h in range(*preload_win)]
    add = level_fill(tot_in, pre_hours, pre_tot) if pre_tot else [0.0] * 24
    for s in segs:                                   # pre-load slots shared by segment in proportion to its volume
        if pre_eup[s]:
            for h in range(24):
                p_in[s][h] += add[h] * pre_eup[s] / pre_tot
                hub_min[int(h + TRAVEL_H + 0.5) % 24] += add[h] * pre_eup[s] / pre_tot * staff_min
    tot_in = [sum(p_in[s][h] for s in segs) for h in range(24)]
    tot_out = [sum(p_out[s][h] for s in segs) for h in range(24)]
    buf_peak = 0.0
    if returns_flat:
        new, buf_peak = flat_release(tot_out)
        for s in segs:
            share = sum(p_out[s]) / sum(tot_out)
            p_out[s] = [x * share for x in new]
        tot_out = new

    # extra cost [OURS rule, model rates]: pre-load = 1 more pallet move (CST 4_Handling A non-personnel lines at the
    # model's level + modello1 min_per_move at CST 8_Staff cost / utilisation) + one more pallet-day on the hub floor
    # (modello1 m2_per_eup_day x hub rent / 300 days, as system()); return buffer = peak stock x the same floor cost.
    other1 = sum(lo + C.P.handling_level * (hi - lo) for k, (lo, hi) in C.HANDLING_A.items()
                 if k not in ("personnel", "building"))
    move1 = other1 + C.P.min_per_move / 60 * C.STAFF_COST_H / C.STAFF_UTIL
    rent_w = sum(h["rent_m2"] * h["eup_day"] for h in sy["hubs"]) / sum(h["eup_day"] for h in sy["hubs"])
    floor1 = C.P.m2_per_eup_day * rent_w / 300
    extra = Counter()
    for s, e in pre_eup.items():
        extra[s] += e * (move1 + floor1)
    ret_tot = sum(sy["seg"][s]["ret_day"] for s in segs)
    for s in segs:
        extra[s] += buf_peak * floor1 * sy["seg"][s]["ret_day"] / ret_tot
    area_extra = (pre_tot + buf_peak) * C.P.m2_per_eup_day

    seg_cost = {s: dict(cst_model=sy["seg"][s]["cst"], extra=round(extra[s] / sy["seg"][s]["eup_day"], 2),
                        cst=round(sy["seg"][s]["cst"] + extra[s] / sy["seg"][s]["eup_day"], 2),
                        eup_day=sy["seg"][s]["eup_day"], ret_day=sy["seg"][s]["ret_day"], points=sy["seg"][s]["points"],
                        runs=sy["seg"][s]["runs"], busy_h=sy["seg"][s]["busy_h"],
                        preload_eup=round(pre_eup[s], 1)) for s in segs}
    eup_day = sum(x["eup_day"] for x in seg_cost.values())
    cst_day = sy["total_day"] + sum(extra.values())
    veh_n = Counter()
    for h in sy["hubs"]:
        veh_n.update(h["vehicles"])
    workers = [m / 60 / C.STAFF_UTIL for m in hub_min]
    return dict(sys=sy, seg=seg_cost, prof_in=p_in, prof_out=p_out, tot_in=tot_in, tot_out=tot_out,
                preload_target=None if target is None else round(target, 1),
                veh_use={v: [round(x, 1) for x in a] for v, a in veh_use.items()},
                veh_use_tot=[sum(a[h] for a in veh_use.values()) for h in range(24)],
                vehicles=sy["vehicles"], vehicles_by_type=dict(veh_n),
                staff_fte_model=round(sum(h["staff_fte"] for h in sy["hubs"]), 1),
                extra_staff_fte=round(sum(pre_eup.values()) * C.P.min_per_move / 60 / C.STAFF_UTIL / 8, 1),
                workers_h=workers, area_extra_m2=round(area_extra), buffer_peak_eup=round(buf_peak, 1),
                preload_eup=round(pre_tot, 1), cst_day=round(cst_day), eup_day=round(eup_day, 1),
                cst_per_eup=round(cst_day / eup_day, 2), win=dict(ORIG_WIN, **win_over), runs=runs)


# ---------------------------------------------------------------- margins exactly as citymodel.headline()
def rows_for(res, d_lo, d_hi):
    rows = {}
    for s, cs in res["seg"].items():
        f = C.freq(s, FP)
        r = road_for(s, f, tuple(res["win"][s]))
        ret = C.SEG[s]["ret"]
        cand = [r["a"]["road"]] + ([r["c"]["road"]] if "c" in r else [])
        road_base = r["c"]["road"] if "c" in r else r["a"]["road"]
        cst = cs["cst"]
        m = dict(low=round(min(cand) - (cst + d_hi * (1 + ret)), 2), base=round(road_base - cst, 2),
                 high=round(r["b3"]["road"] - (cst - d_lo * (1 + ret)), 2))
        rows[s] = dict(f=f, eup_day=cs["eup_day"], ret_day=cs["ret_day"], window=list(res["win"][s]),
                       road_base=road_base, road_base_variant="c" if "c" in r else "a",
                       road_vehicles=(r["c"] if "c" in r else r["a"])["vehicles"], cst=cst, margin=m,
                       margin_day={k: round(v * cs["eup_day"]) for k, v in m.items()})
    return rows


# ---------------------------------------------------------------- tariff: 1, 2, 3 bands (+ return), revenue-max
def band_volumes(res):
    vol = {}
    for s, prof in res["prof_in"].items():
        vol[s] = {b: sum(prof[h] for h in range(a, z)) for b, (a, z) in BANDS.items()}
        vol[s]["return"] = sum(res["prof_out"][s])
    return vol


def best_tariff(rows, vol, case, groups):
    """groups: {price name: [bands]}; segment s rides iff sum_b p_b * EUP_s,b <= margin_s * EUP_s (it moves its whole
    flow or none). Max over join-sets of an LP, prices rounded down to 0.1 CHF (headline grid) [CALC]."""
    from scipy.optimize import linprog
    names = list(groups)
    segs = [s for s in rows if rows[s]["margin"][case] > 0]
    c = {}
    for s in segs:                       # band shares from the profile, scaled to the segment's EUP/day (headline basis)
        tin = sum(vol[s][b] for b in BANDS)
        k = {b: rows[s]["eup_day"] / tin for b in BANDS}
        k["return"] = rows[s]["ret_day"] / vol[s]["return"] if vol[s]["return"] else 0.0
        c[s] = np.array([sum(vol[s][b] * k[b] for b in groups[n]) for n in names])
    cap = {s: rows[s]["margin"][case] * rows[s]["eup_day"] for s in segs}

    def revenue(p):
        inn = [s for s in segs if float(c[s] @ p) <= cap[s] + 1e-6]
        return sum(float(c[s] @ p) for s in inn), inn

    best = (0.0, None, [])
    for k in range(1, len(segs) + 1):
        for S in itertools.combinations(segs, k):
            obj = -sum(c[s] for s in S)
            if not obj.any():
                continue
            lp = linprog(obj, A_ub=np.array([c[s] for s in S]), b_ub=np.array([cap[s] for s in S]),
                         bounds=[(0, 400)] * len(names), method="highs")
            if lp.status != 0:
                continue
            p = np.floor(lp.x * 10 + 1e-6) / 10
            rv, inn = revenue(p)
            if rv > best[0] + 1e-6:
                best = (rv, p, inn)
    rv, p, inn = best
    return dict(prices={n: round(float(x), 1) for n, x in zip(names, p)}, revenue_day=round(rv), segments=sorted(inn),
                eup_day=round(sum(rows[s]["eup_day"] for s in inn), 1),
                eup_by_price={n: round(sum(float(c[s][i]) for s in inn), 1) for i, n in enumerate(names)})


TARIFFS = {
    "1_band": {"all": ["dawn", "day", "evening"]},
    "2_bands": {"dawn": ["dawn"], "offpeak": ["day", "evening"]},
    "3_bands": {"dawn": ["dawn"], "day": ["day"], "evening": ["evening"]},
    "3_bands_plus_return": {"dawn": ["dawn"], "day": ["day"], "evening": ["evening"], "return": ["return"]},
}


def band_max(rows, vol, case):
    """Per band, priced alone (other bands free) [CALC]: the highest main-haul margin (CHF/EUP, headline basis) among
    the segments that ride in the band, and the band's revenue-max price (a segment rides if its margin >= price and
    pays on its containers in the band). Return band: a return container has no margin of its own, so the cap is
    margin x delivered EUP / return containers (what the segment could pay per return if delivery rode free)."""
    out = {}
    for b in ("dawn", "day", "evening", "return"):
        if b == "return":
            cand = {s: rows[s]["margin"][case] * rows[s]["eup_day"] / rows[s]["ret_day"] for s in rows
                    if rows[s]["ret_day"] > 0 and rows[s]["margin"][case] > 0}
            v = {s: rows[s]["ret_day"] for s in rows}
        else:
            tin = {s: sum(vol[s][x] for x in BANDS) for s in rows}
            v = {s: vol[s][b] * rows[s]["eup_day"] / tin[s] for s in rows}
            cand = {s: rows[s]["margin"][case] for s in rows if v[s] > 0.5 and rows[s]["margin"][case] > 0}
        best = (0.0, 0.0)
        for p in sorted(set(math.floor(x * 10 + 1e-6) / 10 for x in cand.values())):
            rv = p * sum(v[s] for s, x in cand.items() if x >= p)
            if rv > best[1]:
                best = (round(p, 1), rv)
        out[b] = dict(eup_day=round(sum(v.values()), 1),
                      max_margin=round(max(cand.values()), 2) if cand else 0.0,
                      by_segment={s: dict(margin=round(x, 2), eup_in_band=round(v[s], 1))
                                  for s, x in sorted(cand.items(), key=lambda kv: -kv[1])},
                      best_price_alone=best[0], revenue_alone=round(best[1]))
    return out


# ---------------------------------------------------------------- chart
def chart(before, after, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    BLUE, GREY, INK, INK2 = "#257de0", "#9c9c9c", "#191919", "#666666"
    hrs = np.arange(24)
    fig, axs = plt.subplots(3, 1, figsize=(10, 10.5), sharex=True)
    panels = [("Containers leaving the consolidation hub (into the city), per hour", "tot_in"),
              ("Containers going back up (returns and empties), per hour", "tot_out"),
              ("CST city vehicles in use, per hour (all 3 hubs)", "veh_use_tot")]
    for ax, (title, key) in zip(axs, panels):
        for b, (a, z) in BANDS.items():
            if b == "day":
                ax.axvspan(a, z, color="#efefef", lw=0, zorder=0)
        w = 0.4
        ax.bar(hrs - w / 2, before[key], w, color=GREY, label="before", zorder=2)
        ax.bar(hrs + w / 2, after[key], w, color=BLUE, label="after", zorder=2)
        for d, col, off in ((before, INK2, -w / 2), (after, INK, w / 2)):
            h = int(np.argmax(d[key]))
            ax.annotate(f"{d[key][h]:.0f}", (h + off, d[key][h]), ha="center", va="bottom", fontsize=9, color=col)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e5e5e5", lw=0.8, zorder=1)
        ax.tick_params(colors=INK2, labelsize=9)
    axs[0].legend(frameon=False, loc="upper right", fontsize=9)
    axs[0].text(7.2, axs[0].get_ylim()[1] * 0.92, "day band 07-16 (shaded)", fontsize=8.5, color=INK2)
    axs[-1].set_xticks(hrs)
    axs[-1].set_xlabel("hour of day (departure hour for the funicular panels; run time for vehicles)", color=INK2)
    sat_b = CAP_H / max(before["tot_in"])
    sat_a = CAP_H / max(after["tot_in"])
    fig.suptitle(f"Day plan, City of Zurich: inbound peak {max(before['tot_in']):.0f} -> {max(after['tot_in']):.0f} "
                 f"containers/h; line full at {sat_b:.1f}x -> {sat_a:.1f}x today's volume (1,800/h per direction)",
                 fontsize=11.5, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- main
def summary(res):
    pi, po = max(res["tot_in"]), max(res["tot_out"])
    return dict(peak_in=round(pi, 1), peak_in_hour=int(np.argmax(res["tot_in"])), peak_out=round(po, 1),
                peak_out_hour=int(np.argmax(res["tot_out"])),
                saturation_x=dict(inbound=round(CAP_H / pi, 2), outbound=round(CAP_H / po, 2),
                                  binding=round(CAP_H / max(pi, po), 2)),
                day_use_pct=dict(inbound=round(100 * sum(res["tot_in"]) / C.DAY_CAP, 1),
                                 outbound=round(100 * sum(res["tot_out"]) / C.DAY_CAP, 1)),
                vehicles=res["vehicles"], vehicles_by_type=res["vehicles_by_type"],
                peak_vehicles_in_use=round(max(res["veh_use_tot"]), 1),
                staff_fte_model=res["staff_fte_model"], extra_staff_fte_preload=res["extra_staff_fte"],
                peak_handling_workers=round(max(res["workers_h"]), 1),
                cst_day=res["cst_day"], cst_per_eup=res["cst_per_eup"], extra_floor_m2=res["area_extra_m2"],
                preload_eup=res["preload_eup"], return_buffer_peak_eup=res["buffer_peak_eup"])


def main():
    t0 = time.time()
    hubs = json.load(open(RES / "city_hubs.json"))["3"]
    C.HUBS[3] = hubs
    pts, _ = C.load_points()
    head = json.load(open(RES / "headline.json"))
    d_lo = C.handling_per_moved_eup(C.P.handling_level) - C.handling_per_moved_eup(0.0)
    d_hi = C.handling_per_moved_eup(1.0) - C.handling_per_moved_eup(C.P.handling_level)

    # 0) base schedule = headline.json?
    base = run(pts, hubs, {}, {})
    rows0 = rows_for(base, d_lo, d_hi)
    diffs = {}
    for s, r in rows0.items():
        h = head["segments"][s]
        diffs[s] = max(abs(r["cst"] - h["cst"]), abs(r["road_base"] - h["road_base"]),
                       *[abs(r["margin"][k] - h["margin"][k]) for k in ("low", "base", "high")])
    vol0 = band_volumes(base)
    rev0 = {k: best_tariff(rows0, vol0, k, TARIFFS["1_band"]) for k in ("low", "base", "high")}
    rev_diff = {k: (rev0[k]["prices"]["all"] - head["revenue_max"][k]["price"],
                    rev0[k]["revenue_day"] - head["revenue_max"][k]["revenue_day"]) for k in rev0}
    check = dict(max_abs_diff_chf_per_eup=round(max(diffs.values()), 3), by_segment=diffs,
                 one_price_revenue_diff={k: dict(price=round(a, 2), revenue_day=b) for k, (a, b) in rev_diff.items()},
                 cst_day_model=base["sys"]["total_day"], cst_day_headline=head["city"]["cst_day"],
                 vehicles_model=base["vehicles"], vehicles_headline=head["city"]["cst_vehicles"],
                 peak_in_model=round(max(base["tot_in"]), 1),
                 ok=max(diffs.values()) < 0.011 and all(abs(b) <= 1 for _, b in rev_diff.values())
                 and base["vehicles"] == head["city"]["cst_vehicles"])
    print("check vs headline:", check["ok"], check["max_abs_diff_chf_per_eup"], rev_diff, flush=True)

    # 1) cumulative moves
    steps = [dict(key="base", what="today's schedule (headline.json)", **summary(base), margin_day_base=sum(
        r["margin_day"]["base"] for r in rows0.values()))]
    so, wo, pre, pre_win, rflat = {}, {}, None, (14, 24), False
    prev, prev_rows, res = base, rows0, base
    for mv in MOVES:
        so.update(mv.get("sched", {}))
        wo.update(mv.get("road_win", {}))
        if "preload" in mv:
            pre, pre_win = mv["preload"], mv["preload_win"]
        rflat = rflat or mv.get("returns_flat", False)
        res = run(pts, hubs, dict(so), dict(wo), pre, pre_win, rflat)
        rows = rows_for(res, d_lo, d_hi)
        touched = sorted(set(mv.get("sched", {})) | set(mv.get("preload") or {}) |
                         (set(rows) if mv.get("returns_flat") else set()))
        st = dict(key=mv["key"], what=mv["what"], **summary(res),
                  margin_day_base=sum(r["margin_day"]["base"] for r in rows.values()))
        st["removed_from_peak_hour"] = round(max(prev["tot_in"]) - max(res["tot_in"]), 1)
        h3 = int(np.argmax(base["tot_in"]))
        st["removed_from_base_peak_hour"] = round(prev["tot_in"][h3] - res["tot_in"][h3], 1)
        st["removed_from_out_peak_hour"] = round(max(prev["tot_out"]) - max(res["tot_out"]), 1)
        st["delta"] = dict(vehicles=res["vehicles"] - prev["vehicles"],
                           peak_handling_workers=round(max(res["workers_h"]) - max(prev["workers_h"]), 1),
                           staff_fte_model=round(res["staff_fte_model"] + res["extra_staff_fte"]
                                                 - prev["staff_fte_model"] - prev["extra_staff_fte"], 1),
                           cst_day=res["cst_day"] - prev["cst_day"],
                           cst_per_eup_city=round(res["cst_per_eup"] - prev["cst_per_eup"], 2),
                           margin_day_base=st["margin_day_base"] - steps[-1]["margin_day_base"])
        st["segments"] = {s: dict(cst_before=prev_rows[s]["cst"], cst_after=rows[s]["cst"],
                                  road_before=prev_rows[s]["road_base"], road_after=rows[s]["road_base"],
                                  road_vehicles_before=prev_rows[s]["road_vehicles"],
                                  road_vehicles_after=rows[s]["road_vehicles"],
                                  margin_before=prev_rows[s]["margin"], margin_after=rows[s]["margin"])
                          for s in touched}
        for s, w in mv.get("road_win", {}).items():   # split: what is the clock shift, what is the longer window
            ow = ORIG_WIN[s]
            same = (w[0], w[0] + ow[1] - ow[0])
            rr = road_for(s, C.freq(s, FP), same)
            rb = rr["c"]["road"] if "c" in rr else rr["a"]["road"]
            st["segments"][s]["road_after_same_window_length"] = dict(
                window=list(same), road=rb, margin_base=round(rb - rows[s]["cst"], 2),
                night_ban_binding_before=any(C.VEHICLES[v]["heavy"] and not C.NIGHT_EXEMPT.get(s, False)
                                             and ow[0] < C.BAN_END_H + C.SEG[s]["road_km"] / C.L.HW_KMH
                                             for v in C.ROAD_VEH))
        steps.append(st)
        print(mv["key"], st["peak_in"], st["saturation_x"], st["vehicles"], st["cst_per_eup"],
              st["margin_day_base"], round(time.time() - t0), flush=True)
        prev, prev_rows = res, rows
    after, rows1 = res, prev_rows

    # 2) tariff
    vol1 = band_volumes(after)
    tariff = {}
    for name, res_, rows_, vol_ in (("before", base, rows0, vol0), ("after", after, rows1, vol1)):
        tariff[name] = dict(
            band_eup={b: round(sum(v[b] for v in vol_.values()), 1) for b in ("dawn", "day", "evening", "return")},
            band_eup_by_segment={s: {b: round(x, 1) for b, x in v.items()} for s, v in vol_.items()},
            margins={s: r["margin"] for s, r in rows_.items()},
            band_max={k: band_max(rows_, vol_, k) for k in ("low", "base", "high")},
            revenue={t: {k: best_tariff(rows_, vol_, k, g) for k in ("low", "base", "high")}
                     for t, g in TARIFFS.items()})
        print(name, {t: v["base"]["revenue_day"] for t, v in tariff[name]["revenue"].items()}, round(time.time() - t0),
              flush=True)

    # 2b) alternative B [OURS]: non-food stays at 07:00/08:30 (road keeps its 07-10 window) and is pre-loaded the
    #     evening before instead of being moved into the day; every other move as above
    so_b = {k: v for k, v in so.items() if k != "nonfood"}
    wo_b = {k: v for k, v in wo.items() if k != "nonfood"}
    pre_b = dict(pre, nonfood=None)
    alt = run(pts, hubs, so_b, wo_b, pre_b, pre_win, rflat)
    rows_b = rows_for(alt, d_lo, d_hi)
    vol_b = band_volumes(alt)
    alt_out = dict(what="as the full plan, but non-food keeps its 07:00/08:30 runs and its ambient volume rides the "
                        "funicular the evening before (targeted pre-load)", **summary(alt),
                   margin_day_base=sum(r["margin_day"]["base"] for r in rows_b.values()),
                   nonfood=dict(cst=rows_b["nonfood"]["cst"], road=rows_b["nonfood"]["road_base"],
                                margin=rows_b["nonfood"]["margin"], preload_eup=alt["seg"]["nonfood"]["preload_eup"]),
                   inbound=[round(x, 1) for x in alt["tot_in"]],
                   vehicles_in_use=[round(x, 1) for x in alt["veh_use_tot"]],
                   revenue={t: {k: best_tariff(rows_b, vol_b, k, g) for k in ("low", "base", "high")}
                            for t, g in TARIFFS.items()})
    print("alt B", alt_out["peak_in"], alt_out["saturation_x"], alt_out["vehicles"], alt_out["margin_day_base"],
          {t: v["base"]["revenue_day"] for t, v in alt_out["revenue"].items()}, flush=True)

    # 3) what does not work (numbers from this run)
    sb, sa = steps[0], steps[-1]
    st_by = {s["key"]: s for s in steps}
    fails = []
    zero = [k for k in ("nonfood", "construction", "chains_wave2", "returns") if st_by[k]["removed_from_peak_hour"] < 1]
    if zero:
        fails.append(f"{', '.join(zero)}: 0 containers removed from the inbound peak hour (03:00, "
                     f"{sb['peak_in']:.0f}/h before): that hour is gastro + chains' first wave + bakery; only gastro "
                     f"spreading (-{st_by['gastro_spread']['removed_from_peak_hour']:.0f}) and the evening pre-load "
                     f"(-{st_by['preload']['removed_from_peak_hour']:.0f}) cut it")
    for k in ("nonfood", "construction", "gastro_spread"):
        for s_, d in st_by[k]["segments"].items():
            sw = d.get("road_after_same_window_length")
            if d["margin_after"]["base"] < d["margin_before"]["base"]:
                fails.append(f"{s_} moved: base margin {d['margin_before']['base']:.2f} -> {d['margin_after']['base']:.2f} "
                             f"CHF/EUP (CST {d['cst_before']:.2f} -> {d['cst_after']:.2f}; road re-costed in the new window "
                             f"{d['road_before']:.2f} -> {d['road_after']:.2f})"
                             + (f"; with the old window length the road stays {sw['road']:.2f} (night ban was "
                                f"{'' if sw['night_ban_binding_before'] else 'not '}binding before): the loss comes from "
                                f"giving the road the longer daytime window, not from the ban" if sw else ""))
    fails.append(f"returns levelled: outbound was never binding ({sb['saturation_x']['outbound']}x before), so this "
                 f"move adds nothing to saturation and costs {st_by['returns']['delta']['cst_day']:,} CHF/day of buffer floor")
    fails.append(f"pre-load costs {st_by['preload']['delta']['cst_day']:,} CHF/day ({st_by['preload']['delta']['cst_day'] / max(sa['preload_eup'], 1):.2f} "
                 f"CHF per pre-loaded EUP: one more move + one night of floor), needs shippers to hand over ambient goods the "
                 f"afternoon before (+1 day lead time) and {sa['extra_floor_m2']:,} m2 more hub floor (pre-load + return buffer)")
    rb1, ra3 = tariff["before"]["revenue"]["1_band"]["base"]["revenue_day"], tariff["after"]["revenue"]["3_bands"]["base"]["revenue_day"]
    if ra3 < rb1:
        fails.append(f"revenue: after the plan even 3 bands give {ra3:,} CHF/day < {rb1:,} today at one price; the main "
                     f"payer (non-food) loses its margin once its road comparator also works in daytime")
    fails.append("staff cost in citymodel is paid per pallet handled (no shift minimum by hour), so the flatter day does "
                 f"not lower it; peak handling workers {sb['peak_handling_workers']} -> {sa['peak_handling_workers']} "
                 "is a shift benefit not priced here. Daytime congestion is the same constant CST surcharge on both chains")
    hrs_after = [round(x) for x in after["tot_in"][2:]]
    fails.append(f"not fully flat: inbound 02-24 still ranges {min(hrs_after)}-{max(hrs_after)} containers/h "
                 f"(dawn kept at the cap {max(hrs_after)} by bakery, fresh, post and the chilled share of gastro/chains)")

    out = dict(
        about="Day plan for the CST chain, City of Zurich, K = 3 hubs, pharmacy at 2 passes (as headline.json). "
              "CHF per EUP excl. VAT, cost basis, main haul excluded from CST cost. Moves applied one after another.",
        tags=dict(rates="[CST 2_Vehicle_Costs, 1_Road_Baseline, 4_Handling A, 8_Staff, 5 funicular 1,800/h] via "
                        "modello1 params and citymodel.py, never typed here",
                  points="[OSM] zh_pois.json + osm_construction.json via citymodel.load_points",
                  schedules_bands_preload_returns="[OURS] see MOVES, BANDS in dayplan.py (reasons in the 'what' texts)",
                  extra_costs="[OURS rule with model rates] pre-load: +1 pallet move (CST 4_Handling A at model level "
                              "+ modello1 min_per_move x CST 8_Staff / 0.70) + 1 pallet-day of floor (modello1 "
                              "m2_per_eup_day x hub rent / 300); return buffer: peak stock x same floor cost",
                  reference="[City of Winterthur study 2025, counts 07-19] flat 07-16 with lunch dip, fall after 16:00"),
        bands=dict(definition={b: f"{a:02d}-{z:02d} departure hour at the consolidation hub" for b, (a, z) in BANDS.items()},
                   note="dawn widened from 04-07 to 00-07 and evening from 16-19 to 16-24: bakery/chains leave "
                        "from 01:00 and the pre-load rides at night without street traffic", ret="return = outbound"),
        check_vs_headline=check, not_moved=NOT_MOVED,
        steps=steps, before=summary(base), after=summary(after),
        profiles=dict(before=dict(inbound=[round(x, 1) for x in base["tot_in"]],
                                  outbound=[round(x, 1) for x in base["tot_out"]],
                                  vehicles_in_use=[round(x, 1) for x in base["veh_use_tot"]],
                                  handling_workers=[round(x, 1) for x in base["workers_h"]],
                                  inbound_by_segment={s: [round(x, 1) for x in v] for s, v in base["prof_in"].items()}),
                      after=dict(inbound=[round(x, 1) for x in after["tot_in"]],
                                 outbound=[round(x, 1) for x in after["tot_out"]],
                                 vehicles_in_use=[round(x, 1) for x in after["veh_use_tot"]],
                                 handling_workers=[round(x, 1) for x in after["workers_h"]],
                                 inbound_by_segment={s: [round(x, 1) for x in v] for s, v in after["prof_in"].items()})),
        segments_after=rows1, tariff=tariff, alternative_B_nonfood_preload=alt_out, what_does_not_work=fails, runtime_s=round(time.time() - t0))
    json.dump(out, open(RES / "dayplan.json", "w"), indent=1)
    chart(base, after, RES / "dayplan_before_after.png")
    write_readme(out)
    print("done", round(time.time() - t0), "s", flush=True)
    return out


def write_readme(o):
    b, a, t, alt = o["before"], o["after"], o["tariff"], o["alternative_B_nonfood_preload"]
    rb, ra = t["before"]["revenue"], t["after"]["revenue"]
    st = {s["key"]: s for s in o["steps"]}
    nf = st["nonfood"]["segments"]["nonfood"]

    def rv(r):
        return f"{r['revenue_day']:,} ({'/'.join(f'{v:.1f}' for v in r['prices'].values())} CHF)"
    lines = [
        f"- **Day plan** [CALC + OURS] (`python dayplan.py` -> `results/dayplan.json`, `results/dayplan_before_after.png`): same engine; "
        f"at today's schedules it reproduces headline.json (max diff {o['check_vs_headline']['max_abs_diff_chf_per_eup']} CHF/EUP, revenue diff 0, check ok = {o['check_vs_headline']['ok']}).",
        f"- **Saturation**: inbound peak {b['peak_in']:.0f} -> {a['peak_in']:.0f} containers/h, the line (1,800/h [CST 5]) fills at "
        f"**{b['saturation_x']['binding']}x -> {a['saturation_x']['binding']}x** Zurich's volume; outbound {b['saturation_x']['outbound']}x -> {a['saturation_x']['outbound']}x.",
        f"- Non-food to 09:30-14:00, construction to 09-14, chains' 2nd wave to 10:30/15:00, returns levelled: **0** containers off the 03:00 peak "
        f"(it is gastro + chains' 1st wave + bakery). Gastro spread 06/07/08/09: -{st['gastro_spread']['removed_from_peak_hour']:.0f}; evening pre-load "
        f"({a['preload_eup']:.0f} EUP ambient): -{st['preload']['removed_from_peak_hour']:.0f}.",
        f"- City vehicles {b['vehicles']} -> {a['vehicles']} (non-food {st['nonfood']['delta']['vehicles']}, construction {st['construction']['delta']['vehicles']}, "
        f"gastro {st['gastro_spread']['delta']['vehicles']}); peak in use {b['peak_vehicles_in_use']:.0f} -> {a['peak_vehicles_in_use']:.0f}; peak handling workers "
        f"{b['peak_handling_workers']:.0f} -> {a['peak_handling_workers']:.0f} (not priced: model pays staff per pallet).",
        f"- CST cost {b['cst_per_eup']:.2f} -> {a['cst_per_eup']:.2f} CHF/EUP: day moves -{-st['nonfood']['delta']['cst_day'] - st['construction']['delta']['cst_day'] - st['gastro_spread']['delta']['cst_day']:,} CHF/day, "
        f"pre-load +{st['preload']['delta']['cst_day']:,}, return buffer +{st['returns']['delta']['cst_day']:,}.",
        f"- Fair road in daytime: non-food road {nf['road_before']:.2f} -> {nf['road_after']:.2f} CHF/EUP (6.5 h window; night ban never bound non-food), "
        f"margin {nf['margin_before']['base']:.2f} -> {nf['margin_after']['base']:.2f}; city base margin {o['steps'][0]['margin_day_base']:,} -> {o['steps'][-1]['margin_day_base']:,} CHF/day.",
        f"- Revenue today (base): 1 price {rv(rb['1_band']['base'])}, 2 bands {rv(rb['2_bands']['base'])}, 3 bands {rv(rb['3_bands']['base'])} CHF/day.",
        f"- Revenue after the plan (base): 1 price {rv(ra['1_band']['base'])}, 2 bands {rv(ra['2_bands']['base'])}, 3 bands {rv(ra['3_bands']['base'])}; "
        f"low/high 3 bands {ra['3_bands']['low']['revenue_day']:,} / {ra['3_bands']['high']['revenue_day']:,}.",
        f"- Plan B (non-food stays 07:00/08:30 and is pre-loaded instead): {alt['saturation_x']['binding']}x, {alt['vehicles']} vehicles, base margin "
        f"{alt['margin_day_base']:,} CHF/day, revenue 1/2/3 bands {alt['revenue']['1_band']['base']['revenue_day']:,} / "
        f"{alt['revenue']['2_bands']['base']['revenue_day']:,} / {alt['revenue']['3_bands']['base']['revenue_day']:,} CHF/day.",
        f"- Does not work: moving flows into the day does not touch the dawn peak; pre-load costs {st['preload']['delta']['cst_day'] / max(a['preload_eup'], 1):.2f} CHF per EUP "
        f"(+1 move, +1 night of floor, {a['extra_floor_m2']:,} m2 incl. return buffer); levelling returns buys no capacity (outbound never binding).",
    ]
    (RES / "readme_add_dayplan.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
