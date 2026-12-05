"""
Freight loops with a delivery frequency PER SEGMENT (pharmacies, post offices, gastro/restaurants).

Why: loops.py ran one frequency f for every stop. That is unrealistic. Restaurants take gastro supplies about once a
day before lunch prep, post access points about twice a day, pharmacies gain from 4-6+ passes.

Schedules [OURS, reasoning in SCHED below]. Times are the start of a loop run at the CST city hub.
  pharmacy   f_p = 1..12 passes, evenly spaced from 07:00 over 07:00-19:00 (t_i = 7 + i*12/f_p), 1/f_p of the daily
             volume per pass (+ uplift u of extra loop-borne volume from f_p >= 4, as in loops.py)
  post       f_post = 1 (08:00), 2 (08:00 drop 60 % + 15:00 drop and pickup 40 %), 4 (07, 10, 13, 16; 25 % each)
  gastro     f_g = 1 (window 06:00-10:00, before lunch prep) or 2 (65 % in 06-10, 35 % in 14:00-16:00, before dinner)

Shared vehicles. Every run PATTERN (set of segments on a run) has its own fixed loop partition (k sweep sectors,
chosen by coordinate descent on total cost): the dense 07:00 drop with post and gastro uses many short loops, the
pharmacy-only passes few long ones. Every run of a sector takes the cheapest vehicle
type that fits it (floor positions, kg, 2 h max); vehicles are a city-wide pool per type (number = peak runs of that
type at the same time; paid = max(4 h, busy hours + 0.75 h prep) per vehicle). NOTE: loops.py paid one vehicle per
loop; the pool is a change of method, so pharmacy-only costs here are lower than loops.py at the same f. A post or gastro drop rides on the pharmacy pass of the same sector if one falls inside its window
(post: +/- 1 h around its slot; gastro: inside 06-10 or 14-16), otherwise it gets its own run at its slot.
A run only visits the stops whose segment is scheduled on it (tour = nearest neighbour + 2-opt over those stops).

Cost allocation of a shared run [OURS, stated rule]:
  * driving (km x CHF/km + driving hours x CHF/h + 6 min hub loading) is split half by each segment's share of the
    run's stops and half by its share of the run's EUP;
  * stop time (fixed + per EUP delivered + per EUP collected) is charged to the segment that uses it;
  * the +20 % temperature-controlled (GDP) surcharge on a run is charged to pharmacies only (their requirement);
  * merging is optional: every case is solved with post/gastro riding on pharmacy passes AND with their own runs,
    and the cheaper total is kept (field "merged").
  * paid-but-idle vehicle time (minimum 4 h shift, 0.75 h prep, gaps between runs) is split by busy-hour share
    within each vehicle type.
Hub: handling per moved EUP (2 moves, returns too), one worker present 07-20 if any segment runs >= 4 a day, staff
split by moved EUP; space by EUP (buffer falls with that segment's own frequency); cool boxes pharmacies only.
The sector count k is chosen for the lowest total cost of all segments together.

Road per segment at its OWN frequency (loops.road, each shipper alone, every wave from 50 km): pharmacies also with the
realistic 12 km platform reference from freqmarkets.py (trunk truck + platform handling + vehicles from 12 km).

Cost basis: modello1 COST (as loops.py). Analytic routing (sweep + 2-opt), not OR-Tools.

python segloops.py -> results/segloops.json, demo/seg.json, results/freq_cst_shared.json
"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loops as L                                          # noqa: E402

PROD, VEH, S = L.PROD, L.VEHICLES, L.S
SEGS = ["pharmacy", "post", "restaurant"]
LABEL = {"pharmacy": "Pharmacies", "post": "Post offices", "restaurant": "Gastro supplies"}
FP = list(range(1, 13))
FPOST = [1, 2, 4]
FG = [1, 2]
UPL = [0.0, 0.25, 0.5, 1.0]
SETS = {"P": ["pharmacy"], "P+Post": ["pharmacy", "post"], "P+Post+Rest": ["pharmacy", "post", "restaurant"]}
LEAD_IN_H = 83.3 / 60 + 0.5          # [CST 5] funicular 50 km at 36 km/h + [ASS] 30 min hub dwell before the run
BACK_H = 1.5                          # [ASS] returns go up the line about 1.5 h after the run starts

# [OURS] schedules: (preferred time, share of daily volume, merge window)
SCHED = {
    "post": {1: [(8.0, 1.0, (7.0, 9.0))],
             2: [(8.0, 0.6, (7.0, 9.0)), (15.0, 0.4, (14.0, 16.0))],
             4: [(7.0, .25, (6.0, 8.0)), (10.0, .25, (9.0, 11.0)), (13.0, .25, (12.0, 14.0)), (16.0, .25, (15.0, 17.0))]},
    "restaurant": {1: [(7.0, 1.0, (6.0, 10.0))],
                   2: [(7.0, 0.65, (6.0, 10.0)), (14.5, 0.35, (14.0, 16.0))]},
}


def schedule(segs, fp, fpost, fg, merge=True):
    """List of runs: dict(t, share={seg: share of daily volume})."""
    runs = []
    if "pharmacy" in segs:
        runs = [dict(t=7.0 + i * 12.0 / fp, share={"pharmacy": 1.0 / fp}) for i in range(fp)]
    for seg, f in (("post", fpost), ("restaurant", fg)):
        if seg not in segs:
            continue
        for t, sh, (a, b) in SCHED[seg][f]:
            cand = [r for r in runs if a - 1e-9 <= r["t"] <= b + 1e-9 and seg not in r["share"]
                    and (merge or "pharmacy" not in r["share"])]
            if cand:
                r = min(cand, key=lambda r: abs(r["t"] - t))
                r["share"][seg] = sh
            else:
                runs.append(dict(t=t, share={seg: sh}))
    return sorted(runs, key=lambda r: r["t"])


def vol(seg, share, up):
    e = PROD[seg]["eup"] * share * ((1 + up) if seg == "pharmacy" else 1.0)
    return e


def sector_runs(sec, runs, up):
    """Runs of one sector. Each run takes the cheapest vehicle type that fits it (floor, kg, 2 h max).
    Returns list of run records, or None if a run fits no vehicle."""
    out = []
    cong = 1 + S["congestion"]
    for r in runs:
        vis = [q for q in sec if q["p"] in r["share"]]
        if not vis:
            continue
        km, _ = L.tour(L.HUBXY, vis)
        e_out = sum(vol(q["p"], r["share"][q["p"]], up) for q in vis)
        e_back = sum(vol(q["p"], r["share"][q["p"]], up) * PROD[q["p"]]["ret"] for q in vis)
        kg_out = sum(vol(q["p"], r["share"][q["p"]], up) * PROD[q["p"]]["kg"] for q in vis)
        kg_back = sum(vol(q["p"], r["share"][q["p"]], up) * PROD[q["p"]]["ret"] * PROD[q["p"]]["kg"] * 0.5 for q in vis)
        svc, n_st = {}, {}
        for q in vis:
            c = PROD[q["p"]]
            e = vol(q["p"], r["share"][q["p"]], up)
            svc[q["p"]] = svc.get(q["p"], 0.0) + (c["s_fix"] + c["s_eup"] * e + L.PICK_MIN_PER_EUP * e * c["ret"]) / 60
            n_st[q["p"]] = n_st.get(q["p"], 0) + 1
        gdp = "pharmacy" in n_st
        eseg = {s_: sum(vol(q["p"], r["share"][q["p"]], up) for q in vis if q["p"] == s_) for s_ in n_st}
        best = None
        for v in ("e-cargo bike", "e-van 3.5t", "e-truck 18t"):
            V = VEH[v]
            if not L.cap_ok(v, max(e_out, e_back), max(kg_out, kg_back)):
                continue
            drive_h = km / L.SPEED[v] + 0.1
            dur = drive_h + sum(svc.values())
            if dur > L.MAX_RUN_H:
                continue
            var = (V["c_km"] * km + V["c_h"] * dur) * (1 + S["chilled"] * gdp) * cong
            if best is None or var < best["var"]:
                drive_c = (V["c_km"] * km + V["c_h"] * drive_h) * cong
                nst = sum(n_st.values())
                esum = sum(eseg.values()) or 1.0
                w = {s_: 0.5 * k / nst + 0.5 * eseg[s_] / esum for s_, k in n_st.items()}   # stops + volume share
                alloc = {s_: drive_c * w[s_] + V["c_h"] * svc[s_] * cong for s_ in n_st}
                busy = {s_: drive_h * w[s_] + svc[s_] for s_ in n_st}
                if gdp:                                          # GDP uplift on the run, charged to pharmacies
                    alloc["pharmacy"] += S["chilled"] * (V["c_km"] * km + V["c_h"] * dur) * cong
                best = dict(var=var, veh=v, t=r["t"], dur=dur, km=km, alloc=alloc, busy=busy,
                            fill_out=e_out / V["floor_eup"], fill_back=e_back / V["floor_eup"])
        if best is None:
            return None
        out.append(best)
    return out


def pooled_fleet(allruns):
    """City-wide pool per vehicle type: vehicles = peak number of runs of that type at the same time;
    paid hours = vehicles x max(4 h, busy hours per vehicle + 0.75 h prep). Returns per type dict."""
    fleet = {}
    for v in ("e-cargo bike", "e-van 3.5t", "e-truck 18t"):
        rs = [x for x in allruns if x["veh"] == v]
        if not rs:
            continue
        ev = sorted([(x["t"], 1) for x in rs] + [(x["t"] + x["dur"], -1) for x in rs], key=lambda e: (e[0], e[1]))
        cur = n = 0
        for _, d in ev:
            cur += d
            n = max(n, cur)
        busy = sum(x["dur"] for x in rs)
        paid = n * max(L.MIN_PAID_H, busy / n + L.PREP_H)
        idle = (paid - busy) * VEH[v]["c_h"] * (1 + S["congestion"])
        fleet[v] = dict(n=n, busy=busy, paid=paid, idle=idle)
    return fleet


def evaluate(segs, fp, fpost, fg, up, gate=True):
    a = evaluate1(segs, fp, fpost, fg, up, gate, True)
    if len(segs) == 1:
        a["merged"] = None
        return a
    b = evaluate1(segs, fp, fpost, fg, up, gate, False)
    a["merged"], b["merged"] = True, False
    return a if a["total"] <= b["total"] else b


def evaluate1(segs, fp, fpost, fg, up, gate, merge):
    u = up if (fp >= 4 or not gate) else 0.0   # extra loop-borne pharmacy volume only with continuous service [ASS]
    pts = L.stops_for(segs)
    runs = schedule(segs, fp, fpost, fg, merge)
    fseg = {"pharmacy": fp, "post": fpost, "restaurant": fg}
    eup = {s: sum(PROD[s]["eup"] for q in pts if q["p"] == s) * ((1 + u) if s == "pharmacy" else 1.0) for s in segs}
    ret = {s: eup[s] * PROD[s]["ret"] for s in segs}
    other2, staff_min = L.handling_per_eup()
    # Each run PATTERN (the set of segments on a run, e.g. pharmacy+post+gastro at 07:00, pharmacy alone at 10:00)
    # gets its own fixed loop partition k_pattern: dense morning drops need many short loops, sparse pharmacy-only
    # passes need few long ones. k per pattern by coordinate descent on the total cost of all segments (2 sweeps).
    pats = sorted({tuple(sorted(r["share"])) for r in runs})
    pat_runs = {p_: [r for r in runs if tuple(sorted(r["share"])) == p_] for p_ in pats}
    cache = {}

    def pat_res(p_, k):
        if (p_, k) not in cache:
            secs = [s_ for s_ in L.sweep(L.HUBXY, [q for q in pts if q["p"] in p_], k) if s_]
            res = [sector_runs(sec, pat_runs[p_], u) for sec in secs]
            cache[(p_, k)] = None if any(r is None for r in res) else [x for r in res for x in r]
        return cache[(p_, k)]

    def system(ks):
        allruns = []
        for p_ in pats:
            rr = pat_res(p_, ks[p_])
            if rr is None:
                return None
            allruns += rr
        fleet = pooled_fleet(allruns)
        lm = {s_: 0.0 for s_ in segs}
        busy = {s_: 0.0 for s_ in segs}
        for x in allruns:
            for s_, c in x["alloc"].items():
                lm[s_] += c
            for s_, h in x["busy"].items():
                busy[s_] += h
        for v, fl in fleet.items():                          # idle/prep/minimum-shift cost by busy share within the type
            bt = {s_: sum(x["busy"].get(s_, 0.0) for x in allruns if x["veh"] == v) for s_ in segs}
            tot = sum(bt.values()) or 1.0
            for s_ in segs:
                lm[s_] += fl["idle"] * bt[s_] / tot
        nveh = sum(fl["n"] for fl in fleet.values())
        moved = {s_: eup[s_] + ret[s_] for s_ in segs}
        mv = sum(moved.values())
        cont = fp >= 4 or ("post" in segs and fpost >= 4)
        staff_tot = max(mv * staff_min / 60, (L.SPAN_H + 1.0) if cont else 4.0) * L.STAFF_COST_H
        btot = sum(busy.values()) or 1.0
        seg = {}
        for s_ in segs:
            handling = moved[s_] * other2 + staff_tot * moved[s_] / mv
            area = eup[s_] * L.P.m2_per_eup_day / max(1.0, fseg[s_] / 2)
            space = area * L.HUB["rent_m2"] / 300 + nveh * (L.P.m2_per_vehicle * L.HUB["rent_m2"] + L.P.charger_chf_year) / 300 * busy[s_] / btot
            cool = eup[s_] * PROD[s_]["chill"] * 8.0
            day = lm[s_] + handling + space + cool
            seg[s_] = dict(day=day, per_eup=day / eup[s_], lastmile=lm[s_] / eup[s_], handling=handling / eup[s_],
                           space=space / eup[s_], cool=cool / eup[s_], eup_day=eup[s_], ret_day=ret[s_], f=fseg[s_])
        return dict(k=dict(ks), total=sum(x["day"] for x in seg.values()), seg=seg, vehicles=nveh,
                    vehicle_h=sum(fl["paid"] for fl in fleet.values()),
                    bikes=fleet.get("e-cargo bike", {}).get("n", 0), vans=fleet.get("e-van 3.5t", {}).get("n", 0),
                    trucks=fleet.get("e-truck 18t", {}).get("n", 0), runs_day=len(allruns),
                    fill_out=sum(x["fill_out"] for x in allruns) / len(allruns),
                    fill_back=sum(x["fill_back"] for x in allruns) / len(allruns))

    ks = {}
    for p_ in pats:                                          # start: cheapest feasible k by the pattern's own run cost
        bestk = None
        for k in range(1, 46):
            rr = pat_res(p_, k)
            if rr is None:
                continue
            c = sum(x["var"] for x in rr)
            if bestk is None or c < bestk[0]:
                bestk = (c, k)
        ks[p_] = bestk[1]
    best = system(ks)
    for _ in range(2):
        for p_ in pats:
            for k in range(1, 46):
                trial = dict(ks); trial[p_] = k
                r = system(trial)
                if r is not None and r["total"] < best["total"] - 1e-6:
                    best, ks = r, trial
    best["k"] = {"+".join(p_): v for p_, v in ks.items()}
    # hourly profile per segment (containers leaving the consolidation hub / going back up)
    prof_in = {s: [0.0] * 24 for s in segs}
    prof_out = {s: [0.0] * 24 for s in segs}
    for r in runs:
        for s, sh in r["share"].items():
            e = eup[s] * sh
            dep = r["t"] - LEAD_IN_H                     # spread over the hour before departure
            for h in range(math.floor(dep - 1), math.ceil(dep) + 1):
                a, b = max(dep - 1, h), min(dep, h + 1)
                if b > a:
                    prof_in[s][h % 24] += e * (b - a)
            up_t = r["t"] + BACK_H
            for h in range(math.floor(up_t - 1), math.ceil(up_t) + 1):
                a, b = max(up_t - 1, h), min(up_t, h + 1)
                if b > a:
                    prof_out[s][h % 24] += e * PROD[s]["ret"] * (b - a)
    best.pop("res", None)
    best["runs"] = [dict(t=round(r["t"], 2), segs=sorted(r["share"])) for r in runs]
    best["prof_in"] = {s: [round(x, 2) for x in v] for s, v in prof_in.items()}
    best["prof_out"] = {s: [round(x, 2) for x in v] for s, v in prof_out.items()}
    return best


_ROAD = {}


def road_seg(seg, f, up):
    key = (seg, f, up)
    if key not in _ROAD:
        r = L.road([seg], f, up)
        _ROAD[key] = r["road"]
    return _ROAD[key]


def task(args):
    sname, fp, fpost, fg, up = args
    segs = SETS[sname]
    b = evaluate(segs, fp, fpost, fg, up)
    u = up if fp >= 4 else 0.0
    out = dict(set=sname, fp=fp, fpost=fpost, fg=fg, up=up, k=b["k"], merged=b["merged"], vehicles=b["vehicles"], vehicle_h=round(b["vehicle_h"], 1),
               bikes=b["bikes"], vans=b["vans"], trucks=b["trucks"], runs_day=b["runs_day"],
               fill_out=round(b["fill_out"], 3), fill_back=round(b["fill_back"], 3), runs=b["runs"],
               prof_in=b["prof_in"], prof_out=b["prof_out"], seg={})
    for s in segs:
        x = b["seg"][s]
        f_s = {"pharmacy": fp, "post": fpost, "restaurant": fg}[s]
        r50 = road_seg(s, f_s, u if s == "pharmacy" else 0.0)
        out["seg"][s] = dict(f=f_s, cst=round(x["per_eup"], 2), lastmile=round(x["lastmile"], 2), handling=round(x["handling"], 2),
                             space=round(x["space"], 2), cool=round(x["cool"], 2), eup_day=round(x["eup_day"], 1),
                             ret_day=round(x["ret_day"], 1), day=round(x["day"], 1), road50=r50)
    return out


def grid():
    t = []
    for sname in SETS:
        for up in UPL:
            for fp in FP:
                if sname == "P":
                    t.append((sname, fp, 2, 1, up))
                elif sname == "P+Post":
                    for fpost in FPOST:
                        t.append((sname, fp, fpost, 1, up))
                else:
                    for fpost in FPOST:
                        for fg in FG:
                            t.append((sname, fp, fpost, fg, up))
    return t


def hero_eval(args):
    """Hero section (freqmarkets): pharmacy cost on loops shared with post (2/day) and gastro (1/day).
    u = extra loop-borne volume (share of the pharmacies' base volume) is passed through for every f: the hero layers
    carry their own minimum frequency."""
    fp, u = args
    b = evaluate(SETS["P+Post+Rest"], fp, 2, 1, u, gate=False)
    x = b["seg"]["pharmacy"]
    return dict(fp=fp, u=u, day=round(x["day"], 1), per_eup=round(x["per_eup"], 2), eup_day=round(x["eup_day"], 1),
                ret_day=round(x["ret_day"], 1), vehicles=b["vehicles"], bikes=b["bikes"], vans=b["vans"], trucks=b["trucks"],
                vehicle_h=round(b["vehicle_h"], 1), fill_out=round(b["fill_out"], 3), fill_back=round(b["fill_back"], 3),
                loops=sum(b["k"].values()), merged=b["merged"], handling=round(x["handling"], 2),
                other_day=round(sum(v["day"] for s_, v in b["seg"].items() if s_ != "pharmacy"), 1))


if __name__ == "__main__":
    import time
    import freqmarkets as FM
    t0 = time.time()
    tasks = grid()
    with ProcessPoolExecutor(2) as ex:
        rows = list(ex.map(task, tasks, chunksize=4))
    print(len(rows), "grid rows", round(time.time() - t0), "s")
    with ProcessPoolExecutor(2) as ex:
        hero = list(ex.map(hero_eval, [(fp, u) for fp in FM.F for u in FM.U], chunksize=4))
    print(len(hero), "hero rows", round(time.time() - t0), "s")
    json.dump(dict(rows=rows, hero=hero), open(HERE / "results" / "segloops.json", "w"), indent=1)
