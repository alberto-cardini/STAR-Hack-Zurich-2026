# S0-MUL: "no hub" portal on the Mülligen rail land (Kreis 9, Altstetten–Schlieren border)

**Design S0:** the funicular ends at a CST portal. Containers are cross-docked straight onto last-mile vehicles. There is no buffer and no storage.

Model: `work/02_scenarios/S0/s0_model.py`, imported unchanged. Cost basis is **full cost**, as in the S0 thread. Main haul is **excluded**. All money is CHF per EUP.

Tags:
- **[CST]** data pack
- **[CALC]** derived
- **[ASSUMPTION]** own
- **[OSM]** OpenStreetMap (Overpass/Nominatim, queried 2026-12-04)
- **[OSRM]** router.project-osrm.org table service, driving profile, one call with 75 points

## Files

| File | Purpose |
|---|---|
| `osm_fetch.py`, `osm_fetch2.py` | Overpass checks at the candidate point and at the corrected site. Raw data in `raw/osm_mul*.json`, summaries in `results/osm_summary*.json` |
| `raw/nominatim_*.json` | Nominatim lookups for Post Mülligen / Mülligen |
| `osrm_table.py`, `osrm_analysis.py` | One OSRM table call: 4 portals + 71 unique customer points. Output: `results/osrm_analysis.json` |
| `mul_common.py` | Imports the S0 model and patches it **at runtime only**: OSRM road km, OSRM minutes × truck factor, and a time-of-day rush factor. The model file is not modified |
| `runs.py` | All runs, about 40 s. Writes `results/runs.csv` / `runs.json` (78 rows), `results/shift_plans.json` and `results/runs.log` |

A third Overpass query for polygon areas failed on both endpoints (empty reply). I dropped it rather than retry again, so the yard's land area is **not quantified**.

## 1. Site reality check [OSM]

**The candidate coordinate is wrong.** The point in `candidates.json` (47.3855, 8.4735) is **not rail land**. Within 700 m of it, OSM shows:
- Friedhof Eichbühl (cemetery) at 0.18 km
- construction sites at 0.16 km
- farmland/meadow (Grünhölzli, Dunkelhölzli) at 0.33 km
- residential at 0.34 km
- **no railway at all within 700 m**
- the only nearby access road, "Im Struppen", has a 28 t limit

At 04:00 this is a noise-sensitive urban edge.

**The actual rail/logistics land is about 1.0 km further north.** Nominatim and Overpass place:
- **Rangierbahnhof Mülligen**, landuse=railway, centroid 47.3954, 8.4740
- **Postzentrum Mülligen**, Zürcherstrasse 161 in Schlieren, building=warehouse, at 47.3960, 8.4695

I therefore re-sited the portal to **MUL_rail = 47.3945, 8.4745**, at the south edge of the yard. Within 600 m of that point, OSM shows:

**Rail and logistics**
- 88 `railway=yard` tracks (nearest 0.03 km), 5 sidings (0.15 km) and main lines 710/711.
- Buildings "Cargo Domizil Zentrum Mülligen", "Stellwerk Zürich Mülligen" and "Gleis 70" are on site.
- Postzentrum Mülligen is 0.41 km away.
- Hitachi Energy industrial land is 0.27 km away.

**Truck access**
- A1 junction "Zürich Altstetten" (exit 2) is **0.43 km** away. The A1H feeder and Bernerstrasse (primary, 60 km/h) are 0.35–0.42 km away.
- Local access is via Vulkanstrasse (`hgv=delivery`, 30 km/h) and Farbhof-/Hermetschloostrasse.
- **Europabrücke is tagged `hgv=no`.** Trucks over 3.5 t cannot use it as a short-cut north to Höngg/Kreis 10.

