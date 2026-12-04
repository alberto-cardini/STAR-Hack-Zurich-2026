# S2 location test: P2_EDGE_MICRO, the Altstetten main hub plus the HB/Sihlpost micro-hub

**Pair under test** (from `work/02_scenarios/S2/candidates.json`):
- **Main hub**: Altstetten, 47.3893 / 8.4830, rent 140 CHF/m², min lease 300 m² [ASSUMPTION S2].
- **Satellite (micro-hub)**: HB/Sihlpost–Lagerstrasse, 47.3775 / 8.5330, rent 230 CHF/m², min lease 100 m², bikes and vans only, radius 2.5 km [ASSUMPTION S2].

**Feed variants:**
- **a1**: the funicular has its terminal at the micro-hub. Every EUP gets 2 handling steps.
- **a2**: an 18 t e-truck shuttles swap boxes from Altstetten. The satellite flow gets 3 steps. Pre-07 goods have to be pre-positioned the evening before.

**Tags.** [CST] data pack (via S2/road_model/hub_model) · [CALC] derived · [ASSUMPTION] our own · [OSM] OpenStreetMap (ODbL), queried 2026-12-04 · [OSRM] OSRM table service.

**Cost basis**: full cost on both sides, exactly as in S2. The S2 files were imported and not modified.

## Files
| File | What it does |
|---|---|
| `osm_query.py`, `osm/*.json`, `osm/second_query_print.txt` | 6 Overpass queries + 2 Nominatim reverse lookups (raw responses cached) |
| `osrm_matrix.py`, `osrm/table_car.json`, `osrm/table_bike.json`, `osrm/osrm_stats.json` | 52×52 road-distance matrices: 4 hub points + 48 base customers. Car from router.project-osrm.org, bike from routing.openstreetmap.de/routed-bike. 1 call each |
| `p2_runs.py` | All model runs. It imports `s2_model` and monkey-patches, in-process only: OSRM distances, a per-hub staff minimum, and the shuttle km. Output goes to `results/p2_rows*.json` and `results/p2_full_base.json` |
| `p2_postcalc.py` | Builds the tables, the crossover, the a1-vs-a2 extension budget and the a2 pre-positioning cost. Output: `results/p2_tables.md`, `results/p2_postcalc.json` |
| `p2_kreis.py` | Bike share and km in Kreise 1/4/5/8. Output: `results/p2_kreis.json` |
| `results/run_log*.txt` | Console output of the runs |

## 1. Site reality check [OSM]

### Altstetten main hub (47.3893, 8.4830): the coordinate is off the industrial land
- **Where the coordinate actually falls.** Nominatim puts the S2 coordinate at **Bachmattstrasse 62, Kreis 9**, south of the SBB tracks. Within 300 m [OSM] there is:
  - landuse grass, construction (way 1474227970 "Monolith") and emergency
  - residential streets (Bachmattstrasse, Jakob-Fügli-Strasse, Robert-Seidel-Hof)
  - Hallenbad Altstetten and Kirche Altstetten
  - That is not the "Vulkanstrasse/Hohlstrasse industrial zone" the candidate describes.
- **The actual logistics land is 0.4–0.9 km to the north and north-east** [OSM]:
  - commercial landuse at 0.40 km (way 158768391, Hohlstrasse)
  - industrial at 0.6–0.9 km (way 1285497401 Hitachi Energy, ways 610791416 and 158713016 by Vulkanstrasse)
  - "Cargo Domizil Zentrum Mülligen" at 0.41 km (way 22944476)
  - rail branch line ref 711 at 0.32 km
  - Abstellanlage Herdern / Lagerplatz Hardhof at about 1.1–1.3 km
- **Road access is good** [OSM]:
  - Hohlstrasse (tertiary) runs 0.23 km away
  - motorway junction "Zürich Altstetten" (ref 2) at **1.05 km**, "Hardturm" (ref 3) at **1.28 km**
  - Limmattaler Kreuz at 4.2 km
  - Truck access is fine **north of the tracks**. The S2 point itself is reached through residential streets.
