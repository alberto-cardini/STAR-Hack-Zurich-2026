# S0-HB: location test, design S0 "no hub" at Zurich HB north / Sihlquai (Kreis 5)

Candidate point 47.3812, 8.5355, `inner_city`, rent 200–260 CHF/m²/yr [CST range], base 230.

**Verdict:** the costs are good, about 1.5–2 CHF/EUP worse than S0-BINZ and 5–9 better than S0-MUL. The site itself is weak:
- The exact candidate point is a residential building.
- The realistic footprint is the edge of the SBB yard along Sihlquai, or something underground.
- 03:45–07:45 operations sit 15–150 m from apartments.

**Scores (1–10, 10 = best):** cost **7**, feasibility **4**, risk **4** (10 = low risk).

**Files in this folder:**
- `osrm_table.py`: one OSRM table call. Output in `osrm/table.json` and `osrm/detour_summary.json`.
- `osm_summary.py`: summarises one Overpass extract (250 m radius) plus one Nominatim reverse lookup. Output in `osm/`.
- `run_s0_hb.py`: all model runs. It imports `02_scenarios/S0/s0_model.py` unchanged. Output:
  - `results/summary.csv` (56 cases, one row each)
  - `results/results_full.json` (full model output per case)
  - `results_run.log`

**Labels:**
- **[CST]** data pack
- **[CALC]** model output or derived
- **[ASSUMPTION]** own assumption
- **[OSM]** OpenStreetMap, Overpass timestamp 2026-12-04 20:53Z
- **[OSRM]** router.project-osrm.org, driving profile

All money is CHF per EUP, full-cost basis as in the S0 README. "MH" is the maximum allowable main-haul cost (road − S0), given as vs 18 t diesel reference / vs best road option.

---

## 1. Site reality check [OSM]

**What is at the point.** Nominatim reverse geocoding returns **Hafnerstrasse 24, an apartment building** (way/123415520, 8005 Industriequartier).
- The candidate coordinate is inside a residential block. It is not on rail land.
- Within 15–62 m there are apartments at:
  - Hafnerstrasse 23 and 24
  - Konradstrasse 30–52 (4–7 storeys)
  - Limmatstrasse 27–35
- Also nearby:
  - Hotel, Konradstrasse 39, at 50 m.
  - Berufsschule (vocational school) at 58 m.
  - Residential buildings at Hafnerstrasse 9 and 11 at 77–86 m.
  - Nightclubs at 118–137 m (Kauz, Flamingo, Attica). The block already has night activity, but it is a dense residential setting.

**Plausible space for the portal:**
- **SBB yard tracks** (`service=yard`, operator SBB) lie 80–200 m SW at 47.3797–47.3809 / 8.531–8.534. A strip along the track-field edge there is the realistic at-grade site.
- **Underground SBB sidings** (`layer=-3`) at about 180 m S (47.37965, 8.5362). Existing underground rail infrastructure makes a shaft or lift portal plausible.
- **Parkhaus Hauptbahnhof** (multi-storey, Sihlquai 41) at 162 m. One car-park entrance is tagged `maxheight=2` m. **No e-van (≥2.5 m) or 7.5 t truck access**, so a car-park level is only usable for e-cargo bikes. The second entrance has no height tag, so check it on site.
- Private surface parking lots and warehouse/"roof" structures 75–180 m away (Ausstellungsstrasse 38/40 service buildings, warehouses at 105–226 m). These are small brownfield options, but every one of them has housing next door.

**Truck/van access:**
- Sihlquai (`tertiary`, 30–50 km/h) at about 200 m, with Zollbrücke at 240 m. Sihlquai connects to Limmatplatz, Hardbrücke and the city ring.
- No `maxweight` tags were found in the 250 m radius.
- The immediate streets are 30 km/h residential (Hafner-, Konrad-, Limmatstrasse). Hafnerstrasse, Josefstrasse, Zollstrasse and Radgasse are **living streets (Begegnungszonen, 20 km/h) at 103–208 m**. Trucks must reach the portal from Sihlquai directly, not through the block.

**Pedestrian zones and delivery windows:**
- No pedestrian zone within 250 m. The Altstadt and Bahnhofstrasse zones are at about 1 km, with their own delivery windows [ASSUMPTION: Stadt Zürich typically allows deliveries in pedestrian zones in the morning until about 11:00]. That matters for customers, not for the portal.

