# S2 "TWO HUBS": two distribution hubs in Zurich, both fed by the CST funicular

Files in this folder:
- `s2_model.py`: the model, `evaluate_location(hubs, customers, **overrides)`
- `s2_analysis.py`: runs every table below and writes `results/s2_results.csv`, `results/s2_rows.json` and `results/s2_results_full.json` (full detail for the base and 300 EUP/day cases)
- `customers_base.json`: 48 addresses. Builder: `build_customers.py`, which uses one Overpass extract.
- `candidates.json`: the 3 candidate hub pairs plus 2 single-hub references

The model imports `work/01_data/road_model.py` and `hub_model.py` and reads `params_road.json`. No CST number is typed in by hand.

Tags: **[CST]** data pack · **[CALC]** derived · **[ASSUMPTION]** our own · **[OSM]** OpenStreetMap.

**Cost basis: full cost on both sides.**
- The road side uses the ASTAG full-cost rates plus the CST surcharges, exactly as `road_model` builds them.
- The hub side uses section A "mid excl. building" per movement and bottom-up staff at CHF 36.51/h [CST]. Space is m² × rent [CST range].
- The last-mile vehicles get **the same surcharge rules as road**: congestion 7.28 % of freight for motor vehicles, +20 % for a chilled vehicle, and +50 % of the hourly rate for hours between 22:00 and 07:00.
- Loading at the consolidation hub is excluded from both chains.
- Main haul = the residual we solve for.

## 1. Headline (base: 3 shippers, 62.5 EUP/day, 48 addresses)

| Case | Hub CHF/EUP | Last mile | Shuttle | **Chain excl. main haul** | **Road** | **Max main haul** | Lead time chain / road (h) | Vehicles (bike/van/truck) |
|---|---|---|---|---|---|---|---|---|
| P1 West+North (2 peers) | 25.3 | 65.2 | – | **90.5** | 104.5 | **14.1** | 3.25 / 3.19 | 2/3/4 |
| P2 Edge + micro-hub, funicular-fed (a1) | 26.5 | 71.3 | – | **97.8** | 104.5 | **6.7** | 2.93 / 3.19 | 2/5/3 |
| P2 Edge + micro-hub, shuttle-fed (a2, 3 steps) | 25.7 | 71.3 | 13.8 | **110.8** | 104.5 | **−6.3** | 3.57 / 3.19 | 2/5/3 |
| **P3 North+South (2 peers)** | 28.2 | 60.3 | – | **88.5** | 104.5 | **16.0** | 3.17 / 3.19 | 2/5/2 |
| Single hub Altstetten (S1 reference) | – | – | – | 83.5 | 104.5 | 21.1 | – | – |
| Single hub Giesshübel (S1 reference) | 18.2 | 54.5 | – | **72.6** | 104.5 | **31.9** | 3.28 / 3.19 | 1/3/3 |

**What the base case shows:**
- **At pilot volume (62.5 EUP/day), two hubs lose to one well-placed hub.** The best pair costs about 16 CHF/EUP more than the best single hub. The reasons are a second set of fixed costs (a 300 m² minimum lease, CHF 25k/yr site costs, at least one worker per shift) and a second fleet, where each vehicle is paid at least 4 h.
- **The road benchmark is CHF 104.5/EUP.** It is the volume-weighted average of the status quo, where each shipper runs its own 18 t diesel from 50 km:
  - café chain before 07:00: 101.9
  - F&V, chilled, 0.5–1.5 EUP drops, 06:00–10:00: 124.9
  - gastro supplies: 78.3

  The benchmark is high because the drops are small and early. That is where the CST chain can win.

**At 300 EUP/day the pair wins** (P3: 72.8 vs best single hub 76.1, max main haul 32.1 CHF/EUP). Section 5 has the detail.

## 2. Operating concept

**Funicular topology** (see `candidates.json`). The line comes in from the Limmattal and has a city portal at Altstetten. The consolidation hub is 50 km out [CST reference]. Tunnel length = 1.15 × straight-line distance [ASSUMPTION].