- **Recommendation: move the main hub to about 47.3950 / 8.4840** (industrial landuse, Vulkanstrasse/Hohlstrasse). The plausibility then becomes good: industrial zone, rail-adjacent, motorway at about 1 km, and a natural western CST portal.
- **What the move does to cost** [CALC/OSRM]. The road distance between the two candidate points is 2.26 km for 0.6 km straight-line, because of the track barrier. Outbound km to customers is shorter (5.9 vs 6.4 km on average), but inbound is longer (6.8 vs 5.6 km, one-ways).
  - At 300 EUP/day the moved site is **better**: a1 73.8 vs 77.6 CHF/EUP.
  - At 62.5 EUP/day it jumps to 106.9. That is a dispatch-slot artefact (next point).

### Micro-hub HB/Sihlpost–Lagerstrasse (47.3775, 8.5330): plausible only as a small car-park or arcade unit
- **What the coordinate is.** Nominatim gives **Lagerstrasse 33, Kreis 4** (a bakery shop).
- **There is no industrial or railway landuse within 350 m** [OSM]. The railway landuse (HB track field) starts at **1.5 km**, by Langstrasse/Hardbrücke (way 32858296).
- **Neighbours within 150 m** [OSM]:
  - Sihlpost (commercial, 6 levels) at 0.17 km
  - office blocks of 5–10 levels (Europaallee)
  - **apartment buildings at 54 m (4 levels), 105 m and 147–154 m (5–8 levels)**
  - **schools**: Sihlhof (7 levels) at 0.10 km, Pestalozzianum at 0.11 km, PHZH
  - the Kasernenwiese park
  - This is a dense mixed-use, residential-plus-education area.
- **Space options** [OSM]:
  - Underground "City Parking" (City Parkhaus AG, **620 spaces**) at 0.27 km
  - another public underground car park at 0.12 km
  - private surface lots at 0.2–0.26 km
  - A 50–120 m² micro-depot on a car-park level is physically plausible. It needs about 2.3 m headroom: fine for bikes, and tight for 3.5 t vans with a box body.
  - Rail arches: none are mapped at the site. The SBB viaduct arches (Viaduktstrasse, Kreis 5) are about 1.5–2 km away and outside the 2.5 km satellite logic for Kreis 1/8.
- **A1 implication: the funicular terminal would sit under this block.** An underground CST station with a vertical lift into a car-park level is the only way to get there. That is a major civil-engineering item, not a lease.
- **Access constraints within 1.5 km** [OSM]:
  - 277 `highway=pedestrian` segments: Bahnhofstrasse, Niederdorf, Altstadt lanes.
  - Old-town delivery windows are tagged `motor_vehicle:conditional = delivery @ (05:00-12:00)` (Münsterhof, Predigerplatz, Zähringerplatz, Oetenbachgasse), `delivery @ (05:00-11:00)` (Seidengasse) and `delivery @ (05:00-19:00)` (Untere Zäune).
  - The Langstrasse quarter has night car bans `no @ (22:00-03:00)` (Dienerstrasse, Reishauerstrasse, Marstallweg).
  - 203 ways are tagged `access=no` and 79 `motor_vehicle=no`.
  - **Consequence:** the model's pre-07 window from 04:30 is not legal for vans in the Altstadt pedestrian zones, where deliveries are allowed only from 05:00. Cargo bikes are less affected (cycling is usually allowed, though not on every pedestrian street). Gessnerbrücke and Kasernenstrasse are one-way next to the site, which the OSRM routing already reflects.
- **Night noise**: hub staff are on shift from **02:15** (model). Roll-container unloading 54 m from apartments and next to schools needs an enclosed, underground handling area (car-park level). A street-side swap box would not do (a2: a reefer unit running all night next to apartments). Night work also needs an ArG permit [CST rules].

