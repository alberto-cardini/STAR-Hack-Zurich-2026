"""Detour factors, OSRM speeds and per-customer coverage for P1 vs single hubs. Writes results/osrm_stats.json
and results/customer_distances.csv. All distances [OSRM] (driving profile, public demo server, 2026-12-04)."""
import csv
import json
from pathlib import Path

import p1_common as pc

HERE = Path(__file__).resolve().parent
(HERE / "results").mkdir(exist_ok=True)
cust = json.loads((pc.S2 / "customers_base.json").read_text())["customers"]
C = pc.CUST_IDX
H = {"ALT": 0, "LEU": 1, "ALT_N": 2, "GIE": 3}
out = {"detour_factor": {"customer_customer": pc.detour_stats([(i, j) for i in C for j in C]),
                         "all_used_for_clones": pc.GLOBAL_F}}
for n, h in H.items():
    out["detour_factor"][f"{n}_hub_to_cust"] = pc.detour_stats([(h, j) for j in C])
    out["detour_factor"][f"{n}_cust_to_hub"] = pc.detour_stats([(j, h) for j in C])
# OSRM implied (free-flow) speeds
km = sum(pc.DKM[i][j] for i in C for j in C if i != j); mn = sum(pc.DUR[i][j] for i in C for j in C if i != j)
out["osrm_free_flow_speed_kmh_cust_cust"] = round(km / mn * 60, 1)
for n, h in H.items():
    k = sum(pc.DKM[h][j] for j in C); t = sum(pc.DUR[h][j] for j in C)
    out[f"osrm_free_flow_speed_kmh_{n}_to_cust"] = round(k / t * 60, 1)
out["note_speeds"] = ("OSRM speeds are free-flow; the model keeps its urban speeds (van 20, truck 18, bike 14 km/h, x1.15 pre-07) "
                      "[ASSUMPTION/CST road_model], i.e. OSRM is used for distances only.")
out["hub_hub_km"] = {"ALT->LEU": pc.DKM[0][1], "LEU->ALT": pc.DKM[1][0], "ALT_N->LEU": pc.DKM[2][1]}

rows = []
eup = {c["name"]: c["eup_per_day"] for c in cust}
for i in C:
    p = pc.PTS[i]; c = next(x for x in cust if x["name"] == p["id"])
    d = {n: round(pc.DKM[h][i], 2) for n, h in H.items()}
    rows.append({"customer": p["id"], "kreis": c.get("kreis"), "eup": c["eup_per_day"], "window": c["window"],
                 **{f"km_from_{n}": v for n, v in d.items()},
                 "km_P1": min(d["ALT"], d["LEU"]), "hub_P1": "ALT" if d["ALT"] <= d["LEU"] else "LEU",
                 "km_P1_reloc": min(d["ALT_N"], d["LEU"])})
with open(HERE / "results" / "customer_distances.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def cov(key, lim):
    """share of drops / EUP within `lim` km car road distance (bike radius 5 km on bike km = car km x 1.2/1.3)."""
    n = [r for r in rows if r[key] * 1.2 / 1.3 <= lim]
    return {"drops": round(len(n) / len(rows), 3), "eup": round(sum(r["eup"] for r in n) / sum(r["eup"] for r in rows), 3)}


V = sum(r["eup"] for r in rows)
out["coverage"] = {}
for key in ("km_P1", "km_P1_reloc", "km_from_ALT", "km_from_GIE"):
    out["coverage"][key] = {"eup_weighted_mean_km": round(sum(r[key] * r["eup"] for r in rows) / V, 2),
                            "bike_reachable_5km": cov(key, 5.0), "within_3km": cov(key, 3.0 * 1.3 / 1.2)}
# north (Oerlikon/Schwamendingen/Seebach = Kreis 11/12) radius halving test
north = [r for r in rows if r["kreis"] in (11, 12)]
out["north_K11_12"] = {"drops": len(north), "eup": sum(r["eup"] for r in north),
                       "mean_km_from_ALT": round(sum(r["km_from_ALT"] for r in north) / len(north), 2),
                       "mean_km_from_LEU": round(sum(r["km_from_LEU"] for r in north) / len(north), 2),
                       "mean_km_from_GIE": round(sum(r["km_from_GIE"] for r in north) / len(north), 2)}
east = [r for r in rows if r["kreis"] in (7, 8)]
out["east_K7_8"] = {"drops": len(east), "eup": sum(r["eup"] for r in east),
                    "mean_km_P1": round(sum(r["km_P1"] for r in east) / len(east), 2),
                    "mean_km_from_GIE": round(sum(r["km_from_GIE"] for r in east) / len(east), 2),
                    "per_customer": [(r["customer"], r["hub_P1"], r["km_P1"], r["km_from_GIE"]) for r in east]}
by_hub = {}
for r in rows:
    b = by_hub.setdefault(r["hub_P1"], {"drops": 0, "eup": 0.0, "kreise": {}})
    b["drops"] += 1; b["eup"] += r["eup"]; b["kreise"][r["kreis"]] = b["kreise"].get(r["kreis"], 0) + 1
out["P1_assignment_by_osrm_km"] = by_hub
(HERE / "results" / "osrm_stats.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
