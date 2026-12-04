# S1 location test B: HB / Sihlpost (Kasernenstrasse / Europaallee service level, Kreis 4)

Candidate 47.3771 / 8.5351, `inner_city`, rent 190–260 CHF/m² (base 225) [CST range]. Design S1 "one hub".

**Verdict.** On cost this is the best or equal-best S1 site. It sits on the demand centroid (mean straight-line stem 1.9 km), so it gives the shortest lead time and the lowest last-mile km. The weak points are the site, not the economics:
- The hub only works as a basement or service-level operation inside a building owned by SBB Immobilien, next to schools and housing.
- A lift from an underground CST terminal is the real bottleneck. It decides the hub cost far more than rent does.

**Scores (1–10, 10 = best):** cost **7**, feasibility **4**, risk **4** (10 = low risk).

**Files in this folder:**
- `osm_fetch.py`: Overpass was down. It returned 502 or empty responses on 3 mirrors, so the script is kept but not used.
- `osm_summary.py`: summarises the cached extracts from S2_P2 / S0_HB / S1 relative to this point. Output in `osm/summary.json`. The Nominatim reverse lookup is in `osm/nominatim_reverse.json`.
- `osrm_fetch.py` and `osrm_analysis.py`: one OSRM table call (candidate + corrected point + 44 customer sites). Output in `osrm/table.json` and `osrm/detour_summary.json`.
- `runs.py`: all model runs (3 worker processes). It imports `02_scenarios/S1/s1_model.py` unchanged; the only patches are in memory and are listed in the docstring. Output:
  - `results/summary.csv` (51 rows)
  - `results/results_full.json` (including trip lists)
  - `results_run.log`
- `lift_check.py`: vertical-transfer capacity check. Output in `results/lift_check.json`.

**Labels:**
- [CST] data pack
- [CALC] model or derived
- [ASSUMPTION] own assumption
- [OSM] OpenStreetMap; cached Overpass extracts with timestamp 2026-12-04 20:37–20:53Z, Nominatim fetched 2026-12-04
- [OSRM] router.project-osrm.org, driving profile

All money is CHF per EUP on a full-cost basis, excluding the main haul, the same basis as the S1 README. MH is the maximum allowable main-haul cost, i.e. road minus chain.

---

## 1. Site reality check [OSM]

### What is at the point
- Nominatim returns **Kasernenstrasse 95** (a shop, node 1391326786), the ground floor of the **Sihlpost** building:
  - way 36927540, `building=commercial`, 6 levels
  - `owner=SBB Immobilien`, built 1927–30
  - 26 m from the building centroid
- The point is therefore correct: it is the historic rail-connected mail centre. Today it is offices, the PHZH campus and shops. There is no free hall at grade.

### Neighbours (distances from the point)

| Use | Distance | Building |
|---|---|---|
| School / university | 55 m | PHZH LAA, 8 levels |
| School / university | 80 m | Pestalozzianum, 8 levels |
| School / university | 101 m | Sihlhof school, 7 levels |
| **Housing** | 88 m | Lagerstrasse 1 (apartments, 5 levels) |
| **Housing** | 127 m | Kasernenstrasse 77 (8 levels) |
| **Housing** | 154–175 m | Militärstrasse 8, Reitergasse, Freischützgasse 4 |
| Bar | 99 m | Rio Bar |
| SBB track field | 189 m | at grade |
| SBB underground tracks | 193–197 m | Löwenstrasse through-station, `layer=-4` |

- Housing is a little further away than at S0_HB, where it was 15–60 m. Even so, an open night yard is not permittable here [ASSUMPTION ES III].
- The SBB underground tracks show that deep rail infrastructure already exists right next to the site.

### Space options
1. **Europaallee / Sihlpost underground service level, entered by the ramp at Lagerstrasse 47.3783 / 8.5340.**
   - It is an underground car park/service entrance, `layer=-1`, **`maxheight=4.1 m`** (node 3628302721), 155 m NW of the point.
   - This is the key finding. A **4.1 m clearance takes 3.5 t box vans (about 2.8–3.2 m) and even an 18 t e-truck (about 3.8–4.0 m)**, so the brief's "no 18 t" is about turning space and noise, not height.
   - **This is the proposed corrected point** ("ramp"). Loading would be fully underground, which removes the night-noise show-stopper.