## 2. Real distances [OSRM]
One table call per profile over 52 points: 2,578 pairs above 0.3 km straight-line.

| | Car (van/truck) | Bike (FOSSGIS routed-bike) | S2 assumption |
|---|---|---|---|
| Detour factor, distance-weighted, hub→customer | **1.39** | **1.35** | 1.3 / 1.2 |
| Detour factor, distance-weighted, customer→customer | 1.38 | 1.31 | |
| Mean / median pairwise | 1.46 / 1.36 | 1.35 / 1.33 | |
| Mean from Altstetten / from micro-hub | 1.51 / 1.52 | 1.35 / 1.43 | |
| Altstetten ↔ micro-hub | 5.12 km (3.99 straight), 8.9 min free-flow | 5.67 km | |
| Mean OSRM free-flow speed | 31 km/h (not used) | 13.7 km/h | van 20, bike 14 km/h |

**How the model was fed** [ASSUMPTION/CALC]. `evaluate_location` has no matrix input, so `p2_runs.py` replaces `s2_model._matrices` and `assign_customers` at runtime:
- **Base 48 customers**: the real OSRM km.
- **Synthetic scaled clones**: straight line × 1.39 (car) or × 1.35 (bike).
- **Shuttle**: 5.12 km.
- **Times** still use the S2 urban speeds. OSRM's free-flow 31 km/h ignores kerb search, signals and 30-zones.

**Bikes do NOT get shorter paths in Zurich here.** The bike profile is only 3 % shorter than car per km of straight line, and from the micro-hub it is worse (1.43), because of the HB track barrier and the pedestrian zones. S2's 1.2 was optimistic.

## 3. Results (CHF/EUP, full-cost basis; road = status-quo 18 t diesel per shipper [CST via road_model])

### Base case, 62.5 EUP/day, 3 shippers, 48 addresses
| Case | Hub | Last mile | Shuttle | **Chain excl. MH** | Road | **Max main haul** | Lead time chain/road h | Bike share | LM km/day | CO2 LM / road kg/EUP | Veh bike/van/truck | Hub staff + drivers |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a1, S2 factor 1.3 (reproduction) | 26.5 | 72.9 | – | 99.4 | 104.5 | 5.1 | 2.91 / 3.19 | 5 % | 184 | 0.81 / 14.0 | 2/5/3 | 2 + 10 |
| **a1, OSRM** | 26.4 | 70.5 | – | **96.9** | 104.5 | **7.6** | **3.03 / 3.19** | 5 % | 198 | 0.90 / 14.0 | 2/4/3 | 2 + 9 |
| **a2, OSRM** | 23.9 | 70.5 | 13.7 | **108.2** | 104.5 | **−3.7** | 3.55* / 3.19 | 5 % | 250 (incl. 51 shuttle) | 1.18 / 14.0 | 2/4/3 | 1.5 + 9 |
| Single Giesshübel, OSRM | 20.0 | 60.4 | – | **80.4** | 104.5 | **24.1** | 3.30 / 3.19 | 2 % | 184 | 0.76 / 14.0 | 2/3/3 | 1.5 + 8 |
| Single Altstetten, OSRM | 18.4 | 61.8 | – | 80.2 | 104.5 | 24.3 | 3.28 / 3.19 | 2 % | 202 | 0.92 / 14.0 | 1/2/4 | 1 + 7 |

\* The a2 lead time excludes the overnight hold. For the 13 pre-07 satellite EUP the real lead time is about **+8 h** (box positioned around 21:00).

- **Real roads hurt the single Giesshübel hub most** (72.6 → 80.4) and P2 least (99.4 → 96.9; within solver noise). The S2 gap of "one hub vs P2 a1" shrinks from about 25 to **about 16.7 CHF/EUP**.
- **Solver noise** (OR-Tools time limit 1/2/4 s): a1 95.6/96.9/96.9, a2 106.9/108.2/108.2, single 80.4. So noise is ±1.5 at base, and about ±3–4 at 300 EUP. Example: two a1 runs at 300 EUP with only rent changed came out at 77.6 and 73.1.

