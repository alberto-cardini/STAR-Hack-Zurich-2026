# S1 "ONE HUB": one distribution hub for the whole city of Zurich

Files in this folder:
- `s1_model.py`: the parametric model. It contains `evaluate_location()`, the multi-trip OR-Tools VRPTW tour builder, the road benchmark on the same customers, and the report generator.
- `customers_base.json`: 56 customers placed on real OSM nodes in Kreise 1–8.
- `candidates.json`: 3 candidate sites.
- `results_*.csv` / `results_s1_*.json`: output of `python s1_model.py [base|bundling|breakeven|sensitivity]`.
- `_osm/`: the Overpass extract and the customer builder script.
- `_prev_detour1.3/`: the previous run with detour factor 1.3, kept for reference.

Tags: **[CST]** data pack, imported through `work/01_data/road_model.py` and `hub_model.py` (no number is re-typed); **[CALC]** derived; **[ASSUMPTION]** our own, with the reason given in `s1_model.py` (dicts `P`, `FLEET`).

**Cost basis: FULL COST on both sides.** That means ASTAG vehicle rates incl. driver, 4_Handling section A "excl. building" plus rent counted separately, and staff at CHF 36.51/h. The road benchmark carries congestion 7.28 %, off-hours +50 % of the hourly rate (22–07) and chilled +20 %. **Our e-vans, e-trucks and hub staff carry exactly the same surcharges** (default `offhours_mode="citytrans"`). The `legal` mode (+10 % night supplement for drivers, 23–06) switches both sides together.
All figures are CHF per EUP excl. VAT. 1 EUP = 1 CST container = 2 roll containers.

## 0. Headline (base: 3 shippers, 55 EUP/day, 44 stops, 1.25 EUP/stop, 44 % chilled, detour 1.5)

| | A Herdern (city edge) | B HB/Sihlpost (inner city) | C Leutschenbach (north edge) |
|---|---|---|---|
| Hub (handling, staff, space, infra) | 20.2 | 21.6 | 20.6 |
| Last mile (e-vans / 18 t e-truck) | 43.2 | 39.6 | 55.2 |
| **CST chain excl. main haul** | **63.4** | **61.2** | **75.8** |
| Road, same customers (18 t diesel, own trucks per shipper) | 135.6 | 135.6 | 135.6 |
| **Max allowable main haul [CALC]** | **72** | **74** | **60** |
| Lead time, hub chain JIT avg (road 2.6 h) | 2.6 h | 2.2 h | 3.3 h |
| Fleet (drivers) | 4 e-vans + 1 e-truck (5) | 5 e-vans (5) | 4 e-vans + 2 e-trucks (6) |
| Last-mile CO2 (road 19.2 kg/EUP) | 0.55 kg | 0.46 kg | 0.83 kg |
| Night-noise risk (see candidates) | low–medium | **high** | medium–high |

Solver noise is about ±4 CHF/EUP (GLS with a time limit). **A and B are equivalent within that noise. C is clearly worse** (+12 CHF, from longer stems across Milchbuck).
**Recommendation: A (Herdern, city edge).** It costs about the same as the inner city, has lower rent, can take an 18 t e-truck at the dock, and it is the only site where night operations next to housing are not a show-stopper.

Why road is so expensive here: **the customer mix is the hub's home ground.** It is mostly small chilled drops of 0.5 EUP, and the café flow is pre-07:00. A diesel truck cannot leave the consolidation hub before 05:00 (night ban), so it makes only about 3 drops before 07:00. Road costs per shipper are café CHF 131/EUP, F&V CHF 177/EUP and gastro CHF 97/EUP.

## 1. Operating concept

**Flow and handling steps counted explicitly (rule 5).** The road chain loads at the consolidation hub and then unloads at the customer. The CST/S1 chain:

| # | Step | Counted where | Cost (base) |
|---|---|---|---|
| 0 | Load the CST container at the consolidation hub | inside main haul (the road truck is loaded there too, so it cancels) | – |
| 1 | Funicular 50 km, 83 min, plus 5 min transfer to the hub terminal | main haul (variable) | – |
| 2 | **Unload the CST container** → place it directly in the tour lane (EUP with an e-pallet truck, or 2 roll containers pushed) | hub handling step 1 | 3.28 rate excl. personnel + 1.4 staff ≈ **5.0** |
| 3 | **Tour lane → vehicle** (loading) | hub handling step 2 | ≈ **5.0** |
| (3b) | optional: put chilled goods away in a cold room and retrieve them later | +1 movement × chilled share | +2.4 (sensitivity) |
| 4 | Unload at the customer | inside stop time (same as road) | – |

