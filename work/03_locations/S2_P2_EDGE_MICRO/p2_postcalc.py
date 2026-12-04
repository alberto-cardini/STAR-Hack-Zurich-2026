"""Post-calculation for P2: tables from results/p2_rows.json, a2 overnight pre-positioning cost, a1 vs a2 capex budget
for the funicular extension Altstetten -> HB, crossover volumes. Writes results/p2_tables.md and results/p2_postcalc.json."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = {r["case"]: r for f in sorted((HERE / "results").glob("p2_rows*.json")) for r in json.loads(f.read_text())}
DAYS = 300            # [CST via hub_model operating_days] (S2 uses hm.A("operating_days"))
out, md = {}, []


def g(case):
    return R.get(case)


def row(r, name=None):
    c = r["cost_per_eup"]
    hub = c["hub_handling"] + c["hub_staff"] + c["hub_space"] + c["hub_infra_site_fixed"] + c["hub_chilled_handling"]
    v = r["vehicles"]
    return (f"| {name or r['case']} | {r['EUP/d']:.1f} | {hub:.1f} | {c['last_mile_vehicles']:.1f} | {c['shuttle']:.1f} | "
            f"**{r['chain_excl_MH']:.1f}** | {r['road']:.1f} | **{r['max_MH']:.1f}** | {r['LT_chain_h']:.2f} / {r['LT_road_h']:.2f} | "
            f"{r['bike_share_eup']*100:.0f} % | {r['km_day']:.0f} ({r['km/EUP']:.2f}) | {r['CO2_lm']:.2f} / {r['CO2_road']:.1f} | "
            f"{v.get('bike',0)}/{v.get('van',0)}/{v.get('truck',0)} | {r['staff']['hub_workers']:g} + {r['staff']['drivers_riders']} | "
            f"{(r['satellite'] or {}).get('eup','-')} |")


HDR = ("| Case | EUP/d | Hub | Last mile | Shuttle | Chain excl. MH | Road | Max MH | Lead time chain / road (h) | Bike share (EUP) | "
       "LM km/day (km/EUP) | CO2 kg/EUP chain LM / road | Veh bike/van/truck | Staff hub + drivers | Satellite EUP |\n"
       "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")

# 1. base
md.append("## Base 62.5 EUP/day: S2 straight-line x1.3 vs OSRM road distances (CHF/EUP) [CALC]\n" + HDR)
for k in ("base|S2_factor1.3|a1", "base|OSRM|a1", "base|S2_factor1.3|a2", "base|OSRM|a2",
          "base|S2_factor1.3|SINGLE_1", "base|OSRM|SINGLE_1", "base|S2_factor1.3|SINGLE_0", "base|OSRM|SINGLE_0"):
    if g(k):
        md.append(row(g(k)))
md.append("\nSolver noise (OSRM base, OR-Tools time limit 1 s / 2 s / 4 s per sub-problem), chain CHF/EUP:\n")
for v in ("a1", "a2", "SINGLE_1"):
    xs = [g(f"noise|TL1.0|{v}"), g(f"base|OSRM|{v}"), g(f"noise|TL4.0|{v}")]
    if all(xs):
        md.append(f"- {v}: " + " / ".join(f"{x['chain_excl_MH']:.1f}" for x in xs))
        out.setdefault("noise", {})[v] = [x["chain_excl_MH"] for x in xs]

# 2. volumes
md.append("\n## Volume sweep (OSRM; synthetic clones use measured detour 1.39 car / 1.35 bike) [CALC]\n" + HDR)
for vol in ("20", None, "100", "300", "1000"):
    for v in ("a1", "a2", "SINGLE_1", "SINGLE_0"):
        k = f"volume|{vol}|{v}" if vol else f"base|OSRM|{v}"
        if g(k):
            md.append(row(g(k), name=f"{vol or '62.5'} EUP/d {v}"))
vt = {}
for vol in ("20", "62.5", "100", "300", "1000"):
    vt[vol] = {}
    for v in ("a1", "a2", "SINGLE_1", "SINGLE_0"):
        k = f"volume|{vol}|{v}" if vol != "62.5" else f"base|OSRM|{v}"
        if g(k):
            vt[vol][v] = g(k)["chain_excl_MH"]
out["volume_chain"] = vt


def crossover(a, b):
    """linear interpolation of the volume where chain(a) == min(single refs) [CALC]"""
    xs = [20, 62.5, 100, 300, 1000]
    keys = ["20", "62.5", "100", "300", "1000"]
    gap = []
    for x, k in zip(xs, keys):
        if a in vt[k] and all(s in vt[k] for s in b):
            gap.append((x, vt[k][a] - min(vt[k][s] for s in b)))
    for (x0, g0), (x1, g1) in zip(gap, gap[1:]):
        if g0 > 0 >= g1:
            return round(x0 + (x1 - x0) * g0 / (g0 - g1)), gap
    return None, gap


for a in ("a1", "a2"):
    cx, gap = crossover(a, ("SINGLE_1", "SINGLE_0"))
    out[f"crossover_{a}_vs_best_single"] = {"eup_day": cx, "gap_chf_eup": gap}
    md.append(f"\nGap {a} minus best single hub (CHF/EUP) by volume: " + ", ".join(f"{x}: {y:+.1f}" for x, y in gap)
              + f" -> crossover ~{cx} EUP/day [CALC]")

# 3. sensitivities
md.append("\n## Site sensitivities, base 62.5 EUP/day, OSRM [CALC]\n" + HDR)
for k, r in R.items():
    if k.startswith(("sens|", "vsens|", "extra|")):
        md.append(row(r))

# 4. a1 vs a2 difference and funicular-extension budget
d_base = g("base|OSRM|a2")["chain_excl_MH"] - g("base|OSRM|a1")["chain_excl_MH"]
res = {"delta_a2_minus_a1_chf_eup": {}}
for vol in ("20", "62.5", "100", "300", "1000"):
    if "a1" in vt[vol] and "a2" in vt[vol]:
        dv = vt[vol]["a2"] - vt[vol]["a1"]
        V = float(vol)
        res["delta_a2_minus_a1_chf_eup"][vol] = {"delta": round(dv, 2), "annual_chf": round(dv * V * DAYS)}
# [ASSUMPTION] extension capex: 4.6 km small-diameter tunnel (1.15 x 3.99 km) + underground terminal at HB.
# Generic urban CST tunnel 30-60 MCHF/km (public CST figures for the whole network are in the tens of billions for
# ~500 km; we do NOT use any data-pack number here) + station 20-40 MCHF; annuity 3 %, 50 y.
ann = 0.03 / (1 - 1.03 ** -50)
tun_km = 1.15 * 3.99
lo = (30 * tun_km + 20) * 1e6 * ann
hi = (60 * tun_km + 40) * 1e6 * ann
res["extension_capex_annuity_chf_yr"] = [round(lo), round(hi)]
res["note"] = ("a1 saves 'delta' CHF/EUP on the hub/last-mile chain vs a2, but needs the tunnel extension Altstetten->HB "
               "(~4.6 km) and an inner-city underground terminal. Break-even daily volume through the system = annuity / (delta x 300).")
res["breakeven_eup_day_at_delta"] = {k: [round(lo / (v['delta'] * DAYS)), round(hi / (v['delta'] * DAYS))]
                                     for k, v in res["delta_a2_minus_a1_chf_eup"].items() if v["delta"] > 0}
out["a1_vs_a2"] = res

# 5. a2 overnight pre-positioning (cost NOT in the S2 model beyond the shuttle trip itself)
sat = g("base|OSRM|a2")["satellite"]
pre = sat["volume_by_wave"].get("pre07", 0.0)
items = {   # CHF/day [ASSUMPTION each]
    "second reefer swap body in rotation (rental ~CHF 1,000/month / 25 d)": 40.0,
    "shore power for reefer unit overnight (~15 kWh x 0.25 CHF)": 4.0,
    "overnight security / insurance of a loaded box in Kreis 4": 8.0,
    "earlier order cut-off & 2nd pick wave at consolidation hub (0.5 h staff @36.51) [CST rate]": 0.5 * 36.51,
    "shrink/quality loss chilled F&V +8 h (0.3 % of goods value ~CHF 600/EUP x chilled EUP)": 0.003 * 600 * pre * 0.44,
}
tot = sum(items.values())
out["a2_prepositioning"] = {"pre07_satellite_eup": pre, "items_chf_day": items, "total_chf_day": round(tot, 1),
                            "per_pre07_eup": round(tot / max(pre, 1e-9), 2), "per_total_eup": round(tot / 62.5, 2)}
# alternative: e-vans (3.5 t, no night ban) as pre-07 shuttle instead of pre-positioning [CALC with CST van rate]
van_h, van_km = 69.02, 0.48          # [CST] e-van 3.5 t (s2_model VEH['van'])
km_hub = 5.12                        # [OSRM]
n_trips = -(-pre // 2.5)
t_h = 2 * km_hub / 20 + 2 * 10 / 60  # [ASSUMPTION] 20 km/h, 10 min dock each end
cost_vans = n_trips * (t_h * van_h * 1.5 + 2 * km_hub * van_km) * 1.2 * 1.0728   # +50 % off-hours, +20 % chilled, congestion
out["a2_prepositioning"]["alternative_evan_night_shuttle"] = {"trips": n_trips, "chf_day": round(cost_vans, 1),
                                                              "per_pre07_eup": round(cost_vans / max(pre, 1e-9), 2)}

(HERE / "results" / "p2_postcalc.json").write_text(json.dumps(out, indent=1))
md.append("\n## a1 vs a2 and extension budget [CALC/ASSUMPTION]\n```\n" + json.dumps(out["a1_vs_a2"], indent=1) + "\n```")
md.append("\n## a2 pre-positioning [CALC/ASSUMPTION]\n```\n" + json.dumps(out["a2_prepositioning"], indent=1) + "\n```")
(HERE / "results" / "p2_tables.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
