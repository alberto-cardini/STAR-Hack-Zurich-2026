# S2 location test: P3_NORTH_SOUTH (Leutschenbach/Hagenholz + Giesshübel/Binz, branched funicular)

Tags: **[CST]** data pack (via `01_data` models) · **[CALC]** derived here · **[ASSUMPTION]** our own · **[OSM]** OpenStreetMap (Nominatim/Overpass, 2026-12-04) · **[OSRM]** router.project-osrm.org demo, driving profile, 2026-12-04.
Cost basis: **full cost on both sides**, exactly as `02_scenarios/S2/s2_model.py` (imported, not modified).

## Verdict

| Criterion | Score (1–10) | Why |
|---|---|---|
| Cost (last mile + hubs) | **6** | Pilot (62.5 EUP/d): P3 at CHF 88.9/EUP loses about 17 CHF/EUP to Giesshübel alone (72.3) [CALC]. From about 150 EUP/d the pair is 2–7 CHF/EUP cheaper [CALC]. |
| Cost incl. the branch | **2** | North spur (7.3 km of tunnel) plus a switching station costs CHF 160–414 M [ASSUMPTION]. That is CHF 30–78/EUP at 1,000 EUP/d. To be paid back by P3's 2–7 CHF/EUP last-mile gain, it needs about **6,000–39,000 EUP/d** [CALC]. |
| Feasibility | **5** | Both plots have road access and are in or next to logistics land. Leutschenbach has a bus depot, warehouses and the A1 at 1.0 km. Giesshübel has the SZU yard and the A3 Sihlhochstrasse at 0.8 km. But the Giesshübel coordinate is on a residential street, and the SZU yard is an operating railway yard and workshop, not a free plot [OSM]. |
| Risk | **3** (high risk) | Night noise at Giesshübel: 27 residential buildings within 100 m. A rule of "no outdoor loading before 06:00" costs about 17 CHF/EUP at 300 EUP/d and wipes out P3's advantage. Other risks: the branch tunnel, the 78/22 imbalance, and solver noise of ±3–5 CHF/EUP. |

**Bottom line.**
- On real road distances, P3 is the best S2 layout from about 150 EUP/day. That is earlier than the 260 found in S2, but within the noise band.
- Its last-mile advantage is only 2–7 CHF/EUP. That can never pay for its own north spur unless the CST network brings the spur anyway.
- Recommended path: **start with Giesshübel alone** (it needs an enclosed loading hall). Add Leutschenbach as a second hub at ≥150–250 EUP/day, and **only if the north tunnel is a system decision, not a last-mile one**.

## 1. Site reality check [OSM]

Files: `osm_fetch.py`, `osm_summary.py`, `osm/*.json` (`site_summary.json`).
Requests made: 2 Nominatim reverse lookups and 2 Overpass queries. The first combined Overpass query got 502/504 from 4 mirrors, so I split it into one small query per site.

### Leutschenbach/Hagenholz (47.4150, 8.5580)

| Item | Finding |
|---|---|
| Address at the coordinate | Hagenholzstrasse 77, Seebach, Kreis 11 (2-storey office building) |
| Logistics use, within 60 m | **Busgarage Hagenholz**, landuse=industrial |
| Logistics use, 127–157 m | Warehouses at Leutschenbachstrasse 60/62/62a |
| Logistics use, 162 m | "Logistikzentrum Schutz & Rettung Zürich" |
| Logistics use, 285 m | Werkhof Riedgrabenweg |
| Commercial | Plots at 320–355 m |
| Road | Hagenholzstrasse, tertiary, 50 km/h, 20 service roads within 120 m |
| Motorway | A1 **Zürich Aubrugg (exit 4) at 1.0 km**, Schwamendingen (3) at 1.1 km, Seebach (62) at 1.5 km, Verzweigung Zürich Nord/Ost at 1.0–1.4 km |
| Rail | SBB main-line segments within 600 m. No siding or yard tagged within 500 m, and landuse=railway only at 0.9 km. A CST tunnel portal would not use rail anyway. |
| Neighbours | The area is now a mixed residential/office district. 31 residential buildings within 200 m, the nearest 98 m away (10-storey apartments). Named estates: Wohnsiedlung Leutschenbach (189 m), Tower55 (220 m), Hunziker Areal (237 m), WolkenWerk (251 m), Andreaspark. |

