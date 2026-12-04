"""Step 4d: what the branched line (north spur + switching station) costs per EUP, expressed as CHF/EUP that must come
out of the max main-haul allowance. Pure calculation; reads results/runs.json for the allowances.

Infrastructure figures are NOT in the CST data pack -> all [ASSUMPTION], deliberately as a wide range:
  - small-diameter freight tunnel (cable funicular, 1 EUP containers): CHF 20 / 35 / 50 M per km
    (order of magnitude of CST's own public communication: ~CHF 3 bn for ~70 km first stage incl. hubs, i.e. ~40 M/km)
  - underground switching / junction station (container diverter, cavern): CHF 15 / 30 / 50 M
  - annuity 4 %, 50 y (tunnel/civil) + 1 %/yr O&M on investment  -> 5.66 %/yr
  - 300 operating days/yr [CST via hub_model]
Spur lengths [CALC]: tunnel = 1.15 x straight line portal Altstetten -> hub (S2 model rule).
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "02_scenarios" / "S2"))
import s2_model as m  # noqa: E402

DAYS = 300
ANN = 0.04 / (1 - 1.04 ** -50) + 0.01
L, G = (47.4150, 8.5580), (47.3610, 8.5220)
spur_L = 1.15 * m.hav(*m.PORTAL, *L)
spur_G = 1.15 * m.hav(*m.PORTAL, *G)
TUN = {"low": 20e6, "mid": 35e6, "high": 50e6}
SW = {"low": 15e6, "mid": 30e6, "high": 50e6}

out = {"annuity_plus_om": round(ANN, 4), "spur_km": {"north_L": round(spur_L, 2), "south_G": round(spur_G, 2)},
       "note": "P3 vs single Giesshuebel: extra = north spur + switching station. P3 vs single Altstetten: both spurs + switch."}
rows = []
for lvl in ("low", "mid", "high"):
    inc_vs_G = spur_L * TUN[lvl] + SW[lvl]
    inc_vs_A = (spur_L + spur_G) * TUN[lvl] + SW[lvl]
    for V in (62.5, 100, 300, 1000, 3000, 10000, 60000):
        rows.append({"level": lvl, "EUP_day_total": V,
                     "inc_vs_single_G_MCHF": round(inc_vs_G / 1e6, 1),
                     "chf_per_eup_vs_single_G": round(inc_vs_G * ANN / (V * DAYS), 2),
                     "chf_per_eup_vs_single_A": round(inc_vs_A * ANN / (V * DAYS), 2)})
out["infra_per_eup"] = rows
# volume at which the north spur + switch costs <= the P3 cost advantage over single Giesshuebel (if any) [CALC]
runs = {r["case"]: r for r in json.loads((HERE / "results" / "runs.json").read_text())}
adv = {}
for v in ("100", "150", "200", "250", "300", "1000"):
    a, b = runs.get(f"volume|{v}|osrmm|P3"), runs.get(f"volume|{v}|osrmm|SINGLE_GIESSHUEBEL")
    if a and b:
        adv[v] = round(b["chain_chf_eup"] - a["chain_chf_eup"], 2)
out["p3_advantage_vs_single_G_chf_eup"] = adv
be = {}
for lvl in ("low", "mid", "high"):
    inc = (spur_L * TUN[lvl] + SW[lvl]) * ANN
    be[lvl] = {f"adv_{x}": round(inc / (x * DAYS)) for x in (2.0, 5.0)}   # EUP/day needed so infra/EUP <= advantage
out["break_even_total_eup_day_for_spur"] = be
# allowance per EUP-km and the extra-km cost (time-based lead time + allowance consumption) [CALC]
for case in ("base|osrmm|P3", "base|osrmm|SINGLE_GIESSHUEBEL", "volume|300|osrmm|P3", "volume|300|osrmm|SINGLE_GIESSHUEBEL",
             "volume|1000|osrmm|P3", "volume|1000|osrmm|SINGLE_GIESSHUEBEL"):
    r = runs.get(case)
    if not r:
        continue
    km = sum(h["EUP"] * h["funicular_km"] for h in r["per_hub"]) / sum(h["EUP"] for h in r["per_hub"])
    out.setdefault("allowance_per_eup_km", {})[case] = {"max_MH": r["max_MH_chf_eup"], "avg_funicular_km": round(km, 2),
                                                        "chf_per_eup_km": round(r["max_MH_chf_eup"] / km, 3)}
out["transit_min_per_extra_km"] = round(1000 / 10 / 60, 2)   # [CST] 10 m/s
(HERE / "results" / "funicular_branch.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
