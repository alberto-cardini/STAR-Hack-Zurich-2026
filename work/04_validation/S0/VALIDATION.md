# S0 "No hub" — independent validation (jury view)

Scope: `02_scenarios/S0` (model, README, results) and the site tests `03_locations/S0_HB|S0_BINZ|S0_MUL`.
Nothing in those folders was modified. All reruns import `s0_model.py` unchanged and patch it only in memory.
Money is CHF per EUP, excl. VAT, main haul excluded. "MH" = max allowable main-haul cost = road − S0 chain, given as **vs 18 t diesel (CST reference) / vs best road option**.

Files in this folder:
- `v1_data_fidelity.py` → `v1_data_fidelity.json`: 129 cell checks and 35 formula reconstructions.
- `osrm_fetch_corrected.py` → `osrm/`: **one** OSRM table call, for the 2 corrected portals that had no cache (HB, BINZ) plus MUL and the 71 customers. Only coordinates were sent.
- `v_common.py`: the single consistent distance/speed basis.
- `v_runs.py` → `results/v_runs.json|log`: checks 2, 3, 4, 5, 6, 8, 9.
- `v7_simpy.py` → `results/v7_simpy.json`: robustness simulation (check 7).

## 1. Issue table

| # | Check | Result | Finding | Fix |
|---|---|---|---|---|
| 1 | Data fidelity | **PASS** | 129/129 [CST] values in `road_model`, `hub_model` and `s0_model` match the XLSX cells (2_Vehicle_Costs, 1_Road_Baseline, 4_Handling, 3_Hub_Space, 5_System, 8_Staff_Emissions). Formulas reproduce exactly: handling sums B15:C18, staff 36.51 CHF/h, tour calculator B18/B19 = 855.24 / 71.27, annuity, 83.3 min funicular, fuel 8 % at 2.40 CHF/l, S0 rate 3.275 CHF per step. | – |
| 1b | CST "Total CHF/h" cells | ISSUE low | They differ from fixed + var × km/h by 0.02–0.17 CHF/h (CST rounding). The models use fixed and variable only, so there is no effect. | None needed |
| 2a | Driver double count | **PASS** | Vehicle fixed rates include the driver. Driver loading time sits inside paid vehicle hours, and the personnel share (2.0 CHF per step) is removed from the handling rate before bottom-up portal staff are added. Bike riders are paid as allowed (2_Vehicle_Costs A3). | – |
| 2b | Rent double count | **PASS** | The handling rate is "full cost excl. building/rent" (4_Handling B18), and space is charged separately (m² × rent, cold zone ≥ 200). | – |
| 2c | Surcharge symmetry | **PASS** with note | Congestion 7.28 %, chilled +20 % and off-hours +50 % (22–07) are applied by the same rule to the S0 vehicles and the road trucks. Fuel 8 % applies to diesel road only, which is correct per the data pack. | – |
| 2d | Cost basis wording | ISSUE med | The "full cost" headline carries **market** surcharges (Citytrans off-hours +50 %, chilled +20 %) on ASTAG cost rates. CST's own road recipe does the same ("rates plus surcharges"), so it is defensible, but rule 6 wants one stated basis. The pure cost basis (legal 10 % night supplement, `night_mode=cost`) cuts MH vs best road by 1–4 CHF/EUP (2 shippers 34.9 → 30.6; 1 shipper 5.1 → **1.2**). | Pitch: "ASTAG full cost + CST road surcharges, applied identically to both chains". Show `night_mode=cost` as the strict cost basis. |
| 2e | Loading at the consolidation hub | ISSUE low | The road tour pays its dock time at the consolidation hub. On the CST side, loading the container is pushed into the main haul. MH therefore has to cover container loading too (about 3–5 CHF/EUP at the CST A rate). | Say this in the MH definition on the slide. |
| 3 | Handling steps | **PASS** (S0-P) / ISSUE med (S0-R) | Code count: S0-P has `['unload_container','movement']`, i.e. 2 steps, both charged. S0-R has `['unload_container']`, i.e. 1 step. The handbook says the chain "adds two handling steps", and unloading the container "is a separate handling step". Rolling straight into the van is physically one push, but a jury will count unloading and loading as two. The S0 README headline already uses S0-P, which is correct. | Present S0-R only as an upside, "subject to CST mentor confirmation". Strict 2-step S0-R is +3.5 CHF/EUP on cost, or +7–9 if the extra time is counted too (table 3). |
| 4a | 7.5 t e-truck rates | ISSUE med | The rates are an own assumption, interpolated by purchase price (170k) between the CST e-van and the CST 18 t e-truck. Reconstruction: 75.9 CHF/h (model 76) and 0.66 CHF/km, which is consistent. The price is plausible: a public list price for a 7.49 t BEV chassis (e.g. eCanter class) is roughly CHF 110–150k, plus CHF 25–35k for box and tail lift [ASSUMPTION, from public list prices, not re-verified online]. **The case depends on this vehicle.** With data-pack vehicles only, MH vs best road falls to −11.6 / 24.4 / 18.6 / 11.8 at 1 / 2 / 3 shippers / 300 EUP/day. | Always show the "CST vehicles only" row next to it. 7.5 t rates +15 % cost +5.4 CHF/EUP; at 18 t e rates, +11. |
| 4b | 7.5 t payload and night ban | **PASS** with note | An independent audit of the plan (all 4 volumes) found 0 departures of vehicles over 3.5 t before 05:00, 0 late drops, and the last pre-07 drop at 06:58. Pre-07 drops happen 05:10–07:00, so none is before 05:00 (Altstadt delivery opens at 05:00 [ASSUMPTION, check the city order]). Driver span is at most 6.7 h. A 3.0 t payload is optimistic for a 7.49 t box truck with tail lift; at 2.5 t, +2.2 CHF/EUP. Drivers of the 7.5 t trucks fall under ARV 1 (tachograph) and need a C1 licence. | Use 2.5–3.0 t and say so. |
| 5a | Road reconciliation | ISSUE med (fixed here) | Road cost does **not** depend on the portal site, so the different road figures for the same 2 shippers come purely from method: 106.4 = straight line × 1.3, 18 km/h; 117.4 = × 1.52 (BINZ); 118.0 = OSRM km (HB); 102.8 = OSRM km + city 22 km/h + rush ×1.3 after 06:30 (MUL); 98.6 = OSRM km + 22 km/h without rush. The HB "OSRM speeds" sensitivity (78.1) uses `traffic_time_factor=0.65`, which in `road_model` **also speeds up the 50 km line-haul** to 85 km/h, so it is biased against S0. The S0 README's "city traffic ×1.25" sensitivity has the same flaw in the opposite direction (road 106 → 129). | One basis for all sites: section 2. |
| 5b | Which comparator for the pitch | – | The 18 t diesel is the CST reference. **Best road** (the cheapest of 18 t d/e and van d/e per shipper and window) is the realistic competitor, because vans may leave before 05:00. | Headline MH **vs best road**, with 18 t diesel as a second column. |
| 6a | Swiss rules | **PASS** | Night ban 22–05 for >3.5 t is enforced in code (`_legal_dep`). Sunday ban is n/a (Mon–Sat, 300 days). Portal staff carry 25 % night supplement (ArG, temporary night work; regular night work needs a permit). Driver spans are ≤ 9.5 h by construction (audit max 6.7 h). | – |
| 6b | Noise / enclosed hall | ISSUE med | If outdoor loading before 06:00 is refused, S0 at 2 shippers goes to 84.6 (MH vs best road 3.0) and at 1 shipper to 138.9. The hall is therefore mandatory near housing. The "≈ +2 CHF/EUP" estimate is **too low** at small volume. A rough estimate (insulated steel hall at 1,800–2,500 CHF/m² over the loading strip, plus 1 acoustic high-speed door per 2 bays at CHF 35k, 25 y at 4 %, plus 2 % maintenance and 15 CHF/m² energy) gives CHF 0.55–0.74M capex and **3.3–4.3 CHF/EUP at 51 EUP/day**, 2.1–2.8 at 100 EUP/day and 1.5–2.0 at 300. At the corrected Binz site (industrial core, further from housing) the hall may be avoidable. | Use +3.3–4.3 at 2 shippers. Verify the noise situation at BINZ_c. |
| 7 | Robustness (SimPy) | **PASS** with note | Independent SimPy replay of the model's own plan, with explicit container arrivals after a stoppage, portal crew as a resource, vehicle re-use and the 05:00 ban. Results agree with the model claims within ±4 pp: BINZ_c 2 shippers 96 / 92 / 84 % on time for a 15 / 30 / 60 min stop; 90 min gives 61 %. The model metric ignores the sync slack, so the 30 min slack the README calls "≈ 0 CHF" really helps: 96 / 96 / 88 %. Monte Carlo (200 days, 10 % of days with a stoppage of mean 20 min at a random time): ≥ 99.9 % of EUP on time. The cafés alone (1 shipper): 100 / 100 / 70 %. | Pitch the 30 min slack plus a road fallback contract for stoppages over 60 min. |
| 8a | HB coordinate | ISSUE med | The original point is an apartment block (Hafnerstrasse 24). Re-sited to the SBB yard strip at 47.3805, 8.5325, which OSRM snaps to **Zollstrasse**, a 20 km/h meeting zone. Access is the real constraint there. | Use HB_c. Treat it as a feasibility risk. |
| 8b | BINZ coordinate | ISSUE med | The original point is on the active SZU depot. Re-sited to the industrial core at 47.3620, 8.5132 (snaps to Binzstrasse). Cost changes by −1 to +0.5 CHF/EUP. | Use BINZ_c. |
| 8c | MUL coordinate | ISSUE high (for the S0 README) | The original point is cemetery/meadow, not rail land. Re-sited to 47.3945, 8.4745 (snaps to Hermetschloostrasse). MUL is the worst site at every volume (+5 to +9 vs BINZ_c), and at 300 EUP/day its MH vs best road is only 5.3. | Use MUL_c. Pitch it only as the S1 growth site. |
| 9 | Sensitivity hand check | **PASS** | With +5 min per stop and the tours held fixed, each 7.5 t truck's paid hours grow by n_stops × 5/60 (or less, where window waiting absorbs it). ΔCHF = Δh × 76 × 1.20 (chilled) × 1.0728 (congestion), e.g. 1.08 h → 105.7 by hand vs 106.0 in the model. With fixed tours, 4 EUP turn late, so the re-optimised plan costs +10.9 CHF/EUP (52.7 → 63.6). Road hand check (18 t, pre-07, 3 stops): 0.25 h × 90.92 + 0.16 off-hours h × 45.46, then × 1.0728 × 1.08 = 34.8, which matches the model exactly. | – |
| – | Bike radius under OSRM | ISSUE low | With `hav_km` patched, the 4 km bike limit becomes road km (stricter). No effect on the headline (bike share 0–4 %). | – |
| – | 300 EUP/day footprint | ISSUE med | 7–11 unloading points and about 2,300 m² including the yard; manual discharge is the bottleneck, not the line. | Treat as the S0 → S1 trigger. |