**Neighbours**
- Wohnsiedlung Im Stückler (residential) at 0.41 km.
- Allotment gardens at 0.29 km.
- Swiss Life Arena at 0.43 km. It has evening events, so no conflict at 04:00.
- Construction sites "Anschluss Schlieren" and "Urban Pulse" are nearby, which signals development pressure on this land.

**Noise:** a portal on the yard's south edge is about 400 m from housing, with the yard and road in between. That is acceptable for 03:00–05:00 operation [ASSUMPTION; no noise study].

Both coordinates were run. Results differ by ≤ 0.6 CHF/EUP, because the two points are 1 km apart and both lie west of the customers. **Everything below uses MUL_rail.**

## 2. Real distances [OSRM]

The S0 model assumes straight line × 1.3, and 18 km/h for trucks / 20 km/h for vans.

| Measured | MUL_rail | MUL_given | BINZ (ref) | HB (ref) |
|---|---|---|---|---|
| Mean straight-line distance, portal → customer (km) | 5.12 | 4.86 | 2.21 | 1.36 |
| Mean road distance, portal → customer (km), out / back | 6.45 / 6.28 | 5.97 / 6.35 | 3.19 / 3.35 | 2.32 / 2.12 |
| **Detour factor**, portal legs | **1.26 / 1.23** | 1.23 / 1.31 | 1.45 / 1.52 | 1.71 / 1.56 |
| Car free-flow speed, portal legs (km/h) | 34.5 | 34.3 | 30.8 | 28.0 |
| Mean minutes, portal → customer: OSRM car / old model truck | 11.2 / 22.2 | 10.5 / 21.1 | 6.2 / 9.6 | 5.0 / 5.9 |

Between customers, OSRM gives:
- **Detour 1.58** for pairs < 3 km, at 28.6 km/h.
- Detour 2.68 for nearest-neighbour hops (0.27 km straight line, one-way streets), at 25.1 km/h.

**How the measured distances are fed into the model.** I patch `hav_km` at runtime so that model km equal OSRM km, which gives each leg its own real detour. S0 vehicle time is set to OSRM car minutes × **1.3** [ASSUMPTION: truck/van vs car, traffic lights, kerbside approach].

**Morning rush test.** Every leg that starts at or after **06:30** gets **×1.3**, and ×1.5 in the sensitivity [ASSUMPTION]. The same factor applies to road trucks in windows starting at or after 06:30. Road wave-1 trucks keep ×1.0, which slightly favours road.

**Road benchmark.** Its city speed is set to the same calibrated 22 km/h (28.6 / 1.3), and its hops use OSRM km.

**Headline mode = "osrm_rush".**

**What this means for Mülligen:**
- Its approach into town is relatively straight (via Badener-/Hohlstrasse), with a detour of 1.25.
- It is fast: OSRM shows **11 min** where the old model assumed 22.
- So OSRM *helps* the edge site in time, but not in km: Mülligen still drives 6.4 road-km per customer vs 3.2 from Binz.

## 3. Results, headline mode (OSRM + rush), MUL_rail, rent 120

| Case | S0 CHF/EUP | of which last mile | Road 18 t ref | Best road | **Max main haul** (ref / best) | Per wave (ref) | Lead time S0 / road, avg h | S0 / road, max h |
|---|---|---|---|---|---|---|---|---|
| 1 shipper, 20 EUP/d | **72.0** | 52.2 | 89.6 | 77.4 | **17.6 / 5.4** | pre-07: 17.6 | 3.58 / 1.86 | 4.5 / 2.4 |
| 2 shippers, 51 EUP/d | **56.6** | 42.0 | 102.8 | 90.3 | **46.2 / 33.8** | pre-07 53.3; day 28.8 | 3.59 / 2.62 | 4.7 / 5.7 |
| 3 shippers, 100 EUP/d | **58.4** | 43.4 | 86.2 | 78.8 | **27.8 / 20.3** | pre-07 47.0; day 18.8 | 3.97 / 3.26 | 6.7 / 5.9 |