**Noise:**
- Portal work runs 03:45–07:45 in the base case.
- [ASSUMPTION] The Kreis 5 mixed zone is noise sensitivity level ES III. Loading noise at night next to apartments at 15–100 m is the main permitting risk.
- **Mitigation that is required:** an enclosed or indoor loading strip, e-vehicles only, and no reversing alarms. Sensitivity 4 below costs this.

## 2. Real distances [OSRM]

One table call: the portal plus 71 unique customer coordinates (the 3-shipper set), 72 × 72, with distance and duration.

| Measure | Value |
|---|---|
| Detour factor, portal → customers (distance-weighted) | **1.71** (median 1.63, p10–p90 1.32–2.82) |
| Detour factor, customers → portal | **1.56** |
| Detour factor, customer ↔ customer (< 3 km) | **1.58** (median 1.52) |
| Mean distance portal → customer | 1.36 km straight line / **2.32 km road** / 5.0 min |
| OSRM median speed | 27–28 km/h (free flow) |

- The model's 1.3 detour is **too optimistic for Zurich, and especially for HB**. The track field, the Limmat/Sihl and one-way streets force long detours to Kreis 1 and 4.
- How the measured distances were used:
  - **Main mode `osrm`:** every leg (portal ↔ customer and customer ↔ customer, asymmetric) uses the real OSRM road km. This is done by swapping `s0_model.hav_km` in memory with `detour_factor=1.0`; the file is not modified. Points outside the matrix (the densified 300-EUP set) fall back to straight line × 1.6.
  - The road comparator's in-city hops get the same real km, which is fair to both chains.
- **Speeds are left at the model's urban speeds** (18 km/h trucks, 20 km/h vans [ASSUMPTION road thread]). OSRM free flow (28 km/h) is optimistic for daytime, though realistic at 05:00.
- A sensitivity with OSRM speeds (`traffic_time_factor=0.65`, both chains) is reported. It shrinks the road benchmark a lot (118 → 78), so **the road-speed assumption matters more than the detour factor**.

## 3. Results [CALC]

### 3a. Customer sets × distance basis

| Case | S0 | Road ref / best | MH ref / best | Lead time S0 / road avg (h) | Vehicles | Bike share |
|---|---|---|---|---|---|---|
| 1 shipper 20 EUP, model 1.3 | 68.2 | 110.6 / 77.5 | 42.4 / 9.3 | 2.45 / 1.72 | 2 e-van | 0 |
| **1 shipper, OSRM** | **76.0** | 111.3 / 77.9 | **35.4 / 1.9** | 3.51 / 1.73 | 2 × 7.5 t | 0 |
| 2 shippers 51 EUP, model 1.3 | 53.0 | 106.4 / 85.7 | 53.3 / 32.7 | 3.41 / 2.39 | 3 × 7.5 t | 0 |
| **2 shippers, OSRM** | **54.2** | 118.0 / 87.6 | **63.7 / 33.4** | 3.48 / 2.43 | 3 × 7.5 t | 0 |
| 3 shippers 100 EUP, model 1.3 | 48.4 | 83.8 / 72.2 | 35.4 / 23.8 | 2.86 / 2.95 | 5 × 7.5 t + 1 bike | 4 % |
| **3 shippers, OSRM** | **50.7** | 91.0 / 74.5 | **40.4 / 23.8** | 2.96 / 3.02 | 6 × 7.5 t | 0 |
| 2 shippers, OSRM + OSRM speeds | 51.5 | 78.1 | 26.6 / 18.4 | 3.38 / 2.18 | 3 × 7.5 t | 0 |
| 3 shippers, OSRM + OSRM speeds | 49.5 | 66.4 | 16.8 / 11.6 | 3.15 / 2.68 | 6 × 7.5 t | 0 |

**Cost breakdown, 2 shippers, OSRM (CHF/EUP):**

| Component | CHF/EUP |
|---|---|
| Handling rate | 6.55 |
| Portal staff (1 coordinator, drivers discharge their own containers) | 3.86 |
| Chilled | 0.79 |
| Space (268 m² × 230) | 4.04 |
| Bays, chargers, yard (135 m²) | 1.63 |
| Vehicles | 37.38 |

**By wave, 2 shippers, OSRM:**

| Wave | S0 / road | MH | Container dispatch at consolidation hub |
|---|---|---|---|
| Pre-07 | 48.4 / 118.0 | **69.6** | 02:22–02:47 |
| Day | 61.4 / 88.6 | **27.2** | |

