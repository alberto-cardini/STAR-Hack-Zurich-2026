"""Print markdown tables from results/runs.json (used to write README.md) -> results/tables.md"""
import json
from pathlib import Path

H = Path(__file__).resolve().parent
R = {r["case"]: r for r in json.loads((H / "results" / "runs.json").read_text())}
L = []


def veh(v):
    return "/".join(str(v.get(k, 0)) for k in ("bike", "van", "truck"))


def row(label, r):
    if not r or r.get("error"):
        return f"| {label} | ERROR {r.get('error') if r else 'missing'} |"
    reps = r.get("chain_all_reps", [])
    hubs = " + ".join(f"{h['EUP']:g}" for h in r["per_hub"])
    return (f"| {label} | {r['EUP_d']:g} ({hubs}) | {r['hub_chf_eup']:.1f} | {r['last_mile_chf_eup']:.1f} | **{r['chain_chf_eup']:.1f}** "
            f"({min(reps):.0f}-{max(reps):.0f}) | {r['road_chf_eup']:.1f} | **{r['max_MH_chf_eup']:.1f}** | {r['LT_chain_h']:.2f} / {r['LT_road_h']:.2f} "
            f"| {100 * r['bike_share_eup']:.0f} % | {r['km_per_eup']:.2f} | {r['co2_lm_kg_eup']:.2f} / {r['co2_road_kg_eup']:.1f} | {veh(r['vehicles'])} "
            f"| {r['hub_workers']:g} / {r['drivers_riders']} |")


HEAD = ("| Case | EUP/d (per hub) | Hub | Last mile | Chain excl. MH (range of 4 solver runs) | Road | Max MH | LT chain/road h | Bike share | km/EUP "
        "| CO2 kg/EUP chain-LM/road | bike/van/truck | hub staff / drivers |\n|" + "---|" * 13)

L.append("## Base, three geometry modes\n" + HEAD)
for mode in ("s2", "osrmf", "osrmm"):
    for k in ("P3", "SINGLE_GIESSHUEBEL", "SINGLE_ALTSTETTEN", "SINGLE_LEUTSCHENBACH"):
        L.append(row(f"{mode} {k}", R.get(f"base|{mode}|{k}")))
L.append("\n## Volumes (OSRM matrix)\n" + HEAD)
for v in ("20", "45", "62.5", "100", "150", "200", "250", "300", "1000"):
    for k in ("P3", "SINGLE_GIESSHUEBEL", "SINGLE_ALTSTETTEN"):
        key = f"base|osrmm|{k}" if v == "62.5" else f"volume|{v}|osrmm|{k}"
        if key in R:
            L.append(row(f"{v} {k}", R[key]))
L.append("\n## Sensitivities (OSRM matrix)\n" + HEAD)
for r in R.values():
    if r["case"].startswith("sens|"):
        L.append(row(r["case"][5:], r))
L.append("\n## Demand skew (OSRM matrix)\n" + HEAD)
for r in R.values():
    if r["case"].startswith("skew|"):
        L.append(row(r["case"][5:], r))
txt = "\n".join(L)
(H / "results" / "tables.md").write_text(txt)
print(txt)