2. **Sihlpost basement / former mail hall level.** It is plausible but there is no OSM evidence of a free court. Treat it as unverified [ASSUMPTION].
3. **City Parking (Gessnerallee)** at 164 m: `maxheight=2.10 m`, so it takes **bikes only**, not vans. Parkhaus HB (S0_HB) is 2.0 m.
4. **SBB yard strip** at about 190 m and beyond: at grade in the track field. It would mean an outdoor night yard next to housing and schools. Not recommended.

### Van access 04:00–07:00
- Kasernenstrasse is one-way (residential/tertiary) beside the building.
- The bus lanes and the Gessnerbrücke service roads at 69–91 m are `access=no` (bus/trolleybus only).
- Lagerstrasse, which leads to the 4.1 m ramp, is the usable access. OSRM routes reflect the one-ways: hub→customer detour 1.47, customer→hub 1.66.
- **Langstrasse quarter has night car bans `no @ (22:00-03:00)`** (Dienerstrasse and others, from S2_P2). These lie outside our departure window (from about 04:45) but block any return before 03:00.
- **Altstadt pedestrian zones allow delivery only from 05:00** [OSM]. The model's café window already starts at 05:00, so it fits.
- No `maxweight` tags were found.

## 2. Real distances [OSRM]

| Measure | Candidate 47.3771 / 8.5351 | Ramp 47.3783 / 8.5340 |
|---|---|---|
| Detour factor, hub → customers (distance-weighted) | **1.47** (median 1.34, p10–p90 1.22–1.93) | 1.50 |
| Detour factor, customers → hub | **1.66** (one-ways, Sihl/track barrier) | 1.53 |
| Mean road km, out / back | 2.70 / 3.05 km (5.4 / 6.4 min) | 2.78 / 2.84 km |

- Customer ↔ customer detour: 1.46 over all pairs, 1.53 under 3 km.
- Detour over all legs: 1.46. OSRM free-flow speed: 30 km/h.
- **The model's 1.5 is confirmed.** Runs use the full asymmetric OSRM matrix ("OSRM") as the main case and ×1.5 as a cross-check. Synthetic customers added for volume growth fall back to ×1.5.
- Model speeds are left unchanged at 20 km/h for vans and 14 km/h for bikes.

## 3. Results base + volumes [CALC]

The OR-Tools runs are **deterministic at a given input**: 2–3 repeats gave identical numbers. Solver noise therefore shows up only when inputs change slightly. OSRM vs ×1.5, and candidate vs ramp, differ by **about ±3–5 CHF/EUP**. That is mostly from the 4 h minimum driver shift and the van count (5 vs 7), because the km are almost the same (141 vs 142).

| Case | EUP/d | Hub | Last mile | **Chain** | Road | **Max MH** | Lead time hub / road (h) | Fleet | Bike share (drops) | km | CO2 LM / road (kg/EUP) | Staff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Café only, OSRM | 20 | 39.2 | 51.5 | **90.6** | 131.4 | **40.8** | 2.18 / 1.76 | 3 e-vans | 0 | 39 | 0.35 / 20.5 | 3 drivers, 12 h; hub 4 h + 4 h dispatcher |
| **Base 3 shippers, OSRM** | 55 | 22.2 | 45.6 | **67.8** | 135.6 | **67.8** | **2.18 / 2.63** | 7 e-vans, 19 trips | 0 | 141 | 0.47 / 19.2 | 7 drivers, 29 h; hub 5.2 h + 4 h |
| Base, ×1.5 | 55 | 21.6 | 41.3 | 62.9 | 135.6 | 72.7 | 2.18 / 2.63 | 5 e-vans, 20 trips | 0 | 142 | 0.47 | 5 drivers, 24 h |
| Base, ramp point, OSRM | 55 | 22.0 | 47.4 | 69.4 | 135.6 | 66.2 | 2.17 | 6 vans + 1 bike | 5 % | 150 | 0.47 | 7 drivers |
| Scaled, OSRM | 62.5 | 21.1 | 42.8 | **63.8** | 141.1 | **77.3** | 2.17 / 2.51 | 6 e-vans | 0 | 159 | 0.46 / 20.6 | 6 drivers, 28 h |
| Scaled, OSRM | 100 | 19.3 | 54.3 | **73.6** | 130.3 | **56.7** | 2.14 / 2.55 | 11 vans + 4 bikes | 20 % | 319 | 0.41 / 18.0 | 15 drivers, 70 h; hub 9.5 h |
| Scaled, OSRM (*) | 300 | 19.2 | 75.2 | **94.3** | 129.6 | **35.2** | 2.19 / 2.65 | 65 vans (*) | 0 | 835 | 0.50 / 17.5 | 65 drivers (*), hub 28.6 h, 3 unloading points, 2,700 m² |

