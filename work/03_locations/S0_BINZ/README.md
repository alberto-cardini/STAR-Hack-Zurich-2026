# Location test S0-BINZ: S0 "No hub" portal at Binz / Giesshübel (Kreis 3)

Site: 47.3615, 8.5200, `industrial`, rent 150 CHF/m²/yr (range 130–180) [ASSUMPTION, candidates.json].
Model: `work/02_scenarios/S0/s0_model.py`, imported and not modified. All money is CHF per EUP, excl. VAT, on a full-cost basis (as in the S0 README). The main haul is excluded from the S0 cost.
Tags: [CST] data pack · [CALC] derived · [ASSUMPTION] own · [OSM] OpenStreetMap (ODbL), fetched 2026-12-04 · [OSRM] public OSRM demo server, driving profile.

**Verdict.** Binz is the cheapest of the three S0 sites when all three are run on the same street-network basis.
- Cost score 8/10.
- Feasibility score 5/10. The exact point lies on the active SZU Giesshübel depot and yard, with apartment blocks 50–120 m away.
- Risk score 5/10. There is no buffer in the city, and outdoor loading before 06:00 near housing is the key exposure.

Recommendation: keep Binz as the S0 site, but plan an **enclosed (noise-insulated) loading hall**, which costs +2 CHF/EUP. Alternatively, move the portal about 500 m west into the Binz industrial core: the cost difference is ≤ 0.5 CHF/EUP.

## Files
| File | What |
|---|---|
| `osm_fetch.py`, `osm/overpass_site.json`, `osm/nominatim_reverse.json` | [OSM] landuse, rail, main roads and motorway junctions, buildings within 400 m, reverse geocode |
| `osrm_fetch.py`, `osrm/table_base.json`, `osrm/table_k67.json`, `osrm/route_*.json` | [OSRM] 72×72 tables (portal and all base customers; Kreis 6/7 variant) and key routes |
| `osrm_analysis.py` → `osrm/osrm_stats.json` | Measured detour factor and free-flow speed |
| `build_k67_shift.py` → `results/customers_k67_shift.json` | Variant customer set with 30 % of records moved to Kreise 6/7 |
| `binz_runs.py` → `results/summary.csv`, `results/runs.json`, `results/run.log` | All evaluate_location runs (customer sets, volume scaling, sensitivities) |
| `binz_compare.py` → `results/compare.csv`, `results/compare.log` | HB / BINZ / MUL / BINZ-W and a 1 km grid on the same basis |

## 1. Site reality check [OSM]

**Where the point is.**
- Nominatim places the point at Staffelstrasse, Alt-Wiedikon, Kreis 3, 8045.
- The coordinate sits **on the SZU Giesshübel yard**: OSM `railway=rail, service=yard, operator=SZU`, 6–50 m away.
- The SZU workshop building ("SZU Werkstätte", Uetlibergstrasse 71) is 17 m away.
- The SZU stations Giesshübel (195 m NE) and Binz (208 m NW) are nearby, and `landuse=railway` is 103 m S.
- This land is the operating depot of a passenger railway (S10 Uetliberg / S4 Sihltal). It is not a vacant freight area. Leasing a 270–470 m² strip plus a yard needs an agreement with SZU [ASSUMPTION: availability unverified].

**Landuse around the site.**
- Mixed. Commercial: HG Commerciale building-materials merchant (92 m W, a heavy-truck user already), Patio-Areal (338 m), Brunaupark (415 m).
- Industrial: Werkhof Bederstrasse (292 m E), plus the Binz industrial core at 516–630 m W (47.3620, 8.5132).
- Residential: 80 m E, 136 m W, and "Binz111" 161 m SW. A brownfield (private) is 190 m NE.