**Other figures (2 shippers / 3 shippers, OSRM):**
- Last-mile km: 79 / 123, against road 953 / 1,391 km.
- CO2: **0.42 / 0.34** kg CO2e per EUP, against road 18.5 / 13.8.
- Staff: 3 drivers + 1 portal worker / 6 drivers + 4 portal workers (12 h).

**On time after a funicular delay** (share of EUP still on time):

| Delay | 1 shipper | 2 shippers | 3 shippers |
|---|---|---|---|
| 15 min | 100 % | 96 % | 90 % |
| 30 min | 80 % | 88 % | 81 % |
| 60 min | 50 % | 80 % | 70 % |

### 3b. Volume scaling (3-shipper mix, OSRM)

| EUP/day | S0 | Road ref | MH ref / best | Lead time S0 / road | 7.5 t trucks | Drivers / portal workers | Peak discharge (EUP/h) / unloading points | Area + yard (m²) | CO2 S0 / road |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 50.7 | 91.0 | 40.4 / 23.8 | 2.96 / 3.02 | 6 | 6 / 4 | 74 / 4 | 470 + 270 | 0.34 / 13.8 |
| 150 (drops ×1.5) | 43.5 | 67.4 | 23.9 / 18.0 | 3.06 / 2.66 | 8 | – | – / 4 | – | – |
| 200 (drops ×2) | 37.5 | 58.1 | 20.6 / 15.8 | 2.69 / 2.56 | 8 | – | – / 5 | – | – |
| 300 (drops ×3) | 34.1 | 50.4 | 16.3 / 14.0 | 2.65 / 2.28 | 12 | 12 / 8 | 147 / 8 | 922 + 540 | 0.23 / 8.5 |
| 300 (addresses ×3) | 47.5 | 69.0 | 21.4 / 16.4 | 2.97 / 2.97 | 16 + 5 bikes | 21 / 9 | 183 / 9 | 1,128 + 740 | 0.24 / 9.6 |

On-time share after a funicular delay at 300 EUP (drops ×3): 98 / 90 / 79 % at 15 / 30 / 60 min.

### 3c. Comparison with the edge sites (same distance basis)

The OSRM matrix exists only for HB, so the comparison uses the scalar factors.

| Case | S0-HB | S0-BINZ | S0-MUL |
|---|---|---|---|
| 2 shippers, ×1.3 | 53.0 | **51.0** | 56.5 |
| 2 shippers, ×1.6 | 54.7 | **52.8** | 59.9 |
| 3 shippers, ×1.3 | 48.4 | 48.4 | 58.3 |
| 3 shippers, ×1.6 | 49.0 | 49.0 | 59.4 |

- HB has the measured portal-out detour of 1.71. With real OSRM legs it comes out at 54.2 / 50.7, so in reality it is likely **about 1.5–2 CHF/EUP above BINZ**.
- The central location does **not** pay off. Rent is +80 CHF/m² (≈ +1.5 CHF/EUP), and the track-field detour cancels the shorter straight-line distances.

## 4. Site-specific sensitivity [CALC] (OSRM basis)

| Case | 2 shippers: S0 / MH ref / MH best | 3 shippers: S0 / MH ref / MH best | 300 EUP (drops ×3): S0 / MH ref / MH best |
|---|---|---|---|
| **Base (rent 230)** | **54.2 / 63.7 / 33.4** | **50.7 / 40.4 / 23.8** | **34.1 / 16.3 / 14.0** |
| Rent 200 | 53.6 / 64.4 / 34.0 | 50.0 / 41.0 / 24.4 | 33.7 / 16.7 / 14.4 |
| Rent 260 | 54.9 / 63.0 / 32.7 | 51.3 / 39.7 / 23.1 | 34.6 / 15.9 / 13.6 |
| Transfer 15 min (shaft/lift) | 54.2 (lead time 3.48 → **3.65 h**) | 50.7 (2.96 → 3.13 h) | 34.1 (2.65 → 2.81 h) |
| Unloading points ≤ 3 | already 2 | **49.5** / 41.5 / 25.0: discharge stretched with 30 min sync slack; lead time 2.96 → 3.21 h | **Not reachable.** Even with 120 min slack and driver discharge it needs ≥ 4 points (34.9, lead time 4.63 h, staging 168 EUP) |
| **No outdoor loading before 06:00** (portal opens 06:00) | **88.0 / 30.0 / −0.3**: 7 trucks instead of 3; on time after 30 min delay drops to 57 % | 53.8 / 37.3 / 20.7 | 34.1 / 16.4 / 14.1 |
| Enclosed indoor bay instead (rent 260 + enclosure 800 CHF/m² [ASSUMPTION], 15 y, 4 %) | 56.2 / 61.8 / 31.4 (+1.3 enclosure) | 52.4 / 38.6 / 22.0 | 35.3 / 15.1 / 12.8 |
| +5 min per stop, S0 only (no kerb space) | 59.6 / 58.3 / 27.9 | **63.0** / 28.0 / 11.5 (9 trucks) | – |
| +5 min per stop, both chains | 59.6 / 69.1 / 37.7 | 63.0 / 41.7 / 24.3 | – |
| Combined: rent 260 + transfer 15 + enclosed + 5 min/stop (S0) | 61.6 / 56.4 / 26.0 | 65.5 / 25.5 / **8.9** | – |
| Roll containers (1 step, reference) | 45.6 / 72.3 / 42.0 | 44.0 / 47.0 / 30.4 | 27.8 / 22.6 / 20.3 |