(*) At 300 EUP the solver is time-limited (4 s) with no fleet search. It gives 108 trips on 65 vans, a poor chaining and an upper bound, just as in the S1 README. Site A on the same settings gets 97.5, so the comparison holds.

**Comparison with site A (Herdern) on the same settings (×1.5, 4 s)** [CALC]:

| EUP/d | A | B (×1.5) | B (OSRM) |
|---|---|---|---|
| 55 | 71.6 | 62.9 | 67.8 |
| 100 | 70.9 | – | 73.6 |
| 300 | 97.5 | – | 94.3 |

- **B ≈ A within noise.** B always has about 25–35 % fewer last-mile km: 141 vs 191 at 55 EUP, 835 vs 1,132 at 300.
- B's lead time is about 0.1 h shorter.
- The latest cut-off at the consolidation hub is **03:16** (A: 03:34).

## 4. Site sensitivities (base 55 EUP, OSRM, same tours unless noted) [CALC]

| Case | Chain | Δ vs base | Max MH |
|---|---|---|---|
| Base (rent 225) | 67.8 | – | 67.8 |
| Rent 190 / 260 | 66.9 / 68.7 | **−0.9 / +0.9** | 68.7 / 66.9 |
| Rent 260 at 300 EUP | 95.1 | +0.8 | 34.4 |
| **Vertical transfer 5 / 10 / 15 min per container (worker tied to the lift)** | 72.3 / 79.7 / 87.0 | **+4.5 / +11.9 / +19.2** | 63.3 / 55.9 / 48.6 |
| Same at 100 EUP | 78.0 / 85.3 / 92.7 | +4.4 / +11.7 / +19.1 | 52.3 / 45.0 / 37.6 |
| Same at 300 EUP | 98.8 / 106.1 / 113.5 | +4.4 / +11.8 / +19.2 | 30.8 / 23.4 / 16.0 |
| Vertical 10 min + rent 260 | 80.6 | +12.7 | 55.0 |
| 18 t e-truck allowed (the 4.1 m ramp permits it), re-solved | 65.4 | −2.4 | 70.2 (lead time 2.52 h, 4 vans + 1 truck, 5 drivers) |
| No 18 t / vans only (= base: inner_city already excludes 18 t) | 67.8 | 0 | 67.8 |
| **+5 min per stop** (walk from the loading point, basement exit), re-solved | 73.5 | **+5.7** | 62.1 |
| **Bikes forced, all customers ≤1.5 km** (32 % of drops, 1 EUP / 250 kg chunks = roll containers) | 83.6 | **+15.8** | 52.0 (13 riders/drivers) |
| **Bikes forced ≤2.5 km** (75 % of drops) | 148.3 | **+80.5** | **−12.8** (36 riders) |
| Bikes forced ≤1.5 km at 100 EUP (35 % of drops) | 86.4 | +12.8 | 43.9 |
| Vans charged full day (no second use) | 77.9 | +10.1 | 57.7 |
| Staff 94 CHF/h (market) | 81.4 | +13.6 | 54.2 |

### Lift bottleneck (`results/lift_check.json`)
Capacity of one lift = 60 / cycle × EUP per cycle [ASSUMPTION]. The pre-07 share of base volume is 51 % [CALC].

| Lift | Capacity |
|---|---|
| Container lift, 1 EUP per cycle, 5 / 10 / 15 min | **12 / 6 / 4 EUP/h** |
| 5 t goods lift, 4 EUP per cycle, 5 / 10 / 15 min | 48 / 24 / 16 EUP/h |

Lifts needed:

| EUP/day | Overnight feed 23–05 (6 h), 1-EUP lift at 5 / 10 / 15 min | Overnight, 4-EUP lift at 10 min | JIT pre-07 peak (51 % in 1.5 h), 1-EUP lift | JIT peak, 4-EUP lift at 10 min |
|---|---|---|---|---|
| 55 | 1 / 2 / 3 | 1 | 2 / 4 / 5 | 1 |
| 100 | 2 / 3 / 5 | 1 | – | 2 |
| 300 | 5 / 9 / 13 | **3** | 9 / 17 / 26 | 5 |

