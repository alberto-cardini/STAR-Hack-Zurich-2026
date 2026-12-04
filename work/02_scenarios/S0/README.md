# S0 "NO HUB": CST portal + direct cross-dock onto last-mile vehicles

Files in this folder:
- `s0_model.py`: the parametric model. The API is `evaluate_location(lat, lon, location_type, rent_chf_m2, customers, **overrides)`. Running `python s0_model.py` regenerates `results_s0.json` and `sensitivity_s0.csv`, which takes about 3–4 min because of the break-even grid. One `evaluate_location` call takes under 1 s.
- `customers_base.json`: the shared base customer set (90 records, 3 shippers, 100 EUP/day). `build_customers.py` regenerates it.
- `candidates.json`: the 3 portal sites.

Tags: **[CST]** data pack · **[CALC]** derived · **[ASSUMPTION]** own, with the reason given in `s0_model.py` `P0`/`VEH`. All money is CHF per EUP, excl. VAT.

**Cost basis is FULL COST, the same as the Phase-1 road benchmark:**
- ASTAG vehicle rates incl. driver.
- Handling at section A mid "excl. building", plus rent.
- Staff at 36.51 CHF/h.

The road benchmark's market surcharges (congestion 7.28 %, off-hours +50 % of the hourly rate 22–07, chilled +20 %) are applied **to the S0 last-mile vehicles by the identical rule**, so both chains carry them. Sensitivity `night_mode=cost` switches both chains to the legal 10 % night supplement. The road side is `01_data/road_model.py`, called on the **same customers**: each shipper sends its own direct truck from the consolidation hub 50 km away, with real stop counts per window, so partial last trucks are not idealised as full.

## 0. Headline (base: 2 shippers, café chain + F&V wholesaler, 51 EUP/day, portal S0-BINZ)

| | S0 (CST chain excl. main haul) | Road 18 t diesel (reference) | Best road (cheapest of 18 t d/e, van d/e per flow) |
|---|---|---|---|
| CHF/EUP, whole day | **51.0** | **106.4** | 85.7 |
| Wave 1, 04:30–08:00 (cafés + early F&V, 28 EUP) | **43.5** | 106.4 | – |
| Wave 2, 07:00–11:00 (restaurants F&V, 23 EUP) | **60.2** | 85.8 | – |
| **Max allowable main haul** (= road − S0) | | **55 CHF/EUP** (wave 1: 63, wave 2: 26) | **35 CHF/EUP** |
| Lead time, avg / max (h; loading at consolidation hub → unloaded at customer) | 3.15 / 4.5 | 2.39 / 5.2 | |
| kg CO2e/EUP (incl. funicular electricity, ewz) | 0.4 | 16.4 | |
| Vehicles / drivers / portal staff | 3 × 7.5 t e-truck, 3 drivers, 2 portal workers (6 h) | 8 truck tours, about 28 truck-h | |

**Where S0 wins and where it doesn't:**
- **S0 wins on early, small drops.** The road truck may not leave before 05:00 and needs about 55 min to reach the city, so it makes only about 3 drops before 07:00. S0 vehicles start inside the city at 04:30–05:00.
- **In daytime deliveries S0 is only marginal.** The max main haul there is about 0–25 CHF/EUP, depending on drop size and how close the stops are.
- **Lead time is worse than road.** The funicular at 36 km/h [CST] is slower than a truck on the motorway, so containers must leave the consolidation hub about 2 h before road would (02:45 vs 04:57 for the cafés).

## 1. Operating concept

**Physical layout (no building).**
- The funicular ends at a CST portal: a terminal at grade, or a shaft with a goods lift (+5 min transfer [ASSUMPTION]).
- The containers leave the line onto a short **portal siding**. That siding is the only buffer: containers wait there at most `sync_slack_min` = 15 min [ASSUMPTION].
- Next to it is a loading strip with 2–6 ground-level bays, and nothing else: no racking, no picking, no cold room.
- Footprint (loading strip + fleet parking/charging):
  - 2 shippers: **270 m² + 135 m²** yard.
  - 3 shippers: 470 + 270 m².
  - 300 EUP/day: about 850 + 500 m².