Verdict: a plausible logistics plot (bus depot and warehouse cluster) with excellent motorway access. Night-noise risk is **medium**. Before committing, check a plot further east, nearer the ERZ Hagenholz plant (not checked here).

### Giesshübel/Binz (47.3610, 8.5220)

| Item | Finding |
|---|---|
| Address at the coordinate | Rüdigerstrasse 4, Alt-Wiedikon, Kreis 3. This is a **30 km/h residential street.** |
| Rail | The SZU yard is real: 77 "yard" track segments, 7 spurs and 3 sidings tagged SZU. Also SZU Werkstätte (Uetlibergstrasse 71, 176 m), the SZU station "Zürich Giesshübel" (179 m) and landuse=railway at 159 m. Several spurs are tagged **razed/disused**, so the old freight sidings are partly gone. |
| Character of the yard | An operating depot and workshop yard of the Sihltal/Uetliberg line. It is not a vacant freight plot. Availability is unknown (not verified). |
| Industrial/commercial | Werkhof Bederstrasse (landuse industrial, 135 m), industrial buildings at Bederstrasse 134 and Manessestrasse 160/162, commercial buildings along Rüdiger-, Staffel- and Edenstrasse, a brownfield at 196 m, Sihlcity (retail, 243–348 m) |
| Road | Manessestrasse (primary, 50 km/h) and the **A3 Sihlhochstrasse (motorway) within 120 m**. Junctions: Zürich Wiedikon at 0.77 km, Brunau at 0.82 km. |
| Neighbours | Nearest residential building **18 m**, **27 residential buildings within 100 m**, 54 within 200 m. Also a school, an allotment garden and Klopstockwiese. |

Verdict: the location is excellent (central, motorway, rail yard), but the coordinate as given would be a residential-street hub. Night-noise risk for 02:15–06:00 operations is **high**.
- Move the hub into the SZU yard or Binz industrial block (Bederstrasse Werkhof / Manessestrasse 160) and load indoors.
- Zoning (Stadt Zürich BZO) was not queried. It must be checked: a mixed or central zone limits night operations, and an industrial zone does not.

## 2. Real distances [OSRM]

Files: `osrm_fetch.py` (one table call: 2 hubs + Altstetten portal + 48 customers = 51 × 51), `osrm/table.json`, `osrm_detour.py`, `osrm/osrm_detour.json`.

| Measured | Value |
|---|---|
| Detour factor, all pairs ≥300 m (n = 2,476), km-weighted / median | **1.38 / 1.36** (P10–P90 1.19–1.76) [OSRM] |
| From Leutschenbach to customers, km-weighted | 1.36 [OSRM] |
| From Giesshübel to customers, km-weighted | 1.40 [OSRM] |
| Leutschenbach ↔ Giesshübel | 8.5 km by road against 6.6 km straight. 15 min free-flow. |
| Portal Altstetten → hubs by road | L 8.8 km, G 5.8 km |
| OSRM free-flow speed (median) | 31 km/h. **Not used.** The demo has no traffic, lights or parking search, so the S2 urban speeds are kept: van 20, truck 18, bike 14 km/h [ASSUMPTION]. |