The base case therefore has **2 handling steps** per EUP. No picking is done at the hub, because shippers pre-pack per drop (EUP or roll container labelled per stop) at the consolidation hub.
Chilled goods: tour lanes sit inside a cold zone (≥ CHF 200/m² [CST]), and chilled handling carries a +20 % surcharge.

**Load carriers and transfer cost from the CST container** (cost basis, from `hub_model` rates; personnel bottom-up at 2 min per move and 70 % utilisation):

| Carrier | Unload container | Load vehicle | Transfer total | Use |
|---|---|---|---|---|
| EUP (e-pallet truck) | 5.0 | 5.0 | **10.0** | café 2-EUP drops, gastro beverages, 18 t tours |
| Roll container (2 per container, pushed) | 5.0 | 5.0 | **10.0** per EUP-eq | F&V and small drops; nestable empties go back in the same container |
| Micro-hub box (4 per EUP-eq, lifted by hand) | 7.6 | 6.8 | **14.3** | only for cargo bikes or unattended drop boxes |
| EUP, automated discharge (0.5× rate, 1 min) | 2.5 | 5.0 | **7.5** | target design for the hub terminal |

**Vehicles** [CST rates; ASSUMPTION capacities]:
- **E-van 3.5 t:** 4 floor positions but only 0.85 t payload [CST], so 2.5–3.5 EUP per trip. It is the workhorse, does 3–4 trips per shift and has no night ban.
- **18 t e-truck:** 15 EUP with a multi-temperature partition, 05:00 earliest (the ban applies to e-trucks too). It is used for one long run of 11 drops (gastro + F&V) from 05:50.
- **E-cargo bike:** 1 EUP / 250 kg; cost [ASSUMPTION] is a CHF 18k bike over 5 years plus the rider at CHF 36.51/h, about CHF 40/h. **The solver almost never chooses it.** At 300 kg/EUP a bike carries 1–2 roll containers per trip, and a 4 h minimum rider shift for 2–3 short trips costs more than a van. Bikes only pay off for light goods (≤ 125 kg per roll container) in the Altstadt or pedestrian zones, or as a micro-hub shuttle.

**One typical day, site A, 55 EUP** (from the solved plan):

| Time | Hub | Last mile |
|---|---|---|
| 23:00–05:00 | The funicular feeds containers **in tour sequence** (9 EUP/h; 1 unloading point is enough). **1 hub worker** (5.2 h paid) unloads straight into the tour lanes; chilled lanes are in the cold zone. | – |
| 04:45–05:30 | Dispatcher (4 h) and drivers arrive; vans are loaded at 2 loading points. | – |
| 05:15–07:30 | – | **Wave 1, café plus same-address F&V, before 07:00:** 3 e-vans × 2 shops each (05:15, 05:24, 05:40, last drop 06:21), then second trips. 18 t e-truck leaves at 05:52 with 14.5 EUP (11 drops, F&V restaurants and shops). |
| 07:30–10:30 | Returns: empty roll containers, crates and pallets are loaded into CST containers going back. | **Wave 2, gastro 08–11 + F&V 06–10:** 4 e-vans with 2–4 drops each, last drop 10:09. |
| 10:30–12:00 | Cleaning; the space is free for rental or a second use. | Vans charge (AC); afternoon second use is possible (revenue). |

Daily resources: **5 drivers / 22 driver-hours**, 15 trips, 148 km, 1 hub worker plus 0.5 dispatcher, 260 m² staging and 180 m² fleet parking.
Drivers work within ArG/ARV1. Shifts start at 04:45, so only van drivers work before 05:00, and vans ≤ 3.5 t are not subject to the ban. Hub night work 23–05 needs a permit for regular night work.

## 2. TCO per EUP vs road (site A, base): CHF/EUP

