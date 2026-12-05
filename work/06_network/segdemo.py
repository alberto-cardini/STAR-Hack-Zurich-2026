"""
Builds the demo data for per-segment frequencies (demo/seg.json) and updates the hero section's pharmacy loop costs
(demo/freq.json -> cst) with the shared-loop results of segloops.py (post 2/day, gastro 1/day held at their schedule).

python segloops.py && python segdemo.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loops as L                                          # noqa: E402
import freqmarkets as FM                                   # noqa: E402
import segloops as G                                       # noqa: E402

D = json.load(open(HERE / "results" / "segloops.json"))
PH = ["pharmacy"]
base_eup = sum(L.PROD["pharmacy"]["eup"] for _ in L.stops_for(PH))
platform = L.cst(PH, 2, 0.0)["handling"]                  # same 2 moves at the platform as at the CST hub [ASS]


def road12(f, u):
    old = (L.P.road_haul_km, L.HW_KMH)
    L.P.road_haul_km, L.HW_KMH = FM.PLATFORM_KM, FM.PLATFORM_KMH
    try:
        r = L.road(PH, f, u)
    finally:
        L.P.road_haul_km, L.HW_KMH = old
    eup = base_eup * (1 + u)
    return round(r["road_day"] / eup + FM.TRUNK_PER_EUP + platform, 2)


r12 = {str(f): {str(u): road12(f, u if f >= 4 else 0.0) for u in G.UPL} for f in G.FP}
rows = {}
for r in D["rows"]:
    key = f'{r["set"]}|{r["fp"]}|{r["fpost"]}|{r["fg"]}|{r["up"]}'
    seg = {s: [x["f"], x["cst"], x["road50"], x["eup_day"], x["ret_day"], round(x["day"]), x["lastmile"], x["handling"],
               round(x["space"] + x["cool"], 2)] for s, x in r["seg"].items()}
    rows[key] = dict(k=sum(r["k"].values()), m=r["merged"], v=[r["bikes"], r["vans"], r["trucks"]], vh=r["vehicle_h"],
                     n=r["runs_day"], fo=r["fill_out"], fb=r["fill_back"], seg=seg,
                     pi={s: [round(x, 1) for x in v] for s, v in r["prof_in"].items()},
                     po={s: [round(x, 1) for x in v] for s, v in r["prof_out"].items()})
out = dict(
    fp=G.FP, fpost=G.FPOST, fg=G.FG, upl=G.UPL, cap_h=1800, days=300, n_pharm=len(L.stops_for(PH)), base_eup=base_eup,
    value=dict(low=5000, mid=12000, high=25000),
    seg_cols=["f", "cst", "road50", "eup_day", "ret_day", "cst_day", "lastmile", "handling", "space_cool"],
    labels={"pharmacy": "Pharmacies", "post": "Post offices", "restaurant": "Gastro supplies"},
    counts={"pharmacy": len(L.stops_for(["pharmacy"])), "post": len(L.stops_for(["post"])),
            "restaurant": len(L.stops_for(["restaurant"]))},
    sched={"post": {"1": "08:00", "2": "08:00 + 15:00", "4": "07, 10, 13, 16"},
           "restaurant": {"1": "06–10", "2": "06–10 + 14–16"}},
    r12=r12, trunk_per_eup=round(FM.TRUNK_PER_EUP, 2), platform_handling=platform,
    rows=rows,
)
json.dump(out, open(HERE / "demo" / "seg.json", "w"), separators=(",", ":"))

# hero section: pharmacy cost on loops shared with post (2/day) and gastro (1/day)
F = json.load(open(HERE / "demo" / "freq.json"))
old = {f: F["cst"][str(f)]["0.0"]["day"] for f in FM.F}
cst = {}
for h in D["hero"]:
    cst.setdefault(str(h["fp"]), {})[str(h["u"])] = dict(
        day=h["day"], per_eup=h["per_eup"], eup_day=h["eup_day"], ret_day=h["ret_day"], vehicles=h["vehicles"],
        bikes=h["bikes"], vans=h["vans"], trucks=h["trucks"], vehicle_h=h["vehicle_h"], fill_out=h["fill_out"],
        fill_back=h["fill_back"], loops=h["loops"], handling=h["handling"], other_day=h["other_day"])
F["cst"] = cst
F["shared_note"] = ("pharmacy loop cost on a network shared with post offices (2 a day) and gastro supplies (1 a day, "
                    "06-10) at their own schedules; vehicles pooled city-wide per type; hub staff shared")
json.dump(F, open(HERE / "demo" / "freq.json", "w"), separators=(",", ":"))
fr = json.load(open(HERE / "results" / "freqmarkets.json"))
fr["cst_shared"] = cst
json.dump(fr, open(HERE / "results" / "freqmarkets.json", "w"), indent=1)
print("seg.json", round((HERE / "demo" / "seg.json").stat().st_size / 1024), "KB")
for f in (2, 4, 6, 12):
    print(f, "hero pharmacy day old", old[f], "new", cst[str(f)]["0.0"]["day"], "r12", r12[str(f)]["0.0"])