`evaluate_location` has no distance-matrix argument, so I tested three geometry modes:
- **s2**: the S2 default, straight line × 1.3 (bikes × 1.2).
- **osrmf**: override `detour_factor = 1.38`, `bike_detour_factor = 1.27` (S2's bike/car ratio kept).
- **osrmm** (used for all results below): **the full OSRM driving matrix**. `p3_runs.py` swaps in its own `_matrices` and `assign_customers` at run time; `s2_model.py` itself is untouched. Bikes use OSRM × 1.2/1.3. Synthetic clones in the scaled cases fall back to × 1.38.

Effect: switching geometry moves results by less than the solver noise (base P3 87.0 / 86.7 / 88.9). Real roads are about 6 % longer than S2 assumed, which matters little.

**Solver noise.** One 1 s OR-Tools run varies by up to ±10 CHF/EUP. The cause is the fleet chaining and 4 h minimum after the VRP, which the solver's objective does not see. Every case was therefore run 4 times (time limits 0.75, 1.5, 2.25 and 3 s) and the cheapest plan kept. The range across runs is shown in brackets. Read differences under about 3–5 CHF/EUP as ties.

## 3. Results (OSRM matrix; full tables in `results/tables.md`, raw in `results/runs.json`)

Max MH = max allowable main haul per EUP = road − chain. Volumes of 20 and 45 are the S2 shipper subsets (café only; café + F&V). 100 and above are S2 clone scaling [ASSUMPTION].

| EUP/d | P3 chain (L + G EUP) | P3 road | **P3 max MH** | **Giesshübel alone chain / max MH** | Altstetten alone max MH | P3 − G alone |
|---|---|---|---|---|---|---|
| 20 | 135.9 (2 + 18) | 101.9 | **−34.0** | 91.2 / **10.7** | – | +44.7 (G better) |
| 45 | 111.0 (8.5 + 36.5) | 114.7 | **3.7** | 95.9 / 18.8 | – | +15.2 (G better) |
| 62.5 base | 88.9 (13.5 + 49) | 104.5 | **15.6** | 72.3 / **32.2** | 24.3 | +16.6 (G better) |
| 100 | 82.3 (18 + 82) | 106.2 | **23.9** | 69.0 / 37.3 | – | +13.3 (G better) |
| 150 | 75.7 (29 + 121.5) | 105.3 | **29.6** | 77.3 / 28.0 | – | −1.6 (tie) |
| 200 | 73.5 (40.5 + 160.5) | 104.9 | **31.4** | 79.3 / 25.6 | – | −5.7 (P3 better) |
| 250 | 73.4 (57 + 193) | 104.5 | **31.1** | 80.6 / 23.9 | – | −7.2 (P3 better) |
| 300 | 72.7 (64 + 236) | 104.9 | **32.2** | 76.1 / 28.8 | 25.8 | −3.4 (P3 better) |
| 1,000 | 72.8 (245 + 755) | 104.5 | **31.7** | 75.3 / 29.2 | 23.4 | −2.5 (P3 better) |

All values are CHF/EUP [CALC].

Other P3 indicators [CALC]:

| P3 indicator | 62.5 | 300 | 1,000 |
|---|---|---|---|
| Hub / last mile (CHF/EUP) | 28.0 / 61.0 | 17.4 / 55.3 | 15.9 / 56.8 |
| Lead time, chain vs road (h, average) | 3.07 vs 3.19 (max 4.5) | 2.93 vs 3.16 | 2.78 vs 3.19 |
| Bike share of EUP (G alone) | 4 % (6 %) | 13 % (10 %) | 18 % (12 %) |
| Last-mile km/EUP (G alone) | 3.16 (2.89) | 3.31 (3.48) | 3.30 (3.41) |
| Last-mile CO2 kg/EUP (G alone) vs road | 0.57 (0.73) vs 14.0 | 0.47 (0.60) vs 14.1 | 0.43 (0.57) vs 14.0 |
| Vehicles bike/van/truck | 2/6/1 | 12/27/4 | 49/94/8 |
| Hub workers / drivers+riders | 2 / 9 | 5 / 43 | 14 / 151 |

## 4. Site-specific sensitivity (OSRM matrix, max MH in CHF/EUP)

| Change | P3 @62.5 | G alone @62.5 | P3 @300 | G alone @300 |
|---|---|---|---|---|
| Base | 15.6 | 32.2 | 32.2 | 28.8 |
| Rent at the low end (L 110, G 140) | 16.3 | 32.7 | 31.9 | 29.1 |
| Rent at the high end (L 150, G 190) | 14.8 | 31.5 | 31.2 | 28.3 |
| **Stop time +5 min** | **7.4** | 17.9 | 22.5 | 17.2 |
| Min staff 2 per hub (lone-work ban) | **5.7** | 27.5 | 30.5 | 28.8 |
| **Noise: no departure/outdoor loading before 06:00 at Giesshübel** | 9.4 | 19.3 | **14.7** | 15.1 |
| Noise rule at both hubs | 9.7 | 19.3 | 13.4 | 15.1 |
| North spur +5 km (funicular) | 15.6 (lead time +0.03 h) | – | 31.6 | – |

How to read the rows:
- **Rents** at the ends of their ranges move the result by at most ±0.7 CHF/EUP. They do not matter.
- **Stop time** is the biggest operational lever: +5 min costs about 8–10 CHF/EUP. P3 suffers less at volume, because more bikes are used and they park at the door.
- **Noise.** Café drops are then made between 06:00 and 07:00 only, which forces 27 → 43 vans at 300 EUP/d. This costs P3 about 6 CHF/EUP at 62.5 and **about 17.5 CHF/EUP at 300**, and erases P3's lead over Giesshübel alone.
  - The fix is an **enclosed loading hall** [ASSUMPTION: +250 m² per hub at hub rent + CHF 20k/yr for doors and ventilation].
  - It costs P3 CHF 114k/yr, which is **6.1 CHF/EUP at 62.5 and 1.3 at 300** [CALC]. For Giesshübel alone it is 3.3 / 0.7.
  - It pays off from about the pilot volume upward, so plan it in from day one at Giesshübel.

**Demand skew.** The base data give Leutschenbach 22 % of the volume. "North 35 %/50 %" re-scales the north and south customer sets separately (S2 clone method, [ASSUMPTION]).

| Total EUP/d | North share | P3 chain / max MH | G alone chain / max MH | P3 − G alone |
|---|---|---|---|---|
| 100 | 22 % (base) | 82.3 / 23.9 | 69.0 / 37.3 | +13.3 |
| 100 | 35 % | 77.2 / 28.7 | 82.7 / 23.2 | −5.5 |
| 100 | 50 % | 79.8 / 25.9 | 77.9 / 27.9 | +1.9 (tie) |
| 300 | 22 % | 72.7 / 32.2 | 76.1 / 28.8 | −3.4 |
| 300 | 35 % | 71.8 / 33.3 | 75.1 / 29.9 | −3.3 |
| 300 | 50 % | 72.9 / 32.6 | 80.4 / 25.1 | **−7.5** |

All values are CHF/EUP [CALC].

When the north grows, P3 gets more robust: at 300 EUP/d its lead grows to 7.5 CHF/EUP, while Giesshübel alone gets dearer because its long north van trips grow. At 100 EUP/d the result is inside the noise band either way.

### Funicular branch: cost per EUP out of the main-haul allowance

Script: `funicular_branch.py`, output `results/funicular_branch.json`.

**Tunnel lengths** [CALC, S2 rule 1.15 × straight line from the Altstetten portal]:
- north spur 7.3 km, south spur 5.0 km
- funicular length per hub: L 57.3 km, G 54.9 km
- P3 vs Giesshübel alone, extra infrastructure = **north spur + switching station**

**Infrastructure assumptions** (none of this is in the CST data pack):
- tunnel CHF 20 / 35 / 50 M per km [ASSUMPTION: order of magnitude of CST's public figure, about CHF 3 bn for about 70 km]
- switching station CHF 15 / 30 / 50 M [ASSUMPTION]
- annuity 4 % over 50 years plus 1 % O&M, which gives **5.66 %/yr**

| Total city EUP/day | Branch cost, CHF/EUP (low / mid / high) |
|---|---|
| 300 | 101 / 179 / 260 |
| 1,000 | 30 / 54 / 78 |
| 10,000 | 3.0 / 5.4 / 7.8 |
| 60,000 (system maximum [CST]) | 0.5 / 0.9 / 1.3 |

Against the whole allowance:
- **The whole allowance is only 15.6 (62.5 EUP/d) to 32 CHF/EUP (≥300)** [CALC], and it must also pay for the 55 km main line.
- P3's last-mile advantage over Giesshübel alone (2–7 CHF/EUP) covers the north spur only above about **6,000 EUP/d** (low cost, 5 CHF advantage) to **39,000 EUP/d** (high cost, 2 CHF advantage) [CALC].

Variable effect of the extra length:
- The allowance works out to about CHF 0.28–0.58 per EUP-km [CALC].
- P3's EUP-weighted extra length over Giesshübel alone is only 0.5 km, which uses up about 0.3 CHF/EUP.
- The north EUP ride 2.3 km more, which is +3.9 min at 10 m/s [CST].
- A +5 km detour on the north spur changes lead time by only 0.03 h.
- **The cost problem is the fixed tunnel and junction, not the km.**

## 5. Answers

**What to test, part 1: does P3 have the best geometric coverage, the highest bike share and the lowest km?**
- **Only at volume.**
  - At 62.5 EUP/d, P3 has 4 % bike share and 3.16 km/EUP. Giesshübel alone has 6 % and 2.89: one central hub at pilot size covers better than two thin ones.
  - From 300 EUP/d, P3 has the highest bike share of the layouts tested here: 13 % at 300 and 18 % at 1,000, against 10–12 % for Giesshübel alone and 5–6 % for Altstetten alone.
  - It also has the lowest km/EUP (3.3 vs 3.4–4.4) and the lowest last-mile CO2 (0.43–0.47 vs 0.57–0.89 kg/EUP).
- The bike share stays modest because pre-07 café drops of 2 EUP exceed the bike's 1 EUP.

**What to test, part 2: the cost of two full hubs plus the branch.**
- Hub duplication costs +9.5 CHF/EUP at 62.5 (28.0 vs 18.5) and +1.1 at 300 (17.4 vs 16.3) [CALC].
- The branch is the deal-breaker below system scale (section 4).
- The longer funicular length itself is negligible: +0.3 CHF/EUP-equivalent and +4 min for the north EUP.

**Does Giesshübel ALONE dominate P3 at every volume below 260 EUP/day?** **No, not on real road distances.**
- Giesshübel alone clearly wins at 20, 45, 62.5 and 100 EUP/d, by 13–45 CHF/EUP.
- At 150 it is a tie (1.6 apart).
- At 200 and 250, P3 is cheaper by 5.7 and 7.2 CHF/EUP, more than the noise.
- The crossover is about **140–150 EUP/d** (band 130–200), against about 260 in S2's straight-line run.
- Two things move it:
  - the measured geometry: the matrix cuts single-hub long north trips less favourably than × 1.3;
  - the best-of-4 solver runs: in S2's single runs the single-hub costs were noisy.
- **Including the north-spur infrastructure, Giesshübel alone dominates at every volume below about 6,000 EUP/d.**

## 6. Red flags

1. **The Giesshübel coordinate is in a residential street** (nearest housing 18 m away). A hub there working 02:15–06:00 is not credible. The site must move into the SZU yard or the Binz industrial block, with indoor loading, and the yard is an operating SZU depot.
2. **The noise rule (no outdoor loading before 06:00)** costs about 17 CHF/EUP at 300 EUP/d. An enclosed hall (about 1 CHF/EUP) is mandatory, not optional.
3. **The branch tunnel and switching station** (CHF 160–414 M) are not fundable from a 2–7 CHF/EUP last-mile gain below about 6,000 EUP/d.
4. **Imbalance.** At pilot volume Leutschenbach handles 13.5 EUP/d, which means 1 worker and 1 van for very little volume. With a lone-work ban, the pilot's max MH falls to 5.7.
5. **Stop time** (+5 min gives −8 to −10 CHF/EUP) and solver noise (±3–5) are larger than the P3 vs single-hub difference at most volumes.
6. **Leutschenbach** is becoming residential (Tower55, Hunziker Areal, WolkenWerk), so its night-noise risk is medium.

## Files

| File | Purpose |
|---|---|
| `osm_fetch.py`, `osm_summary.py`, `osm/` | Step 1, OSM evidence |
| `osrm_fetch.py`, `osrm_detour.py`, `osrm/` | Step 2, OSRM matrix and detour factor |
| `p3_runs.py` | All model runs. `REPS=4 TL=0.75 python p3_runs.py` takes about 8 min on 8 cores. Writes `results/runs.json`/`.csv` and `results/run_all.log`. |
| `make_tables.py` | Writes `results/tables.md` (every case, with the range across solver runs) |
| `funicular_branch.py` | Writes `results/funicular_branch.json` (branch cost per EUP, allowance per EUP-km) |