- For comparison, the hub thread's S1 m² model gives 150 + 2 m²/EUP, i.e. about 350 m² at 100 EUP/day, **before** any buffer or picking. S0 is therefore small enough for rail-land strips, the corner of an industrial plot or a car-park level.

**Synchronisation (the core of S0).**
- Each tour gets a slot on the funicular.
- The consolidation hub loads the containers **in tour sequence**: per tour, the stops in reverse order, so the driver loads last-stop-first.
- The containers arrive 15 min before that vehicle's loading slot. They are discharged onto the bay lane and loaded straight into the vehicle.
- The vehicle is at the bay when the containers arrive, because the timetable is built backwards from the delivery windows. `container_dispatch_from_cons_hub` in the model output gives the dispatch times.
- The funicular runs at night, so the pre-07:00 wave is fed from 02:45.

**Load carriers.**
- **S0-P (base, conservative):** Euro-pallets. Two handling steps:
  1. A portal worker discharges the CST container with an e-pallet truck.
  2. The driver loads the pallet into the vehicle.
- **S0-R (recommended variant):** **2 roll containers per CST container.** This is common for bakery and F&V. The driver rolls them straight from the CST container into the e-truck or e-van, or into an e-cargo-bike trailer. That is **one handling step**: the roll container is the last-mile load carrier, and at the customer it is swapped full-for-empty. The empties go back up the funicular in the same containers.
- **Micro-hub box:** a lockable roll container, or one EUP-sized box per bike trailer, dropped at the customer as a night drop. Customers can receive at 04:30 without staff present.

**Vehicles** (chosen per day by the model; it re-uses vehicles across waves):

| Vehicle | Source | Capacity | Cost | When the model picks it |
|---|---|---|---|---|
| **E-truck 7.5 t** | [ASSUMPTION] CHF 170k; rates interpolated between the CST e-van and 18 t e-truck | 12 EUP floor / 3 t | 76 CHF/h + 0.66 CHF/km | Workhorse in almost every case. Night ban applies (departure ≥ 05:00) |
| E-van 3.5 t | [CST] | 0.85 t payload, i.e. 2 EUP at 300 kg, 4 at 200 kg | 69.02 CHF/h + 0.48 CHF/km | Small volumes (cafés only), may leave before 05:00 |
| E-cargo bike + trailer | [ASSUMPTION] | 2 roll containers ≤ 250 kg | 44.1 CHF/h (rider 36.51 × 1.10 + CHF 15k bike/5 y + maintenance) + 0.08 CHF/km | Only drops ≤ 0.5 EUP within about 4 km of a central portal (S0-HB at 3 shippers). Useful for Altstadt/pedestrian zones, not for cost |
| E-truck 18 t | [CST] | 16 EUP | – | Only when drops are ≥ 4 EUP or the portal is far out (MUL) |

**Typical day, base (2 shippers, S0-BINZ, model output `shift_plan`):**

| Time | Funicular / portal | Vehicles |
|---|---|---|
| 02:45–03:00 | Consolidation hub dispatches wave 1 containers (28 EUP) in tour sequence | – |
| 04:15 | Portal shift starts: 2 workers on 3 h minimum shifts (36.51 CHF/h + 25 % night supplement [ASSUMPTION/ArG]) | – |
| 04:30–05:00 | Containers discharged, trucks loaded (2 min/EUP each step) | 3 × 7.5 t e-trucks load at 3 bays |
| 05:00–07:30 | – | Wave 1: 10 cafés (2 EUP each, plus F&V 0.5 EUP merged at 4 café addresses) and 4 food shops, all before their deadlines (07:00 / 08:00) |
| 04:45–05:15 | Consolidation hub dispatches wave 2 containers | – |
| 07:00–07:30 | Wave 2 discharge; portal shift ends 07:30 | Same 3 trucks reload |
| 07:30–09:30 | – | Wave 2: 22 restaurants (F&V, 0.5–1.5 EUP, window 07–11); trucks back by 09:15–09:30, paid 4.6–4.8 h each |
| 09:30–12:00 | Portal empty; space free for other uses (returns, parcel lockers) | Trucks free for afternoon work, e.g. returns or empties, or a 2nd shipper flow |