**The base satellite (a1)** [CALC]:
- **Volume and customers**: 29 EUP/day (pre-07 13, early 14, morning 2), 21 customers.
- **Fleet**: 1 bike + 4 e-vans.
- **Staff and space**: 1 worker, 02:15–10:00. Area 118 m².
- **Cost**: hub cost CHF 831/day, i.e. **28.6 CHF per satellite EUP**. Staff alone is CHF 297/day.
- **The main hub at Altstetten**: 33.5 EUP, 1 bike + 3 trucks.

### Volume sweep (OSRM)
- 20 EUP/day means the café chain only (as in S2).
- 100–1,000 EUP/day use S2 `scale_customers` (clones 0.3–0.9 km away) [ASSUMPTION S2].

| EUP/day | a1 chain → max MH | a2 chain → max MH | Single Giesshübel | Single Altstetten | a1 − best single |
|---|---|---|---|---|---|
| 20 | 123.3 → −21.4 | 121.3 → −19.4 | 91.2 → 10.7 | 91.6 → 10.3 | +32.1 |
| 62.5 | 96.9 → 7.6 | 108.2 → −3.7 | 80.4 → 24.1 | 80.2 → 24.3 | +16.7 |
| 100 | 85.4 → 20.8 | 96.9 → 9.3 | 82.7 → 23.6 | 93.2 → 13.0 | +2.7 |
| 300 | 77.6 → 27.2 | 87.2 → 17.7 | 78.2 → 26.7 | 80.1 → 24.7 | −0.6 |
| 1,000 | 75.1 → 29.4 | 84.7 → 19.8 | 78.4 → 26.1 | 79.4 → 25.1 | −3.2 |

- **a1 beats the best single hub from about 270 EUP/day** [CALC, linear interpolation; band 150–350 given the noise]. S2 had about 280, so this confirms it.
- **a2 never beats a single hub.** It stays +6 to +9 CHF/EUP worse at 300–1,000.

**Other metrics at 300 EUP/day (a1)** [CALC]:
- **Fleet**: 10 bikes, 24 vans, 8 trucks.
- **Satellite**: 155.5 EUP, 2 workers.
- **Lead time**: 2.93 h vs road 3.16 h. Staff: 5 hub workers + 42 drivers/riders.
- **CO2 and bike share**: last-mile CO2 0.50 kg/EUP vs road 14.1 kg/EUP; bike share 8 %.
- **Moved Altstetten site**: 73.8 → max MH 31.1, the best P2 number found.

## 4. Site-specific sensitivities (62.5 EUP/day unless noted, OSRM)
| Change | a1 chain / max MH | a2 chain / max MH |
|---|---|---|
| Base | 96.9 / 7.6 | 108.2 / −3.7 |
| Micro-hub rent 150 / 190 / 260 CHF/m² [CST range] | 96.0 / 96.4 / 97.3 (MH 8.5 / 8.1 / 7.3) | 107.4 / 107.8 / 108.5 |
| Satellite 50 m² (car-park bay), 1 worker | 96.5 / 8.0 | |
| Satellite 0.5-shift minimum | 96.9 (no change: the model needs ≥1 worker per unloading point) | |
| Satellite 200 m² lease | 98.1 / 6.5 | |
| **Satellite 2 workers (no lone night work)** | **102.2 / 2.3** | |
| **Min 2 staff at both hubs** | **105.8 / −1.3** (single Giesshübel 82.4 / 22.2) | |
| **Satellite radius 1.5 km** (11 customers, 15 EUP) | **92.8 / 11.7** | 99.0 / 5.5 |
| Satellite radius 3.5 km (33 customers, 44 EUP) | 97.0 / 7.5 | 108.7 / −4.2 |
| Radius at 300 EUP: 1.5 / 2.5 / 3.5 km | 80.9 / 77.6 / 77.1 | |
| Micro rent 260 at 300 EUP | 73.1 (in the noise; rent ≤0.5 CHF/EUP) | |
| **Stop time +5 min** | **109.9 / −5.4** (single 90.9 / 13.7) | 119.5 / −15.0 |
| Urban speeds ×0.8 | 109.0 / −4.4 (single 94.4 / 10.1) | |
| **No vehicle reuse (min paid 6.67 h)** | **118.4 / −13.8** (single 100.5 / 4.0) | |
| Van/bike dispatch slots 75 min instead of 60 | 95.0 / 9.5 | |
| Altstetten moved to OSM industrial land (60-min slots / 75-min slots) | 106.9 / 97.4 | 118.5 |
| Tunnel factor 1.15 → 1.5 → 2.0 (funicular km 54.6 → 56.0 → 58.0) | cost unchanged; lead time 3.03 → 3.05 → 3.08 h | – |

