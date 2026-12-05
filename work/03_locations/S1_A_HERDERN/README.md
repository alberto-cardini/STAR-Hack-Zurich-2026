# S1 location test A: Herdern / Schlachthof / Pfingstweid (Kreis 9 / 5 west, `city_edge`)

Design S1 ("one hub"), base rent 140 CHF/m² [ASSUMPTION, `city_edge` band]. Three points about 150–600 m apart were tested:

| Key | Point | What is there [OSM] |
|---|---|---|
| `A_orig` | 47.3839 / 8.5070 | Herdernstrasse. **Apartments 14–60 m away** (Herdernstrasse 62–74, Eichbühlstrasse). Schlachthofareal (industrial) 131 m away |
| `A1_schlachthof` | 47.3850 / 8.5055 | Inside the Schlachthofareal industrial zone, Hardgutstrasse access |
| `A2_pfingstweid` | 47.3893 / 8.5060 | Pfingstweid industrial strip: Migros Betriebszentrale 132 m, Engrosmarkt 286 m, SBB workshop 303 m. Nearest mapped building 150 m |

**Verdict.**
- **Cost:** the three points cost the same within solver noise at base volume: about 63–66 CHF/EUP chain excluding main haul.
- **Site:** what differs is the site. `A_orig` sits beside housing and would need loading from 03:00, so it should be dropped.
- **Pick:** `A1_schlachthof` and `A2_pfingstweid` are the realistic options:
  - A2 has the best motorway access: 1.6 km / 3.4 min to Hardturm, against 2.6–2.7 km for A_orig and A1.
  - A2 is about 0.4 km further from the Kreis 7/8 customers.
- **Biggest swing factor:** a night-loading ban before 06:00. It adds about 9 CHF/EUP, far more than rent (±0.3) or a 10-minute portal lift (+2.8).

## Files
- `osm/`: cached Overpass and Nominatim extracts plus `osm_summary*.txt`, made by `osm/osm_summary.py`.
- `osrm/`: `osrm_fetch.py` and `osrm_analysis.py`. They produce `table.json` (hub points + 44 sites, driving), `osrm_stats.json` (detour factors) and `motorway_access.json`.
- `a_runs.py`: all 37 model runs, using 3 worker processes.
  - It imports `02_scenarios/S1/s1_model.py` unchanged. OSRM distances are injected in memory by replacing `_matrices`.
  - It can resume: tasks already in `results/runs.json` are skipped.
- `make_tables.py`: builds `results/summary.md` from `results/runs.json`.
- `results/run.log`: console log of the runs.

**Running it.** Use the pinned environment: `pip install -r work/requirements.txt`, which includes `ortools==9.15.6755`. Without OR-Tools the model **silently** falls back to nearest-neighbour routing and costs inflate by 15–27 CHF/EUP. That happened once on 2026-12-05, and the affected rows were discarded and rerun. The `solver` field in `runs.json` must read `ortools_multitrip_vrptw…`, except for the 300 EUP cases, where the model uses nearest-neighbour by design.

Labels:
- [OSM]: OpenStreetMap
- [OSRM]: router.project-osrm.org, driving profile
- [CALC]: model output
- [ASSUMPTION]: own assumption

All money is CHF per EUP on a full-cost basis, excluding the main haul. MH = maximum affordable main-haul cost, i.e. road cost minus chain cost. Values are the mean over solver repeats (time limits 3/4/5 s).

## 1. Road geometry [OSRM]
| | A_orig | A1 | A2 |
|---|---|---|---|
| Detour, hub to customers (out / back) | 1.39 / 1.42 | 1.43 / 1.48 | 1.48 / 1.58 |
| Mean road km to customers | 3.84 | 4.12 | 4.53 |
| Kreis 7/8 mean road km (free-flow min) | 6.2 (11.6) | 6.5 (12.6) | 6.8 (13.6) |
| To motorway at Hardturm | 2.7 km / 4.7 min | 2.6 km / 5.2 min | **1.6 km / 3.4 min** |

The customer-to-customer detour is 1.46. The flat model default of 1.5 is therefore slightly pessimistic: at A_orig base55, OSRM gives a chain of 62.9 against 64.8 with the flat 1.5.

## 2. Results [CALC] (full table in `results/summary.md`)
| Case | A_orig chain / MH | A1 chain / MH | A2 chain / MH |
|---|---|---|---|
| CAFE only, 20 EUP | 83.0 / 48.5 | 83.4 / 48.1 | – |
| **Base, 55 EUP** | **62.9 / 72.7** | **65.7 / 69.8** | **65.4 / 70.2** |
| 62.5 EUP | 65.6 (63.6–68.5) / 75.5 | 72.5 / 68.5 | – |
| 100 EUP | 64.0 / 66.3 | 71.6 / 58.7 | 70.7 / 59.6 |
| 300 EUP (NN heuristic) | 94.6 / 34.9 | 95.2 / 34.4 | – |

- **A_orig vs A1 at 62.5 and 100 EUP.** The 6–8 CHF gap is mostly **solver path, not geography**:
  - At A_orig the "vans-only" plan came out cheaper.
  - At A1 the solver kept a bike + truck mix: 1 bike, 9 vans and 3 trucks at 100 EUP.
  - The points are only 150 m apart. Read the gap as solver uncertainty of about ±4 CHF, not as a site advantage.
- **Lead time** at base volume: chain average 2.2–3.1 h; road 2.6 h. Latest first-wave cut-off 03:00–03:25. No late flags in any run.
- **Scale effect.** The chain is cheapest around 55–100 EUP. At 300 EUP it rises to about 95 because the last mile becomes van-bound (65 vans); this is also the nearest-neighbour heuristic.

### Sensitivities (A1, base 55 EUP unless stated; reference chain 65.7, MH 69.8)
| Case | Chain | Δ | MH | Note |
|---|---|---|---|---|
| No outdoor loading before 06:00 | 74.7 | **+9.0** | 60.9 | Fleet grows from 5 vans to 7 vans + 1 truck; cut-off 04:10 |
| +5 min per stop | 72.4 | +6.7 | 63.2 | 6 vans |
| Kreis 7/8 heavy (+20 EUP clones, 75 EUP) | 69.0 | – | 66.2 | LT avg/max 3.02 / 6.12 h |
| Control: all-area clones to 75 EUP | 68.8 | – | 64.4 | LT avg/max 2.52 / 4.35 h |
| Rent 120 / 160 CHF/m² | 65.4 / 66.1 | ±0.3 | | Cost only, same tours |
| Portal at grade (2 min transfer) | 65.7 | 0.0 | | |
| Portal lift (10 min) + 4 min unload | 68.6 | +2.8 | 67.0 | LT +0.11 h |

Demand concentrated in Kreis 7/8, the far side of town from this site, costs almost nothing extra per EUP (+0.2 against the control). It does cost lead time: +0.5 h on average and +1.8 h at the maximum.

## 3. Assessment
- **A_orig:** cheapest on paper, but next to apartments. Night loading there is not credible, and the 06:00 sensitivity shows about +9 CHF/EUP if loading is restricted. **Drop it.**
- **A1_schlachthof:** an industrial site that is being redeveloped; check whether a hall is available. It has the same cost as A2 at base volume.
- **A2_pfingstweid:** an established logistics neighbourhood (Migros, Engrosmarkt) with the best motorway access. It adds about 0.4 km to each Kreis 7/8 run.
- **Recommendation:** **A2 first, A1 second.** The cost difference is inside solver noise, so choose on site availability and night-work permits.