**Residential neighbours (noise at 03:00–06:00): a red flag.**
- 27 `apartments` buildings within 150 m and 102 within 250 m.
- The nearest are at Wolframplatz 11–14 (49–123 m E), Uetlibergstrasse 75/77/83 (101–120 m NW/W), Staffelstrasse 13/14 (105–109 m S/SE, 7 levels) and Rüdigerstrasse 1/7 (111–122 m).
- The location is therefore **not** a quiet industrial zone at night. Container discharge, roll-cage movement and truck reversing from 04:15 is critical.
- [ASSUMPTION, to verify] A new installation has to meet the planning values of the Swiss noise ordinance (LSV Annex 6, sensitivity level III, night). This likely requires an enclosed hall.

**Road access.**
- [OSRM route] Exit via an unnamed depot service road (122 m), then **Uetlibergstrasse (433 m, passing the apartment blocks at No. 75–83)**, then Manessestrasse (route 4), then the A3W **Sihlhochstrasse** at junction Zürich-Wiedikon: **0.87 km, 1.7 min** [OSRM].
- The A3W motorway is 221 m away in straight line [OSM]. Junction Brunau is 916 m and Verzweigung Zürich-Süd (A3) is 1.5 km [OSM].
- No `maxweight` or `hgv` restrictions are tagged on the access roads. Only footways and service roads within 1.2 km carry 3.5 t / 16 t limits [OSM]. A second street-class query failed (Overpass 429 twice, so not retried further).
- **Night access is physically good.** The 7.5 t e-trucks may not leave before 05:00 anyway (night ban [CST]). The night traffic that matters is portal handling plus e-vans before 05:00.

**Travel times to the centre [OSRM, free-flow].**

| Destination | km | min |
|---|---|---|
| Paradeplatz | 2.81 | 5.4 |
| HB | 3.82 | 7.2 |
| Bellevue | 4.09 | 8.2 |
| Rigiplatz (K6) | 4.66 | 9.1 |
| Kreuzplatz (K7) | 4.35 | 8.5 |
| Fluntern (K7) | 5.45 | 9.6 |

## 2. Real distances [OSRM]

There was one table call per customer set, 72 points each: the portal plus all unique 3-shipper addresses. The base set gave 4,884 pairs; pairs shorter than 0.3 km straight-line were dropped.

| Pairs | Detour (km-weighted) | Median | Free-flow speed |
|---|---|---|---|
| Portal ↔ customers | 1.48 (out 1.45, back 1.52) | 1.44 | 30 km/h |
| Customer ↔ customer | 1.52 | 1.49 | 29 km/h |
| **All (used)** | **1.52** | 1.49 | 29 km/h |
| K6/7 variant, portal ↔ moved customers | 1.51 | – | 32 km/h |

**How this is used:**
- The model's [ASSUMPTION] detour of 1.3 is **replaced by the override `detour_factor=1.52`** [OSRM].
- The override applies to S0 legs **and** to the road comparator's intra-city hops, because both chains use the same streets.
- Speeds are **not** overridden. The model's loaded urban speeds (18 km/h trucks, 20 km/h vans [ASSUMPTION road thread]) already include congestion and lights, while OSRM is free-flow.

**Effect of the detour override:**
- S0 rises +1.3 CHF/EUP at 2 shippers and +0.5 at 3 shippers.
- Road rises more (+11 at 2 shippers, +6 at 3 shippers), so the max main haul **increases**: 55 → 65 and 35 → 41.
- At 1 shipper the model switches from 2 e-vans to 2 × 7.5 t: S0 goes 66.3 → 72.7 and lead time 2.46 → 3.44 h.

## 3. Results at S0-BINZ (OSRM detour 1.52, S0-P pallet handling with 2 steps)