| Component | CHF/EUP | Basis |
|---|---|---|
| Unload + load rates excl. personnel (2 movements × 3.28) | 6.55 | [CST] 4_Handling A mid, excl. building |
| Chilled handling +20 % on rates | 0.57 | [ASSUMPTION hub_model] |
| Hub staff bottom-up (5.2 h + 4 h dispatcher × 1.2, +50 % off-hours, +chilled) | 8.63 | [CST] 36.51/h |
| Space, staging 260 m² (blended with cold space ≥ 200) | 2.62 | [CST] rent range, mid 140 |
| Docks, chargers, pallet trucks + fleet parking (yard at 60 % of rent) | 1.81 | [ASSUMPTION hub_model infra_annual] |
| **Hub subtotal** | **20.2** | |
| Last mile, km | 1.64 | [CST] variable rates |
| Last mile, time (driver ≥ 4 h shift + vehicle hours) | 29.2 | [CST] fixed rates; driver share 65 % |
| Chilled +20 % of vehicle tariff (trips carrying chilled goods) | 5.14 | [CST] market surcharge, same as road |
| Off-hours +50 % of hourly rate before 07:00 | 4.74 | [CST] same as road |
| Congestion 7.28 % | 2.97 | [CST] same as road |
| **Last mile subtotal** | **43.7** | |
| **Total excl. main haul** | **63.4–63.9** | (two solver runs) |
| Road benchmark, same 56 customers | **135.6** | `road_model.road_tour`, per shipper, own trucks |
| **Maximum allowable main haul** | **≈ 72 CHF/EUP** | = 135.6 − 63.4 |

Market-basis cross-check: staff at CHF 94/h gives a total of 77.0 and a max main haul of 58.6. A carrier margin on the road side was not added there, so this is conservative.

**Lead time.** Measured from loading at the consolidation hub to unloading at the customer, just-in-time:
- **Hub chain:** 92 min funicular plus transfer, unload and load, then the tour. Average **2.6 h at A, 2.2 h at B, 3.3 h at C**.
- **Road:** 2.6 h.
- With a planned 1 h buffer in the hub, the chain takes 3.2–3.6 h.

What matters operationally: **the café goods arrive by 06:00–06:20 instead of the 05:55–07:00 a road truck can manage**, and all 10 shops are served before 07:00 by 3 vans. Road needs 4 chilled 18 t trucks. Latest cut-off at the consolidation hub for wave 1 is about **03:30**, versus about 04:45 for road truck loading.

## 3. Bundling effect (1 → 2 → 3 shippers; 20 → 55 → 100 → 300 EUP/day)

Each row is solved by OR-Tools. The road benchmark changes with the customer mix (each shipper sends its own trucks).

| Case | EUP/d | Stops | EUP/stop | Hub A / B / C | Last mile A / B / C | **Chain A / B / C** | Road | **Max main haul A / B / C** |
|---|---|---|---|---|---|---|---|---|
| 1 shipper (café, 10 shops × 2 EUP, pre-07) | 20 | 10 | 2.0 | 35.8 / 39.2 / 36.1 | 48.1 / 51.8 / 58.5 | **83.9 / 90.9 / 94.6** | 131.4 | **47.6 / 40.5 / 36.9** |
| 2 shippers (+ F&V, 4 shared addresses) | 38 | 32 | 1.19 | 24.4 / 26.8 / 25.4 | 52.3 / 50.5 / 60.8 | **76.7 / 77.3 / 86.2** | 152.9 | **76.2 / 75.7 / 66.7** |
| 3 shippers (+ gastro, 8 shared addresses) | 55 | 44 | 1.25 | 20.2 / 21.6 / 20.6 | 43.6 / 39.6 / 55.2 | **63.8 / 61.2 / 75.8** | 135.6 | **71.8 / 74.4 / 59.8** |
| 3 shippers scaled [ASSUMPTION synthetic clones ±0.5 km] | 100 | 88 | 1.14 | 18.0 / 19.3 / 18.4 | 47.3 / 45.8 / 57.6 | **65.3 / 65.1 / 76.0** | 130.3 | **65.0 / 65.2 / 54.3** |
| 3 shippers scaled | 300 | 288 | 1.04 | 16.3 / 17.6 / 16.2 | 62.0 / 58.9 / 69.8 (*) | 78.3 / 76.6 / 86.0 (*) | 129.6 | 51.2 / 53.0 / 43.5 (*) |

(*) At 288 stops the solver is time-limited and runs without the fleet-mix search, so these last-mile values are upper bounds. In the detour-1.3 run the same case gave 51.5 / 42.2 / 59.6 (`_prev_detour1.3/`). A realistic 300 EUP/day figure is hub 16–18 plus last mile about 45, i.e. **about 62 CHF/EUP**.

What bundling does:
1. **Hub cost per EUP falls with volume:** 36 → 24 → 20 → 18 → 16. Fixed staff (one night worker plus dispatcher), space and docks get spread over more pallets.
2. **The road benchmark rises when the F&V wholesaler joins** (0.5-EUP chilled drops cost CHF 177 by road). That is where the hub gains most: the max main haul goes from 48 to 76 CHF/EUP.
3. **Last mile per EUP stays roughly flat** (40–50) above about 40 EUP/day. E-vans are payload-limited (0.85 t ≈ 2.5–3.5 EUP per trip), so denser stops help less than larger drops do. Same-address bundling (café + F&V, F&V + gastro) is worth about 4–5 CHF/EUP (sensitivity "no merging").
4. One shipper alone (café, 20 EUP/day) is still cheaper than road (84 vs 131) because of the pre-07 night-ban effect. But it leaves only about 40–48 CHF/EUP for the main haul.