**The satellite's size, radius and rent**
- **Smallest viable satellite: about 50–120 m² on a car-park level with 1 night worker.** Rent is irrelevant: 150 → 260 CHF/m² moves the result by only 1.3 CHF/EUP.
- **Staffing is the satellite's minimum cost.** At base the worker costs about 10 CHF per satellite EUP, and a second worker (lone-work rule) eats 5.3 CHF/EUP of the 7.6 headroom.
- **The satellite pays off when it is either very small or big.** At pilot volume a **1.5 km radius is best** (92.8): the satellite keeps only the densest Kreis 1/4 drops. At 300 EUP, 2.5–3.5 km is best.

**Fragility (red flag).** The 60-min van dispatch slot plus the 4 h minimum pay make the result jump by up to ±10 CHF/EUP on small km changes. Example: moving Altstetten 0.6 km costs +10 with 60-min slots but only +2.4 with 75-min slots. Treat any P2 figure at 62.5 EUP/day as about ±5 CHF/EUP.

### a2 evening pre-positioning (not costed in S2 beyond the truck trip) [ASSUMPTION/CALC]
The satellite's pre-07 volume is 13 EUP/day. Pre-positioning it means a reefer swap box parked at the micro-hub from about 21:00. Daily costs:

| Item | CHF/day |
|---|---|
| Second reefer swap body in rotation (about CHF 1,000/month) | 40 |
| Shore power, about 15 kWh | 4 |
| Overnight security and insurance | 8 |
| Earlier order cut-off plus a second pick wave at the consolidation hub (0.5 h at 36.51 [CST]) | 18 |
| Chilled F&V shrink, +8 h | 10 |
| **Total** | **CHF 81/day** |

- That is **+6.2 CHF per pre-07 satellite EUP**, or +1.3 CHF/EUP on the total. Max main haul for a2 becomes **about −5.0**.
- **A chilled-storage need appears.** A plug-in reefer box (3–5 kW unit) has to run all night 54 m from apartments, a noise conflict. Otherwise the micro-hub needs a cold room of about 15–20 m² (≥200 CHF/m² cold rent [CST]).
- **The alternative of e-vans as a night shuttle** (3.5 t, no ban): 6 trips at 2.5 EUP cost **CHF 714/day = 55 CHF per pre-07 EUP**, which is far worse.

### Funicular extra km (a1)
- **Extra length**: the terminal adds **4.6 km** of tunnel (1.15 × 3.99 km), or 4.0–8.0 km at tunnel factor 1.0–2.0.
- **Lead time**: transit is +7.7 min for the satellite flow. The chain lead time is still **3.03 h vs road 3.19 h**.
- **Main haul**: 46 % of the EUP travel 9 % more tunnel km. If main-haul cost scales with km, a1's allowance has to cover about 4 % more tunnel-km per average EUP.

## 5. Answers to `what_to_test`

