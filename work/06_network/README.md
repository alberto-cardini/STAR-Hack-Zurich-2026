# 06_network: road vs CST per product, funicular occupancy, backhaul, second use of the fleet

Engine: the team's `work/modello1/model` (OR-Tools VRPTW, COST basis), imported read-only. Nothing in modello1 was edited.
Food flows (bakery chain, F&V wholesaler, gastro supplies) were added as extra product configs on modello1, using the
customer points of `work/02_scenarios/S0/customers_base.json`.
Tags: [CST] data pack · [ASS] our assumption · [CALC] model output. All money CHF per EUP excl. VAT, main haul excluded.
**Contains CST data pack values: keep the repo and the demo private.**

Files
- `net_model.py` → `results/network.json`, `results/products.csv`, `results/hub.json`: one network hub for all six flows, per-product road (best and 18 t ref) vs CST, returns, backhaul, fill rates, hourly funicular demand.
- `fill_variants.py` → `results/fill_variants.json`: pharmacy window and fleet levers.
- `triangle.py` → `results/triangle.json`: morning fleet hours and the intra-city meal triangle (second use).
- `demo/index.html`: the partner demo (artifact "CST network occupancy"); `demo/data.json` is the data it embeds.

Run: `python3 net_model.py && python3 fill_variants.py && python3 triangle.py` (≈ 3 min, needs ortools; paths to modello1 at the top of net_model.py).

## 1. Model check of modello1 (do not trust the headline numbers until these are settled)

| # | Severity | Where | Issue | Suggested fix |
|---|---|---|---|---|
| 1 | High | chain.py:211, params.py:171 | Restock revenue = 50 CHF per delivery, the Swiss Post "2 h window" **market price**, added into the **COST**-basis daily margin (rule 6: one basis). It is also a surcharge, not a full freight price. | Keep restock in the PRICE basis or show it as a separate revenue line; never add it to the COST margin. |
| 2 | High | chain.py:84-86 (one trip per vehicle per wave) | With a 2 h window every vehicle makes one trip: pharmacy CST = 8 e-trucks at 42 % fill, road = 8 diesel 18 t trucks. Vans never win because 20 would be needed. Both chains are inflated, and fill rates are an artefact of the shortcut. | Multi-trip (re-use vehicles inside a wave) or a wider window; see fill_variants (05:00-08:00: fill 56 %, CST −7 CHF/EUP). |
| 3 | High | params.py:187 `handling_cost_move`, chain.py:218 | Hub staff = minutes × 36.52 CHF/h with no utilisation, no minimum shift, no dispatcher: pharmacy hub staff = 0.7 FTE. S0/S1 found fixed staff (night worker + dispatcher, 3-4 h minimum shifts) worth 8-30 CHF/EUP at 20-55 EUP/day. CST cost is understated at small volume. | Add a minimum paid shift and a dispatcher, as in S0/S1 (`min_staff_shift_h`, `dispatcher_h_per_day`, utilisation 0.70). |
| 4 | Med | chain.py:258-260 | `max_main_haul_all_eup` divides the margin by morning + restock EUP, but restock EUP have no road counterpart; the per-EUP figure mixes two different things. | Report restock as CHF/day only. |
| 5 | Med | params.py:50-51 vs S0/S1 | Night: modello1 COST = legal +25 % on a 60 % driver share; S0/S1 = Citytrans +50 % on the whole hourly rate on both chains. Both are internally symmetric, but the team publishes two different bases. | Pick one for the pitch (the validation threads suggest stating "ASTAG + CST surcharges, symmetric"). |
| 6 | Med | params.py:142 | Circuity 1.3; OSRM checks in 03_locations / 04_validation measured 1.38-1.71 in Zurich. | Use 1.5 or the cached OSRM matrices. |
| 7 | Med | params.py:89, 103 | Parcels and construction road fleet = 18 t only, so "best road" = reference for them. In this run vans were offered as well (net_model) and never chosen, so the effect is nil here; it matters once multi-trip exists. | Always offer vans as road alternative. |
| 8 | Low | params.py:19, 23 | CO₂ of 18 t / 40 t diesel = 3.5-7.5 t proxy (1.191 kg/km); the mobitool docx in the data pack was not read. | Read mobitool v3.1 values. |
| 9 | Low | chain.py:161 | Lead time adds `eup/1800/2` min of "waiting to ship": correct order of magnitude, but containers are loaded per tour sequence, so the real constraint is the departure slot per tour (see occupancy chart: departures pile into 02:00-05:00). | Schedule containers per tour against hourly slots (idea 2). |
| 10 | OK | chain.py:184-185 | Rule 5: unload CST container + 1 movement = 2 steps, both charged; rent excluded from handling (no double count); driver inside the vehicle rate (no double count); +20 % temperature-controlled vehicles on both chains. | – |