| Case | EUP/d | S0 | Road 18 t d | Best road | **Max main haul** (ref / best) | Last-mile / portal | Lead time S0 vs road, avg/max (h) | Bike share | Last-mile km/d (road km) | kg CO2e/EUP S0 / road | Fleet | Staff (drivers + portal peak) | On time after funicular delay of 15 / 30 / 60 min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 shipper | 20 | 72.7 | 111.6 | 78.0 | **38.9 / 5.3** | 51.6 / 21.1 | 3.44/4.21 vs 1.74/2.09 | 0 | 31 (412) | 0.42 / 20.4 | 2 × 7.5 t | 2 + 1 | 100 / 90 / 60 % |
| **2 shippers** | 51 | **52.4** | 117.4 | 87.0 | **65.0 / 34.7** | 35.4 / 17.0 | 3.19/4.58 vs 2.42/5.32 | 0 | 82 (950) | 0.44 / 18.4 | 3 × 7.5 t | 3 + 2 (6 portal-h, 04:15–07:30) | 92 / 92 / 88 % |
| 3 shippers | 100 | 48.9 | 89.8 | 73.3 | **41.0 / 24.4** | 33.2 / 15.6 | 3.02/4.16 vs 2.98/5.41 | 0 | 141 (1,380) | 0.39 / 13.7 | 6 × 7.5 t | 6 + 4 (12 portal-h, 04:15–10:00) | 90 / 85 / 70 % |
| 3 shippers, drops ×2 | 200 | 40.5 | 57.6 | 52.9 | 17.1 / 12.3 | 27.0 / 13.6 | 2.73 vs 2.54 | 5 % | 323 (1,875) | 0.32 / 9.3 | 9 × 7.5 t + 3 bikes | 12 + 6 | 90 / 87 / 78 % |
| 3 shippers, addresses ×2 | 200 | 51.4 | 70.8 | 65.7 | 19.4 / 14.3 | 39.4 / 12.0 | 4.34 vs 3.02 | 0 | 163 (1,995) | 0.31 / 9.9 | 10 × 18 t e | 10 + 1 | 93 / 88 / 73 % |
| 3 shippers, drops ×3 | 300 | 34.1 | 50.2 | 47.9 | 16.1 / 13.8 | 21.8 / 12.3 | 2.68 vs 2.27 | 0 | 332 (2,567) | 0.31 / 8.5 | 12 × 7.5 t | 12 + 7 | 91 / 75 / 75 % |
| 3 shippers, addresses ×3 | 300 | 49.8 | 68.7 | 63.7 | 18.9 / 13.9 | 34.6 / 15.2 | 3.12 vs 2.96 | 0 | 353 (2,903) | 0.33 / 9.6 | 21 × 7.5 t | 21 + 11 | 97 / 90 / 77 % |
| 2 shippers, roll containers (S0-R, 1 step) | 51 | 45.5 | 117.4 | 87.0 | 71.9 / 41.5 | – | as base | 0 | – | – | – | 3 + 1 | – |
| 3 shippers, roll containers (S0-R) | 100 | 42.4 | 89.8 | 73.3 | 47.5 / 30.9 | – | – | – | – | – | – | – | – |

**Waves, 2 shippers:**
- Pre-07 wave (28 EUP): S0 44.7 vs road 117.4, max main haul **72.7**. Containers are dispatched from the consolidation hub at 02:45–03:00.
- Day wave (23 EUP): 61.7 vs 87.6, max main haul 25.8.

**Portal footprint and peaks:**
- 2 shippers: 268 m² + 135 m² yard.
- 3 shippers: 472 + 270 m². Peak discharge is 75 EUP/h, needing 4 unloading points.
- 300 EUP/day: 922–1,338 m² + 540–945 m² yard. Peak discharge is 143–227 EUP/h, needing 7–11 unloading points. That is about 2,300 m² in total, which does **not** fit a yard strip.
- [CALC] All values are from the model output.

**Lead time.**
- S0 is 0.75 h slower on average at 1–2 shippers and equal at 3 shippers.
- Its maximum is always lower than road's (4.2–4.6 vs 5.3–5.4 h).
- The 1.79 h fixed part (83 min funicular for 50 km [CST speed]) dominates.

## 4. Site-specific sensitivity (OSRM detour 1.52)

Changes are shown against the OSRM base of each column.