| Pair | Topology | Funicular km per hub | What it implies |
|---|---|---|---|
| P1 | **Two stops on one line**: Altstetten is an intermediate station, Leutschenbach the terminal (under the Käferberg) | 50.0 / 57.3 | One tunnel. The intermediate station must detach containers from the continuous cable, like a detachable ropeway station. The 1,800/h per direction is shared, which is no limit below about 10,000 EUP/day. |
| P2 | Two stops on one line, Altstetten then HB/Sihlpost terminal, along the rail corridor | 50.0 / 54.6 | Cheapest tunnel extension. a2 (shuttle) needs no city station at all, but it adds a 3rd handling step and a road shuttle. |
| P3 | **Branch** at the portal: north spur to Leutschenbach, south spur to Giesshübel | 57.3 / 54.9 | Needs a switching station plus two spurs, so the most tunnel km. The trunk capacity is unchanged. Every EUP travels 5–7 km further than with an Altstetten hub, so the main-haul allowance must also pay for more tunnel (+8 min transit). |

**Vehicles.** All of these work today.
- **E-cargo bike** [ASSUMPTION]: heavy trike or trailer, 1 EUP or 2 roll containers, 300 kg payload.
  - Cost: CHF 15k, 5 y, CHF 2k/yr upkeep, 1,500 h/yr. That gives CHF 3.6/h of ownership plus the rider at CST CHF 36.51/h, so **CHF 40.1/h** and CHF 0.07/km.
  - Speed 14 km/h, 5 min per stop. Radius ≤5 km by road.
- **E-van 3.5 t** [CST]: CHF 69.02/h incl. driver, CHF 0.48/km. The 0.85 t payload means **2.5 EUP = 5 roll containers at 300 kg/EUP**. Not subject to the night ban.
- **18 t e-truck** [CST]: CHF 97.68/h, CHF 1.23/km, 16 EUP. It cannot leave before 05:00 (night ban). It is only for the large café drops and dense F&V clusters, and never from the micro-hub.

**Load carriers.**
- **Roll containers** (2 per CST container, counted as 0.5 EUP each) for restaurant drops.
- **EUP** for café drops of 2 EUP and above.
- The transfer from the CST container is the "unload container" step, priced like one movement:
  - CHF 3.28/EUP excl. personnel, plus 2 productive minutes of staff [CST section A + hub_model]
  - the full 2-step transfer comes to **about CHF 12–15/EUP** including staff, space and site costs at 62–300 EUP/day

**Delivery intervals and tours.**
- Three delivery waves:
  - pre-07 (04:30–07:00): café chain
  - early (06:00–10:00): F&V and bundled addresses
  - morning (08:00–11:30): gastro supplies only
- Bikes and vans leave in **60-min dispatch slots**, trucks in 150-min slots.
- OR-Tools CVRPTW per hub and wave:
  - heterogeneous fleet
  - capacities in roll-container units
  - time windows
  - bike radius
  - truck departure ≥05:00
  - sweep sectors of ≤70 nodes for large instances
- Trips are then chained onto physical vehicles (max 9 h shift) and costed at max(shift, 4 h min paid) × rate.
- The nearest-neighbour fallback was never needed. All runs were OR-Tools with 0 unserved customers.

**One typical day, P3 at 300 EUP/day** (from `results/s2_results_full.json`).

| | Leutschenbach (north, 66 EUP, 56 addresses) | Giesshübel (south/centre, 234 EUP, 170 addresses) |
|---|---|---|
| Inbound (funicular) | 02:15–04:15 pre-07 wave (20.5 EUP), 04:30–06:30 early wave (38), 06:30–08:30 morning (7.5). Peak 19 EUP/h, 1 unloading point | 02:15–04:15 (89.5), 04:30–06:30 (128), 06:30–08:30 (16.5). Peak 64 EUP/h, **4 unloading points** (manual, ~21 EUP/h each) |
| Hub staff | 1 worker, 02:15–09:50 (7.6 h, 50 % night share, +10 % night supplement) | 4 workers, 02:15–11:00 |
| Fleet | 3 bikes (10 trips), 5 e-vans (23 trips), 1 truck (1 trip, 05:00–07:20) | 7 bikes (30 trips), 24 e-vans (83 trips), 1 truck (2 trips) |
| Drivers and riders | 9, about 40 paid h | 32, about 142 paid h |