- The model's unloading-point count matches this: 1 → 2 → 3 → 4 at 55 EUP, and 3 → 6 → 12 → 18 at 300 EUP.
- **The morning peak fits only with an overnight buffer in the basement** (feed 23–05 in tour sequence) and multi-pallet lifts. JIT feeding through a single-EUP lift does not fit above about 20 EUP/day.
- An **automated vertical conveyor** (worker not tied to the lift) keeps the cost close to base. It adds about 5–15 min of lead time and the capex of the shaft [ASSUMPTION, not costed].

### Complementary use [CALC on ASSUMPTION]
Base space + infra + fleet parking = 6.5 CHF/EUP, about CHF 107k/yr at 55 EUP/day × 300 days.

| Income source | CHF/yr | CHF/EUP |
|---|---|---|
| Sublet 50 % of the 260 m² staging area 11:00–22:00 at 50 % rent (city services, courier micro-depot) | about 14.6k | 0.9 |
| Parcel-locker hosting, 2 banks at CHF 3–6k/yr | 6–12k | 0.4–0.7 |

- **Total offset about 1.3–1.6 CHF/EUP**, which covers the rent premium over A (225 vs 140 CHF/m², about 1.5 CHF/EUP) and the 190 → 260 rent swing (1.8).
- It does not cover the lift effect: about 12 CHF/EUP at 10 min with a worker tied to the lift.

## 5. Answers to `what_to_test`
1. **Rent/space in a basement logistics level vs 225.** Rent hardly matters: ±0.9 CHF/EUP for 190 / 260, under 1 at 300 EUP. A real access exists: the **4.1 m Lagerstrasse ramp** into the Europaallee/Sihlpost underground level [OSM]. Whether 450–700 m² (55–100 EUP) or about 2,700 m² (300 EUP incl. fleet) is actually free in an SBB Immobilien basement is **unverified**. 300 EUP/day almost certainly does not fit, so the fleet would have to be parked elsewhere.
2. **Vertical transfer of 5–15 min.** **This is the decisive cost risk**: +4.5 / +12 / +19 CHF/EUP if staff wait for the lift, cutting max MH from 68 to 49. The minimum workable design is:
   - multi-pallet lifts or a vertical conveyor;
   - overnight feed 23–05 into a basement buffer;
   - 1 lift at 55–100 EUP, 3–5 at 300.
3. **Van access 04:00–07:00 via Kasernenstrasse/Lagerstrasse.** It works. Lagerstrasse leads to the 4.1 m ramp. Kasernenstrasse is one-way and the bus-only lanes are excluded, so return legs are 1.66× straight line. Altstadt delivery from 05:00 fits the café window. The Langstrasse night bans (22–03) do not affect the 04:45+ departures.
4. **Can bikes take >40 % of drops?** **No, not economically.**
   - Café drops of 2 EUP at 400 kg and gastro drops at 350 kg/EUP exceed the 250 kg bike payload. Forcing a roll-container split gives +16 CHF at 32 % of drops and +80 CHF (worse than road) at 75 %.
   - The solver chooses bikes on its own only at 100 EUP: 20 % of drops, 4 bikes.
   - Bikes make sense for the light 0.5-EUP F&V drops and the Altstadt lanes only.
5. **Complementary use.** It offsets about 1.3–1.6 CHF/EUP, which equals the rent premium. It is worth doing for the permit story (city services, parcel lockers), not as a cost lever.

## 6. Red flags
- **Underground CST terminal plus lift** under a 1930 listed-era SBB building (wikidata Q1450275), next to the Löwenstrasse tunnel at `layer=-4`. Major civil works, not a lease.
- **Night handling 55–130 m from schools and apartments.** It is acceptable only if everything is underground and vehicles are electric. Any at-grade yard is a show-stopper.
- **Scaling.** 300 EUP/day needs about 2,700 m² and 3–5 lifts. That is not credible in the inner-city basement, so beyond about 100 EUP/day pair it with an edge hub (S2 logic).
- **Modelling limit.** The 300-EUP case is solver-limited, giving an upper bound of 94 CHF/EUP.