The last-mile column is from `runs.json`.

**Same customers, Binz portal, same mode:** S0 costs 65.8 / 51.5 / 52.2, with a max main haul of 23.8 / 51.3 / 34.0.

**The Mülligen last-mile penalty is +5 to +6 CHF/EUP** [CALC]. In the old model mode it was +5.8 at 2 shippers and +9.8 at 3 shippers. In OSRM mode it is +6.2 / +5.1 / +6.2 for 1 / 2 / 3 shippers.

**Operations [CALC]:**

| Volume | Fleet | Drivers | Portal staff | Containers leave the consolidation hub | Portal area + yard |
|---|---|---|---|---|---|
| 2 shippers | 3 × 7.5 t e-truck, 04:10–10:20 | 3 | 1 worker, 03:45–08:00 | 02:26–02:46 for wave 1 | 268 + 135 m² |
| 3 shippers | 5 × 18 t e-truck | 5 | 4 workers, 04:15–08:00 | – | 446 + 300 m² |

At 3 shippers the long edge tours favour the big truck.

**Bike share is 0 %** in the headline runs. Bikes cannot reach customers from the edge: the nearest is 4 km by road and the average 6.4 km.

**km and CO2:**

| Volume | Last-mile km/day, S0 | Road km/day | kg CO2e/EUP, S0 | kg CO2e/EUP, road |
|---|---|---|---|---|
| 2 shippers | 129 | 757 | 0.66 | 14.7 |
| 3 shippers | 173 | 1,196 | 0.63 | 11.8 |

S0 is 0.44 / 0.41 at Binz: more km, but still about 95 % below road.

**Robustness: share of EUP still on time after a funicular delay just before the wave:**

| Case | 15 min | 30 min | 60 min |
|---|---|---|---|
| 2 shippers | 96 % | 92 % | 88 % |
| 3 shippers | 91 % | 90 % | 80 % |
| Pre-07 drops alone | 93 % | 86 % | 79 % |
| 1 shipper (cafés) | 90 % | 80 % | 50 % |

### Volume scaling (headline mode)

| EUP/day | MUL S0 | BINZ S0 | Road ref | Max main haul MUL / BINZ | MUL fleet | MUL lead time S0 / road, avg h |
|---|---|---|---|---|---|---|
| 20 | 72.0 | 65.8 | 89.6 | 17.6 / 23.8 | 2 × 7.5 t | 3.58 / 1.86 |
| 51 | 56.6 | 51.5 | 102.8 | 46.2 / 51.3 | 3 × 7.5 t | 3.59 / 2.62 |
| 100 | 58.4 | 52.2 | 86.2 | 27.8 / 34.0 | 5 × 18 t | 3.97 / 3.26 |
| 200 (drops ×2) | 46.1 | 41.3 | 61.4 | 15.2 / 20.0 | 9 × 18 t | 3.55 / 2.76 |
| 300 (drops ×3) | 40.4 | 33.8 | 53.7 | 13.3 / 19.9 | 17 × 7.5 t | 3.04 / 2.48 |
| 300 (addresses ×3) | 52.5 | 47.7 | 72.5 | 20.0 / 24.7 | 15 × 18 t | 4.02 / 3.16 |

At 300 EUP/d the site needs about **1,100–1,200 m² of loading strip plus 770–900 m² of yard**, 15–17 drivers and up to 9 portal workers.

## 4. Site-specific sensitivity (MUL_rail, headline mode)

