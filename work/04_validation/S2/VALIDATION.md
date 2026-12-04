# S2 "TWO HUBS": independent validation

**Scope.** I checked:
- `work/02_scenarios/S2` (README, `s2_model.py`, `s2_analysis.py`, `candidates.json`, results)
- the three location tests (`S2_P1_WEST_NORTH`, `S2_P2_EDGE_MICRO`, `S2_P3_NORTH_SOUTH`)
- the Phase 1 models (`road_model.py`, `hub_model.py`, params) against the XLSX and the handbook

**Method.** No input file was modified. Every script here imports `s2_model` read-only and monkeypatches it only inside its own process.

| File | What it does |
|---|---|
| `v1_data_fidelity.py` → `v1_data_fidelity.json` | 126 [CST] cells compared programmatically, plus independent recomputation of the formula cells |
| `v2_rerun.py` → `v2_main/tl/perturb/window05/sens.json`; `v2b_extra.py` → `v2_extra.json` | Re-run on corrected coordinates with the cached OSRM matrices (no web calls). 7 configurations × 7 volumes, with repeats, time-limit variants (0.5–5 s) and clone-seed variants (7–10) |
| `v3_summarize.py` → `v3_summary.md` | Tables: medians, ranges, compliance counters |
| `v4_crossover.py` → `v4_crossover.json` | Paired P3 − single differences and the crossover |
| `v5_road_variants.py` → `v5_road_variants.json` | Road benchmark reproduction, hand check, symmetric sensitivities, choice of comparator, lead-time basis |

Tags: [CST] data pack · [CALC] derived here · [ASSUMPTION] own · [OSRM] cached tables in the location folders.

---

## 1. Issue table

