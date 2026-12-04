# Road baseline: direct truck from the consolidation hub (thread A)

Files: `params_road.json` (every cell, tagged), `road_model.py` (model; `python road_model.py` regenerates
`baseline_table_road.csv` and `sensitivity_road.csv`).
Tags: **[CST]** data pack · **[CALC]** derived · **[ASSUMPTION]** own · **[MOBITOOL]** mobitool-Faktoren v3.1 (public).

## 1. What the cells mean

**README sheet.** No figures. It sets the rules: everything is per EUP, costs are in CHF excl. VAT, and blue text is source data while black text is a formula. Vehicle rates come from the ASTAG cost model (validated 12/2024). Surcharges come from carrier averages, the ASTAG fuel table and the Swiss Post Cargo 07/2026 price list. Off-hours and chilled surcharges come from Citytrans 04/2025. E-cargo-bike costs and **vehicle pallet capacities are not provided**.

**1_Road_Baseline.**
- Rows 6–9 give the truck rates for 18 t and 40 t, diesel and electric. Columns are payload, variable CHF/km, fixed CHF/h, total CHF/h and total CHF/km. They are identical to rows 7–10 of 2_Vehicle_Costs.
- Rates assume 2,000 h/yr and 260 days/yr (A10). The fixed rate already includes the driver (A11).
- Rows 14–29 are surcharges (see `params_road.json → surcharges`):
  - congestion 7.28 % of freight
  - fuel 8 % of freight (diesel only)
  - per-order fees: advance notice 5, appointment 5, slot booking 20
  - per-shipment time-window fees: by 08:00 80, by 10:00 50, by 12:00 30, fixed time ±30 min 80, 2-hour window 50
  - floor delivery 20/100 kg (min. 30)
  - waiting 130/h beyond **5 min per 1,000 kg**
  - pallet exchange 4 %, dangerous goods 10 % (21–55)
  - off-hours **+50 % of the hourly rate** (before 07:00, night, weekend)
  - chilled vehicle **+20 % of the vehicle tariff**
- Rules (A31): HGV over 3.5 t night ban 22:00–05:00 and Sunday ban; night work 23:00–06:00 earns +10 % time.

**2_Vehicle_Costs.** Rows 5–10 cover vans (3.5 t, payload **0.85 t**), 18 t trucks and 40 t semi-trailers, each diesel and electric. Columns are purchase price, useful life, km/yr, h/yr and the same four rates as above. Row 11 (e-cargo bike) is left as "your assumption". The tour-cost calculator in B14:B19 is the only formula block on my sheets:
`B18 = km × INDEX(G, MATCH(vehicle)) + h × INDEX(H, MATCH(vehicle))`, `B19 = IF(pallets>0, B18/pallets, 0)`.
For the example (18 t electric, 60 km, 8 h, 12 EUP) this gives **CHF 855.24 per tour and CHF 71.27 per EUP** [CALC]. The calculator adds no surcharges.

**8_Staff_Emissions B.** Van <3.5 t petrol/diesel 0.38 kg/vkm; truck 3.5–7.5 t diesel 1.191 kg/vkm; ewz electricity 0.017 kg/kWh. All other vehicles point to mobitool v3.1. The mobitool DOCX contains no numbers, only the download link. I pulled the official `mobitool-Faktoren-v3.1-20250408.xlsx` (public) and converted g/tkm to kg per vehicle-km using mobitool's own average loads.

**DE vs EN workbook.** All numbers, formulas and the tour calculator are identical. The only differences are translated text and the SUMIFS criteria "direkt"/"indirekt" in 4_Handling, which matter only inside each language file. The DE version adds nothing new.

## 2. Check of the given totals (implied average speed)
Total CHF/h = fixed + variable × v and Total CHF/km = variable + fixed / v. Both hold to within rounding when v = km/yr ÷ h/yr:

| Vehicle | var CHF/km | fixed CHF/h | implied v (km/h) | annual cost CHF | depreciation CHF/h |
|---|---|---|---|---|---|
| Van 3.5 t diesel / el. | 0.49 / 0.48 | 67.51 / 69.02 | **20** | 154.6k / 157.2k | 8.2 / 10.2 |
| Truck 18 t diesel / el. | 1.36 / 1.23 | 90.92 / 97.68 | **26** | 252.6k / 259.3k | 10.8 / 19.3 |
| Semi 40 t diesel / el. | 1.80 / 1.71 | 93.01 / 101.62 | **39** | 326.4k / 336.6k | 11.8 / 22.8 |