| Case | S0, 2 shippers | Max main haul (ref / best), 2 shippers | S0, 3 shippers | Max main haul (ref / best), 3 shippers | Note |
|---|---|---|---|---|---|
| Base | 56.6 | 46.2 / 33.8 | 58.4 | 27.8 / 20.3 | |
| Rent 100 / 150 | 56.1 / 57.3 | 46.7 / 45.6 | 58.0 / 59.0 | 28.2 / 27.2 | **Rent is irrelevant: ±0.6** |
| Roll containers (1 step) | 48.2 | 54.6 / 42.1 | 51.0 | 35.2 / 27.8 | |
| No 7.5 t (CST vehicles only) | 67.9 | 34.9 / 22.4 | 57.0 | 29.2 / 21.8 | The 7.5 t is worth 11 CHF at 2 shippers. At 3 shippers the 18 t is chosen anyway |
| **E-van only** | 79.1 | 23.7 / 11.2 | 80.3 | **5.9 / −1.6** | 5 / 13 vans, 370 / 710 km/d |
| E-van only, pre-07 windows open 04:00 (vans leave about 03:45) | 79.1 | 23.7 / 11.2 | 79.4 | 6.8 / −0.6 | **No gain**: van capacity binds, not time. Containers would leave the consolidation hub at 01:42 |
| Auto fleet, windows open 04:00 | 56.6 | 46.2 | 58.4 | 27.8 | Unchanged: the >3.5 t trucks still wait until 05:00 |
| 7.5 t night-ban permit (from 03:00) | 58.8 | 44.0 / 31.5 | 56.4 | 29.8 / 22.3 | ±2 CHF. Robustness at 2 shippers rises to 100/100/96 % |
| +5 min per stop, S0 only | 63.0 | 39.9 / 27.4 | 64.5 | 21.7 / 14.2 | +6.4 CHF. Robustness at 2 shippers falls to 94/79/59 % |
| +5 min per stop, both chains | 63.0 | 68.7 / 37.4 | 64.5 | 45.2 / 27.9 | Road suffers more |
| Rush ×1.5 after 06:30 (both) | 57.9 | 47.8 / 35.4 | 59.6 | 30.0 / 22.6 | |
| Rush ×1.3, S0 only (road free-flow) | 56.6 | 42.0 / 29.5 | 58.4 | 22.1 / 14.7 | Worst-case fairness |
| Slow city (truck factor 1.6) + rush | 59.3 | 63.2 / 32.8 | 59.8 | 36.8 / 20.2 | |
| Night mode "cost" (10 %, both chains) | 50.2 | 41.2 / 29.7 | 54.1 | 24.9 / 17.9 | |
| Funicular 45 / 40 km | 56.6 | 46.2 | 58.4 | 27.8 | Lead time 3.45 / 3.31 h (2 shippers), 3.83 / 3.69 h (3 shippers) |

## 5. Answers to the what_to_test questions

**1. Last-mile km and cost penalty vs central sites.**
- Last-mile km/day is **+56 % at 2 shippers** vs Binz (129 vs 83 km) and +16 % at 3 shippers (173 vs 149 km).
- The cost penalty is **+5 to +6.5 CHF/EUP at every volume from 20 to 300 EUP/d** [CALC, OSRM].
- The max main haul is correspondingly 5–7 CHF/EUP lower than at Binz.
- OSRM confirms the S0 thread's "+5–10" estimate at the lower end. The edge approach is fast (34 km/h free-flow, detour 1.25), but the extra distance remains.

**2. 7.5 t e-truck share and the night ban.**
- **100 % of S0 EUP ride on vehicles over 3.5 t**: 7.5 t up to 51 EUP/d, 18 t at 100–200 EUP/d.
- All of them are bound by the 05:00 start. Leaving the portal at 05:00 and reaching town about 05:15 still serves every pre-07:00 drop, with **0 late EUP in all runs**. Wave-1 slack is thin: 79 % on time after a 60 min delay.
- **An e-van-only fleet leaving at 04:00 fits the window but is uneconomic.** It costs 79 CHF/EUP. The max main haul falls to 24 at 2 shippers and 6 at 3 shippers, and to 11 / −2 against best road. The binding constraint is van payload (2–4 EUP), not the departure time.
- A night-ban permit for silent e-trucks buys robustness, not cost.