With 3 shippers (100 EUP/day): 6 × 7.5 t e-trucks (3 working 04:30–11:15, 3 working 07:30–11:15) and 4 portal workers. Peak discharge is 75 EUP/h, i.e. 4 unloading points at 21 EUP/h each [hub thread].

**Bundling at the same address:** the model merges records within 25 m whose windows overlap ≥ 0.5 h. The F&V drops at 4 cafés ride on the café wave. Road cannot do this, because each shipper drives alone; those 4 F&V drops alone cost road 362 CHF/EUP.

## 2. Handling steps (rule 5): counted explicitly

| Chain | Step at consolidation hub | Extra transfer steps in the city | Cost of extra steps (cost basis, CHF/EUP) |
|---|---|---|---|
| Road | Truck loaded (in truck dock time) | 0 | 0 |
| **S0-P** (pallet) | Container loaded (part of main haul) | **2**: (1) unload CST container (portal worker), (2) load vehicle (driver, time inside vehicle hours) | Rate excl. personnel and building 2 × 3.28 = 6.55, plus portal staff bottom-up 5.8, chilled 0.8, space 2.6, bays/chargers/yard 1.2 → **17.0** |
| **S0-R** (roll) | Container loaded (main haul) | **1**: roll containers from the CST container straight into the vehicle (driver) | 3.27 + staff 3.0 + space 2.1 + ... → **about 10** |

The S0-P portal total of 17 is higher than the hub thread's "about 12 CHF/EUP" for two reasons:
- Space includes bays and fleet parking.
- The bottom-up staff cost carries minimum shifts at small volume.

The S0-R one-step reading should be **confirmed with the CST mentors**: it treats "unload container = load vehicle" as one movement.

## 3. TCO per EUP: S0 vs road (same basis), base case S0-BINZ

| Component (CHF/EUP) | S0-P | Road 18 t diesel |
|---|---|---|
| Portal handling rate (equipment, energy, IT, admin, safety, disruption reserve; personnel removed) [CST A mid] | 6.55 | – |
| Portal staff, bottom-up (2 × 3 h × 36.51, 83 % at night) | 5.82 | – |
| Chilled handling +20 % on chilled share | 0.79 | – |
| Portal space: 268 m² × 150 CHF | 2.63 | – |
| Bays (15k each), chargers, fleet yard (60 % of rent) | 1.20 | – |
| Last-mile vehicles: time 21.1, distance 0.9, chilled 4.4, off-hours 5.4, congestion 2.3 | 34.04 | – |
| Road: distance, time, chilled, off-hours, congestion, fuel, per real tour | – | 106.4 |
| **Total excl. main haul** | **51.0** | **106.4** |
| **Max allowable main haul** | **55.3** (vs best road: 34.7) | |

**Comparison with the Phase-1 table:** road pre-07:00 at 2 EUP/stop is 101.9 there and 110.6 here. Here the cafés have real spacing (1.8 km between stops) and the last truck is part-loaded.

## 4. Lead time vs road

The S0 fixed part is 1.79 h:
- 2 min container loading
- 83 min funicular [CALC: 50 km at 36 km/h]
- 5 min transfer
- 2 min discharge
- 15 min sync slack

Truck loading and the tour come on top of that.