| Case | 2 shippers: S0 | 2 shippers: max main haul (ref / best road) | 3 shippers: S0 | 3 shippers: max main haul (ref / best road) | Comment |
|---|---|---|---|---|---|
| **Base** | 52.4 | 65.0 / 34.7 | 48.9 | 41.0 / 24.4 | |
| Rent 130 | 51.9 (−0.5) | 65.5 / 35.1 | 48.4 | 41.4 / 24.8 | Rent is irrelevant (±0.6) |
| Rent 180 | 53.0 (+0.6) | 64.3 / 34.0 | 49.5 | 40.3 / 23.8 | |
| **30 % of customers moved to Kreise 6/7** (records; 22.5 % / 31 % of EUP) | 52.5 (+0.1) | 65.4 / 34.9 | 52.6 (+3.7) | 38.6 / 22.0 | Portal→customer legs +0.5–2 km; km/day +4 % (2 shippers) / +48 % (3 shippers) |
| **E-van only (no 7.5 t)**; e-van + bike gives the same result | 62.6 (+10.3) | 54.7 / 24.4 | 65.6 (+16.7) | 24.2 / **7.7** | 4 / 11 e-vans. Lead time improves to 2.35 h, because vans may leave before 05:00 |
| E-van only + K6/7 shift | 67.0 | 50.9 / 20.4 | 67.6 | 23.6 / **7.0** | |
| **No loading before 06:00** (portal opens 06:00) | **79.4 (+27)** | 38.0 / **7.6** | 50.9 (+2.1) | 38.9 / 22.3 | 2 shippers needs 7 vehicles for the pre-07 wave. On-time share after a delay falls to 79 / 61 / 49 % |
| ↳ Mitigation: enclosed loading hall [ASSUMPTION: 1,800 CHF/m², 25 y, 4 %] | 54.4 (+2.0) | 63.0 / 32.6 | 50.7 (+1.8) | 39.2 / 22.6 | Keeps 04:15 operations indoors |
| **+5 min per stop**, S0 only | 58.8 (+6.5) | 58.6 / 28.2 | 61.2 (+12.3) | 28.7 / 12.1 | 3 shippers needs 9 trucks |
| +5 min per stop, both chains (road_model DEFAULTS patched at runtime, restored) | 58.8 | 69.4 / 37.9 | 61.2 | 42.3 / 24.9 | Road suffers equally, so the margin holds |
| City traffic time ×1.25 (both chains) | 55.9 | 84.1 / 42.0 | 56.4 | 47.9 / 25.4 | |
| Sync slack 30 min | 52.4 | 65.0 / 34.6 | 47.9 | 41.9 / 25.3 | Buffer costs about 0 CHF/EUP, but adds +0.25 h lead time |

The 1-shipper case moved to Kreise 6/7 gives S0 72.6 (unchanged) vs road 89.5. The road comparator's nearest-neighbour hop shrinks for the moved cafés, so road gets fewer tours. This is a road-model artefact, not a site effect, so it is not used for conclusions.

## 5. The candidate's what_to_test questions, answered

**1. Does the middle position give the lowest total cost (vehicle km vs rent)?** Yes, but the margin is narrow. Same model and same 1.52 detour (`results/compare.csv`):

| Site | 2 shippers: S0 | 2 shippers: max main haul | 3 shippers: S0 | 3 shippers: max main haul | 3 shippers: km/day |
|---|---|---|---|---|---|
| S0-HB (rent 230) | 54.2 | 63.2 | 48.8 | 41.0 | 136 |
| **S0-BINZ (150)** | **52.4** | **65.0** | 48.9 | 41.0 | 141 |
| S0-MUL (120) | 59.1 | 58.3 | 58.7 | 31.2 | 169 (5 × 18 t e) |
| S0-BINZ-W, industrial core 500 m W [OSM] | 52.6 | 64.8 | 49.3 | 40.6 | 157 |
| Grid, 1 km N / S / E / W of Binz | 51.5 / 54.8 / 52.5 / 54.3 | 62.6–65.8 | 50.2–52.5 | 37.3–39.6 | – |