**3. Does the pre-07:00 wave still fit?**
- Yes. The pre-07 wave alone costs 73.7 vs road 115.0, giving a **max main haul of 41 CHF/EUP**. This is still where S0 earns its money at Mülligen.
- The daytime wave is weak: max main haul 19–29, or 15–22 vs best road if road also gets the rush.

**4. Lead time.**
- S0 averages 3.6–4.0 h, against road at 2.6–3.3 h, so S0 is **0.7–1.0 h worse than road**.
- It is also 0.4–0.9 h worse than at Binz, because the last-mile tours are longer.
- Wave-1 containers must leave the consolidation hub at **02:25–03:00**, against 04:57 for road.
- The 3-shipper maximum is 6.7 h, from long 18 t day tours.

**5. Shorter funicular: main-haul allowance freed.**
- If the line comes from the west (Limmattal) [ASSUMPTION about the alignment], Mülligen saves the last **about 5 km** (straight line from Mülligen to Binz is 5.0 km [CALC]) of what would be **inner-city tunnel plus a deep shaft**. It also allows an **at-grade portal** on rail land.
- In lead time, the shorter line gives back about 0.14 h per 5 km.
- In money: at an equal per-km main-haul cost, Mülligen's allowance per funicular km is 46.2 / 45 = **1.03 CHF/EUP·km** vs Binz's 51.3 / 50 = 1.03 at 2 shippers, and 0.62 vs 0.68 at 3 shippers. This is **a tie at linear costs**.
- **Mülligen wins whenever the last 5 urban km plus the city shaft cost more than about 5–7 CHF/EUP**, i.e. more than about 11–13 % of the main-haul budget. Because urban tunnelling and a shaft cost much more per km than the rural section, this is likely but **not proven** (there are no CST main-haul data).

**6. Space, charging and growth, and the upgrade path to S1.**
- The site has cheap land (100–150 CHF/m²; rent hardly matters at ±0.6 CHF/EUP), A1 access in 0.4 km, existing yard tracks and sidings, and a neighbouring logistics cluster (Post, Cargo Domizil). Fleet charging for 3–17 trucks (135–900 m² of yard) fits.
- **The S1 upgrade on the same land is the strongest argument for Mülligen.**
  - A buffer hub using the S1 sizing rule of 150 + 2 m²/EUP needs 350 m² at 100 EUP/d and 750 m² at 300 EUP/d.
  - At 120 CHF/m² that costs about **1.0–1.4 CHF/EUP in rent** [CALC: 350 × 120 / (100 × 300 d)].
  - The buffer decouples the funicular from the vehicles. Containers could arrive overnight at any slot. That removes S0's 79–88 % delay robustness ceiling and the 02:30 dispatch constraint.
  - Mülligen is the one S0 site where adding a buffer is cheap and needs no new land.
- **Caveat:** the yard's free area and its SBB availability are not verified. The OSM area query failed, and the construction sites nearby show development competition.

## 6. Verdict

Scores are 1–10, where 10 is best (for risk, 10 = low risk).

| Dimension | Score | Reasoning |
|---|---|---|
| Cost | **6** | +5–6 CHF/EUP vs Binz at every volume. The max main haul is still 46 (2 shippers) / 28 (3 shippers) vs the 18 t reference, and 34 / 20 vs best road |
| Feasibility | **7** | Real rail/logistics land with A1 in 0.4 km, no 04:00 noise conflict on the corrected site, all pre-07 drops on time. But the candidate coordinate is wrong, and Europabrücke is `hgv=no` |
| Risk | **6** | 100 % dependence on vehicles over 3.5 t and the 05:00 ban; thin wave-1 delay margin; longest lead time of the S0 sites; unverified SBB land availability |

**Recommendation:** Mülligen is the best **S0 → S1 growth site**, and a candidate if the CST line approaches from the west. On last-mile cost alone, Binz stays the better pure-S0 site.