The totals are therefore whole-year averages, valid only at the implied speeds. Our tours run 50 km line-haul plus slow city stops, so **always cost a tour as km × var + h × fixed and never use the "Total" columns.**

For the 18 t electric truck, energy accounts for CHF 0.75/km of the CHF 1.23/km variable rate (150 kWh/100 km × CHF 0.50). At field values of 100 kWh/100 km the variable rate drops to CHF 0.98/km, which saves only CHF 1.2 per EUP. Fuel surcharge rule [CALC]: % = floor((price − 1.64 + 0.045) / 0.09), which gives 8 % at CHF 2.40/l.

## 3. Model logic (`road_tour()` / `road_cost_per_pallet()`)
- **Tour shape:** hub → d km → n stops, 2.5 km apart → d km back. Tour km = 2d + (n−1) × 2.5.
- **Tour hours** add up five parts [ASSUMPTION unless noted]:
  - hub dock time: 15 min plus 5 min/t
  - line-haul at 55 km/h, in both directions
  - urban driving: trucks 18 km/h, vans 20 km/h
  - each stop: 10 min fixed plus 5 min/t unloading [CST allowance used as the time standard] plus optional waiting
  - `congestion_time_factor`, which scales all driving time
- **How surcharges are applied** ("% of freight" means a share of the transport price):
  1. FREIGHT = km × var + h × fixed. Then add chilled = 20 % × (km + h part), which is the "vehicle tariff". Then add off-hours = 50 % × fixed × hours falling in 22:00–07:00, which is the "hourly rate". An optional carrier margin is added last.
  2. Congestion % and fuel % (diesel only) are multiplied onto that FREIGHT, including the chilled and off-hours parts. Pallet exchange 4 % is optional and applied the same way.
  3. Per-order and per-shipment fees are added once per stop and then divided over the pallets of that stop.
  4. The night-work 10 % supplement is charged only when the off-hours surcharge is switched off, so the same night labour is not paid twice. It is applied to an assumed driver share of 65 % of the fixed rate.
- **Swiss rules:**
  - Vehicles over 3.5 t cannot leave before 05:00. The model flags any time on the road during 22:00–05:00.
  - With `deliver_before_h=7`, the model schedules the latest legal departure and caps the stops at what fits before 07:00.
  - `night_ban_exempt=True` is a sensitivity case for an exemption permit.
  - Vans are not affected by the ban.
- **Capacity** = min(floor positions, payload ÷ EUP weight). Floor positions: 18 t = 16 EUP (the market range is 15–18; −1 for a chilled box), van = 4, 40 t = 33. EUP weight is **300 kg** [ASSUMPTION; bakery 150–250 kg, F&V 300–400 kg, beverages 700+ kg]. **A van therefore carries only 2 EUP**, limited by its 0.85 t payload; at 250 kg it carries 3.
- **Lead time per pallet** runs from the start of loading at the consolidation hub to the moment that pallet is unloaded. The model reports the average, minimum and maximum over the pallets on the tour. It does not include order cut-off or consolidation waiting time.
- **CO2** = tour km × kg/vkm ÷ EUP on the tour. `electricity_ef="ewz"` swaps mobitool's Swiss consumer mix for ewz's 0.017 kg/kWh.

## 4. Baseline (hub 50 km, 18 t, 16 EUP full, 300 kg/EUP; cost basis + congestion 7.28 % + fuel 8 %)

