# S2 location test: P1_WEST_NORTH (Altstetten + Leutschenbach)

**Pair:** Altstetten (47.3893, 8.4830) + Leutschenbach/Hagenholz (47.4150, 8.5580), two peer hubs on one funicular line. Altstetten is an intermediate station and Leutschenbach the terminal.
**Model:** `work/02_scenarios/S2/s2_model.py`, imported read-only. No S2 file was changed.
**Tags:** [CST] data pack · [CALC] derived · [ASSUMPTION] own · [OSM] OpenStreetMap · [OSRM] OSRM demo router.

## Verdict

| Criterion | Score (1–10) | Why |
|---|---|---|
| Cost | **3** | With real road distances, P1 never reliably beats the best single hub (Giesshübel). It is +13.8 CHF/EUP worse at 62.5 EUP/day, +6.7 at 300 and +2.1 at 1,000. It beats a single **Altstetten** hub only from about 100 EUP/day. |
| Feasibility | **5** | Leutschenbach is a real industrial/depot belt with motorway access about 1 km away. The Altstetten coordinate, however, lies **in a residential block** south of the tracks. The pair also needs a 7.3 km tunnel extension under the Käferberg and a detachable intermediate station. |
| Risk | **3** | Residential neighbours sit 100–190 m from both sites, so the 02:15–07:00 operation has a noise risk. The pair's margin is thin and fixed-cost driven (one lone-work rule or one noise restriction wipes it out at pilot volume). Kreis 7/8 is served by 18 t trucks from 7–10 km away. |

**Recommendation:** do not pick P1 as the S2 pair. Its north hub is well placed, but the west hub duplicates what a central hub does better. If a north hub is wanted, pair Leutschenbach with a central/south hub (P3).

## 1. Site reality check [OSM]

Overpass queries were run on 2026-12-04 (mirror maps.mail.ru, because overpass-api.de returned 429/502), plus one Nominatim lookup. The raw files are in `raw/osm_*.json`, and the summaries are `osm_summary.json` and `osm_summary2.json`.

### Altstetten (47.3893, 8.4830): wrong plot

- **Neighbours.** Within 250 m there are **91 residential + 73 apartment + 27 house buildings, 5 school buildings and 3 kindergartens**. The nearest homes are 100–117 m away (Bachmattstrasse, Im Struppen, Jakob-Fügli-Strasse, Badenerstrasse, Robert-Seidel-Hof). The landuse there is residential/grass/construction, and the **nearest landuse=industrial is 0.39 km away**.
- **Location.** The point is south of the SBB tracks, at Badenerstrasse/Hohlstrasse. The industrial Vulkanstrasse is **north** of the tracks, about 0.8 km away (Nominatim: 47.3960, 8.4737; industrial polygons at 0.6–0.9 km, e.g. Hitachi Energy, and the Hardhof storage yard at 1.1 km).
- **Rail and roads.** There are rail sidings 379 m away, a yard 417 m away and Zürich Altstetten station 527 m away. The access roads are all tertiary: Hohlstrasse, Badenerstrasse and Altstetterstrasse.
- **Motorway.** The A1 Zürich-Altstetten junction is 1.05 km away (straight line) and Hardturm 1.28 km.
- **Verdict.** The area is a plausible logistics district, but the coordinate must move north of the tracks. I tested the relocated site **ALT_N = Vulkanstrasse N (47.3960, 8.4737)** as variant `P1_reloc` (sections 3 and 4). Relocating makes coverage *worse*: the bike-reachable share of drops falls from 62.5 % to 46 % [OSRM/CALC], because the site moves away from the centre.

### Leutschenbach (47.4150, 8.5580): plausible zone, occupied plot

- **The plot itself.** It sits on landuse=industrial **"Busgarage Hagenholz"** (a VBZ bus depot), 57 m away. Neighbours are Logistikzentrum Schutz & Rettung (0.16 km), Werkhof Riedgrabenweg (0.28 km), KVA Hagenholz (0.50 km) and Toggenburger (0.51 km). **The plot would have to be leased from the city or VBZ, or found nearby.**
- **Neighbours.** The new residential quarter is 120–190 m away: Leutschenbachstrasse/Hagenholzstrasse apartments, Andreaspark, Wohnsiedlung Leutschenbach, Hunziker Areal and Tower55. Within 250 m there are 40 apartment and 15 residential buildings and a kindergarten. **There is a night-noise risk on the Leutschenbach side as well.**
- **Roads and motorway.** Access is via Hagenholzstrasse (tertiary). Motorway junctions are close: Aubrugg 1.02 km, Verzweigung Zürich Ost 1.03 km, Schwamendingen 1.12 km and Zürich Nord 1.3 km.
- **Rail.** A rail line is 266 m away and the Oerlikon and Seebach stations are 1.1 km away.
- **Zoning.** OSM shows the strip as an industrial/depot zone, but a rapidly densifying mixed area surrounds it. Industrial zoning is not verified against the Zurich BZO [ASSUMPTION: needs a zoning-plan check].