Values checked against S0/S1: staff 36.52 CHF/h ✓, handling non-personnel section A mid 3.275 + staff minutes ✓ (no 0.70 utilisation, see #3), congestion 7.28 % ✓, diesel 8 % ✓, chilled +20 % ✓, e-van 0.85 t → 2.5 EUP at 150 kg/RC ✓, funicular 83 min ✓, 1,800/h/direction ✓.

## 2. Per product (one hub for the network: Schlachthofareal, city edge, 130 CHF/m², chosen by modello1) [CALC]

| Flow | Stops | EUP/day | Road best | Road 18 t ref | CST excl. MH | **Left for main haul (best / ref)** | Returns EUP/day | Return cost CST backhaul / separate tour / road | Fill out-back CST | Fill out-back road |
|---|---|---|---|---|---|---|---|---|---|---|
| Pharmacies | 101 | 50.5 | 130.4 | 130.4 | 83.7 | **46.7 / 46.7** | 40.4 (80 %) | 37.1 / 85.0 / 48.1 | 42 % / 34 % | 42 % / 34 % |
| Post offices (parcels) | 36 | 144.0 | 47.6 | 47.6 | 34.9 | **12.7 / 12.7** | 43.2 (30 %) | 19.1 / 47.8 / 9.9 | 80 % / 24 % | 80 % / 24 % |
| Construction (30 % of 337 sites) | 101 | 303.0 | 67.2 | 67.2 | 55.5 | **11.6 / 11.6** | 121.2 (40 %) | 19.5 / 61.0 / 9.9 | 74 % / 30 % | 89 % / 36 % |
| Bakery chain | 10 | 20.0 | 83.8 | 93.8 | 53.2 | **30.6 / 40.6** | 10.0 (50 %) | 21.4 / 56.8 / 21.8 | 87 % / 44 % | 59 % / 29 % |
| Fruit & veg | 30 | 30.0 | 64.9 | 65.0 | 60.5 | **4.4 / 4.5** | 12.0 (40 %) | 28.5 / 91.1 / 18.8 | 100 % / 40 % | 100 % / 40 % |
| Gastro supplies | 50 | 50.0 | 56.0 | 56.1 | 43.2 | **12.8 / 12.9** | 15.0 (30 %) | 28.2 / 74.2 / 19.0 | 83 % / 25 % | 83 % / 25 % |
| **All six** | 328 | **597.5** | | | | **9,099 CHF/day → 15.2 CHF/EUP on average** | 241.8 | | | |

Return shares are [ASS] (pharmacy 80 % from the mentor brief; others in net_model.py `RETURNS` with reasons).
Reading the returns: the road truck carries returns home on its empty leg almost for free (only extra stop time); CST
must handle each return twice at the hub (≈ 10 CHF/EUP) and send it up the line. **Returns fill the empty upward
direction but do not create a cost advantage**, except for pharmacies, where the long road stop times make road
pickups dearer. Collecting returns on **separate** tours costs 48-91 CHF/EUP: backhaul on the delivery tour is the
only sensible way.

## 3. Funicular occupancy [CALC]

- At 1× (the six Zurich flows above): **597 containers in / 242 back per day = 1.4 % / 0.6 %** of 43,200 per direction.
- Departures are concentrated: **284 containers leave the consolidation hub in the 03:00 hour (16 % of 1,800)**, then almost nothing after 09:00.
- The busiest hour is full at **6.3× today's volume**, when the day is only 8.7 % used. Moving 60 % of construction, parcels and gastro into 09:00-17:00 day waves pushes that to 11.1× (≈ 15 % of the day).
- Pure volume needed for 25 % / 50 % daily use: **18× / 36×** Zurich's six flows — reachable only with daytime and return flows (slot pricing) and more cities on the line.
- At a tested main-haul price of 15 CHF/EUP only pharmacies and the bakery chain pay it (1,058 CHF/day at 1×); parcels, construction, gastro (≈ 12-13) and F&V (4) do not.

## 4. Last mile: fill rates and the window [CALC] (`fill_variants.json`, pharmacies)

| Variant | Fill out | CST | Road | Left | CST fleet |
|---|---|---|---|---|---|
| base 06:00-08:00 | 42 % | 83.7 | 130.4 | 46.7 | 8 e-truck 18 t |
| window 05:00-08:00 | 56 % | 76.9 | 125.5 | 48.6 | 6 e-truck |
| window 04:30-08:30 | 67 % | 73.7 | 107.7 | 34.1 | 5 e-truck |
| e-vans + bikes only, 05:00-08:00 | 100 % | 103.4 | 125.5 | 22.1 | 20 e-vans + 1 bike |

Full vehicles are not automatically cheaper: the binding constraint is the delivery window and the driver's time,
not the box. Wider windows help both chains; forcing small vans full needs 20 drivers.

## 5. Second use of the fleet: intra-city meal triangle [ASS + CALC] (`triangle.py`)

Morning wave uses 174 vehicle-hours of 80 vehicles × 9 h = **24 %** of the fleet's shift. Meal triangle: 10 central
kitchens → 60 canteens/schools, 1 roll container of thermo-boxes each (0.5 EUP), pickup 10:30-11:30, delivered by
12:00, empty thermo-boxes collected 13:30-15:00; 12 van loops × 2.7 h = 32 vehicle-hours (+5 points of fleet use),
≈ 2,570 CHF/day = 86 CHF per meal pallet at e-van rates (the floor price for a caterer). HACCP: thermo-boxes travel
in dedicated roll containers, never with pharma returns; vans cleaned between runs. If vans and drivers are paid for
the whole shift, filling idle hours is worth **6.7-15.3 CHF per morning pallet** (team sensitivity "vehicles charged
full day": S1 site A +6.7, Kreis 1 Sihlpost +15.3). **It raises last-mile use and margin but fills no funicular slots.**

## 6. How to continue (prioritised)

1. **Multi-trip + minimum shifts in modello1** (issues 2-3): one change that fixes fill rates, fleet size and hub staff at once.
2. **Slot scheduling against the line**: give each tour a departure slot at the consolidation hub (1,800/h), with a cost for early cut-off; shows when the 03:00 peak binds and what day waves are worth.
3. **Pickup-and-delivery VRP with backhaul** (OR-Tools pickups and deliveries, or two load dimensions): prove capacity feasibility of returns per stop instead of the "pickup ≤ drop" argument used here; price the upward slot separately.
4. **Day products to fill the line**: restock waves (in the PRICE basis), parcels day waves, construction day deliveries, the meal triangle; give each a cost on the same basis.
5. **Slot pricing / tariff tiers**: peak (02:00-05:00) vs off-peak vs upward slots; at 15 CHF only 2 of 6 flows pay, so a single price leaves volume on the road.
6. **Demand from data, not guesses**: drop sizes per pharmacy/post office/site from mentors, Post annual report, BFS; Zurich-wide parcel volume for a multi-carrier hub.
7. **OSRM distances** (cached matrices exist in 03_locations) and **SimPy** for outages and peaks at the hub.
8. **One basis across team models** (S0/S1 vs modello1 night supplement and road comparator) before the pitch.

## 7. Continuous flow: freight loops ("little but constantly") [CALC + ASS] (`loops.py` → `results/loops.json`)

Concept: the city is cut into K fixed loops (sweep sectors around the CST hub, Schlachthofareal); one vehicle per loop
(e-cargo bike, e-van or e-truck, cheapest that fits floor and kg) drives the loop every T minutes from 07:00 to 19:00,
dropping AND collecting at every stop like a bus line. Frequency f = deliveries per stop per day = 720 / T.
For each f the model picks the K with the lowest cost; each run ≤ 2 h; vehicles are phased on a loop when the run is
longer than T. Road at the same frequency: each shipper (pharma wholesaler, Post, restaurant supplier) alone, a vehicle
from the consolidation hub 50 km out for every wave, diesel van or 18 t, each wave done within 2 h.
Same COST basis as modello1 (ASTAG rates incl. driver, congestion 7.28 %, diesel 8 %, +20 % GDP vehicle on loops
carrying pharma, handling 2 moves for deliveries AND returns, rent, cool boxes 8 CHF/chilled EUP).
Analytic parts: sweep + nearest neighbour + 2-opt routing (not OR-Tools), speeds 20 km/h vehicles / 15 km/h bikes,
4-4.5 min per stop + 3-4 min per EUP dropped + 2 min per EUP collected, vehicles paid busy hours + 0.75 h prep with a 4 h
minimum (idle time between sparse runs assumed usable elsewhere), 1 hub worker present 13 h when f ≥ 4.
Stops: 101 pharmacies (0.5 EUP/day), 36 post offices (4.0), 50 restaurants (1.0); return shares as in §2.

CHF per EUP, same daily volume (no uplift), all three stop groups (187 stops, 244.5 EUP/day):

| f / day | T | CST loops | Road same f | Left for main haul | Fill out / back | Loops / fleet |
|---|---|---|---|---|---|---|
| 1 | 12 h | 90.5 | 84.8 | −5.7 | 51 % / 22 % | 34 (mostly e-trucks) |
| 2 | 6 h | 70.0 | 99.1 | 29.2 | 39 % / 17 % | 23 |
| 4 | 3 h | 88.4 | 154.7 | 66.3 | 30 % / 13 % | 20 (6 vans, 14 e-trucks) |
| 6 | 2 h | 103.6 | 215.0 | 111.4 | 35 % / 14 % | 22 |
| 8 | 90 min | 117.7 | 275.3 | 157.6 | 36 % / 15 % | 30 |
| 12 | 1 h | 148.9 | 369.4 | 220.5 | 31 % / 13 % | 30 |
| 24 | 30 min | 238.1 | 648.1 | 410.0 | 60 % / 26 % | 78 (60 bikes) |

Density (economy of scale on the same loops), CST CHF/EUP at f = 4: pharmacies alone 158.7 → + post offices 87.7 → +
restaurants 88.4; at f = 2: 111.4 → 65.9 → 70.0. Adding the post offices nearly halves the cost per pallet; the
restaurants add stops faster than volume.

Reading:
- **Against road at the same frequency CST always wins more as f rises** (road pays 100 km per wave): 29 CHF/EUP at 2 a
  day, 111 at 6, 410 at 24. Both chains get dearer per pallet when the same volume is split into more drops.
- **Against today's road (2 waves) plus the value of frequency** (101 pharmacies × CHF 12k a year for 2 → 4, rising to
  ~1.8× at 24 [ASS]), the daily budget for the funicular is 7.1k CHF at 2/day, 6.7k at 4/day, 4.3k at 6/day without new
  volume. It **peaks at 4 deliveries a day** as soon as continuous service brings extra volume: +50 % → 14.6k CHF/day,
  +100 % → 22.4k CHF/day (high value 25k: 19.0k / 26.8k). Pharmacies alone with high value peak at 6/day.
- **Occupancy is flat**: 244.5 EUP/day = 20 containers every hour 05:00-17:00 (1.1 % of 1,800/h) instead of 284 in the
  03:00 hour. Volume needed for 10 / 25 / 50 % of every operating hour: **8.8× / 22× / 44×** these stops (vs the
  peaky morning profile, whose 03:00 hour is full at 6.3×). Per loop at f = 4: ≈ 1 container per hour.
- Fill rates stay low (30-40 %) except at the extremes: with this volume, frequency is bought with vehicle-hours,
  not with full vans. Extra volume (uplift) is what fills them: +100 % at f = 4 gives the same loads as f = 2 today.

Caveats: road here starts 50 km out for every wave; the mentor brief's road starts at the Regensdorf platform 12 km
out, so our road costs are higher than the brief's (2.9 M vs 1.5 M CHF/yr for pharmacies at 2/day). Extra volume is
assumed to replace road at today's 2-wave road cost per EUP. The value of frequency is the brief's labelled assumption.

## 8. Frequency → new markets → fuller network (pharmacies) [CALC + ASS] (`freqmarkets.py`, demo section "More passes a day")

One slider: deliveries per pharmacy per day f = 1..12 (passes of fixed CST loops 07–19). Gain per day **before the
funicular fee**, against today's road setup at 2 waves. Three parts, all live in the demo:

- **A, value of frequency to the pharmacy** [OURS, levers in the page]: stock per pharmacy CHF 200k (about: ~2.3 M
  turnover, ~70 % cost of goods, ~8 turns), holding cost 20 %/yr; cycle stock ½ day ÷ f and safety stock ∝ √(1/f + ½),
  calibrated to one day of demand at f = 2; slow movers 30 % of stock, up to half of them delisted to "within hours"
  as 0.5·(1 − 2/f); requests not in stock 3 % of turnover, 25 % of them lost at f = 2, lost share ∝ √(2/f), gross
  margin 30 %; 3 urgent courier runs a week at f = 2, avoided ∝ (1 − 2/f), CHF 50 each (**CST data pack Post 2 h
  time-window surcharge: a market price**). This value lands with the pharmacy (receiver); CST and the wholesaler must
  capture part of it in their price.
- **B, new flows on the same loops** [OURS volumes/prices, CALC costs]: incremental loop cost = loops re-solved with the
  added loop-borne volume (`loops.cst`, interpolated over u = added EUP / 50.5) allocated by volume, plus extra stop time
  (van CHF 69.02/h × GDP 1.2 × 1.0728) and cool boxes (CHF 8/EUP):
  1. same-day restock: 30 % of pharmacies × min(5, f − 2) extra passes × ¼ EUP; CHF 50 per request (Post 2 h window, CST market price); from f = 3;
  2. prescription home delivery: 4 orders per pharmacy a day, 0.01 EUP, fee CHF 12, cargo-bike leg ~12 min (CHF 40/h); from f = 4;
  3. clinics and practices: about 200 practices × 0.05 EUP + 10 clinics × 1.5 EUP (labelled estimate, no OSM extract), one visit a day, CHF 12 per visit (replaces a B2B parcel/courier); from f = 3;
  4. cold-chain fast lane: 6 EUP/day at CHF 100/EUP, cool boxes CHF 8/EUP; from f = 4;
  5. outbound: totes/returns already ride back on every pass (80 % of volume, cost already in the chain); adds expired-medicine disposal CHF 25 per pharmacy a month and 40 lab-sample pickups a day at CHF 15 (2 EUP/day up the line); from f = 1;
  6. pharmacy-to-pharmacy transfers: 0.2 per pharmacy a day, 0.05 EUP, CHF 30 each (avoided taxi); loops only, **no funicular slots**; from f = 4.
- **C, logistics delta** [CALC]: today's road at 2 waves − CST chain at f (hub handling, space, loops; main haul excluded).
  Road today, realistic: trunk truck ~70 km to a platform 12 km out (Regensdorf; CHF 42.71/EUP, full 18 t, GDP),
  platform handling = the same 2 moves as the CST hub (CHF 17.27/EUP), vans/trucks from 12 km (45 km/h): **CHF 9,839/day**.
  CST reference (rule 3): direct from 50 km: CHF 9,782/day. The two references are almost equal.

Results (all layers on, realistic road, default levers; CHF per day):

| f | A value | B restock | B home | B health | B cold | B returns/lab | B transfers | C logistics | **Net** | in / back per h |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | −3,413 | 0 | 0 | 0 | 0 | 583 | 0 | 2,195 | **−635** | 4.2 / 3.5 |
| 2 (today) | 0 | 0 | 0 | 0 | 0 | 583 | 0 | 4,215 | **4,797** | 4.2 / 3.5 |
| 3 | 1,894 | 1,205 | 0 | 254 | 0 | 583 | 0 | 3,067 | **7,003** | 6.9 / 5.7 |
| 4 | 2,873 | 2,429 | 1,517 | 284 | 314 | 583 | 446 | 1,826 | **10,271** | 8.4 / 6.7 |
| 5 | 3,476 | 3,736 | 1,517 | 386 | 338 | 583 | 450 | 521 | **11,007** | 9.0 / 7.2 |
| 6 | 3,888 | 4,479 | 1,517 | −28 | 239 | 583 | 434 | 224 | **11,335** | 9.7 / 7.7 |
| 8 | 4,417 | 4,523 | 1,517 | −739 | 68 | 583 | 405 | −1,196 | **9,579** | 10.3 / 8.2 |
| 12 | 4,972 | 4,358 | 1,517 | −847 | 42 | 583 | 401 | −5,345 | **5,681** | 10.3 / 8.2 |

Reading: net gain peaks at **5–6 passes a day (~CHF 11k/day, ~3.4 M/yr)**; at 4 passes it is CHF 10.3k/day (3.1 M/yr),
about twice today's 2-wave CST saving (4.8k). Beyond ~6 the extra loop cost of more passes (C) outgrows the value of
frequency, and practices with one tiny drop a day stop paying for their stop time. Per pharmacy the value of
frequency is ~CHF 8.5k/yr at 4 passes and ~11.5k at 6 (inside the mentor brief's 5k–25k range). The biggest single
new flow is the same-day restock; without it the net at f = 4 falls by ~2.4k/day. Occupancy stays tiny (8–10
containers an hour in, 7–8 back, ~0.5 % of 1,800/h), but flat and two-way.

Caveats: A is a bottom-up estimate with public-order-of-magnitude inputs, not partner data; B prices are market
reference prices (revenue), not costs, so the net mixes cost savings (C), receiver value (A) and new revenue (B): say
so on the slide. Home delivery is costed analytically (bike legs), clinics/practices are a labelled estimate, the
trunk truck is assumed full, platform handling is set equal to CST hub handling, loops are sweep + 2-opt.

## 9. Each segment at its own frequency [CALC + OURS] (`segloops.py`, `segdemo.py` → `results/segloops.json`, `demo/seg.json`)

**Why.** §7 ran one frequency for every stop. Restaurants take gastro supplies about once a day before lunch prep;
post access points about twice a day (morning drop, afternoon drop + pickup); pharmacies gain from 4–6+ passes.

**Schedules [OURS].**

| Segment | Passes a day | When (run start at the CST hub) |
|---|---|---|
| Pharmacies (101) | 1–12 (slider) | evenly from 07:00 over 07:00–19:00 |
| Post offices (36) | 1 / **2** / 4 | 08:00 · 08:00 (60 %) + 15:00 (40 %) · 07, 10, 13, 16 |
| Gastro supplies (50) | **1** / 2 | window 06:00–10:00 · + 35 % in 14:00–16:00 before dinner |

**Method changes.**
- Every run *pattern* (set of segments on a run) has its own fixed loop partition (sweep sectors, k by coordinate
  descent on the total cost of all segments): dense morning post/gastro drops use many short loops, pharmacy-only
  passes few long ones.
- Each run takes the cheapest vehicle that fits it (floor, kg, 2 h). Vehicles are a **city-wide pool per type**
  (number = peak runs of that type at once; paid = max(4 h, busy + 0.75 h prep)). §7 paid one vehicle per loop, so
  pharmacy-only costs here are a little lower than §7 at the same f.
- Merging is optional: each case is solved with post/gastro riding on the pharmacy pass inside their window and with
  their own runs; the cheaper total is kept. **Their own runs win in 400 of 432 multi-segment cases**: riding on a
  pharmacy pass makes the run temperature-controlled (GDP +20 %) and needs a bigger vehicle. Post and gastro still
  merge with each other in the morning, and all three share the hub, its staff and the vehicle pool.
- Shared run cost: driving split half by share of stops, half by share of EUP; stop time to the segment that uses it;
  the GDP uplift to pharmacies; idle/minimum-shift time by busy hours within each vehicle type.
- Road per segment at its own frequency (each shipper alone): pharmacies against the 12 km platform (default) or
  50 km direct; post and gastro from 50 km.

**Results** (all three segments, post 2/day, gastro 1/day, no extra volume; CHF/EUP; pharmacy road = 12 km platform)

| Pharmacy passes | Pharmacy CST / road / left | Post CST / road / left | Gastro CST / road / left | All: CST / road | Margin a day* | Fleet |
|---|---|---|---|---|---|---|
| 2 | 109.0 / 194.8 / 85.8 | 50.7 / 59.0 / 8.3 | 68.0 / 83.9 / 15.8 | 66.3 / 92.2 | 6,325 | 11 vans, 17 e-trucks |
| 4 | 156.5 / 284.7 / 128.1 | 50.2 / 59.0 / 8.8 | 67.3 / 83.9 / 16.6 | 75.6 / 110.7 | **8,078** | 9 vans, 17 e-trucks |
| 6 | 189.4 / 392.7 / 203.3 | 49.9 / 59.0 / 9.1 | 66.8 / 83.9 / 17.0 | 82.2 / 133.0 | 7,832 | 17 bikes, 17 e-trucks |

\* Pharmacies against today's road at 2 waves + value of frequency (mid 12k CHF/yr); post and gastro against road at
their own frequency. In this section the daily margin peaks at **4 pharmacy passes**.

**Hero section ("More passes a day…").** The pharmacy loop cost now comes from this shared network (post 2/day, gastro
1/day at their own schedule). Net gain per day, all layers on, 12 km road: f = 2: 4,917 (was 4,797); f = 4: 10,198
(10,271); f = 5: 10,890; **f = 6: 11,189 (11,335)**; f = 12: 5,591 (5,681). The optimum stays at **5–6 passes a day,
about 11k CHF/day**; the change is −1 % to +2.5 %, because pharmacies keep their own loops and only share hub staff and
the vehicle pool.

**Hourly profile.** No longer flat: post and gastro put about 120 containers in the 05:00 departure hour (for the
07:00 drop, about 7 % of 1,800/h) and about 50–60 around 12:00–13:00 (afternoon post); pharmacies add 4–11 an hour
spread over 05:00–17:00. Going back up follows each run by about 1.5 h.

**Caveats.** Sweep + 2-opt routing, not OR-Tools; schedules and splits are our assumptions; city-wide pooling assumes a
vehicle can move between loops between runs; post and gastro road references are each shipper alone from 50 km.

## 10. The whole city on one network [OSM + OURS + CALC] (`citymodel.py`, `citydemo.py` → `results/city.json`, `results/city_hubs.json`, `demo/city.json`, demo section "The whole city on one network")

**Points [OSM].** `work/modello1/data/zh_pois.json` (Overpass overpass.osm.ch, 2026-12-05, City of Zurich, 6,739 objects) +
modello1's 337 construction sites. Services with no goods flow are dropped (1,339: hairdressers 573, beauty 258, car repair 85,
massage 66, tailors 61, travel agencies 49, …); node/building duplicates within 20 m with the same name are merged.
**5,721 delivery points** remain. Retail volume is scaled ×1.38 so the 3,027 OSM retail points stand for the city study's
4,178 retail sites [OURS]; gastro has more OSM points (2,221) than the city counts restaurants (1,727), so it is not scaled.

**Volumes and schedules [OURS].** EUP/day per point: pharmacy 0.5 (80 % returns); post 4 (30 %); restaurant 0.6, fast food 0.4,
café/bar/pub 0.25 (30 %, 40 % chilled); bakery outlet 1.0 (50 % crates back); butcher/deli/greengrocer 0.5 (60 % chilled);
independent grocery/convenience 0.6; supermarket chains (Migros, Coop, Denner, Lidl, Aldi, Spar, Volg, Migrolino, avec)
supermarket 4, convenience 1 (50 % roll cages back) = **base load**; non-food by type 0.1–0.4 (fashion 0.15, electronics 0.15,
books/paper 0.10, health/beauty 0.20, home/DIY 0.40, furniture 0.30, drinks 0.30, kiosk 0.10, department store 2.0; 20 % back);
construction 0.9 EUP/site of 800 kg pallets (40 % back). Run waves at the hub: pharmacy 4 passes 07–16 (2/6 selectable), post
08:00 60 % + 15:00 40 %, gastro 06:00/08:00, bakery 04:45/05:30, fresh 05:30/07:00, grocery 06:00/07:30, chains 05:15/06:30 70 %
+ 14:00 30 %, non-food 07:00/08:30, construction 07:00/08:00/09:00 (e-trucks only). Road waves may use the whole delivery
window in the city (pharmacy/post/bakery 2 h, gastro/construction 4 h, others 3 h).

**Engine.** Same COST basis and rules as §7–9: CST vehicle rates incl. driver, congestion 7.28 %, diesel 8 %, +20 % for GDP and for
runs/waves with ≥ 25 % chilled goods (both chains), 2 handling moves on deliveries and returns, cool boxes 8 CHF per chilled pallet.
Changes vs modello1, following the §1 check: hub staff at 70 % utilisation + 8 h dispatcher per hub + one worker 04–20.
Segments run separately (segloops showed mixing rarely pays) and share hub, staff and a pooled fleet per hub (≥ 4 h paid).
Road: each segment alone at its own frequency from 50 km (chains from their own DC 30 km out [OURS]), cheapest diesel van / 18 t.
Pharmacy road at 50 km: freqmarkets showed the realistic 12 km platform path costs the same within 1 %.

**Hubs.** Weighted p-median (pallets × km + rent of goods area and fleet parking) over the 88 industrial sites within 9 km of the
main station; K by total daily cost: K = 1 268,017 · K = 2 248,990 · **K = 3 230,974 CHF/day**. Chosen:

| Hub | Points | Pallets in / back a day | Area needed / lot | Hub FTE | Unloading points (peak pallets/h) | Fleet |
|---|---|---|---|---|---|---|
| Binz / Giesshübel industrial area (Kreis 3, OSM way 28453108) | 2,843 | 1,475 / 508 | 14,672 / 178,052 m² | 30.5 | 17 (348) | 13 bikes, 75 e-vans, 96 e-trucks |
| Schlachthofareal (Kreis 9) | 1,975 | 1,271 / 466 | 10,520 / 55,125 m² | 26.8 | 14 (286) | 6 bikes, 31 e-vans, 68 e-trucks |
| Oerlikon, Binzmühle industrial area (Kreis 11, OSM way 426426108) | 903 | 735 / 288 | 6,207 / 18,277 m² | 16.2 | 9 (181) | 6 bikes, 11 e-vans, 47 e-trucks |

(Area names of the two unnamed OSM ways are given from their position.) One hub cannot hold the city: the best single site needs
~33,000 m² and 37 unloading points.

**Per segment** (pharmacy 4 passes; CHF/EUP; road = today's road at the segment's own frequency)

| Segment | Points | Pallets/day | Returns/day | CST | Road | Left for main haul | CHF/day |
|---|---|---|---|---|---|---|---|
| Pharmacies | 101 | 50 | 40 | 156.2 | 321.0 | **164.8** | 8,323 |
| Post offices | 36 | 144 | 43 | 40.8 | 59.0 | 18.2 | 2,620 |
| Gastro | 2,221 | 1,013 | 304 | 72.4 | 78.1 | 5.6 | 5,723 |
| Bakery outlets | 119 | 164 | 82 | 59.8 | 100.7 | 40.9 | 6,714 |
| Butchers, delis, greengrocers | 90 | 62 | 19 | 69.1 | 82.3 | 13.2 | 823 |
| Independent grocery | 139 | 115 | 35 | 63.2 | 86.4 | 23.2 | 2,668 |
| Supermarket chains (base load) | 239 | 972 | 486 | 52.3 | 59.4 | 7.1 | 6,870 |
| Non-food retail | 2,440 | 658 | 132 | 74.2 | 115.4 | **41.2** | 27,136 |
| Construction | 336 | 302 | 121 | 75.4 | 86.8 | 11.4 | 3,447 |
| **City** | **5,721** | **3,481** | **1,261** | 66.4 | 84.8 | **18.5** | **64,323** |

Pharmacies at 2 / 6 passes: CST 113.8 / 174.0 vs road 193.7 / 477.2 CHF/EUP.
**Price view:** at a main-haul price p only segments with room ≥ p join. Funicular revenue p × pallets peaks at
**p ≈ CHF 40 → ~35k CHF/day** (pharmacies, bakeries, non-food); at CHF 20: 988 pallets/day, ~20k CHF/day; at CHF 5–7 the base
load (chains, gastro) joins and fills the line but adds little revenue.

**Funicular.** 3,481 containers into the city and 1,261 back a day = **8.1 % / 2.9 %** of 43,200 per direction. The morning
departure hours dominate: **03:00–05:00, peak 834 containers (46 % of 1,800)**; little moves after 14:00. Daily use of 10 / 25 / 50 %
needs **1.2× / 3.1× / 6.2×** Zurich's volume, but the 03:00 peak hits capacity at **2.2×**: beyond that, flows must move to
day waves (restock, construction, non-food in the afternoon, returns) or the morning windows must widen.

**Caveats.** All volumes per point and the retail scaling are our assumptions; every point is active every day; one virtual shipper
per segment on the road side (flatters road: several wholesalers serve the same streets today); heuristic routing (sweep +
2-opt); no mixing of segments on a run; linear volume scaling in the demo; hub capacity checked by area and unloading points
only; e-truck heavy fleet (211 of 353 vehicles) because e-vans carry only 0.85 t: a 4.25 t e-van class would change the mix.

### 10.x Fair road comparison and headline numbers (A1, `python citymodel.py --headline` -> `results/headline.json`)
- Road is now computed in three variants per segment: (a) one shipper from 50 km (chains: own DC 30 km), the handbook rule; (b) 2/3/5 shippers over the same streets; (c) today's network for pharmacy, post and non-food: 40 t semi to a platform ~12 km out [OURS, mentor brief], 2 handling moves at CST rates, city vehicles from there.
- Night rule by goods type [FINDINGS W01, VRV Art. 91a]: bakery and fresh loads are exempt; mixed loads, non-food, pharma, post and construction are not. It only bites the supermarket-chain wave (road 59.4 -> 63.9); exempt bakery is unchanged at 100.7.
- Pharmacies are compared at today's 2 passes on both chains (CST 113.8 vs road c 164.8, a 193.7); the 4-pass case is kept as `pharmacy_at_4_passes` for information only.
- **Headline = "base": road (c) where the platform path exists, else (a).** Why: (c) is how pharma, parcels and non-food actually travel today and is the cheaper realistic road for pharma and non-food, so the margin cannot be accused of a straw-man truck; (a) is still shown because the handbook defines the benchmark that way.
- Interval: low = cheapest of {a, c} with CST handling at the top of the CST 4_Handling range; high = (b) with 3 shippers and CST handling at the bottom. Quote ranges, not points.
- Non-food (the segment carrying ~40 % of the margin) is robust: road 115.4 (a) / 118.7 (b3) / 114.3 (c) vs CST 72.2, margin 38.5 / 42.2 / 50.1 CHF/EUP (low/base/high).
- City margin for the main haul: 49k / 65k / 88k CHF/day (low/base/high) on 3,481 EUP/day. Revenue-maximising main-haul price ~CHF 42/EUP (base; 37 low), ~36.7k CHF/day, served by bakery, non-food and pharmacy (873 EUP/day).
- Negative / weak: gastro 1.7-9.7 and supermarket chains 7.0-14.9 CHF/EUP stay base load; fresh low case 9.5. Variant (b) is sometimes slightly below (a) (bakery b2 96.8, chains b5 62.4): sweep-heuristic lumpiness (FINDINGS W14), not a real effect.
- Not modelled: off-hours surcharge on either chain (so a night departure is never dearer), platform rent, trunk partial loads beyond ceil(EUP/33) per wave.

### 10.y Shared courier tours, 4.25 t e-van, sensitivity and checks (A2, `python citymodel.py --a2` -> `results/sensitivity.json`, keys `road_d`, `van425` in `results/headline.json`)
- Road (d): one courier from the ~12 km platform serves non-food, post (morning wave) and independent grocery in the same streets (window 07-10 [OURS], shared sector cost split 0.5 stops / 0.5 EUP). Non-food road 114.1 vs 114.3 in (c): **non-food margin 42.0 CHF/EUP, 27,600 CHF/day** - the key number survives a shared-tour road. Post 26.4, independent grocery 21.5.
- 4.25 t e-van with tail lift [OURS, FINDINGS W02: 0.54 CHF/km, 70.24 CHF/h, 8 positions, 1.35 t, ban-exempt], CST side only: fleet 334 -> 378 vehicles (e-trucks 211 -> 134, 4.25 t vans 0 -> 120), CST cost 227.3k -> 227.2k CHF/day, city margin 64.8k -> 64.9k. Bakery -10.9, fresh -5.9, food_indep -5.2, gastro -3.0 CHF/EUP; **but non-food +6.0 and pharmacy +19.0 (negative)**: the run-level vehicle choice minimises variable cost only and ignores the pooled minimum-shift idle time, so an extra option can raise a segment's cost. Fix: put the 4 h minimum into the choice.
- Sensitivity (city margin CHF/EUP; non-food / chains / bakery margin): base 18.6 (42.2 / 11.6 / 42.0); pallets per stop x0.5 23.3 (16.2 / 17.5 / 63.1), x2 22.8 (49.1 / 16.5 / 33.8); wage -20 % 18.2, +30 % 19.6 (road uses more driver hours per EUP); daily volume x0.5 15.6, x2 20.7; consolidation hub 30 km **11.4** (37.8 / 11.6 / 31.4), 70 km 26.1 (46.6 / 11.6 / 59.7).
- Distance is the strongest lever (30 km halves the margin); wages barely move it; non-food is not monotone in drop size (x1.5 gives 38.6 < base) - heuristic routing, read +-5.
- Check 1 (road never dearer with a bigger vehicle or a wider window): passed for all 9 segments (18 t +3 positions; window +1 h lowers road by 0-20 CHF/EUP).
- Check 2 (half-empty run not charged as full): passed - run and road-sector costs come from the real stops; run durations recomputed by hand match to 1e-6; delivered EUP per segment equals the points' EUP. Some 6-stop test sectors were infeasible as one run (test limitation, not a model error). The trunk semi is charged per trip (ceil(EUP/33)), which is a real cost, not phantom volume.
- Chains keep their own DC at 30 km in the distance sensitivity; the wage lever adds delta x CST staff cost/h to every vehicle rate and to hub staff [CST 8 via params].