| Vehicle | EUP/stop | Case | Stops | EUP | Tour km / h | CHF/EUP | Lead time avg / max (h) | kg CO2e/EUP |
|---|---|---|---|---|---|---|---|---|
| 18 t diesel | 1 | day | 16 | 16 | 137.5 / 7.6 | **63.4** | 4.2 / 6.7 | 8.5 |
| 18 t diesel | 2 | day | 8 | 16 | 117.5 / 5.2 | **45.4** | 3.0 / 4.3 | 7.3 |
| 18 t diesel | 4 | day | 4 | 16 | 107.5 / 4.0 | **36.4** | 2.4 / 3.0 | 6.6 |
| 18 t diesel | 8 | day | 2 | 16 | 102.5 / 3.3 | **31.9** | 2.2 / 2.4 | 6.3 |
| 18 t diesel | 1 | pre-07:00 | 3 | 3 | 105 / 3.0 | **196.0** | 1.8 / 2.1 | 34.6 |
| 18 t diesel | 2 | pre-07:00 | 3 | 6 | 105 / 3.2 | **101.9** | 1.9 / 2.2 | 17.3 |
| 18 t diesel | 4 | pre-07:00 | 3 | 12 | 105 / 3.5 | **54.9** | 2.1 / 2.5 | 8.7 |
| 18 t diesel | 8 | pre-07:00 | 2 | 16 | 102.5 / 3.3 | **39.9** | 2.2 / 2.4 | 6.3 |
| 18 t diesel | 2 | pre-07:00, night-ban exemption, drops from 04:00 | 8 | 16 | 117.5 / 5.2 | 59.4 | 3.0 / 4.3 | 7.3 |
| 18 t electric | 1 / 2 / 4 / 8 | day | as above | | | 61.2 / 43.6 / 34.7 / 30.3 | same | 3.0 / 2.5 / 2.3 / 2.2 |
| 18 t electric | 1 / 2 / 4 / 8 | pre-07:00 | 3/3/3/2 | | | 187.3 / 97.6 / 52.7 / 38.3 | same | |
| Van 3.5 t diesel | 1 / 2 | day | 2 / 1 | 2 | 102.5 / 100 | 131.2 / 119.1 | 1.6 / 1.4 | 19.5 / 19.0 |
| Van 3.5 t diesel | 1 / 2 | pre-07:00 | 2 / 1 | 2 | | 164.6 / 146.8 | | |
| Van 3.5 t electric | 1 / 2 | day / pre-07:00 | | 2 | | 123.6 / 112.2 · 155.4 / 138.6 | | 9.3 / 9.1 |

The full table is in `baseline_table_road.csv`. Component breakdown for 18 t diesel at 2 EUP/stop (day), in CHF/EUP: distance 10.0, time 29.4, congestion 2.9, fuel 3.2. **About 65 % of the cost is time.**

## 5. Sensitivity (18 t diesel, CHF/EUP, from `sensitivity_road.csv`)

| EUP/stop \ congestion | 0 % | 7.28 % | 15 % | 25 % |
|---|---|---|---|---|
| 1 | 59.4 | 63.4 | 67.6 | 73.1 |
| 2 | 42.5 | 45.4 | 48.4 | 52.4 |
| 4 | 34.1 | 36.4 | 38.9 | 42.0 |
| 8 | 29.9 | 31.9 | 34.1 | 36.8 |

Other sensitivities at 2 EUP/stop, base CHF 45.4 per EUP:
- Hub distance 20 / 35 / 75 / 100 km: 32.4 / 38.9 / 56.3 / 67.1, roughly **+0.43 CHF/EUP per km**.
- Partial load of 4 / 6 stops: 67.6 / 52.8.
- Travel time ×1.25 / ×1.5: 50.0 / 54.5.
- Stop overhead 5 / 15 / 20 min: 41.0 / 49.8 / 54.1.
- Carrier margin 10 / 20 %: 49.9 / 54.5.
- Chilled: 58.3; chilled and pre-07:00: 118.4.
- Post Cargo "by 08:00" fee: 85.4; 2-hour window fee: 70.4. These fees are per shipment, so they hurt small drops most.
- E-truck at 120 / 100 kWh/100 km: 42.4 / 41.6.
- Van with 200 kg EUPs (4 EUP by weight): 78.3.

## 6. Emissions (life cycle, urban delivery, kg CO2e)