| # | Check | Result | Severity | Finding | Fix |
|---|---|---|---|---|---|
| 1a | [CST] numbers vs XLSX | **PASS** | – | 126 of 126 cells match exactly: all 6 vehicles × 9 columns in 2_Vehicle_Costs and 1_Road_Baseline, the surcharges in B14–B29, handling A B6:C14, B24, staff B6–B10, rents, new-build, 5_System, the ewz/van emission factors, and S2's `VEH`/`DEFAULTS`. | – |
| 1b | Formula reconstructions | **PASS** | – | Handling sums low/high/full/excl. building: 4.05/9.30/3.25/7.30, mid excl. building 5.275, minus personnel = 3.275 CHF per movement. Staff 58,300 × 1.19 / 1,900 = 36.51 CHF/h. Annuity 4 %/40 y = 0.0505. City capital cost 156.4 CHF/m². Funicular 1.667 min/km, 83.3 min for 50 km. Bike 3.58 + 36.51 = 40.09 CHF/h. The CST "Total CHF/h" columns differ from fixed + var × km/h by ≤0.17 (CST rounding; the models do not use them). | – |
| 2a | Same cost basis on both sides | **PASS with note** | low | Road uses ASTAG cost rates plus the CST surcharges (congestion, fuel, Citytrans +50 % off-hours, +20 % chilled), as sheet 1 A2 instructs. The chain uses ASTAG rates, section A "excl. building" per movement, staff at 36.51, and the **same** surcharges on the last mile. No Citytrans 7 CHF or 94 CHF/h prices are mixed in. Note: +50 % off-hours and +20 % chilled are market surcharges sitting on a cost base. That is acceptable because it applies to both sides, but it should be said. | State "ASTAG cost + CST surcharges, applied symmetrically" on the slide. |
| 2b | Driver wage counted twice? | **PASS** | – | Vans and trucks use the fixed rate, which already includes the driver. The bike rider is costed once (36.51 + 3.58 ownership). Hub staff are separate from drivers. In citytrans mode, drivers do not get the 10 % night supplement on top of the +50 %. | – |
| 2c | Rent counted twice? | **PASS** | – | Handling uses "full excl. building", and space = m² × rent (fleet parking at 60 %). | – |
| 2d | Minor double counts | ISSUE | low | `hub_day` → `infra_annual` adds pallet trucks (CHF 10k, 8 y), although section A "equipment" stays in the rate (hub_model itself warns "Already in section A"). This is ≈0.1–0.2 CHF/EUP. The 25k/yr "site fixed" also partly overlaps section A IT/insurance. | Drop `n_pallet_trucks`, or state it as conservative. No effect on ranking. |
| 2e | **Sensitivities are asymmetric** | ISSUE | **high** | S2's "stop time +5 min", "urban speed ×0.8", "off-hours at cost basis (10 %)" and "staff ±20 %" change **only the chain**. The road benchmark reacts too [CALC, v5]: stop +5 min → road 104.5 → **133.0**; speed ×0.8 → **111.6**; cost-basis night → **93.9**. Results: S2's "stop time +5 min → P3 max main haul 3.8, the biggest risk" **reverses** when applied symmetrically. P3 max main haul is 133.0 − 98.5 = **+34.5**, single Giesshübel 35.0. The road truck from 50 km loses pre-07 stops, so the chain gains. Cost-basis night instead **lowers** the max main haul by about 5 (road −10.6, chain −5.8), where S2 reports it rising. | Apply every operational sensitivity to both chains. Rewrite S2 README §6 and the break-even text. |
| 3 | Handling steps (rule 5) | **PASS** | – | In code (`hub_day`), steps = `["unload_container", "movement"]`. Unloading is a separate step: 1 × the movement rate (3.28 CHF/EUP) plus 2 min of staff (`unload_min`). The a2 shuttle counts 3 steps (main: unload + load swap box; satellite: 1 movement incl. personnel). EUP-weighted extra steps = 2.00 in every rerun. The per-movement reading of "per EUP handled" is the conservative one. | – |
| 4a | Max main-haul formula | **PASS** | – | `max_main_haul = road_benchmark − total_excl_main_haul`, the same function in S2 and all 3 location tests. The road value of 104.52 is reproduced exactly. A hand check of the café tour gives (105 km × 1.36 + 3.146 h × 90.92 + 0.5 × 90.92 × 2.237 h off-hours) × 1.1528 / 6 EUP = **101.93**, equal to the model. | – |
| 4b | Is the road comparator right? | ISSUE | **med** | Per-shipper 18 t diesel trucks match the handbook's "its current truck delivery" (café example). Rule 3, though, lets the road truck start at the same consolidation hub where goods are already bundled. Alternatives [CALC, v5]: 18 t **electric** 100.7 (−3.8); multi-shipper road bundled per address **91.1 diesel / 87.6 electric (−13 to −17)**. Against bundled road, the P3 pilot allowance falls to ≈5 CHF/EUP and the single hub's to ≈13. Vans from 50 km cost 148–157, so they are not a threat. | In the pitch, show the max main haul as a band: status quo per shipper (headline) vs bundled road (floor). |
| 4c | Lead-time basis | ISSUE | **med** | Road lead time counts from the **start of loading** (+0.5 h dock and loading). The chain counts from **leaving** the consolidation hub. On the same basis the road is **2.69 h**, not 3.19 h. At 62.5 EUP/day the chain (3.2 h) is therefore about **0.5 h slower on average**, not "on par". At ≥300 it is about 0.15–0.2 h slower. The real time advantage is **window reach**: café drops from 04:30 vs road from about 05:55. | Report lead time on the same basis, and lead with "on-time before 07:00". |
| 5a | HGV night ban 22–05 / Sunday | **PASS** | – | In every run of the rerun (all configs and volumes), 0 trucks left the hub before 05:00. Slots start at 04:50 plus 10 min loading. Operation is 300 d/yr, Mon–Sat. | – |
| 5b | Driver hours and breaks | ISSUE | low | Maximum span is 7.6 h (≤9 h cap, OK). However, 0–5 shifts per day are over 5.5 h with no gap of ≥15 min, which breaks the ArG/ARV break rule (15 min > 5.5 h, 30 min > 7 h). The 15-min "prep" is not a break. | Add a break gap. Cost ≈ +0.1–0.3 CHF/EUP. |
| 5c | Night work | **PASS with note** | low | Hub staff get +10 % in 23–06 and drivers get the +50 % off-hours. The ArG art. 17 night-work permit is needed for **van drivers and riders too** (03:45 starts), not only hub staff. | Mention it in the feasibility section. |
| 5d | Altstadt windows (from 05:00) | ISSUE | low | Motor-vehicle arrivals before 05:00 in the Kreis 1 Altstadt box are 0–5 per day (P2a1 at 1,000: 32). A rerun with the pre-07 window at **05:00–07:00** costs P3 −1.4/−1.0 and the single hub +7.7/−1.0 CHF/EUP at 62.5/300, which is inside the solver sensitivity. Separately, the base plan sends an **18 t truck into Niederdorf/Altstadt lanes** (CAFE-01/02, FV-01..05), which is practically doubtful (narrow lanes, local restrictions). | Use a 05:00 window start in K1, and keep trucks out of the Altstadt (`allowed_vehicles` per zone). |
| 6 | Two-hub vs one-hub crossover | ISSUE | **high** | Corrected result (§3): **≈130 EUP/day, band 100–150**, robust from 150. S2's 260 was a linear interpolation between only 100 and 300, and its 100 EUP point uses clone seed 7, where the single hub is an outlier (69 vs 79–87 for seeds 8–10). P3's 140–150 is confirmed. P1 (≈300 / never) and P2 (≈270) are crossovers **of different pairs**, not contradictions. P1 is never reliably better, and P2 a1 ties the single hub from 150 (+0.2…0.4). | Use "≈130 (100–150) EUP/day; S2 lead 3–6 CHF/EUP above 150". |
| 6b | Solver noise | ISSUE | **med** | Repeats with identical inputs are deterministic (spread ≤0.4). The "noise" is a **chaotic response to small input changes**: time limit 0.5–5 s, clone geometry, a 200 m site move. Typical range ±3–6 CHF/EUP, and up to **77.8–89.4** for the single hub at 62.5 (a longer time limit gave *worse* costs, because fleet chaining and the 4 h minimum are not in the VRP objective). Example: moving Giesshübel 0.2 km changed P3 at 62.5 from 95.7 to 85.7. S2's "±2–3" understates this. | Report medians over perturbations, put the 4 h minimum or a vehicle fixed cost into the VRP objective, and compare paired. |
| 7 | Site coordinates | ISSUE | **med** | Altstetten (Bachmattstrasse, residential) is moved to **47.3950 / 8.4840**, with exact OSRM rows from the P2 table. Giesshübel (Rüdigerstrasse 4, residential) is moved to **47.3606 / 8.5196**, the Manessestrasse 160/162 industrial block next to the SZU yard, with OSRM rows of the old point scaled by the straight-line ratio [APPROX]. The corrections do **not** change the verdict (§3). The SZU yard is an operating depot, so plot availability is unverified. | Use the corrected coordinates in all slides and maps. |
| 8 | Uncosted infrastructure, noise | ISSUE | **high** | The north spur (7.3 km) plus switching station (P3), or the 7.3 km + detachable intermediate station (P1), is CHF 161–415 M. At a 5.66 %/yr annuity plus O&M that is **CHF 486–1,252/EUP at 62.5, 202–522 at 150, 101–261 at 300, 30–78 at 1,000 EUP/day** [ASSUMPTION: CHF 20–50 M/km, station 15–50 M]. P2a1 (4.6 km + underground HB terminal): 338–814 / 141–339 / 70–170 / 21–51. The enclosed loading hall [ASSUMPTION P3: +250 m² + 20k/yr per hub] costs P3 6.1 / 2.5 / 1.3 / 0.4 and the single hub 3.3 / 1.4 / 0.7 / 0.2. The S2 last-mile advantage (3–6 CHF/EUP) covers the spur only at **≈6,700–17,400 EUP/day** city volume. | Charge infrastructure against the allowance explicitly, and present S2 as "if CST builds the north branch anyway". |
| 9 | Sensitivity sanity (stop time) | **PASS with note** | low | S2 +12.2 CHF/EUP (P3) and this rerun +12.8 (P3) / +20.3 (single) for +5 min/stop are at the top of the plausible range. Hand check: a van carrying 2.5 EUP over 2–5 stops gets +10–25 min × 69.02 CHF/h × 1.0728 ≈ 12–31 CHF, which is **5–12 CHF/EUP** if it is paid. A truck carrying 15.5 EUP over 7 stops gets +35 min ≈ 70–90 CHF, i.e. **4–6 CHF/EUP**. Vans already at the 4 h minimum cost **0**. The model's figure is higher because the pre-07 truck no longer meets 07:00, so trips re-split into extra vehicles (step effects of the 60-min slots). Elasticity: about 2.4 CHF/EUP per minute, non-linear. See 2e for the missing road side. | Show it as a step function, symmetric with the road. |

