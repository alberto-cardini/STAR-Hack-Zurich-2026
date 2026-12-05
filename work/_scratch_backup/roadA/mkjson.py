import json, sys, openpyxl
sys.path.insert(0, "/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/work/01_data")
import road_model as m
X = "/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/CST_Data_Pack/2_Data_Pack/CST_Case_Data_Pack_START_Hack_2026_EN.xlsx"
wb = openpyxl.load_workbook(X)
r1, r2, r8 = wb["1_Road_Baseline"], wb["2_Vehicle_Costs"], wb["8_Staff_Emissions"]
keys = {5:"van_diesel",6:"van_electric",7:"truck18_diesel",8:"truck18_electric",9:"semi40_diesel",10:"semi40_electric"}
checks = {c["vehicle"]: c for c in m.check_cst_totals()}
veh = {}
for row, k in keys.items():
    lab = r2[f"A{row}"].value
    v = m.VEHICLES[k]
    c = checks[lab]
    veh[k] = {
      "label": lab, "source": "[CST] 2_Vehicle_Costs row %d" % row + (" (= 1_Road_Baseline)" if row >= 7 else ""),
      "payload_t": r2[f"B{row}"].value, "purchase_price_chf": r2[f"C{row}"].value,
      "useful_life_years": r2[f"D{row}"].value, "km_per_year": r2[f"E{row}"].value,
      "operating_hours_per_year": r2[f"F{row}"].value,
      "variable_chf_per_km": r2[f"G{row}"].value, "fixed_chf_per_h_incl_driver": r2[f"H{row}"].value,
      "total_chf_per_h": r2[f"I{row}"].value, "total_chf_per_km": r2[f"J{row}"].value,
      "CALC_implied_avg_speed_kmh": round(c["speed_km_per_year_over_h"], 2),
      "CALC_implied_speed_from_total_chf_h": round(c["speed_from_total_h"], 2),
      "CALC_implied_speed_from_total_chf_km": round(c["speed_from_total_km"], 2),
      "CALC_annual_cost_chf": round(c["annual_cost_chf"]),
      "CALC_straight_line_depreciation_chf_per_h": round(c["depreciation_chf_h"], 2),
      "ASSUMPTION_floor_positions_eup": v.floor_eup,
      "ASSUMPTION_capacity_eup_at_300kg": m.capacity_eup(v, 300),
      "subject_to_hgv_night_sunday_ban": v.over_3_5t,
      "co2e_kg_per_vkm": v.ef_kg_km, "co2e_energy_chain_kg_per_vkm": v.ef_energy_kg_km,
      "co2e_source": ("[CST] 8_Staff_Emissions B15 (identical to mobitool v3.1 3.5t ICEV-d urban: 1086.9 g/tkm x 0.35 t)" if k=="van_diesel"
                      else "[MOBITOOL v3.1] urban delivery <150 km, g/tkm x mobitool average load -> per vkm"),
    }