## 4. Break-even (synthetic grid of customers around the city centre, hub at A, one shipper, 50 % chilled, 300 kg/EUP)

Values are the **max allowable main haul in CHF/EUP** (road minus CST chain). The road benchmark uses its own 18 t diesel per this one shipper, with the same window. Cells marked † were solved by the nearest-neighbour fallback (OR-Tools found no plan within 5 s), so they understate the hub. Grid run in parallel, 5 s per solve.

| Window | EUP/stop | spacing 0.5 km, 30 EUP/d | 0.5 km, 100 EUP/d | 2 km, 30 EUP/d |
|---|---|---|---|---|
| pre-07 (05–07) | 0.5 | **282** | **271†** | **222** |
| pre-07 (05–07) | 1.0 | **93** | **63†** | **42†** |
| pre-07 (05–07) | 2.0 | **41** | **38** | **17** |
| pre-07 (05–07) | 4.0 | -4 | -25† | -7 |
| day (06–10) | 0.5 | **80** | **14** | **35** |
| day (06–10) | 1.0 | **17** | **10** | **1** |
| day (06–10) | 2.0 | **11** | **10** | **7** |
| day (06–10) | 4.0 | **8** | -22† | -3 |

Break-even conditions (hub competitive = max main haul ≥ 0; attractive = ≥ about 30 CHF/EUP):
- **EUP per stop: the hub wins at ≤ 2 EUP per stop. At 4 EUP per stop it is at break-even or worse (−25 to +8).** At 4 EUP per stop the direct 18 t truck is already efficient (road CHF 55–69), and the hub's 2 extra handlings plus payload-limited vans cannot catch up.
- **Delivery window: pre-07:00 is the strongest lever.** The night ban caps a road truck at about 3 drops, so the max main haul is 17–41 at 2 EUP per stop, 42–93 at 1 EUP and over 200 at 0.5 EUP. In a day window the hub only breaks even at 1–2 EUP per stop (max main haul 1–17). It pays clearly only for 0.5-EUP drops (35–80).
- **Distance between stops: going from 0.5 km to 2 km costs 25–60 CHF/EUP of max main haul at small drops.** The hub needs a dense catchment, roughly ≤ 1 km between neighbouring stops. Road is less sensitive, because its cost is dominated by the 2 × 50 km line haul.
- **Daily volume: about 30–40 EUP per day is the minimum** for one hub (hub fixed cost 36 CHF/EUP at 20 EUP/d, 20 at 55, 16 at 300). Above that, volume helps only through the hub cost. The last mile per EUP is set by van payload, not by density.
- The real customer mix (section 0) sits at 1.25 EUP/stop with 40 % of EUP before 07:00, inside the winning zone. That gives a max main haul of about **60–75 CHF/EUP**.

## 5. Sensitivity (site A, 3 shippers, 55 EUP/day; total = chain excl. main haul; max MH = road − total)

| Case | Chain excl. MH | Road | **Max main haul** |
|---|---|---|---|
| **Base** | 63.4 | 135.6 | **72.2** |
| Staff CHF 94/h (market) | 77.0 | 135.6 | 58.6 |
| Handling level low / high (section A range + hub assumptions) | 55.6 / 81.3 | 135.6 | 80.0 / 54.3 |
| Market-basis handling rates | 63.8 | 135.6 | 71.8 |
| Container unload 4 min (manual, lift) / 1 min (automated) | 66.2 / 62.1 | 135.6 | 69.4 / 73.5 |
| Rent 260 / 110 CHF/m² | 66.2 / 62.9 | 135.6 | 69.4 / 72.7 |
| Off-hours at legal +10 % (both sides) | 57.6 | 122.5 | 64.9 |
| Chilled via passive insulated covers (CHF 2/EUP) instead of +20 % vehicle surcharge | 58.8 | 135.6 | 76.8 |
| **Vehicles charged full day (no second use of the fleet)** | 70.1 | 135.6 | 65.5 |
| Minimum driver shift 6 h | 69.2 | 135.6 | 66.4 |
| Travel time × 1.3 (both sides) | 66.8 | 175.7 | 108.9 |
| Detour factor 1.3 / 1.7 | 62.4 / 66.9 | 135.6 | 73.2 / 68.7 |
| No e-truck / vans only | 67.3 / 69.6 | 135.6 | 68.3 / 66.0 |
| Road = 18 t electric | 63.4 | 130.1 | 66.7 |
| **Main haul distance 30 / 75 km** | 63.4 | 100.5 / 200.1 | **37.1 / 136.7** |
| No same-address merging of shippers | 68.8 | 135.6 | 66.8 |
| Extra put-away move for every chilled EUP | 65.9 | 135.6 | 69.7 |
| Dispatcher 8 h/day | 66.9 | 135.6 | 68.7 |

