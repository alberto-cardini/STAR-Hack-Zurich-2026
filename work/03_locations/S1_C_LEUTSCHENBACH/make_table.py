"""Collect all results/*.json into results/summary.csv and print key fields."""
import json, pathlib, csv
H = pathlib.Path(__file__).parent
rows = []
for f in sorted((H / "results").glob("*.json")):
    if f.name in ("analytic.json",): continue
    o = json.load(open(f))
    cafe = [t for t in o["full"]["trip_list"] if t["dep"] < "06:30"]
    rows.append(dict(case=o["case"], vol=o["vol"], stops=o["stops"], total=o["total"], hub=o["hub"], lastmile=o["lastmile"],
                     road=o["road"], max_mh=o["max_mh"], lt_hub=o["lt"]["hub_chain_jit_avg"], lt_road=o["lt"]["road_avg"],
                     cutoff=o["lt"]["latest_cutoff_consolidation_hub_first_wave"],
                     evan=o["vehicles"]["evan"], etruck=o["vehicles"]["etruck18"], bike=o["vehicles"]["cargobike"],
                     bike_eup_share=o["eup_share"].get("cargobike", 0), km=o["km"]["total"], co2_kg_eup=o["co2"]["lastmile_kg_per_eup"],
                     drivers=o["drivers"], driver_h=o["driver_h"], hub_paid_h=o["hub_paid_h"], late=o["late_flags"],
                     early_trips=len(cafe), latest_drop_early_trips=max([t["last_drop"] for t in cafe], default="")))
w = csv.DictWriter(open(H / "results" / "summary.csv", "w"), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows:
    print(" | ".join(str(v) for v in r.values()))