**Funicular topology [CALC].** The straight line from Altstetten to Leutschenbach is 6.33 km, so the tunnel is 7.3 km at factor 1.15 [ASSUMPTION]. It runs under the Käferberg/Hönggerberg. The EUP-weighted funicular distance is **53.3 km**, against 50.0 for a single Altstetten hub and 54.95 for a single Giesshübel hub. Transit to the north hub is 95.5 min against 83.3 min to Altstetten [CALC via hub_model].

## 2. Real distances [OSRM]

I made two OSRM table calls (driving profile, router.project-osrm.org, via curl because Python's LibreSSL failed the TLS handshake). The tables cover 52 points (4 hub sites + 48 customers) and are stored in `raw/osrm_table.json` and `raw/osrm_table52.json`. The largest snap offset was 87 m (FV-03 in the Altstadt).

### Measured detour factor (road km / straight-line km, km-weighted)

| Relation | Factor |
|---|---|
| Customer → customer (2,186 pairs) | **1.383** (median 1.36, p10–p90 1.19–1.78) |
| Altstetten → customers / customers → Altstetten | **1.453** / 1.271 |
| Leutschenbach → customers / customers → Leutschenbach | **1.360** / 1.286 |
| Giesshübel ↔ customers | 1.40 |

The model assumes 1.3, so **real road distances are about 6–12 % longer** [OSRM/CALC]. Altstetten outbound is the worst relation because of one-way and turn restrictions around Badenerstrasse.

**How the distances enter the model.** The model has no distance-matrix argument. `p1_common.use_osrm()` therefore replaces `s2_model.hav` at runtime, so that the model's `hav × 1.3` equals the OSRM km exactly (this was checked).

- Bikes get OSRM km × 1.2/1.3 [ASSUMPTION: same bike/van ratio as the model].
- Synthetic clones from volume scaling use their parent's directed OSRM ratio.
- Funicular km are kept on the straight-line tunnel formula.
- OSRM durations, which imply free-flow speeds of 32–35 km/h, are **not** used. The model keeps its urban speeds: van 20, truck 18 and bike 14 km/h.

**Effect on P1 at 62.5 EUP/day.** Last-mile km/EUP goes from 2.67 to 2.98 (+12 %) and the chain from 90.46 to 91.47 CHF/EUP (+1.0) [CALC]. Giesshübel suffers more (+5.1), so real distances *narrow* P1's gap at pilot volume, from 17.8 to 13.8 CHF/EUP.

## 3. Volume runs: P1 against single hubs, real distances

Source: `results/p1_repeats.csv`. Each case was run 3 times with 4 workers, and the spread was ≤0.6 CHF/EUP. Road is the 18 t diesel benchmark from 50 km [CST via road_model]. All values are [CALC].

**Chain cost excl. main haul → max main haul, CHF/EUP**

| EUP/day | Road | **P1** | P1_reloc (ALT_N) | Single Altstetten | **Single Giesshübel (best ref.)** | P1 − best single |
|---|---|---|---|---|---|---|
| 20 (café only)* | 101.9 | 112.4 → **−10.5** | 112.5 → −10.6 | 91.6 → **+10.3** | 117.4 → −15.5 | +20.8 (vs ALT) |
| 62.5 (base) | 104.5 | 91.5 → **13.1** | 90.1 → 14.5 | 80.2 → 24.3 | 77.7 → **26.8** | **+13.8** |
| 100 | 106.3 | 81.6 → **24.7** | 87.0 → 19.2 | 85.6 → 20.7 | 83.6 → 22.7 | −2.0 (solver noise) |
| 300 | 104.9 | 82.4 → **22.5** | 86.6 → 18.3 | 87.0 → 17.8 | 75.7 → **29.2** | **+6.7** |
| 1,000 | 104.5 | 78.5 → **26.1** | 79.0 → 25.5 | 79.2 → 25.3 | 76.3 → **28.2** | +2.1 |

\* The 20 EUP/day row comes from the single 8-worker batch (`results/p1_rows.csv`), which is noisier (see the solver note below).

**Solver noise [CALC].** The 1 s OR-Tools limit gives different tours under CPU contention. For example, P1 at 62.5 EUP/day with OSRM came out at 91.5 with 4 workers and 96.6 in the 8-worker batch. Read differences below ±5 CHF/EUP between environments as noise. **All sensitivity deltas below are measured inside one batch, against that batch's own base.**

**P1 detail, OSRM** (repeat runs) [CALC]

| EUP/day | Hub | Last mile | Lead time chain avg/max vs road (h) | Bike share (EUP) | km/day (km/EUP) | CO2 last mile vs road (kg/EUP) | Vehicles bike/van/truck | Hub workers | Drivers + riders |
|---|---|---|---|---|---|---|---|---|---|
| 62.5 | 26.4 | 65.1 | 3.25 / 4.40 vs 3.19 | 2 % | 186 (2.98) | 0.79 vs 14.0 | 2/3/4 | 2 | 9 |
| 100 | 20.1 | 61.4 | 3.19 / 4.51 vs 3.02 | 6 % | 337 (3.37) | 0.74 vs 14.6 | 3/5/5 | 2 | 13 |
| 300 | 17.6 | 64.8 | 2.93 / 4.48 vs 3.16 | 7 % | 1,167 (3.90) | 0.71 vs 14.1 | 6/28/8 | 5 | 42 |
| 1,000 | 15.9 | 62.5 | 2.87 / 4.52 vs 3.19 | 11 % | 4,234 (4.23) | 0.71 vs 14.0 | 27/94/17 | 14 | 137 |

**Split between the hubs** at 62.5 EUP/day: Altstetten 34.0 EUP (27 drops), Leutschenbach 28.5 EUP (21 drops). That is 46 % north, so the pair is well balanced. Each hub has 1 worker (shifts 02:53–08:55 and 03:05–08:56).

**Per-EUP comparison at the base volume.**

| Component | P1 | Single Giesshübel | Difference |
|---|---|---|---|
| Hub | 26.4 | 18.8 | **+7.6** (duplication) |
| Last mile | 65.1 | 59.0 | **+6.1** (second, under-used fleet; east and centre served from the edges) |

The P1 last-mile components at 62.5 EUP/day are time 49.6, distance 2.7, chilled 5.3, off-hours 8.1 and congestion 4.3 [CALC].

## 4. Site-specific sensitivity (real distances; deltas within the 8-worker batch, `results/p1_rows.csv`)

Max main haul in CHF/EUP. The batch base is P1 7.9 / 21.4 and Giesshübel 19.9 / 27.4 at 62.5 / 300 EUP/day.

| Change | P1 @62.5 | P1 @300 | Single Giesshübel @62.5 / @300 |
|---|---|---|---|
| Rent low 110/110 CHF/m²/yr [CST range] (hub component) | +0.55 | +0.24 | – |
| Rent high 150/150 [CST range] | −0.33 | −0.14 | – |
| **Stop time +5 min** | **−14.7** (→ −6.9) | −9.6 (→ 11.9) | −16.3 / −12.2 |
| Demand skew: north 50 % (≈ actual 46 %) | 0 | −0.4 | – |
| Demand skew: north 10 % (west-heavy)** | −3.8 | +2.2 | – |
| Demand skew: north 70 % (north-heavy, repeats)** | −0.5 | **+5.5** | – |
| Tunnel factor 1.4 to Leutschenbach (58.9 km instead of 57.3) | lead +0.02 h, cost 0 | lead +0.02 h | – |
| **Noise A**: enclosed loading bay, +200 m² and +15k/yr per hub [ASSUMPTION] | **−5.2** | −1.0 | −2.8 / −0.1 |
| **Noise B**: no outdoor loading before 06:00, café drops slip to 06:00–08:00 (**breaks the 07:00 requirement**) | **−10.5** (→ −2.6) | +1.4 (noise; +11 drivers) | −4.9 / −6.1 |
| Min 2 staff per hub (lone-work ban at night) | **−8.2** (→ −0.3) | 0 | −4.7 / 0 |

\*\* Skew re-weights drops (rounded to 0.5 EUP), so volume and road cost shift too. Read the max main haul, not the chain cost.

**Funicular topology cost [CALC].** The main-haul allowance per funicular-km is:

| Volume | P1 (53.3 km) | Single Giesshübel (54.95 km) | Single Altstetten (50 km) |
|---|---|---|---|
| 62.5 EUP/day | 13.1 / 53.3 = **0.25 CHF/EUP-km** | 0.49 | 0.49 |
| 300 EUP/day | 0.42 | 0.53 | 0.36 |

On top of that, P1 needs 7.3 km of extra tunnel and a detachable intermediate station. A single Altstetten hub needs neither. None of this infrastructure is costed here: it has to come out of the main-haul allowance [ASSUMPTION, as in the S2 README].

## 5. Answers to `what_to_test`

**1. Does halving the north tour radii pay for the second set of fixed costs?** Only against a single **Altstetten** hub, and only from about 100 EUP/day. It never pays against a central single hub.

- For the north drops (Kreis 11/12: 9 drops, 10.5 EUP), the mean road distance falls from 9.6 km (from Altstetten) to **2.5 km** (from Leutschenbach), which is −74 % [OSRM]. Giesshübel is 8.4 km away.
- Duplication costs +8.0 CHF/EUP of hub cost at 62.5 EUP/day (26.4 against 18.4 for single Altstetten), and the last mile does not get cheaper (65.1 against 61.8).
- At 300 EUP/day, the hub penalty shrinks to +1.8 and the last mile is 6.5 cheaper. P1 then beats single Altstetten by 4.7 CHF/EUP, but still loses 6.7 to Giesshübel.

**2. Which share of drops becomes cargo-bike reachable (≤5 km bike road distance)?** [OSRM/CALC]

| Setup | Share of drops (share of EUP) |
|---|---|
| **P1** | **62.5 %** (59 %) |
| Altstetten alone | 37.5 % |
| P1 relocated to Vulkanstrasse | 46 % |
| Giesshübel alone | **75 %** (78 %) |

The bike share actually delivered is only **2–11 % of EUP**. Bikes carry 1 EUP / 300 kg, and the 2-EUP café drops and many F&V drops need vans or trucks.

**3. Kreis 7/8 (east): van share.** [OSRM/CALC]

- Kreis 7/8 has 7 base drops (9.5 EUP). Their mean road distance to the nearest P1 hub is **7.9 km**, against 4.0 km from Giesshübel.
- Four of them (Seefeld/Riesbach) are served from Altstetten and three (Hottingen/Witikon) from Leutschenbach.
- **Kreis 7/8 drops in P1 go by 18 t e-truck in 82–100 % of cases**: van share 0 % at 62.5–100 EUP/day, 6 % at 300 and 18 % at 1,000, and no bikes at all.
- Giesshübel serves the same drops with 29–67 % vans and 21–43 % bikes. The east is P1's structural blind spot.

## 6. Red flags

1. **The Altstetten coordinate is in a residential block**, with schools and kindergartens within 250 m. It has to be moved north of the tracks (Vulkanstrasse/Hardhof), which worsens coverage.
2. **Leutschenbach plot = VBZ bus garage Hagenholz.** It is occupied by a public operator, and a new residential quarter is 120–190 m away.
3. **Night noise.** Both sites have homes within 200 m, and the hub works from 02:15–03:00. An enclosed bay costs 5.2 CHF/EUP at pilot volume, and banning loading before 06:00 breaks the café's 07:00 window.
4. **The margin is fragile at pilot volume.** The max main haul of 13 CHF/EUP goes to ≤0 with stop time +5 min, a 2-person minimum staff rule, or noise rule B.
5. **Topology.** The pair needs 7.3 km of extra tunnel under the Käferberg, plus an intermediate detachable station. Neither is costed.

## Files

- `osm_query.py`, `osm_query2.py`: site checks. Outputs `osm_summary.json`, `osm_summary2.json` and `raw/osm_*.json`, `raw/nominatim_vulkanstrasse.json`.
- `osrm_table.py`: OSRM calls (`raw/osrm_points.json`, `raw/osrm_table*.json`).
- `osrm_analysis.py`: detour, coverage, north/east statistics (`results/osrm_stats.json`, `results/customer_distances.csv`).
- `p1_common.py`: distance override and helpers.
- `p1_runs.py`: volume and sensitivity batch (`results/p1_rows.csv|json`, `results/p1_full_base.json` with per-hub tours and shifts at 62.5 and 300 EUP/day).
- `p1_repeats.py`: noise-controlled repeats (`results/p1_repeats.csv|json`; headline tables).
- Run logs: `results_run.log`, `results_repeats.log`.