Reading:
- The chain is robust: **the max main haul stays at 54–80 CHF/EUP** across all cost-side assumptions.
- The largest swings come from distance (road +2.2 CHF/EUP per km for this pre-07, small-drop customer mix), the handling level, and staff basis (market).
- Bundling at the same address and second use of the fleet are each worth about 5–7 CHF/EUP.

## 6. Hub position: city edge vs inner city (handbook question)

- **Inner city (B)** has the shortest stems: last mile 39.6 vs 43.2. Rent costs +1.4 CHF/EUP (225 vs 140 CHF/m²). With 55 EUP/day the two effects cancel, and **cost is equal within the noise**. B has the best lead time (2.2 h) but runs vans only: no 18 t at the dock, so more trips (19 vs 15).
- **City edge, west (A):** an e-truck can take the long multi-drop run, the hall can be big and cheap, it is rail-connected, and housing is 300–600 m away.
- **North edge (C):** +12 CHF/EUP and +0.7 h lead time, because every tour crosses Milchbuck/Bucheggplatz. It is only sensible if demand moves north (Oerlikon, Kreise 11/12, airport).
- Distance to the customers is worth more than rent. Every km of extra stem costs about 2–3 CHF/EUP, while 100 CHF/m² of rent costs about 2 CHF/EUP at 55 EUP/day, and less at higher volume.
- The deciding factor between A and B is **not cost but permits.** Night container handling at B is next to Europaallee housing, which is only possible fully underground.

## 7. Additional revenue streams [ASSUMPTION, order of magnitude]

| Stream | Basis | Potential |
|---|---|---|
| Returns and empties: roll containers, crates, pallets back to the consolidation hub in empty return containers | the funicular runs empty inbound; handling 1 move ≈ CHF 5 cost vs market CHF 7 | CHF 2–4 per returned EUP; it also removes the shippers' own empty runs |
| Load-carrier pool and cleaning (roll containers, insulated covers) | rental per cycle | CHF 1–3 per cycle |
| Space rental in the afternoon / day buffer stock for shippers | 260 m² staging is idle 11:00–22:00 | 50 % of staging rent, ≈ CHF 18k/yr at A |
| Second use of the fleet in the afternoon (parcels, municipal services, catering) | vans idle after 10:30 | worth 6.7 CHF/EUP vs the "full-day" case |
| Premium for pre-07:00 and zero-emission delivery (café chains, Altstadt) | road charges +50 % off-hours or CHF 80 for "by 08:00" | shipper pays part of the CHF 70+ saving |
| City: fewer trucks | 9 diesel truck tours → 1 e-truck + 4 e-vans; 19.2 → 0.55 kg CO2/EUP last mile | basis for a city subsidy or slot privileges |

## 8. Risks

1. **Night noise and permits.** Container discharge happens 23–05. B is next to housing; C sits in a zone converting to housing. Use indoor docks, e-vehicles only, no reversing beepers.
2. **Van payload of 0.85 t [CST]** caps vans at 2.5–3.5 EUP. It is the key cost driver. A 4.25 t e-van class (Swiss category B allows e-vans up to 4.25 t [ASSUMPTION, check]) would cut last-mile cost markedly. Not modelled.
3. **Fixed hub staff at low volume.** At 20 EUP/day the hub costs 35 CHF/EUP. Start with 2+ shippers.
4. **Fleet utilisation.** Without a second use of the vans in the afternoon, cost rises by 7 CHF/EUP.
5. **Funicular sequencing and reliability.** The hub buffers overnight, so a 1–2 h outage before 03:30 is tolerable. Later outages break the café wave. Fallback: a road truck from 05:00.
6. **Model limits.** Distances are straight line × 1.5 (no road network). GLS noise is ±4 CHF. The 300 EUP case is solved with less optimality. CO2 of the main haul is not included. The customer set is synthetic.