## 2. One consistent 3-site table (corrected points)

Basis:
- Real OSRM road km on every leg of **both** chains (portal legs, customer hops, and the road truck's city hops).
- The same city speeds for both chains: 18 km/h for >3.5 t, 20 km/h for vans.
- The 50 km road line-haul is unchanged.
- S0-P with 2 handling steps, auto fleet.

Road is identical for every site: **111.4 / 118.0 / 91.0 / 50.4** (18 t diesel) and **77.9 / 87.6 / 74.4 / 48.1** (best road) at 1 / 2 / 3 shippers / 300 EUP/day.

| Site (corrected) | Rent | S0 at 1 / 2 / 3 shippers / 300 EUP/day | MH vs 18 t | MH vs best road | LT S0 avg (h), 2 shippers |
|---|---|---|---|---|---|
| HB_c (SBB yard strip, Zollstrasse) | 230 | **68.8** / 54.5 / 51.5 / **31.9** | 42.6 / 63.4 / 39.5 / 18.5 | 9.1 / 33.1 / 22.9 / 16.2 | 3.49 |
| **BINZ_c (industrial core)** | 150 | 72.7 / **52.7** / **48.1** / 33.6 | 38.6 / **65.3** / **42.9** / 16.9 | 5.1 / **34.9** / **26.3** / 14.6 | 3.20 |
| MUL_c (Mülligen yard) | 120 | 72.1 / 58.1 / 56.6 / 42.8 | 39.3 / 59.8 / 34.4 / 7.6 | 5.8 / 29.5 / 17.9 / 5.3 | 3.65 |

The original points (HB/BINZ/MUL) differ by ≤ 2 CHF/EUP, except MUL at 300 EUP/day.

With a 22 km/h city speed for both chains, road falls to 98.6 / 80.5 / 50.1 (18 t). The site ranking is unchanged, and MH vs best road changes by < 1 CHF/EUP. It is MH vs **18 t** that is speed-sensitive (BINZ_c 2 shippers: 65 → 47).

**Best S0 site:** BINZ_c. It is cheapest at 2–3 shippers, the core case. HB_c is ahead by 1.7–3.9 CHF/EUP at 1 shipper (e-vans) and at 300 EUP/day, but it has access through a 20 km/h meeting zone, SBB land and housing next door. Heuristic noise is about ±1–2 CHF/EUP.

## 3. Corrected headline numbers: BINZ_c, consistent OSRM basis

| | 1 shipper (20 EUP/day) | 2 shippers (51) | 3 shippers (100) | 300 EUP/day (drops ×3) |
|---|---|---|---|---|
| **S0 chain excl. main haul, strict 2 steps (S0-P)** | 72.7 | **52.7** | 48.1 | 33.6 |
| Road 18 t diesel / best road | 111.4 / 77.9 | 118.0 / 87.6 | 91.0 / 74.4 | 50.4 / 48.1 |
| **MH vs 18 t / vs best road** | 38.6 / **5.1** | 65.3 / **34.9** | 42.9 / **26.3** | 16.9 / **14.6** |
| Same, after enclosed hall (if needed; low–high) | 31–33 / −2.6 to −0.7 | 61–62 / 30.6–31.6 | 40–41 / 23.5–24.2 | 15–15.4 / 12.6–13.1 |
| Same, strict cost basis (`night_mode=cost`) | 31.0 / 1.2 | 57.7 / 30.6 | 38.2 / 23.3 | 16.3 / 13.9 |
| Same, CST vehicles only (e-van + 18 t e) | 21.9 / −11.6 | 54.7 / 24.4 | 35.2 / 18.6 | 14.1 / 11.8 |
| Lead time S0 / road, avg (h) | 3.46 / 1.73 | 3.20 / 2.43 | 3.06 / 3.02 | 2.70 / 2.28 |
| **Lenient 1 step (S0-R roll containers):** S0 / MH vs best road | 67.0 / 10.9 | 45.9 / 41.7 | 43.1 / 31.4 | 28.3 / 19.9 |
| Strict 2 steps applied to roll containers (cost only / cost + 2 min/EUP) | 70.4 / 71.8 | 49.6 / 53.7 | 46.6 / 51.5 | 31.7 / 37.1 |

Wave split, 2 shippers: the pre-07 wave carries MH vs 18 t of about 70, the day wave about 26. S0's margin is the pre-07 small-drop delivery, where the 05:00 night ban and the 55 min approach cap road.

## 4. Confidence

**Medium.**

Solid:
- The data handling (129/129 cells match).
- The cost logic: no double counts.
- The night-ban compliance.
- The robustness numbers (independently reproduced).

Soft:
1. The 7.5 t e-truck, an own assumption worth 10 CHF/EUP at 2 shippers.
2. The noise and enclosed-hall question at any site near housing, worth up to 30 CHF/EUP if loading before 06:00 is refused and no hall is built.
3. Hypothetical customers.
4. The heuristic VRP (±1–2).
5. The urban-speed assumption, which swings MH vs 18 t by about 30 %.

## 5. Verdict

**S0 belongs in the pitch, in a specific role: the low-capex entry and pilot mode for the pre-07:00 bundled wave. It is not the scaled end-state.**

- At 2 shippers (cafés + F&V), on a strict 2-step, full-cost basis with real distances, the chain leaves **about 31–35 CHF/EUP** for the main haul against the best road option, and **about 60–65** against the CST 18 t reference. It stays positive with CST vehicles only (24) and on the pure cost basis (31).
- Use it to answer the "bundling" and "pilot" questions: a portal of about 270 m², 3 trucks, 2 portal workers, and no hub building.
- Do **not** pitch:
  - 1 shipper alone (MH vs best road 1–5, negative with CST vehicles only).
  - 300 EUP/day on S0. MH is about 15, and it needs 7–11 unloading points and about 2,300 m², which is the trigger to move to S1 (Mülligen is the natural growth site).
  - The 1-step roll-container count as the base case.
- Lead time is a weakness to state openly. It is +0.8 h on average at 2 shippers, and containers must leave the consolidation hub at about 02:45 instead of road's 04:57.
- Add to the pitch:
  - The enclosed hall (+3–4 CHF/EUP at small volume).
  - The 30 min sync slack.
  - A road fallback for stoppages over 60 min.