| Vehicle | kg/vkm mobitool | kg/vkm with ewz power | kg/EUP (base tour, 2 EUP/stop) |
|---|---|---|---|
| Van 3.5 t diesel | 0.380 [CST = MOBITOOL] | – | 19.0 (2 EUP) |
| E-van 3.5 t (3.5 t BEV box proxy) | 0.181 | 0.142 | 9.1 / 7.1 |
| Truck 7.5 t diesel | 0.572 (CST says 1.191, see pitfalls) | – | – |
| Truck 18 t diesel | 0.989 | – | 7.3 |
| Truck 18 t electric | 0.345 | 0.227 (at CST 150 kWh) | 2.5 / 1.7 |
| Semi 40 t diesel / electric | 1.685 / 0.783 | 0.585 | 7.2 / 3.4 |
| E-cargo bike | 0.0128 | 0.0116 | (last mile only) |

## 7. Pitfalls
1. **Never add a driver wage.** The fixed CHF/h already contains the driver, relief driver, social costs and expenses. The only exception is cargo-bike riders: use staff cost (8_Staff A: 58,300 × 1.19 / 1,900 = CHF 36.5/h) or the market rate of CHF 94/h.
2. **Mixed basis.** Vehicle rates are full costs with no margin. Surcharges and fees are market prices. The road benchmark here is cost plus surcharges, as A2 instructs. Compare it with the hub chain on the same basis, i.e. the handling full-cost estimate and not Citytrans prices. Otherwise set `margin_pct`.
3. **Do not use the Total CHF/h or CHF/km columns.** They only hold at 20, 26 or 39 km/h.
4. **"% of freight"** is applied to the transport price of the tour, including chilled and off-hours, and is then divided over the pallets. It is not a per-pallet fixed fee.
5. **Off-hours versus the "by 08:00" fee.** Both price an early delivery. Use one or the other: off-hours (Citytrans) is the default, Post Cargo window fees are an alternative. Do not apply both.
6. **Night ban.** An 18 t truck leaves at 05:00 at the earliest. With a 50 km line-haul, only about 3 stops fit before 07:00.
7. **Chilled.** A30 says chilled transport is "not covered", yet B29 gives +20 %. That 20 % is a market surcharge and should be labelled as such.
8. **Van payload of 0.85 t**, not the floor area, limits a van. Do not assume 4–6 EUP.
9. **The 3.5–7.5 t factor of 1.191** is about 2× mobitool v3.1 (0.57). Flag it if you use it.
10. **The tour calculator example** (60 km, 8 h) describes a full-day city tour. It is not the 50 km benchmark.

## 8. Key insights for the solution designers
1. **The road benchmark for the base case is about CHF 45/EUP** (18 t diesel, 2 EUP/stop, full truck, daytime). It ranges from **CHF 32 at 8 EUP/stop to CHF 63 at 1 EUP/stop.** Big drops are where road is strongest. Target small drops.
2. **Before 07:00, road costs explode.** Because of the 05:00 night ban plus about 55 min of line-haul, an 18 t truck makes only about 3 drops before 07:00. That gives **CHF 102/EUP at 2 EUP/stop and CHF 196 at 1 EUP/stop**. The café chain (10 shops × 2 EUP before 07:00) needs about 4 trucks at around CHF 100/EUP. This is the clearest case for an in-city hub, where vehicles are already near the customers at 05:00.
3. **Time drives the cost.** About 65 % of road cost is hours × fixed rate. Every minute saved per stop is worth about CHF 0.9/EUP (at 2 EUP/stop), and each extra km of hub distance costs about CHF 0.43/EUP.
4. **Vans are not a cheap road option from 50 km out.** Payload limits them to 2 EUP, giving CHF 112–131/EUP and 19 kg CO2e/EUP. Vans only make sense for short last-mile legs from a city hub.
5. **Electric changes cost by only −4 %** (no fuel surcharge offsets the higher fixed rate) but cuts CO2 by about 65 % for the 18 t (0.99 → 0.35 kg/vkm, or 0.23 with ewz power).
6. **Congestion surcharge:** each +10 points adds about CHF 4/EUP at 2 EUP/stop. A longer travel time (×1.5) adds about CHF 9/EUP. Both get worse for road over time.
7. **Lead time** for road is about 2.2–4.3 h from loading to the last drop. The average is about 3 h at 2 EUP/stop and about 2 h with an early start. The hub chain's lead time has to be compared against that, plus the 05:00 constraint.
8. **Maximum allowable main haul** = road CHF/EUP from this model − hub-chain CHF/EUP excluding main haul. Use the same scenario row: same EUP/stop, time window, chilled flag and cost basis.
