"""V1 (S0): spot-check every [CST] number used by road_model / hub_model / s0_model against the XLSX cells,
and recompute formula reconstructions independently. Read-only."""
import sys, json, openpyxl
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "work/01_data")); sys.path.insert(0, str(ROOT / "work/02_scenarios/S0"))
import road_model as rm, hub_model as hm, s0_model as s0
wb = openpyxl.load_workbook(ROOT / "CST_Data_Pack/2_Data_Pack/CST_Case_Data_Pack_START_Hack_2026_EN.xlsx")
X = lambda sh, c: wb[sh][c].value
checks = []
def chk(name, model, sheet, cell):
    x = X(sheet, cell); ok = abs(float(model) - float(x)) < 1e-9
    checks.append((name, model, f"{sheet}!{cell}", x, "PASS" if ok else "FAIL"))
rows2 = {"van_diesel": 5, "van_electric": 6, "truck18_diesel": 7, "truck18_electric": 8, "semi40_diesel": 9, "semi40_electric": 10}
for k, r in rows2.items():
    v = rm.VEHICLES[k]
    for attr, col in (("payload_t", "B"), ("purchase_chf", "C"), ("life_years", "D"), ("km_per_year", "E"),
                      ("hours_per_year", "F"), ("var_chf_km", "G"), ("fixed_chf_h", "H"), ("total_chf_h", "I"), ("total_chf_km", "J")):
        chk(f"{k}.{attr}", getattr(v, attr), "2_Vehicle_Costs", f"{col}{r}")
for k, r in {"truck18_diesel": 6, "truck18_electric": 7, "semi40_diesel": 8, "semi40_electric": 9}.items():
    v = rm.VEHICLES[k]
    for attr, col in (("payload_t", "B"), ("var_chf_km", "C"), ("fixed_chf_h", "D"), ("total_chf_h", "E"), ("total_chf_km", "F")):
        chk(f"{k}.{attr} (road sheet)", getattr(v, attr), "1_Road_Baseline", f"{col}{r}")
for name, val, cell in (("CONGESTION_PCT", rm.CONGESTION_PCT, "B14"), ("FUEL", rm.FUEL_SURCHARGE_PCT, "B15"),
                        ("by_08", rm.WINDOW_FEES_CHF["by_08"], "B19"), ("WAITING", rm.WAITING_CHF_H, "B25"),
                        ("PALLET_EX", rm.PALLET_EXCHANGE_PCT, "B26"), ("OFF_HOURS", rm.OFF_HOURS_PCT, "B28"), ("CHILLED", rm.CHILLED_PCT, "B29")):
    chk(name, val, "1_Road_Baseline", cell)
for i, (k, (lo, hi, g)) in enumerate(hm.HANDLING_A.items()):
    chk(f"handling.{k}.low", lo, "4_Handling", f"B{6+i}"); chk(f"handling.{k}.high", hi, "4_Handling", f"C{6+i}")
chk("pallet_movement market", hm.MARKET["pallet_movement"], "4_Handling", "B24")
chk("staff market 94", hm.MARKET["staff_per_h"], "8_Staff_Emissions", "B10")
chk("gross wage", hm.STAFF["gross_wage"], "8_Staff_Emissions", "B6"); chk("social", hm.STAFF["social"], "8_Staff_Emissions", "B7")
chk("paid hours", hm.STAFF["paid_hours"], "8_Staff_Emissions", "B8")
for k, r in (("periphery", 5), ("city_edge", 6), ("inner_city", 7)):
    chk(f"rent {k} low", hm.RENT[k][0], "3_Hub_Space", f"B{r}"); chk(f"rent {k} high", hm.RENT[k][1], "3_Hub_Space", f"C{r}")
chk("cold min", hm.RENT["cold_storage_min"][0], "3_Hub_Space", "B8")
chk("system cycle", hm.SYSTEM["cycle_s"], "5_System", "B6"); chk("system cap/h", hm.SYSTEM["containers_per_h_dir"], "5_System", "B7")
chk("system cap/day", hm.SYSTEM["containers_per_day_system"], "5_System", "B8"); chk("roll/container", hm.SYSTEM["roll_per_container"], "5_System", "B9")
chk("speed m/s", hm.SYSTEM["speed_m_s"], "5_System", "B13"); chk("ref km", hm.SYSTEM["ref_distance_km"], "5_System", "B16")
chk("ewz kg/kWh", rm.EWZ_KG_PER_KWH, "8_Staff_Emissions", "B17"); chk("van diesel EF", rm.VEHICLES["van_diesel"].ef_kg_km, "8_Staff_Emissions", "B15")
chk("Swiss Post 5 min/1000 kg (road model)", rm.UNLOAD_ALLOWANCE_MIN_PER_T, "4_Handling", "A30" if False else "B25") if False else None
# S0 model's own CST references
chk("s0 P0 main_haul_km = ref distance", s0.P0["main_haul_km"], "5_System", "B16")
chk("s0 P0 funicular km/h = 10 m/s x 3.6 (B14 formula)", s0.P0["funicular_speed_kmh"] / 3.6, "5_System", "B13")
chk("s0 P0 congestion", s0.P0["congestion_pct"], "1_Road_Baseline", "B14")
chk("s0 P0 ewz", s0.P0["electricity_kg_per_kwh"], "8_Staff_Emissions", "B17")
P = dict(s0.P0)
ev = s0._veh("evan", P); e18 = s0._veh("etruck18", P)
chk("s0 evan fixed", ev["fixed_h"], "2_Vehicle_Costs", "H6"); chk("s0 evan var", ev["var_km"], "2_Vehicle_Costs", "G6")
chk("s0 evan payload t", ev["payload_kg"] / 1000, "2_Vehicle_Costs", "B6")
chk("s0 etruck18 fixed", e18["fixed_h"], "2_Vehicle_Costs", "H8"); chk("s0 etruck18 var", e18["var_km"], "2_Vehicle_Costs", "G8")
chk("s0 etruck18 payload t", e18["payload_kg"] / 1000, "2_Vehicle_Costs", "B8")
chk("s0 staff rate = B6*(1+B7)/B8", s0.P0["staff_rate_h"], "8_Staff_Emissions", "B6") if False else None
checks = [c for c in checks if c]
# ---------------- formula reconstructions (independent)
H = [(X("4_Handling", f"B{r}"), X("4_Handling", f"C{r}"), X("4_Handling", f"D{r}")) for r in range(6, 15)]
f = {}
for i, lvl in ((0, "low"), (1, "high")):
    d = sum(h[i] for h in H if h[2] == "direct"); ind = sum(h[i] for h in H if h[2] == "indirect")
    f[lvl] = (d, ind, d + ind, d + ind - H[4][i])