Shifts for drivers and riders start between 03:45 and 09:30, and a van does 3–4 slot trips. Before 05:00 only vans and bikes run: that is the night ban for vehicles over 3.5 t, and this is where the in-city hub beats the road. Hub staff do night work (23:00–06:00), which needs a permit under ArG art. 17 and earns the 10 % time supplement.

Base day (62.5 EUP):
- Each hub has **1 worker** (about 6–8 h).
- Fleet in total: 2 bikes, 5 vans, 2 trucks, so **9 drivers/riders against 7 for the single hub**.

## 3. Handling steps (rule 5), per EUP

| Chain | Steps after the funicular | Count | Extra vs road |
|---|---|---|---|
| Road (direct 18 t) | – | 0 | 0 |
| Peer hubs P1/P3, and P2 a1 (funicular-fed micro-hub) | (1) unload CST container, (2) load last-mile vehicle | **2** | +2 |
| P2 a2 (micro-hub fed by e-truck swap box) | (1) unload container at Altstetten, (2) load swap box, (3) swap box → bike/van at micro-hub | **3** for the satellite flow (2 for the main flow) | +2.58 EUP-weighted in the base case |
| Option with a buffer/put-away | +1 movement (hub_model `S1_hub_with_buffer`) | 3 | not used: pure cross-dock in waves |

a2 also needs a road shuttle, which costs **CHF 13.8/EUP in total** in the base case. Pre-07 goods must be **pre-positioned in a reefer box the evening before (~21:00)** because of the 22:00–05:00 truck ban. That adds about 8 h of lead time for the café chain. **a2 is never competitive** (max main haul −6.3 at 62.5 EUP/day, +18–21 at 300–1,000, always 10–12 CHF worse than a1).

## 4. TCO per EUP, base P3, CHF/EUP, cost basis

| Component | P3 two hubs | Single Giesshübel |
|---|---|---|
| Hub handling (2 movements, section A mid excl. building and personnel) | 6.55 | 6.55 |
| Hub staff bottom-up (36.51 CHF/h, night +10 %) | 8.95 | 3.71 |
| Hub space (2 × 300 m² min lease + yard) | 7.28 | 4.70 |
| Infrastructure + site fixed (25k/site) | 3.91 | 2.20 |
| Chilled handling (+20 %) | 1.54 | 1.02 |
| **Hub subtotal** | **28.2** | **18.2** |
| Last mile, time (incl. driver, 4 h minimum) | 45.1 | 38.6 |
| Last mile: km, chilled +20 %, off-hours +50 %, congestion 7.28 % | 15.2 | 15.8 |
| **Chain excl. main haul** | **88.5** | **72.6** |
| Road benchmark (same flows, windows, chilled) | 104.5 | 104.5 |
| **Max allowable main haul = road − chain** | **16.0** | **31.9** |

Duplication shows up in three places: hub staff (+5.2), space (+2.6) and site/infra (+1.7). Together that is **about 10 CHF/EUP at 62.5 EUP/day**. On top of that, last-mile time is +6.5 CHF/EUP because the second fleet is poorly loaded.

**Lead time** is measured from the container leaving the consolidation hub to the pallet unloaded at the customer:

transit 83–96 min + transfer 5 + unload 2 + dispatch buffer 30 + load 2 + tour

| Volume | Chain average | Chain max | Road average |
|---|---|---|---|
| 62.5 EUP/day | 3.2 h | 4.5 h | 3.2 h |
| 300 EUP/day | 2.8 h | – | 3.2 h |

- The chain is **on par with the road at base and faster at volume**.
- It also decouples from the night ban: containers run all night, and the pre-07 drops start at 04:30 rather than about 06:00.
- The funicular itself costs the second hub +5–7 min (P3).

## 5. Bundling effect and the volume at which two hubs beat one

Max main haul per EUP (road − chain) and chain CHF/EUP:

| Volume / shippers | P1 | P2 a1 | P2 a2 | **P3** | Single Altstetten | **Single Giesshübel** |
|---|---|---|---|---|---|---|
| 20 EUP/day, 1 shipper (café) | 111.7 → **−9.8** | 141.7 → −39.7 | – | 119.9 → −18.0 | 91.2 → **+10.7** | 100.0 → +2.0 |
| 45 EUP/day, 2 shippers (+F&V) | 106.1 → 8.6 | 120.7 → −5.9 | – | 106.8 → 7.9 | 99.7 → 15.0 | 92.5 → **22.3** |
| 62.5 EUP/day, 3 shippers (+gastro) | 90.5 → 14.1 | 97.8 → 6.7 | 110.8 → −6.3 | 88.5 → 16.0 | 83.5 → 21.1 | 72.6 → **31.9** |
| 100 EUP/day (scaled [ASSUMPTION]) | 79.9 → 26.4 | 87.3 → 18.9 | 101.8 → 4.5 | 83.2 → 23.1 | 79.6 → 26.7 | 70.6 → **35.6** |
| 300 EUP/day | 80.2 → 24.7 | 75.3 → 29.6 | 86.6 → 18.3 | **72.8 → 32.1** | 77.0 → 27.9 | 76.1 → 28.7 |
| 1,000 EUP/day | 75.7 → 28.8 | 72.6 → 31.9 | 83.6 → 20.9 | **71.5 → 33.0** | 79.1 → 25.4 | 76.5 → 28.0 |

How the volumes were scaled [ASSUMPTION]: each address is cloned 0.3–0.9 km away with the same drop and window, so the network gets denser while drop sizes stay the same. Road cost per EUP stays at about 104.5 because the road side has no cross-shipper bundling: each shipper keeps its own trucks.

- **Bundling 1 → 2 → 3 shippers** lowers the chain cost from 100 to 92 to 73 (single hub) and from 120 to 107 to 89 (P3). Fixed hub and fleet minimums get spread, and shared addresses merge stops (café + F&V). The road average moves the other way, because the added flows are dearer by road.
- **Two hubs beat the best single hub from about 250–300 EUP/day.** Linear interpolation of P3 against the single Giesshübel hub gives a gap of +12.6 at 100 and −3.4 at 300, so the crossover is at **about 260 EUP/day**. P2 a1 beats the single hub from about 280.
- **Above that volume the advantage is 3–5 CHF/EUP** (300 → 1,000), and it comes from shorter van trips and more bikes. The single central hub gets *more* expensive with volume (70.6 → 76.5). Its north addresses fall outside the bike radius and its pre-07 van trips get long.
- The OR-Tools runs use a 1 s limit per sub-problem, so comparisons between cases carry about ±2–3 CHF/EUP of solver noise. Read the crossover as a band of 250–300, not a point.
- **Best pair: P3 North+South (branch).** It has the best geometry, with most addresses within 3 km of a hub. Second is P2 a1 (edge + funicular-fed micro-hub), which needs no branch, only a terminal stop.
- **P1 West+North** leaves Kreise 7/8 far from both hubs. It does worst at volume.

## 6. Sensitivity (base, 62.5 EUP/day; max main haul in CHF/EUP)

| Change | P3 chain | P3 max MH | Single Giesshübel max MH |
|---|---|---|---|
| Base | 88.5 | 16.0 | 31.9 |
| EUP weight 200 kg (vans take 4 EUP) / 400 kg | 79.1 / 89.7 | 25.4 / 14.8 | 32.2 / 21.0 |
| Min paid per vehicle-day 2 h / **6.67 h (no reuse of vans and drivers)** | 77.8 / 111.0 | 26.7 / **−6.5** | 39.2 / 11.6 |
| Off-hours at cost basis (10 % night instead of +50 %) | 82.7 | 21.9 | 37.2 |
| Hub staff rate −20 % / +20 % | 86.7 / 90.3 | 17.8 / 14.2 | 32.6 / 31.1 |
| Handling level low / high (section A range) | 83.0 / 100.1 | 21.5 / 4.5 | 36.9 / 21.3 |
| **Min staff 2 per hub** (lone-work ban) | 98.5 | **6.0** | 27.7 |
| Site fixed 0 / 50k per hub | 84.4 / 89.7 | 20.1 / 14.8 | 33.2 / 30.6 |
| Bike radius 3 / 8 km | 90.0 / 87.0 | 14.5 / 17.5 | 29.9 / 26.7 |
| Container unload 1 min (automated) / 4 min (manual) | 87.0 / 94.0 | 17.5 / 10.5 | 31.9 / 27.6 |
| Urban speeds ×0.8 | 94.6 | 9.9 | 24.4 |
| **Stop time +5 min** | 100.7 | **3.8** | 13.4 |
| **Drops ×2 (pallets per stop)**, where road falls to 61.3 | 56.8 | 4.5 | 9.9 |

