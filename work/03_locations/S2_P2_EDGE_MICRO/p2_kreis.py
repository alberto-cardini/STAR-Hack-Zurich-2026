"""Bike share and km attributable to Kreise 1/4/5/8 (base 62.5 EUP/day, OSRM runs). Trip km are apportioned to the
customers of the trip by EUP [CALC]. Writes results/p2_kreis.json."""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
S2 = HERE.parent.parent / "02_scenarios" / "S2"
cust = {c["name"]: c for c in json.loads((S2 / "customers_base.json").read_text())["customers"]}
F = json.loads((HERE / "results" / "p2_full_base.json").read_text())
CORE = {1, 4, 5, 8}
out = {}
for case in ("base|OSRM|a1", "base|OSRM|a2", "base|OSRM|SINGLE_0", "base|OSRM|SINGLE_1"):
    r = F[case]
    agg = {"core_eup": 0.0, "core_eup_bike": 0.0, "core_km_motor": 0.0, "core_km_bike": 0.0, "all_km_motor": 0.0,
           "core_eup_from_satellite": 0.0}
    for h in r["hubs"]:
        for t in h["trips"]:
            e = {s: cust[s]["eup_per_day"] for s in t["stops"]}
            tot = sum(e.values())
            if t["vehicle"] != "bike":
                agg["all_km_motor"] += t["km"]
            for s, x in e.items():
                if cust[s]["kreis"] in CORE:
                    agg["core_eup"] += x
                    if h["role"] == "satellite":
                        agg["core_eup_from_satellite"] += x
                    if t["vehicle"] == "bike":
                        agg["core_eup_bike"] += x; agg["core_km_bike"] += t["km"] * x / tot
                    else:
                        agg["core_km_motor"] += t["km"] * x / tot
    agg = {k: round(v, 1) for k, v in agg.items()}
    agg["core_bike_share"] = round(agg["core_eup_bike"] / agg["core_eup"], 3)
    agg["shuttle_km"] = r["km"]["shuttle_day"]
    out[case] = agg
    print(case, agg)
(HERE / "results" / "p2_kreis.json").write_text(json.dumps(out, indent=1))