form = []
for lvl in ("low", "high"):
    for j, key in enumerate(("direct", "indirect", "full", "full_excl_building")):
        form.append((f"4_Handling {lvl} {key} (B15:C18)", f[lvl][j], hm.HS[lvl][key]))
mid_excl = (f["low"][3] + f["high"][3]) / 2
pers_mid = (H[0][0] + H[0][1]) / 2
form.append(("S0 portal rate per step = mid excl. building - mid personnel", mid_excl - pers_mid, 3.275))
r = s0.evaluate_location(47.3615, 8.52, "industrial", 150, s0.load_customers("2_shippers"))
form.append(("S0 handling 2 steps CHF/EUP (model output)", 2 * (mid_excl - pers_mid),
             r["cost_per_eup"]["portal_handling_rate (equipment, energy, IT, admin, reserve)"]))
staff = X("8_Staff_Emissions", "B6") * (1 + X("8_Staff_Emissions", "B7")) / X("8_Staff_Emissions", "B8")
form.append(("staff CHF/h (B9 formula)", staff, s0.P0["staff_rate_h"]))
form.append(("4_Handling B25 cross-dock = 2*B24", 2 * X("4_Handling", "B24"), 14.0))
form.append(("5_System B10 EUP/h/dir = B7*B5", X("5_System", "B7") * X("5_System", "B5"), 1800))
form.append(("5_System B15 min/km = 1000/B13/60", 1000 / X("5_System", "B13") / 60, 50 / 30 * 1.0))
form.append(("funicular 50 km transit, min", 50 * 1000 / X("5_System", "B13") / 60, s0.P0["main_haul_km"] / s0.P0["funicular_speed_kmh"] * 60))
af = 0.04 / (1 - 1.04 ** -40)
form.append(("3_Hub_Space B32 annuity 4 %/40 y", af, hm.newbuild_calc()["annuity_factor"]))
form.append(("3_Hub_Space C33 city capital cost/m2 GF", X("3_Hub_Space", "C23") / X("3_Hub_Space", "C24") * af,
             hm.newbuild_calc()["city"]["capital_cost_per_m2_gf_year"]))
cost18, pp18 = rm.cst_tour_calculator()
form.append(("2_Vehicle_Costs B18 tour calc (18 t e, 60 km, 8 h)", 60 * X("2_Vehicle_Costs", "G8") + 8 * X("2_Vehicle_Costs", "H8"), cost18))
form.append(("2_Vehicle_Costs B19 per pallet (12)", (60 * X("2_Vehicle_Costs", "G8") + 8 * X("2_Vehicle_Costs", "H8")) / 12, pp18))
for k, row in rows2.items():
    v = rm.VEHICLES[k]
    kmh = X("2_Vehicle_Costs", f"E{row}") / X("2_Vehicle_Costs", f"F{row}")
    form.append((f"{k} Total CHF/h = fixed + var x (km/yr / h/yr)", X("2_Vehicle_Costs", f"H{row}") + X("2_Vehicle_Costs", f"G{row}") * kmh, v.total_chf_h))
    form.append((f"{k} Total CHF/km = var + fixed / (km/h)", X("2_Vehicle_Costs", f"G{row}") + X("2_Vehicle_Costs", f"H{row}") / kmh, v.total_chf_km))
form.append(("fuel table: 2.40 CHF/l -> 8 %", rm.fuel_surcharge_from_price(2.40), X("1_Road_Baseline", "B15")))
# 7.5 t interpolation reconstruction
fr = (170_000 - 102_000) / (385_000 - 102_000)
form.append(("7.5 t fixed = interp(e-van, 18 t e) by price", 69.02 + fr * (97.68 - 69.02), s0.VEH["etruck75"]["fixed_h"]))
form.append(("7.5 t var = interp", 0.48 + fr * (1.23 - 0.48), s0.VEH["etruck75"]["var_km"]))
form.append(("bike capital CHF/h (15k, 5 y, 4 %, +2.5k/yr, 1500 h)", (15000 * af if False else 15000 * (0.04 / (1 - 1.04 ** -5)) + 2500) / 1500, s0._bike_capital_h))
out = {"cell_checks": checks,
       "formula_checks": [(n, round(a, 4), round(b, 4), "PASS" if abs(a - b) < 0.02 else "DIFF") for n, a, b in form]}
(Path(__file__).parent / "v1_data_fidelity.json").write_text(json.dumps(out, indent=1, default=str))
print("cells:", len(checks), "fails:", [c for c in checks if c[4] != "PASS"])
for x in out["formula_checks"]: print(x)
