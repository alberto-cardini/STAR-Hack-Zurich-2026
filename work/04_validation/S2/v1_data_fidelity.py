"""V1: spot-check every [CST] number used by road_model / hub_model / s2_model against the XLSX cells,
and recompute formula cells independently. Read-only."""
import sys, json, openpyxl
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "work/01_data")); sys.path.insert(0, str(ROOT / "work/02_scenarios/S2"))
import road_model as rm, hub_model as hm, s2_model as s2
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
    for attr, col in (("payload_t", "B"), ("var_chf_km", "C"), ("fixed_chf_h", "D")):
        chk(f"{k}.{attr} (road sheet)", getattr(v, attr), "1_Road_Baseline", f"{col}{r}")
for name, val, cell in (("CONGESTION_PCT", rm.CONGESTION_PCT, "B14"), ("FUEL", rm.FUEL_SURCHARGE_PCT, "B15"),
                        ("ADVANCE", rm.ADVANCE_NOTICE_CHF, "B16"), ("APPT", rm.APPOINTMENT_CHF, "B17"), ("SLOT", rm.SLOT_BOOKING_CHF, "B18"),
                        ("by_08", rm.WINDOW_FEES_CHF["by_08"], "B19"), ("by_10", rm.WINDOW_FEES_CHF["by_10"], "B20"),
                        ("by_12", rm.WINDOW_FEES_CHF["by_12"], "B21"), ("WAITING", rm.WAITING_CHF_H, "B25"),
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
for k, c in (("rural", "B"), ("city", "C")):
    chk(f"newbuild {k} inv", hm.NEWBUILD[k]["investment"], "3_Hub_Space", f"{c}23"); chk(f"newbuild {k} gf", hm.NEWBUILD[k]["gf_m2"], "3_Hub_Space", f"{c}24")
chk("system cycle", hm.SYSTEM["cycle_s"], "5_System", "B6"); chk("system cap/h", hm.SYSTEM["containers_per_h_dir"], "5_System", "B7")
chk("system cap/day", hm.SYSTEM["containers_per_day_system"], "5_System", "B8"); chk("speed", hm.SYSTEM["speed_m_s"], "5_System", "B13")
chk("ref km", hm.SYSTEM["ref_distance_km"], "5_System", "B16"); chk("ewz", rm.EWZ_KG_PER_KWH, "8_Staff_Emissions", "B17")
chk("van diesel EF", rm.VEHICLES["van_diesel"].ef_kg_km, "8_Staff_Emissions", "B15")
chk("s2 VEH van fixed", s2.VEH["van"]["fixed_chf_h"], "2_Vehicle_Costs", "H6"); chk("s2 VEH van var", s2.VEH["van"]["var_chf_km"], "2_Vehicle_Costs", "G6")
chk("s2 VEH truck fixed", s2.VEH["truck"]["fixed_chf_h"], "2_Vehicle_Costs", "H8"); chk("s2 VEH truck var", s2.VEH["truck"]["var_chf_km"], "2_Vehicle_Costs", "G8")
chk("s2 congestion", s2.DEFAULTS["congestion_pct"], "1_Road_Baseline", "B14"); chk("s2 chilled", s2.DEFAULTS["chilled_vehicle_pct"], "1_Road_Baseline", "B29")
chk("s2 funicular base km", s2.DEFAULTS["funicular_base_km"], "5_System", "B16")
# formula reconstructions, independent
H = [(wb["4_Handling"][f"B{r}"].value, wb["4_Handling"][f"C{r}"].value, wb["4_Handling"][f"D{r}"].value) for r in range(6, 15)]
f = {}
for i, lvl in ((0, "low"), (1, "high")):
    d = sum(h[i] for h in H if h[2] == "direct"); ind = sum(h[i] for h in H if h[2] == "indirect")
    f[lvl] = (d, ind, d + ind, d + ind - H[4][i])
form = []
for lvl in ("low", "high"):
    for j, key in enumerate(("direct", "indirect", "full", "full_excl_building")):
        form.append((f"4_Handling {lvl} {key}", f[lvl][j], hm.HS[lvl][key]))
mid_excl = (f["low"][3] + f["high"][3]) / 2
form.append(("mid full excl building", mid_excl, hm.HS["mid"]["full_excl_building"]))
form.append(("per movement excl building & personnel (mid)", mid_excl - 2.0, hm.HS["mid"]["full_excl_building"] - hm.component("personnel", "mid")))
form.append(("staff CHF/h B9", 58300 * 1.19 / 1900, hm.STAFF_COST_H))
af = 0.04 / (1 - 1.04 ** -40)
form.append(("annuity 4 %/40 y B32", af, hm.newbuild_calc()["annuity_factor"]))
form.append(("city capital cost/m2 GF C33", 80280000 / 25940 * af, hm.newbuild_calc()["city"]["capital_cost_per_m2_gf_year"]))
form.append(("funicular min/km B15", 1000 / 10 / 60, hm.funicular_transit(1.0)["transit_min"]))
form.append(("50 km transit min", 50 * 1000 / 10 / 60, hm.funicular_transit(50)["transit_min"]))
form.append(("bike own CHF/h (15k,5y,4%,2k,1500h)", (15000 * (0.04 / (1 - 1.04 ** -5)) + 2000) / 1500, s2.VEH["bike"]["own_chf_h"]))
form.append(("bike CHF/h", 58300 * 1.19 / 1900 + (15000 * (0.04 / (1 - 1.04 ** -5)) + 2000) / 1500, s2.VEH["bike"]["fixed_chf_h"]))
# ASTAG total consistency: total_h = fixed + var * (km/h)
for k, v in rm.VEHICLES.items():
    form.append((f"{k} total CHF/h = fixed + var*km/h", v.fixed_chf_h + v.var_chf_km * v.km_per_year / v.hours_per_year, v.total_chf_h))
out = {"cell_checks": checks, "formula_checks": [(n, round(a, 4), round(b, 4), "PASS" if abs(a - b) < 0.02 else "DIFF") for n, a, b in form]}
(Path(__file__).parent / "v1_data_fidelity.json").write_text(json.dumps(out, indent=1, default=str))
print("cells:", len(checks), "fails:", [c for c in checks if c[4] != "PASS"])
for r in out["formula_checks"]: print(r)