veh["van_electric"]["co2e_source"] += "; mobitool 3.5t box-body BEV used as proxy for e-van (27 kWh/100 km)"
veh["semi40_diesel"]["note"] = veh["semi40_electric"]["note"] = "not suitable for Zurich inner-city B2B drops; kept for completeness"
out = {
 "_meta": {
   "source_file": "CST_Data_Pack/2_Data_Pack/CST_Case_Data_Pack_START_Hack_2026_EN.xlsx (DE version checked: identical numbers and formulas; only translated text and SUMIFS criteria 'direkt'/'indirekt' in 4_Handling)",
   "tags": "[CST]=data pack, [CALC]=derived, [ASSUMPTION]=own, [MOBITOOL]=mobitool-Faktoren v3.1 (PSI/EnergieSchweiz, 2025-04-08, public download)",
   "currency": "CHF excl. VAT", "unit": "per Euro-pallet (EUP 1200x800)",
   "cost_basis": "Vehicle rates = full cost own fleet (ASTAG Selbstkosten, no margin). Surcharges/service fees = market prices (Swiss Post Cargo 07/2026, Citytrans 04/2025). Road benchmark default = cost rates + surcharges as instructed in 1_Road_Baseline!A2; margin_pct parameter converts to a carrier price.",
   "model": "work/01_data/road_model.py"},
 "README_sheet": {
   "version": "November 2026", "colour_code": "Blue text = source data, black = formula",
   "sources": {"road_surcharges": "congestion = avg carrier surcharges 2025; fuel = ASTAG fuel table 2026; service = Swiss Post Cargo 07/2026",
               "vehicle_rates": "CST calc on ASTAG cost model (Selbstkostenrechnung), validated 12/2024",
               "offhours_chilled": "Citytrans GmbH price list 04/2025",
               "ecargo_bike_and_pallet_capacity": "NOT provided -> own assumption",
               "emissions": "mobitool (PSI), ewz"}},
 "vehicles": veh,
 "vehicle_rate_basis": {"operating_hours_per_year": 2000, "days_per_year": 260, "source": "[CST] 1_Road_Baseline A10",
     "fixed_rate_includes": "driver wage, relief driver, social contributions, expenses -> never add driver wage [CST A11]",
     "tour_cost_formula": "km x variable + h x fixed [CST 1_Road_Baseline A2, 2_Vehicle_Costs A2]",
     "consistency_check": "[CALC] total_chf_h = fixed + variable x v and total_chf_km = variable + fixed / v hold with v = km_per_year / hours_per_year (van 20, 18 t 26, 40 t 39 km/h) within rounding (<0.1%)"},
 "e_truck_energy": {"value_in_rates_kwh_per_100km": {"truck18_electric":150,"semi40_electric":250},
     "electricity_chf_per_kwh": 0.50, "field_data_kwh_per_100km": {"truck18_electric":100,"semi40_electric":120},
     "source": "[CST] 1_Road_Baseline A3 / 2_Vehicle_Costs A12",
     "CALC_energy_share_of_variable_chf_km": {"truck18_electric": 0.75, "semi40_electric": 1.25},
     "CALC_variable_rate_at_field_values_chf_km": {"truck18_electric": 0.98, "semi40_electric": 1.06}},
 "surcharges": {
   "congestion": {"value": 0.0728, "unit": "share of freight", "applies_to": "road transport price, all vehicles", "source":"[CST] B14", "note":"key lever, test higher"},
   "fuel_diesel": {"value": 0.08, "unit": "share of freight", "applies_to": "diesel only", "source":"[CST] B15",
                   "formula": "[CALC] pct = floor((price - 1.64 + 0.045)/0.09) %; 0% at 1.64 CHF/l, 8% band 2.315-2.405, Oct 2026 avg 2.40 CHF/l"},
   "advance_notice_by_driver": {"value": 5, "unit": "CHF per order", "source":"[CST] B16 Swiss Post Cargo"},
   "appointment_by_customer_service": {"value": 5, "unit": "CHF per order", "source":"[CST] B17"},
   "slot_booking": {"value": 20, "unit": "CHF per order", "source":"[CST] B18"},
   "delivery_by_08": {"value": 80, "unit": "CHF per shipment", "source":"[CST] B19"},
   "delivery_by_10": {"value": 50, "unit": "CHF per shipment", "source":"[CST] B20"},
   "delivery_by_12": {"value": 30, "unit": "CHF per shipment", "source":"[CST] B21"},
   "fixed_time_pm30min": {"value": 80, "unit": "CHF per shipment", "source":"[CST] B22"},
   "time_window_2h": {"value": 50, "unit": "CHF per shipment", "source":"[CST] B23"},
   "floor_delivery": {"value": 20, "unit": "CHF per 100 kg, min CHF 30", "source":"[CST] B24"},
   "waiting_time": {"value": 130, "unit": "CHF per hour", "free_allowance": "5 min per 1,000 kg loading/unloading", "source":"[CST] B25"},
   "pallet_exchange": {"value": 0.04, "unit": "share of freight", "note": "8% for new pallets", "source":"[CST] B26"},
   "dangerous_goods": {"value": 0.10, "unit": "share of freight, min CHF 21 max CHF 55", "source":"[CST] B27"},
   "off_hours_night_weekend": {"value": 0.50, "unit": "share of hourly rate", "applies_to":"vehicle and staff hours", "note":"relevant for deliveries before 07:00", "source":"[CST] B28 Citytrans"},
   "chilled_vehicle": {"value": 0.20, "unit": "share of vehicle tariff", "source":"[CST] B29 Citytrans",
                       "pitfall": "A30 says chilled transport 'not covered' -> 20% is a market surcharge, not an ASTAG cost; label it"},
   "not_covered": "tail lift (usually standard), chilled transport cost basis, inner-city zones -> own assumption [CST A30]"},
 "rules": {"hgv_night_ban_over_3_5t": "22:00-05:00", "sunday_ban_over_3_5t": True,
           "night_work": "23:00-06:00 regular night work -> 10% time supplement as rest time",
           "source": "[CST] 1_Road_Baseline A31",
           "lead_times": "compute yourselves: travel + loading + unloading + waiting [CST A32]"},
 "tour_cost_calculator_2_Vehicle_Costs": {
   "inputs": {"vehicle": "Truck 18 t, electric", "tour_km": 60, "tour_h": 8, "pallets": 12},
   "B18_formula": "=B15*INDEX($G$5:$G$10,MATCH(B14,$A$5:$A$10,0))+B16*INDEX($H$5:$H$10,MATCH(B14,$A$5:$A$10,0))",
   "B19_formula": "=IF(B17>0,B18/B17,0)",
   "CALC_B18_tour_cost_chf": 855.24, "CALC_B19_cost_per_pallet_chf": 71.27,
   "note": "no surcharges in the calculator; 60 km/8 h implies 7.5 km/h -> a full-day city tour, not a 50 km line-haul"},
 "staff_8A_reference": {"gross_wage_chf_y": 58300, "social": 0.19, "paid_h_y": 1900,
     "B9_formula": "=B6*(1+B7)/B8", "CALC_staff_cost_chf_h": round(58300*1.19/1900, 2),
     "market_rate_chf_h": 94, "note": "part A belongs to the hub thread; listed only for e-cargo-bike rider cost"},
 "emission_factors_8B": {
   "van_lt3_5t_petrol_diesel": {"value": 0.38, "unit": "kg CO2e/vkm", "source": "[CST] B15 mobitool v3.0"},
   "truck_3_5_7_5t_diesel": {"value": 1.191, "unit": "kg CO2e/vkm", "source": "[CST] B16 mobitool v3.0",
       "pitfall": "mobitool v3.1 7.5t ICEV-d urban gives 0.572 kg/vkm (893 g/tkm x 0.64 t); CST value ~2x higher -> use with care"},
   "electricity_ewz_2022": {"value": 0.017, "unit": "kg CO2e/kWh", "source": "[CST] B17"},
   "mobitool_docx": "contains only a pointer to https://www.energieschweiz.ch/umweltrechner-verkehr/ (no numbers); factors below pulled from mobitool-Faktoren-v3.1-20250408.xlsx",
   "MOBITOOL_v3_1_urban_delivery_kg_per_vkm": {
       "van_3_5t_diesel": 0.380, "van_3_5t_bev": 0.181, "truck_7_5t_diesel": 0.572, "truck_7_5t_bev": 0.334,
       "truck_18t_diesel": 0.989, "truck_18t_bev": 0.345, "truck_26t_diesel": 1.333,
       "semi_40t_diesel": 1.685, "semi_40t_bev": 0.783, "e_cargo_bike": 0.0128,
       "method": "g CO2e/tkm (sum: direct+energy chain+maintenance+vehicle+EoL+road) x mobitool average load (3.5t: 0.35 t, 7.5t: 0.64 t, 18t: 3.05 t, 26t: 7.66 t, 40t: 8.83 t); bike per vkm (1 pkm)",
       "energy_chain_kg_per_vkm": {"van_3_5t_bev": 0.044, "truck_18t_bev": 0.143, "semi_40t_bev": 0.241, "e_cargo_bike": 0.0014},
       "mobitool_consumption": {"van_3_5t_bev_kwh_100km": 27, "truck_18t_bev_kwh_100km": 92.6, "semi_40t_bev_kwh_100km": 155.9, "truck_18t_diesel_l_100km": 27.4, "e_cargo_bike_kwh_100km": 0.96},
       "CALC_with_ewz_electricity_kg_per_vkm": {"van_3_5t_bev": 0.142, "truck_18t_bev_at_150kWh": 0.227, "semi_40t_bev_at_250kWh": 0.585, "e_cargo_bike": 0.0116}}},
 "assumptions": {
   "eup_weight_kg": {"value": 300, "range": "150 (bakery, voluminous) - 400 (F&V) - 700+ (beverages)", "tag": "[ASSUMPTION] mixed gastro/food EUP"},
   "capacity_rule": "[CALC] min(floor positions, payload / EUP weight)",
   "floor_positions": {"van_3_5t": "4 (long-wheelbase box van, e.g. 4.3 m load floor) but payload 0.85 t [CST] binds -> 2 EUP at 300 kg, 3 at 250 kg",
                       "truck_18t": "16 (7.2-7.5 m swap body, 15-18 EUP in the market; 16 incl. tail-lift/loading slack); chilled box -1",
                       "semi_40t": "33 (13.6 m trailer)"},
   "distance_km_one_way": "50 [CST reference]", "inter_stop_km": 2.5, "linehaul_speed_kmh": 55, "urban_speed_kmh": "18 truck / 20 van",
   "hub_dock_min": 15, "stop_fixed_min": 10, "unload_min_per_1000kg": "5 [CST allowance B25 used as time]",
   "waiting_min_per_stop": 0, "off_hours_window": "22:00-07:00 (CST note: relevant before 07:00)",
   "driver_share_of_fixed_rate": 0.65, "day_tour_departure": "08:00",
   "billing": "vehicle hours billed for actual tour duration (vehicle re-used for other work the rest of the day)"}
}
json.dump(out, open("/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026/work/01_data/params_road.json","w"), indent=1, ensure_ascii=False)
print("ok")