### a1 vs a2: is a funicular station worth it compared with a road shuttle plus a third handling step?
**Operationally yes, always.**
- a1 is cheaper by **11.3 CHF/EUP** at 62.5 EUP/day, 11.5 at 100, and 9.6 at 300–1,000 [CALC]. The pre-positioning cost adds 1.3 to that.
- a2 is also 0.5 h slower on average and about 8 h slower for café goods.
- a2 never reaches a positive margin at pilot scale, and it never beats a single hub at any volume.

**Infrastructure: no, unless system volume is high.**
- The saving is worth CHF 0.21 M/yr at 62.5 EUP/day and CHF 0.86 M/yr at 300.
- The extension (4.6 km tunnel plus an underground inner-city terminal) has an annuity of about **CHF 6–12 M/yr**. That assumes 30–60 MCHF/km plus a 20–40 MCHF station, 3 %, 50 y [ASSUMPTION, generic urban tunnel figures, not CST data].
- **Break-even is about 1,800–4,300 EUP/day** through the HB terminal [CALC].
- **What follows**: a1 only makes sense if the CST line goes to the HB anyway, for other customers. As a dedicated spur for this gastro use case it does not pay. a2 is the only option that needs no new station, and it is uncompetitive.

### How small can the satellite be?
- **Minimum**: 1 night worker per unloading point, 50–120 m² (a car-park level, the City Parking area, or units at Europaallee), at a rent of 150–260 CHF/m². Rent has an effect of ≤1.3 CHF/EUP.
- **Staff is the binding minimum.** A 2-person rule takes the a1 margin to 2.3 CHF/EUP.
- **Below about 15 EUP/day** (e.g. 20 EUP/day, café chain only) the satellite costs **+32 CHF/EUP** against a single hub and is not viable.

### Bike share and km saved in Kreise 1/4/5/8
These Kreise take 27 of the 62.5 EUP; 16 of those come from the satellite (base, OSRM) [CALC]:

| Case | Bike share of Kreis 1/4/5/8 EUP | Motor km attributable to those Kreise |
|---|---|---|
| **a1** | **9 %** (2.5 EUP) | **55 km/day** |
| Single Altstetten | 2 % | 75 km/day |
| Single Giesshübel | 4 % | 54 km/day |

- **So P2 saves about 19 motor-km/day (−26 %) against the Altstetten single hub, but nothing against a central single hub.**
- **The overall bike share stays at 5 % at base and 8–11 % at volume.** The reasons: café drops of 2 EUP do not fit a 1-EUP bike, the measured bike detour is 1.35, and van economics win under the 4 h minimum.
- **a2 adds 51 shuttle km/day.**

## 6. Verdict
| Criterion | a1 (funicular-fed) | a2 (shuttle-fed) |
|---|---|---|
| Cost (pilot 62.5 EUP/day) | **4/10**: +16.7 vs the best single hub. Margin 7.6 CHF/EUP | **2/10**: margin −3.7 to −5 |
| Cost (≥300 EUP/day) | 7/10: par to −3 CHF/EUP vs single, margin 27–31 | 4/10 |
| Feasibility | **3/10**: an underground CST terminal beneath a mixed-use block in Kreis 4 (apartments at 54 m, schools at 100 m). A car-park-level micro-hub is OK | 5/10: a surface micro-depot is feasible, but the overnight reefer box in Kreis 4 is a noise and security issue |
| Risk (10 = low) | **3/10**: dominated by the extension capex, and the margin collapses with 2-person staffing, +5 min stop time, no vehicle reuse, or slot thresholds | 3/10 |

**Recommendation**
1. Use **S1 with a single central hub** (Giesshübel) for the pilot.
2. Keep the HB micro-hub as a **phase-2 satellite (≥270 EUP/day)**, and only if the CST line reaches the HB for other reasons.
3. In the meantime, test a **1.5 km "Kreis 1/4 only" bike micro-depot** in the City Parking car park, fed from the main hub by **e-vans during the day**, not the pre-07 wave. That needs a separate run.
4. **Move the Altstetten point north of the tracks** (47.3950 / 8.4840).