---

## 2. Corrected headline numbers

**Basis of all figures in this section:**
- corrected coordinates and OSRM distances; bikes at 0.97 × car km (measured)
- full cost on both sides; road = per-shipper 18 t diesel status quo
- median of all perturbed runs; best-of-N in brackets; n = 5–12 runs per cell

All values are CHF/EUP [CALC].

| EUP/day | Configuration | Chain excl. main haul | Road | **Max main haul** | Lead time chain / road (h)\* | Vehicles bike/van/truck | Hub staff + drivers |
|---|---|---|---|---|---|---|---|
| 62.5 | **S2 best: P3 Leutschenbach + Giesshübel (corrected)** | 85.7 (84.7) | 104.5 | **18.8** | 3.20 / 2.69 | 2/4/2 | 2 + 8 |
| 62.5 | Single Giesshübel (corrected) | 77.8 (77.8; up to 89.4) | 104.5 | **26.7** | 3.28 / 2.69 | 1/3/3 | 1.5 + 7 |
| 150 | P3 | 76.1 (72.2) | 105.3 | **29.2** | 2.97 / ≈2.55 | 6/12/2 | 3 + 20 |
| 150 | Single Giesshübel | 79.2 (76.0) | 105.3 | **26.1** | 2.94 / ≈2.55 | 4/15/3 | 2 + 22 |
| 300 | P3 | 75.0 (69.7) | 104.9 | **29.9** | 2.84 / ≈2.66 | 10/30/2 | 5 + 42 |
| 300 | Single Giesshübel | 77.1 (76.3) | 104.9 | **27.8** | 2.91 / ≈2.66 | 9/28/4 | 4 + 41 |
| 1,000 | P3 | 72.0 (70.8) | 104.5 | **32.6** | 2.80 / 2.69 | 43/90/8 | 14 + 141 |
| 1,000 | Single Giesshübel | 77.5 (76.5) | 104.5 | **27.0** | 2.94 / 2.69 | 28/88/22 | 14 + 138 |

