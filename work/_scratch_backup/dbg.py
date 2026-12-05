import sys, json
sys.path.insert(0, "/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/work/02_scenarios/S2")
import s2_model as m
cust, cand = m.load_inputs()
pair = cand["pairs"][2]
r = m.evaluate_location(pair["hubs"], cust, time_limit_s=1.0)
print(json.dumps({k: r[k] for k in ("cost_per_eup","cost_day","last_mile_components_per_eup","road_benchmark","lead_time","vehicles","staff","km")}, indent=1))
for h in r["hubs"]:
    print(h["name"], h["volume_eup"], h["volume_by_wave"], h["hub"]["workers"], h["hub"]["shift"], h["hub"]["cost_day"], h["hub"]["area_m2"])
    print(json.dumps(h["fleet"]))
    for t in h["trips"]: print("  ", t["vehicle"], t["wave"], t["depart"], t["back"], t["km"], t["eup"], len(t["stops"]))