### Break-even conditions for the chain against road

- The chain only pays where **drops are small (≤1–2 EUP/stop) and early**. At twice the drop size the margin shrinks to 4.5 (P3) or 9.9 (single hub), because road is strong with large drops.
- **Vans and drivers must be reused after the morning waves**, so that min paid is ≤4 h. Afternoon returns, empties and other city work do this. Otherwise P3 goes negative.
- **The handling time per stop** is the single biggest operational lever: each extra minute costs about 2.4 CHF/EUP.
- **For two hubs to beat one:**
  - volume ≥ about 260 EUP/day
  - each hub ≥ about 60 EUP/day, so that it is not a 1-worker hub at 15 EUP
  - customers spread so that most are within 3 km of a hub

## 7. Extra revenue (not netted in the TCO)

- **Afternoon use** of the 30+ e-vans and bikes: returns, empties, roll containers back into CST containers (empty containers return anyway), and parcels. This is what justifies the 4 h minimum paid. One more hour of paid work per van-day is worth about CHF 69.
- **Hub space rental.** The micro-hub and the Giesshübel yard sublet to courier, express and parcel firms or to cargo-bike operators. This uses the inner-city rent level of CHF 150–260/m² [CST].
- **Municipal services**: city waste and recycling logistics, construction logistics consolidation.
- **Public benefit, 62.5 EUP/day.**
  - Road is 14.0 kg CO2e/EUP. The last mile of the chain is 0.46 kg/EUP, excluding the funicular electricity.
  - 0 diesel trucks in the city before 07:00 instead of about 7–8 road trucks a day for these 3 shippers.

## 8. Risks

1. **Duplicated minimums.** At <250 EUP/day the second hub costs about 10 CHF/EUP of fixed hub cost, plus an under-used second fleet. If the lone-worker rule forces 2 staff, P3 drops to 6 CHF/EUP of headroom.
2. **Imbalance.** With the realistic, centre-heavy demand, Giesshübel gets 78 % of the volume and Leutschenbach 22 %. The north hub stays at minimum staffing. An S1 hub that grows into S2 later (open the 2nd site at about 250 EUP/day) is lower-risk.
3. **Funicular topology.** P3 needs a branch with a switching station and the most tunnel. P1 and P2 need an intermediate station on a continuous cable. None of this is costed: it sits in the main-haul allowance, which only reaches CHF 16–33/EUP.
4. **E-van payload** (0.85 t → 2.5 EUP) drives the fleet size. At 400 kg/EUP the margin falls about 1–11 CHF.
5. **Night work** needs permits (ArG) for hub staff from 02:15, and noise rules apply to pre-05:00 deliveries in residential Kreise.
6. **Micro-hub fed by shuttle (a2)** is uncompetitive because of the third step, the road shuttle and the night ban. Do not plan a satellite without its own funicular stop.
7. **Model limits.**
   - Straight-line distance × 1.3 (no road network).
   - Synthetic scaling.
   - 1 s solver limit.
   - The road benchmark (road_model abstraction: 2.5 km between stops, a 9 h cap) is not re-optimised per address.

## 9. Using the model

```python
import s2_model as m
cust, cand = m.load_inputs()
r = m.evaluate_location(cand["pairs"][2]["hubs"], cust, eup_weight_kg=250, min_paid_h=4)
r["cost_per_eup"], r["max_main_haul_per_eup"], r["lead_time"], r["vehicles"], r["staff"], r["assignment"]
```

- Hubs accept `role` (`peer`/`main`/`satellite`/`single`), `feed` (`funicular`/`shuttle`), `funicular_km`, `min_lease_m2` and `allowed_vehicles`.
- Customers accept `flows` per shipper. Pass `shippers=[...]` to run the bundling analysis.
- Every key in `DEFAULTS` can be overridden, and every one is tagged in the code.