\* Road lead time is measured from departure, on the same basis as the chain (issue 4c). S2's tables show 3.02–3.19 h from start of loading. Maximum chain lead time is 4.4–4.6 h. ≈ marks values estimated as the model value minus 0.5 h of loading.

**Paired difference P3 − single Giesshübel** (median [min–max]; negative = two hubs cheaper):

| EUP/day | Difference | Share of runs where the pair is cheaper |
|---|---|---|
| 62.5 | +7.9 [−4.7 … +8.0] | 20 % |
| 100 | +2.8 [−6 … +11] | 29 % |
| 150 | −3.6 [−7.2 … +1.0] | 88 % |
| 200 | −4.2 [−8.2 … −3.3] | 100 % |
| 250 | −6.5 [−9.6 … −4.8] | 100 % |
| 300 | −3.3 [−6.7 … −1.0] | 100 % |
| 1,000 | −5.4 [−6.4 … −2.8] | 100 % |

**→ Crossover ≈ 130 EUP/day (band 100–150).**

**The other pairs** (median chain cost; two-hub − single-Giesshübel difference in brackets):

| Pair | 62.5 | 150 | 300 | 1,000 |
|---|---|---|---|---|
| P1 (corrected) | 86.9 (+9.1) | 79.2 (+0.1) | 82.3 (+5.3) | 78.8 (+1.3) |
| P2a1 (corrected) | 104.6 (+26.8) | 79.4 (+0.2) | 77.4 (+0.4) | 77.8 (+0.3) |
| Single Altstetten-N | 83.7 | 82.0 | 80.5 | 81.4 |

So P3 is the only pair that beats the single hub.

**Adjustments that are not in the rows above (P3 / single), CHF/EUP:**

