# Product test: pharmacies + post (+ bakery chain) in Zurich Kreis 1 (Altstadt)

Question: do **pharmacies** and **post access points** suit the CST chain, in one precise neighbourhood?
Neighbourhood: **Kreis 1 Altstadt** (quarters Rathaus, Lindenhof, Hochschulen, City). It is the Kreis with the most
pharmacies in OpenStreetMap (30 pharmacy/post/drugstore objects vs 7-24 in the other Kreise), it has pedestrian
zones with morning delivery windows, and narrow lanes where heavy trucks are unwelcome.

Files:
- `osm_kreis1_pois.json`: raw Overpass result (overpass.osm.ch, 2026-12-05), (c) OpenStreetMap contributors, ODbL.
- `build_customers.py` → `customers_kreis1.json`: the customer set and every assumption, with reasons.
- `k1_runs.py` → `results/runs.json`, `results/summary.csv`: all runs. `k1_repeats.py` → `results/repeats.json`: solver-noise check.
- The team models are imported **unchanged**: `02_scenarios/S1/s1_model.py` (OR-Tools) and `02_scenarios/S0/s0_model.py`.

Tags: [OSM] locations · [ASSUMPTION] our own · [CST] data pack via the team models · [CALC] model output.
All money CHF per EUP (1 EUP = 2 roll containers = 1 CST container), full-cost basis, main haul excluded.

## 1. Customers

| Shipper | Stops | EUP/day | Drop | Window | kg/EUP | Chilled | Basis |
|---|---|---|---|---|---|---|---|
| PHARMA (full-line pharma wholesaler) | 21 (20 pharmacies + 1 drugstore) | 13.5 | 0.5 EUP-eq (1 roll container of totes); 1.0 at 6 high-turnover sites (HB, Bahnhofplatz, Stadelhofen, Bellevue 24/7, Coop Vitality) | 05:00-07:30 | 150 | 10 % | [OSM] locations, [ASSUMPTION] volumes |
| POST (Swiss Post) | 3 (post office Urania, post partner Zumstein, PickMup locker) | 3.0 | 2.0 / 0.5 / 0.5 | 05:00-08:00 | 250 | 0 | [OSM], [ASSUMPTION] |
| CAFE (CST handbook example) | 10 bakery locations | 20.0 | 2.0 | 05:00-07:00 | 200 | 30 % | [OSM] locations, handbook volumes |

Rossmann and Müller drugstores are left out (retail chains with their own logistics). Two duplicate pharmacy nodes were dropped.
**Kreis 1 has only 3 post access points in OSM**, so the post flow is small here.

## 2. Road benchmark (one basis for all runs)

`s1_model.road_benchmark` assumes 2.5 km between stops (road_model default). In Kreis 1 the real hop between a shipper's
own stops is 0.3-1.0 km, so that default makes road about twice as expensive (pharma 290 instead of 140 CHF/EUP).
All results below therefore use **`s0_model.road_baseline`**: real nearest-neighbour hops × 1.5, the same 50 km line haul and
the same CST rates and surcharges. Two comparators:
- **18 t diesel** = CST reference (each shipper its own truck, night ban until 05:00).
- **Best road** = the cheapest of van diesel / van electric / 18 t diesel / 18 t electric per shipper. **For all three shippers this is the electric van**, which may leave before 05:00.

Hand check, best road for PHARMA: one e-van tour = 101.6 km × 0.48 + 3.24 h × 69.02 + 1.84 off-hours h × 69.02 × 0.5, × 1.0728 congestion = CHF 360.5 for 3.86 EUP → 93.5 CHF/EUP for a full tour; the model's 101.9 includes a part-loaded 4th tour. ✓

## 3. Results [CALC] (detour 1.5 for every leg; S1 median over solver time limits 3/5/8 s)

| Case | EUP/d | Best design + site | Chain excl. MH | Road 18 t / best | **MH vs 18 t / vs best road** | Lead time chain / road (h) |
|---|---|---|---|---|---|---|
| 1 PHARMA alone | 13.5 | S0 portal HB_c (cargo bikes) | 80.6 | 139.7 / 101.9 | **59 / 21** | 2.2 / 2.0 |
| 1 PHARMA alone | 13.5 | S1 hub Sihlpost/HB | 106.3 | 139.7 / 101.9 | **33 / −5** | 2.3 / 2.0 |
| 2 PHARMA + POST | 16.5 | S1 hub Sihlpost/HB | 89.4 | 144.6 / 101.0 | **55 / 12** | 2.1 / 1.9 |
| 3 PHARMA + POST + CAFE | 36.5 | S0 portal HB_c | 65.5 | 112.0 / 87.0 | **47 / 22** | 2.3 / 1.8 |
| 3 PHARMA + POST + CAFE | 36.5 | S1 hub Sihlpost/HB | 64.7-73.1 | 112.0 / 87.0 | **39-47 / 14-22** | 2.0 / 1.8 |
| 0 CAFE alone (handbook example in Kreis 1) | 20 | S0 portal HB_c | 65.9 | 85.1 / 75.5 | **19 / 10** | – |