- Binz ties with HB and beats Mülligen by 6–10 CHF/EUP. Points 1 km around it are equal to 3 CHF/EUP worse; the heuristic noise is about ±1–2.
- Rent is a second-order term: space costs 2.4–2.6 CHF/EUP at Binz vs 3.2–4.0 at HB. Last-mile vehicle cost (33–35 CHF/EUP) decides.
- The middle position wins because it is close enough (2.8–4.7 km, 5–9 min [OSRM]) to Kreise 1–5 while paying edge-like rent.

**2. E-van vs bike mix.**
- Bikes are **not** chosen at Binz in any base case (bike share 0 %). They appear only marginally (4–5 %) at 200 EUP or with the K6/7 shift.
- With bikes allowed but trucks banned, the result is identical to e-van only, i.e. no bike tours.
- The reason: drops average 1.4–2 EUP, which is above the bike threshold of ≤ 0.5 EUP. Most customers are 2–4 km away, close to the 4 km bike limit [ASSUMPTION].
- E-vans alone cost +10 to +17 CHF/EUP vs the 7.5 t truck. Vs best road the 3-shipper margin then drops to 7.7 CHF/EUP.
- **The 7.5 t e-truck [ASSUMPTION] carries the Binz case.** Bikes are an Altstadt niche product that belongs to the HB site.

**3. Customers in Kreise 6/7 (far side of the centre).** The site is robust:
- +0.1 CHF/EUP at 2 shippers, +3.7 CHF/EUP at 3 shippers.
- The max main haul falls only 0–2.4 CHF/EUP.
- OSRM: Kreuzplatz and Rigiplatz are 8.5–9 min away; the far-side detour is the same as elsewhere (1.51).
- What changes is km: +48 % at 3 shippers (141 → 209 km/day), still only about 0.43 kg CO2e/EUP.
- If customers concentrate in Kreise 6/7/8, a site north of the centre (HB) becomes equal.

**4. Night access via Sihlhochstrasse.**
- Good: 0.87 km, 1.7 min to the A3W Wiedikon junction [OSRM], with no weight restrictions tagged [OSM].
- The bottleneck is not the road. It is the **first 550 m (depot road + Uetlibergstrasse) past apartment blocks**, together with on-site handling from 04:15 next to housing at 49–120 m.
- The 7.5 t trucks leave at ≥ 05:00 (night ban [CST]). Their engines are electric (low noise), but reversing alarms and roll cages are not.
- If the city or the neighbours impose **no outdoor loading before 06:00**, the 2-shipper case costs +27 CHF/EUP and loses most of its edge vs best road (7.6 CHF/EUP max main haul). An enclosed hall (+2 CHF/EUP) is therefore part of the design, not an option.

## 6. Red flags and open points
1. **Land.** The coordinate is on the operating SZU depot and yard. The lease or co-use is unverified. The fallback is the Binz industrial core 500 m W (47.3620, 8.5132; same cost, further from housing), or the HG Commerciale/commercial plots at 90–100 m W.
2. **Noise.** 27 apartment buildings lie within 150 m. Plan an enclosed, noise-insulated loading hall (+2 CHF/EUP [ASSUMPTION]) and a route that avoids Uetlibergstrasse 75–83 if possible.
3. **Fleet dependency.** The 7.5 t e-truck is an own assumption. With CST e-vans only, the 3-shipper margin vs best road is 8 CHF/EUP.
4. **Stop time.** +5 min/stop costs S0 +6.5 to +12 CHF/EUP. Road suffers equally, but the absolute S0 cost then reaches about 60.
5. **Funicular delay.** There is no buffer: 30 min of delay leaves 85–92 % of EUP on time, and 60 min leaves 70–88 %. A road fallback contract is required.
6. **Scaling.** At 300 EUP/day the portal needs about 2,300 m² and 7–11 unloading points. That no longer fits a yard strip, so it is the trigger point for an S1 hub.
7. **Lead time.** Containers must leave the consolidation hub at about 02:45 for the 07:00 café wave. That is about 2 h earlier than road (S0 3.2 h vs road 2.4 h at 2 shippers).