## 5. Answers to `what_to_test`

1. **Bike share and S0 cost vs the edge sites.**
   - Bike share is **0 %** with real distances and 0–4 % with ×1.3 (one bike at 100 EUP). Only the densified 300-EUP set, with 0.5-EUP drops, uses 5 bikes for 4.7 % of EUP.
   - The cargo-bike premise of the central site does not hold for these customers. The drops are 1–2 EUP, which is over the bike's 1 EUP / 250 kg, and road detours from HB are 1.6–1.7.
   - Cost is about equal to BINZ on the scalar basis, and realistically +1.5–2 CHF/EUP. MUL is +5–10 CHF/EUP.
2. **Rent 260 and transfer 15 min.**
   - Rent 260 costs only +0.6–0.7 CHF/EUP.
   - Transfer 15 min costs nothing in last-mile cost: its cost is in the main haul or shaft. It adds +0.17 h lead time, and containers must leave the consolidation hub 10 min earlier (about 02:12 for the cafés).
3. **Peak discharge with ≤ 3 unloading points.**
   - Enough up to about 100 EUP/day. Spreading container arrival with 30 min sync slack brings the peak from 74 to 51 EUP/h, and is even 1.2 CHF/EUP cheaper (fewer peak workers).
   - At 300 EUP/day it is **not** enough: the peak is 147 EUP/h, which needs 7–8 manual points, and still ≥ 4 points even with 2 h of pre-staging.
   - A tight HB footprint therefore caps S0-HB at roughly 100–150 EUP/day unless discharge is automated.
4. **Noise at 04:00 next to housing.**
   - [OSM] Apartments are 15–100 m away. The portal is staffed 03:45–07:45, and 7.5 t trucks leave at 05:00.
   - If loading outdoors before 06:00 is refused, the 2-shipper case collapses (S0 88 CHF/EUP, MH vs best road −0.3). The pre-07 café wave needs 7 trucks for 1-hour tours.
   - Larger volumes (3 shippers, 300 EUP) survive (+3 / ±0 CHF), because daytime volume fills the trucks.
   - **An enclosed, indoor or underground bay is mandatory at HB.** It costs about +1.3–2 CHF/EUP, which is affordable.

## 6. Red flags

- **The candidate coordinate is an apartment building.** The site must move about 100–200 m SW onto SBB yard land along Sihlquai, or underground (there are SBB sidings at layer −3). That needs SBB as landlord, and its availability is unknown [ASSUMPTION].
- **The car park is not usable for vans or trucks.** Parkhaus HB has a 2.0 m height limit on one entrance [OSM].
- **Night noise next to housing.** Without an enclosed bay, the café wave becomes uneconomic.
- **The 1-shipper case is barely viable.** MH vs the best road option is only 1.9 CHF/EUP.
- **Peak capacity is limited by the footprint.** At 300 EUP/day it needs ≥ 4–8 unloading points.
- **The model's 1.3 detour understates real km by about 25 %** [OSRM 1.56–1.71]. The **road urban speed** assumption (18 vs 28 km/h) swings the maximum main haul by −35 to −60 %.
- **+5 min per stop** (no kerb space in Kreis 1/4/5) costs +5–12 CHF/EUP for S0.