| Case | S0 avg / max (h) | Road avg / max (h) | Latest dispatch at consolidation hub for the cafés |
|---|---|---|---|
| 1 shipper (cafés) | 2.46 / 2.8 | 1.72 / 2.1 | S0 02:20–04:25 (e-vans) vs road 04:57 |
| 2 shippers | 3.15 / 4.5 | 2.39 / 5.2 | S0 02:45 vs road 04:57 |
| 3 shippers | 2.99 / 4.1 | 2.95 / 5.3 | |

S0 is **about 0.3–0.8 h slower on average**, but it has a lower maximum: road's late stops on long day tours run to 5.2 h. The cost is time at the consolidation hub, not at the customer:
- Goods must be ready about 2 h earlier, which matters for bakery freshness.
- Each 10 km less main haul saves 17 min (sensitivity, 20 km: 2.3 h vs road 2.0 h).

## 5. Break-even conditions (synthetic grid; `results_s0.json → breakeven`)

**Table A** sets up the area as follows:
- Fixed service area 5 × 5 km (about Kreise 1–8), with the portal 2 km from its centre.
- 30 % chilled, 300 kg/EUP.
- Each cell is S0 / road / **max main haul** in CHF/EUP.

| EUP/stop → | 0.5 | 1 | 2 | 4 | 8 |
|---|---|---|---|---|---|
| **pre-07, 20 EUP/d** | 156/292/**136** | 98/153/**54** | 72/113/**41** | 71/62/**−9** | 43/54/**11** |
| pre-07, 100 EUP/d | 133/241/**108** | 81/148/**67** | 65/81/**16** | 61/56/**−5** | 46/63/**17** |
| pre-07, 300 EUP/d | 127/238/**111** | 74/124/**50** | 60/78/**18** | 55/52/**−3** | 45/39/**−5** |
| **day, 20 EUP/d** | 93/116/**23** | 64/72/**9** | 40/56/**16** | 39/50/**11** | 38/44/**6** |
| day, 100 EUP/d | 71/94/**24** | 57/57/**0** | 37/43/**6** | 31/37/**6** | 26/52/**26** |
| day, 300 EUP/d | 65/88/**22** | 56/52/**−4** | 36/39/**4** | 32/34/**2** | 27/32/**5** |

**Table B: road km between stops, 100 EUP/d. Max main haul, CHF/EUP:**

| km between stops | pre-07, 1 EUP/stop | pre-07, 2 EUP/stop | pre-07, 4 EUP/stop | day, 1 EUP/stop | day, 2 EUP/stop | day, 4 EUP/stop |
|---|---|---|---|---|---|---|
| 0.5 | 44 | 15 | 2 | −1 | 6 | 6 |
| 1.0 | 64 | 16 | −4 | 3 | 6 | 6 |
| 2.0 | 86 | 36 | −4 | 8 | −7 | 1 |
| 3.0 | 64 | 33 | 13 | 13 | −8 | −1 |

**Table C: portal distance to the service-area centre** (100 EUP/d, 1.5 EUP/stop). Max main haul for 0 / 2 / 4 / 6 / 8 km:
- pre-07: 29 / 28 / 27 / 27 / 26
- day: 5 / 4 / −1 / −12 / −15

**Break-even rules:**
1. **Pre-07:00 deliveries with ≤ 2 EUP/stop: S0 always wins.** Max main haul is 15–110 CHF/EUP, and it gets larger the smaller the drops and the further apart the stops. The 05:00 night ban plus the 55 min approach caps road at about 3 drops per truck.
2. **Pre-07 with ≥ 4 EUP/stop: road ≈ S0 (−20 to +17).** A full 18 t truck makes 3 big drops efficiently, while the 7.5 t carries only about 9 EUP at 300 kg.
3. **Daytime: S0 earns only 0–25 CHF/EUP.** It is ≥ 0 when drops are ≤ 2 EUP and stops are ≤ 1 km apart, or drops are 0.5 EUP. Daytime volume alone does not justify the chain unless the main haul costs < about 5–10 CHF/EUP.
4. **Daily volume barely matters above about 50 EUP/day**, because S0 has almost no fixed costs. That is the point of having no hub. Below about 20 EUP/day, the 4 h minimum driver shifts and the 3 h minimum portal shifts dominate.
5. **Portal location matters for daytime only.** Beyond about 4 km from the customers' centre, S0 loses the day wave. Pre-07 is insensitive, because the window, not the distance, binds.

## 6. Bundling effect (S0-BINZ; road = each shipper alone)

| Shippers / volume | EUP/stop after merging | S0 | Road ref | Best road | Max main haul (ref / best) | Fleet | kg CO2e/EUP S0 / road |
|---|---|---|---|---|---|---|---|
| 1: café chain, 20 EUP/d | 2.0 | 66.3 | 110.6 | 77.5 | **44** / 11 | 2 e-vans | 0.38 / 20.3 |
| 2: + F&V wholesaler, 51 EUP/d | 1.42 | 51.0 | 106.4 | 85.7 | **55** / 35 | 3 × 7.5 t | 0.38 / 16.4 |
| 3: + gastro supplies, 100 EUP/d | 1.45 | 48.4 | 83.8 | 72.2 | **35** / 24 | 6 × 7.5 t | 0.33 / 12.6 |
| 3 shippers, 300 EUP/d, drops ×3 (same addresses) | 4.35 | 33.7 | 49.9 | 47.6 | **16** / 14 | 12 × 7.5 t | 0.27 / 8.4 |
| 3 shippers, 300 EUP/d, addresses ×3 (density) | 1.28 | 47.8 | 68.2 | 63.2 | **20** / 15 | 20 × 7.5 t | 0.29 / 9.5 |

**Reading the bundling table:**
- S0 cost per EUP falls 66 → 51 → 48 → 34 as shippers join, because the same trucks and portal shifts are filled.
- The max main haul is **highest with 2 shippers**, because that mix is dominated by the expensive pre-07 drops.
- Adding daytime gastro volume lowers the average cost per EUP **and** the average road benchmark. Its own max main haul is about 20 CHF/EUP.
- Bigger drops (×3) make road cheap too, so the margin shrinks to 16 CHF/EUP.

## 7. Candidates (`candidates.json`); results for 1 / 2 / 3 shippers

| Site | Type, rent | S0 CHF/EUP (1/2/3 shippers) | Max main haul vs road ref | Lead time avg, 2 shippers | Note |
|---|---|---|---|---|---|
| **S0-HB**, HB north / Sihlquai, Kreis 5 | Inner city, 230 | 68.2 / 53.1 / 48.4 | 42 / 53 / 35 | 3.41 h | Bikes become viable for small drops; the shaft is costly (main haul) |
| **S0-BINZ**, Binz / Giesshübel, Kreis 3 (recommended) | Industrial, 150 | 66.3 / **51.0** / 48.4 | 44 / **55** / 35 | 3.15 h | Best overall; 24 h use allowed; near Kreise 2–4 |
| **S0-MUL**, Mülligen rail land, Kreis 9 | Rail land / edge, 120 | 72.0 / 56.5 / 58.3 | 39 / 50 / 25 | 3.57 h | Cheapest land, but +5–10 CHF/EUP in last-mile km at 3 shippers. Room to grow into S1 |

Rent hardly matters: 150 → 260 CHF/m² costs +2.5 CHF/EUP. Distance to the customers matters most: Mülligen is about 5–7 km out.

## 8. Sensitivity (S0-BINZ, 2 shippers; `sensitivity_s0.csv`)

| Case | S0 | Road ref | Max main haul (ref / best road) | Lead time S0 (h) |
|---|---|---|---|---|
| **Base** | **51.0** | 106.4 | **55.3 / 34.7** | 3.15 |
| Roll containers, 1 handling step | 44.2 | 106.4 | 62.2 / 41.5 | 3.15 |
| Handling level low / high (CST A range) | 46.6 / 55.8 | 106.4 | 59.7 / 50.6 | 3.15 |
| Container unload 4 min instead of 2 | 56.7 | 106.4 | 49.7 / 29.0 | 3.80 |
| Staff 94 CHF/h (market) for portal and riders | 58.6 | 106.4 | 47.7 / 27.1 | 3.46 |
| Night mode "cost" (10 % legal, both chains) | 45.0 | 94.3 | 49.3 / 30.7 | 3.15 |
| Chilled via passive boxes instead of +20 % vehicle | 47.2 | 106.4 | 59.1 / 38.5 | 3.15 |
| E-vans only (CST vehicles only, no 7.5 t) | 60.7 | 106.4 | 45.7 / 25.0 | 2.33 |
| Sync slack 30 min (more buffer) | 51.1 | 106.4 | 55.3 | 3.40 |
| Minimum driver shift 6 h | 57.2 | 106.4 | 49.1 | 3.46 |
| Detour factor 1.5 | 52.2 | 117.3 | 65.0 | 3.18 |
| Consolidation hub 20 km (road and main haul) | 51.0 | 59.5 | **8.4** / 3.8 | 2.31 |
| Consolidation hub 100 km | 51.0 | 324.2 | 273 / 86 | 4.53 |
| City traffic time ×1.25 (road and S0 trucks) | 52.6 | 129.0 | 76.3 / 43.7 | 3.21 |
| Road night-ban exemption (road from 04:00) | 51.0 | 90.0 | **39.0** / 30.3 | 3.15 |
| S0 e-truck night-ban permit | 54.7 | 106.4 | 51.7 (no gain: earlier start, more off-hours) | 3.15 |
| Road carrier margin 15 % (market-price road) | 51.0 | 122.3 | 71.3 / 47.5 | 3.15 |
| Rent 260 | 53.5 | 106.4 | 52.8 | 3.15 |
| 250 operating days | 51.8 | 106.4 | 54.6 | 3.15 |

**Biggest levers:**
1. **Consolidation-hub distance.** At 20 km the chain is barely viable (main haul ≤ 8 CHF/EUP).
2. **Road night-ban exemption**, which takes 16 CHF/EUP off the max main haul.
3. **Unload time and wage basis**, ±5–8 CHF/EUP each.
4. **Roll containers and passive cooling**, each worth +4–7 CHF/EUP to S0.

## 9. Risks (S0-specific) and mitigations

1. **No buffer, so S0 is fragile to funicular disruption.** Share of EUP still on time after a delay just before the wave (base, BINZ): 96 % at 15 min, 92 % at 30 min, 88 % at 60 min. For cafés alone it is 90 / 80 / 60 %.
   - Mitigations: 30 min sync slack costs about 0 CHF/EUP. Dispatch wave 1 earlier. Keep a road fallback contract (an 18 t truck from the consolidation hub, which arrives about 1.5 h later).
   - S0 has **no** fallback stock in the city.
2. **Peaks.**
   - Peak container discharge is 42–75 EUP/h at 51–100 EUP/day, which needs 2–4 unloading points. At 300 EUP/day it needs 7–10 points and workers within about 1 h. Manual discharge at 21 EUP/h per point is the bottleneck, not the 1,800/h line.
   - Seasonal peaks (Christmas) cannot be pre-staged.
   - Mitigations: spread wave dispatch, automate discharge, and put a peak-day surcharge into contracts.
3. **Synchronisation discipline.**
   - The consolidation hub must load in tour sequence, and one wrong container order blocks a bay.
   - It needs an integrated dispatch system (TMS and funicular slot booking), which is not costed separately; it falls under IT 0.5–1.5 CHF/EUP in the handling rate.
4. **Lead time and cut-off.** Goods must be at the consolidation hub about 2 h earlier than for road. This may not suit fresh bakery production, unless production sits at the consolidation hub, which is pre-carriage and excluded.
5. **7.5 t e-truck is an own assumption.** With only CST vehicles (e-vans), S0 is 60.7 and the max main haul is 46 / 25. The conclusion holds, but with less margin.
6. **Night ban and noise.**
   - 7.5 t trucks cannot leave before 05:00. The model respects this, which is why pre-07 capacity per truck is limited.
   - Portal noise at 04:00 rules out residential sites. HB needs a closed/indoor bay; Binz and Mülligen are industrial.
7. **Small volume.** Below about 20 EUP/day, minimum shifts (drivers 4 h, portal 3 h) make S0 about 66–72 CHF/EUP. That is cheaper than the road reference, but **not** than the best road option for the café chain alone: an e-van from 50 km out costs 77.5, so the max main haul vs best road is only 5–11.
8. **Handling-step interpretation.** S0-R counts one step. If the jury insists on two steps, use the S0-P numbers (the headline already does).

## 10. Using the model (location threads)

```python
import sys; sys.path.insert(0, ".../work/02_scenarios/S0")
import s0_model as m
cust = m.load_customers("2_shippers")          # or "1_shipper_20eup", "3_shippers_100eup", or your own list
r = m.evaluate_location(47.3615, 8.5200, "industrial", 150, cust)               # S0-P, auto fleet
r = m.evaluate_location(lat, lon, "inner_city", 230, cust, handling_mode="roll", chilled_mode="passive")
r["s0_total_excl_main_haul"], r["road_ref_per_eup"], r["max_main_haul_per_eup"], r["lead_time"], r["by_window"]
```

**Customer records:** `{name, lat, lon, eup_per_day, chilled_share, window}`. Optional fields are `shipper` and `kg_per_eup`. `window` may be `[4.5, 7]` or `"04:30-07:00"`.

**Returned keys:**
- Cost and main haul: `cost_per_eup` (breakdown), `last_mile_breakdown_per_eup`, `max_main_haul_per_eup` (vs 18 t diesel), `max_main_haul_vs_best_road`, `by_window` (per wave incl. container dispatch times).
- Operations: `vehicles`, `vehicle_paid_hours`, `staff`, `portal` (m², bays, discharge peak, unloading points), `shift_plan`.
- Environment and robustness: `km`, `co2_kg_per_eup`, `robustness_on_time_share_after_funicular_delay`.
- Road detail: `road_groups`.

Overrides: any key of `P0`, e.g. `main_haul_km`, `road_distance_km`, `staff_rate_h`, `unload_min`, `sync_slack_min`, `vehicles_allowed`, `fleet_mode`, `night_mode`, `etruck_night_ban_exempt`, `traffic_time_factor`, and `veh_<type>_<field>` (e.g. `veh_etruck75_fixed_h=85`).

**Model logic:**
1. Merge stops at the same address.
2. Group stops into waves (windows overlapping ≥ 1 h).
3. Sweep from the portal into tours bounded by capacity (floor and payload) and by every stop's window, using a nearest-neighbour stop order, straight-line distance × 1.3 and urban speeds from `road_model`.
4. Evaluate whole-day fleet plans (one motor type all day ± bikes for small near drops, or the cheapest per wave), schedule them exactly with vehicle re-use across waves, and keep the cheapest. Drivers are paid from first loading to last return, with a minimum of 4 h.
5. Size portal staff from a 15-min discharge profile.
6. Price handling with `hub_model.hub_chain_cost_per_pallet` (cost basis, bottom-up staff replaces personnel).
7. Run the road comparator `road_model.road_tour` per shipper and window.

**Limitations:**
- A heuristic, not an optimal VRP.
- No OSRM: straight line × detour factor.
- Customers are hypothetical on real OSM POIs [ASSUMPTION].
- Funicular energy is 2 kWh/EUP [ASSUMPTION].
- Pre-carriage and container loading at the consolidation hub are part of the main haul on the CST side, just as truck dock time sits in the road tour.