| Adjustment | Volume | P3 | Single |
|---|---|---|---|
| Enclosed loading (mandatory for night noise) | 62.5 | −6.1 | −3.3 |
| | 300 | −1.3 | −0.7 |
| North spur + switching station (P3 only, vs single) | 62.5 | −486 … −1,252 | – |
| | 150 | −202 … −522 | – |
| | 300 | −101 … −261 | – |
| | 1,000 | −30 … −78 | – |
| 2 staff per hub (lone-work ban), at 62.5 | 62.5 | max main haul **8.8** | max main haul **13.2** |
| Road = bundled multi-shipper 18 t | all | about −13 to −17 on every max main haul | about −13 to −17 on every max main haul |
| Road = 18 t electric | all | −3.8 | −3.8 |
| Night surcharge at cost basis (10 %) on both sides | all | about −5 | about −5 |

**Net pilot figures at 62.5 EUP/day**, including the enclosed hall:
- **Single central hub**: max main haul ≈ **23 CHF/EUP** (status-quo road) and ≈ **6–10** (bundled road).
- **P3**: ≈ **13** and ≈ **−4 to 0** respectively, *before* any branch cost.

## 3. Why the threads disagreed on the crossover

1. **S2 (260).**
   - S2 had only the 100 and 300 EUP points and interpolated linearly between them.
   - At 100 EUP its clone draw (seed 7) is an outlier in favour of the single hub: single 69 here, against 79–87 with seeds 8–10.
   - Straight-line × 1.3 geometry and the residential Giesshübel point add further noise.
2. **P3 (140–150).**
   - It used a finer grid (150/200/250), OSRM and best-of-4. This rerun confirms it.
3. **P1 (≈300 / never) and P2 (≈270).**
   - These are different pairs. Both are weaker than P3, and P2a1 only ties the single hub.
   - They do not contradict a P3 crossover at ~130.
4. **Reference hub.** All threads used the single Giesshübel hub as the reference, so the reference is not the cause.
5. **What the variation comes from.** Identical-input repeats are deterministic. The ±3–6 (up to ±12) variation comes from the plan's chaotic sensitivity (60-min slots, 4 h minimum paid, post-hoc fleet chaining).
6. **Whether the conclusions survive.**
   - Yes for the ranking at 62.5 (single better in 4 of 5 runs) and at ≥200 (pair better in 100 % of runs).
   - No point estimate between 100 and 150 is reliable.

## 4. Confidence

| Claim | Confidence |
|---|---|
| CST data fidelity and formulas | **High** |
| Ranking "single hub < pair at pilot volume; pair 3–6 CHF/EUP cheaper above ~150 EUP/day (last mile + hubs only)" | **Medium** |
| Absolute max-main-haul values (±10 CHF/EUP from the choice of road comparator and surcharge basis, plus ±5 from the solver) | **Low–medium** |
| S2 being economic once the funicular branch is included, below several thousand EUP/day | **Low** |

## 5. Verdict: should S2 be in the pitch, and in what role?

**Do not make S2 the main design. Keep it as the scale-up (phase 2) slide.**

- **Pilot (62.5 EUP/day).** One well-placed central hub is cheaper by about 8 CHF/EUP (median), and by about 11 once the enclosed halls are included. A two-hub pilot also duplicates the minimum staff and fleet, has a thin north hub (16 EUP), and is fragile under a lone-work rule (max main haul 8.8).
- **Volume above about 130 EUP/day (band 100–150).** A north–south pair (P3) is 3–6 CHF/EUP cheaper on last mile plus hubs, gives a higher bike share and lower km/CO₂, and improves the max main haul to about 30–33 CHF/EUP. That is a genuine finding for the jury's "hub position" and "bundling" questions.
- **Precondition.** The north spur plus junction costs 30–78 CHF/EUP even at 1,000 EUP/day. It pays only from about 7,000–17,000 EUP/day. Pitch S2 as **"S1 now; open a second (north) hub when the city flow exceeds ~150 EUP/day *and* CST builds a north branch for network reasons."** It is not an investment the last mile can justify on its own.
- **Before using any S2 numbers, fix:**
  - the asymmetric sensitivities (2e)
  - the lead-time basis (4c)
  - the road-comparator band (4b)
  - the corrected coordinates (7)
  - the trucks in the Altstadt and the 05:00 window (5d)