Site comparison (S1, chain excl. MH; MH vs best road in brackets):

| Case | Sihlpost/HB (inner city) | Binz (edge, Kreis 3) | Pfingstweid (edge, Kreis 5) |
|---|---|---|---|
| PHARMA alone | 106.3 (−5) | 124.4 (−23) | 129.4 (−28) |
| PHARMA + POST | 89.4 (12) | 107.3 (−6) | 111.0 (−10) |
| PHARMA + POST + CAFE | 64.7-73.1 (14-22) | 71.0 (16) | 77.5 (10) |

**For a Kreis 1 service area the inner-city site wins clearly at small volume** (−18 to −23 CHF/EUP against the edge sites for pharma alone). At 36 EUP/day the sites converge.

Fleet: PHARMA alone = 2 e-vans, 4 trips (S1) or 3 cargo bikes (S0). Bundled = 4 e-vans + 2 cargo bikes, 17 trips, 44 km, 6 drivers, 1 hub worker + dispatcher. No 18 t truck enters the Altstadt.
CO2 last mile 0.1-0.2 kg/EUP vs 19-51 kg/EUP for the 18 t reference (main haul excluded).

## 4. Sensitivities (S1 Sihlpost, 3 shippers; base chain 73.1, MH vs best road 13.9; solver noise about ±6)

| Case | Chain | MH vs 18 t | MH vs best road |
|---|---|---|---|
| Base | 73.1 | 38.9 | 13.9 |
| Passive insulated covers instead of +20 % chilled vehicle | 68.6 | 43.4 | 18.4 |
| Staff at market 94 CHF/h | 88.6 | 23.4 | **−1.5** |
| Handling level high | 90.9 | 21.1 | **−3.9** |
| Vehicles charged full day (no 2nd use) | 88.4 | 23.6 | **−1.3** |
| Off-hours at legal 10 % (both sides) | 61.2 | 33.2 | 10.5 |
| Road trucks exempt from night ban | 73.1 | 16.0 | 6.0 |
| Main haul distance 30 km | 71.1 | 3.1 | **−12.2** |
| Pharma volume ×2 (1 EUP per pharmacy) | 54.7 | 28.1 | 18.6 |
| Pharma delivered in a daytime wave 11:00-14:00 | 58.7 | 34.3 | 21.5 |
| S0 HB_c with roll containers, 1 handling step (needs mentor OK) | 58.1 | 53.9 | 28.9 |

PHARMA alone (S1 Sihlpost): volume ×2 → MH vs best road 3.2; daytime wave → 4.1; passive covers → 0.4; road night exemption → −4.5.

## 5. Reading

1. **Pharmacies alone do not beat today's delivery.** Pharma wholesalers already deliver with vans, and vans are not
   subject to the 22:00-05:00 ban. CST's main lever (the night ban that stops 18 t trucks) therefore does not apply.
   Against the van, pharma alone leaves −5 to +21 CHF/EUP for the main haul, depending on the design. Hub fixed staff
   (1 night worker + dispatcher, minimum shifts) costs 30 CHF/EUP at 13.5 EUP/day.
2. **Pharmacies are a good *second* flow.** They are light, small and dense, so cargo bikes take a real share of the
   drops (3 bikes in S0, 2 in S1), and they fill the same pre-07 vans and the same hub shift as the bakery
   chain. Bundled with the bakery chain the chain leaves **14-22 CHF/EUP vs the best road** and **39-47 vs the CST 18 t reference**.
3. **Post in Kreis 1 is too small** (3 access points, 3 EUP/day) to matter on its own; it adds 3 stops to the morning wave.
   A post flow only becomes relevant if it means parcels to businesses (many stops), which needs other data.
4. **Kreis 1 makes road cheap too.** Stops are 0.3-1 km apart, so a road truck makes more drops before 07:00 than in
   the team's Kreise 1-8 customer set (18 t road for the bakery chain 85 here vs about 111 there on the same S0 road method). The CST margin is therefore lower
   than in the food mix (S0 2 shippers: 35 vs best road).
5. **Fragile points:** market staff rates, high handling level, no second use of the vans, or a 30 km main haul each
   remove the margin against the best road. The roll-container single step and passive cooling help most.
6. **Lead time:** the chain is 0.2-0.5 h slower on average; containers must leave the consolidation hub by about 03:15.

## 6. Limits
- Volumes per pharmacy/post point are our assumptions (no public data found); test them with a wholesaler or the mentors.
- Straight line × 1.5, no OSRM (the network was not reachable from this run).
- S0 heuristic shows path effects: PHARMA + POST came out at 88 (7.5 t trucks) vs 81 for PHARMA alone (bikes). Read S0 single values ±5-10.
- One delivery per pharmacy per day. Many wholesalers deliver twice a day; a second (daytime) wave would add volume to the same hub.
