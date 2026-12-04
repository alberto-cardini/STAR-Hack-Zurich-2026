# Hub side of the CST data pack (thread B)

Files: `params_hub.json` (all values with unit, tag, source), `hub_model.py` (formulas, defaults, cost function;
`python hub_model.py` regenerates the JSON and prints every table below).
Tags: **[CST]** data pack, **[CALC]** derived, **[ASSUMPTION]** our labelled default. CHF excl. VAT, per EUP.

**EN and DE check:** I compared every cell of sheets 3–8 (data_only=False). All numbers, formulas and notes are identical, and
there are no hidden rows, columns or comments. The only difference is a label: DE calls the rural reference hub just "Land".
No DE value is missing in EN.

## 1. What each cell means

### 3_Hub_Space
| Cell | Content | Value |
|---|---|---|
| B5:C5 | Periphery rent (simple unheated storage up to the CH median) [CST] | 70–110 CHF/m²/yr |
| B6:C6 | City edge / agglomeration [CST] | 110–150 |
| B7:C7 | Inner city (Geneva asking 180–260; Zurich among Europe's most expensive) [CST] | 150–260 |
| B8 | Cold storage, any location, **minimum** for chilled zones (upper bound n/a) [CST] | ≥200 |
| A13–A16 | Docks, equipment, charging/parking, m² per EUP throughput → **our assumptions** | – |
| A18 | Handling rates already include equipment, energy, IT and building: use "excl. building" if you count space | – |
| rows 23–33 | New-build reference hubs ±25 %, excl. land, logistics/conveyor equipment, charging, VAT | see 2.4 |
| A35 | The city hub has much higher site-prep costs (special civil engineering), and these are NOT included | – |

### 4_Handling
- **A) Full-cost estimate per EUP handled** (industry ranges [CST]). Direct: personnel 1.5–2.5, equipment 0.3–0.8, energy 0.1–0.3,
  consumables 0.05–0.2. Indirect: building/rent 0.8–2.0, IT 0.5–1.5, admin 0.4–1.0, safety/insurance 0.2–0.5, disruption reserve 0.2–0.5.
- **B) Rates by type**: pallet movement in OR out CHF 7/EUP (Citytrans, **market price**). Cross-dock = 2 × 7 = 14. Goods receipt
  1.50–2.50 per order line and picking 1.50 + 0.50 per extra item (Fulfillment Service, **market**). These two are *text* cells, so parse them.
  Unloading the CST container and chilled handling: **no value** (B28/B29). The only reference is chilled vehicles +20 %.
  All the "Time" cells say "Your assumption". Time reference: Swiss Post 5 min per 1,000 kg for loading/unloading.

### 5_System
Container = 1 EUP or 2 roll containers. Cycle 2 s. 1,800 containers/h/direction. 60,000/day system-wide. 10 m/s. Reference distance 50 km.
Our assumptions are needed for distance, hub operating hours and the funicular→hub transfer time.

### 6_Hub_and_Area, 7_Volumes
Empty templates (every cell says "Your assumption"): city, location, location type, catchment, floor space; product group, EUP/day,
chilled share, drop size, delivery window, segment. The scenario threads fill these in.

### 8_Staff_Emissions A
Gross wage CHF 58,300/yr (median warehouse worker, ZH, 13 salaries), +19 % social contributions, 1,900 paid h/yr (CST planning assumption).
Market reference CHF 94/h incl. margin (Citytrans). For night, Sunday and shift work, see 1_Road_Baseline: off-hours **+50 % of hourly rate**
(Citytrans, "relevant for deliveries before 07:00").

## 2. Computed formula cells [CALC]

### 2.1 Handling full cost (CHF/EUP)
| | low | mid | high |
|---|---|---|---|
| Direct | 1.95 | 2.875 | 3.80 |
| Indirect | 2.10 | 3.80 | 5.50 |
| **Full cost** | **4.05** | **6.675** | **9.30** |
| **Full cost excl. building/rent** | **3.25** | **5.275** | **7.30** |
| Cross-dock market (2 × 7) | 14 | 14 | 14 |

### 2.2 Staff
58,300 × 1.19 / 1,900 = **CHF 36.51/h** (paid hour). If only ~1,650 h/yr are productive, the rate is CHF 42.05 per productive hour.
The market rate of 94 is 2.57× the cost rate.

### 2.3 System
1,800 EUP/h/direction and 60,000 EUP/day system-wide. 36 km/h, so **1.667 min/km** and **83.3 min for 50 km**.
One line in one direction running 24 h carries at most 43,200 EUP, so the 60,000/day figure covers the whole network (several lines and directions).

### 2.4 New-build reference hubs (annuity factor 40 y, 4 % = **0.050523**)
| | Rural ("Land") | City |
|---|---|---|
| Investment per m² GF | 2,955.6 | 3,094.8 |
| Share of complementary use | 22.8 % | 44.5 % |
| **Capital cost CHF/m² GF/yr** | **149.3** (112–187 at ±25 %) | **156.4** (117–195) |
| Market rent for comparison | periphery 70–110 | inner city 150–260 / edge 110–150 |
| Complementary investment per m² NFA | 3,472 | 3,472 (identical, so CST uses a flat rate) |
| Rent needed to cover the complementary part | 175/m² NFA/yr | 175 |

**Build vs rent:** in the periphery, **renting is clearly cheaper** (149 vs 70–110, before adding land and equipment). In the city, building
(156 + land + special civil engineering) only competes with **upper inner-city rents (≥200)**. Complementary space breaks even
at about CHF 175/m²/yr, which is realistic only for inner-city uses, so the city hub's 45 % complementary share is a revenue lever (handbook: hub space rental).
**Recommendation: rent** for the S0/S1/S2 base case, and show new-build as a sensitivity with land added.

## 3. Cost vs market price: the basis issue
Section A is a **full cost** (no margin). Citytrans CHF 7/movement, CHF 94/h and the Fulfillment Service prices are **market prices**.

| | Cost basis | Market basis | Implied markup (margin on price) |
|---|---|---|---|
| Pallet movement | 6.675 full / 5.275 excl. building (mid) | 7.00 / 5.53 excl. building* | +4.9 % (4.6 %) vs mid; +73 % vs low; −25 % vs high |
| Staff hour | 36.51 | 94.00 | +157 % (61 %), which covers overhead, supervision, equipment and margin, not only profit |
| Night/off-hours | +10 % (ArG time compensation, regular night work 23–06); high case +25 % | +50 % (Citytrans) | – |
| Goods receipt / picking | market ÷ 1.049 [ASSUMPTION] | 1.50–2.50 per line; 1.50 + 0.50 per item | – |
| Space | rent (it is the operator's cost) | rent | – |

*7 − 1.40 (mid building share) × 1.049.

**Interpretation of section A as per movement:** CST does not say whether "per EUP handled" means one movement or a full
transshipment (in + out). I read it **per movement**. Then the mid full cost (6.68) sits just under the Citytrans price (7.00), a plausible 5 % margin.
Read per transshipment, the implied margin would be 52 %, which is implausible. To be conservative, every transfer is costed at the per-movement rate.

**Recommendation: COST basis.** The road baseline (1_Road_Baseline, 2_Vehicle_Costs) is an ASTAG own-fleet full-cost calculation, so the
like-for-like comparison is full cost on both sides. Use section A **mid "excl. building"** (5.275/movement) plus space from 3_Hub_Space,
and staff at 36.51/h if staffing is modelled bottom-up. Show market basis as a cross-check: per EUP the two bases differ by only about 0.5 CHF on handling,
but staff hours cost 2.6× more on the market basis. On the market basis, the road side would also need a margin added (the price surcharges from Swiss Post are prices).

## 4. Default assumptions (low / base / high) [ASSUMPTION]
| Item | Low | Base | High | Reasoning |
|---|---|---|---|---|
| Unload CST container, time | 1 min | 2 min | 4 min | Automated discharge / e-pallet truck (≈ 5 min/1000 kg × 400 kg) / manual with lift, 2 roll containers |
| Unload CST container, cost | 0.5× movement | 1.0× movement (5.28 cost, 7.00 market) | 1.25× | Its own handling step (rule 5), same work content as one movement |
| Chilled handling surcharge | +10 % | +20 % | +35 % | Analogy with chilled vehicle +20 % [CST]; cold floor space separately at max(200, 1.3 × rent) |
| Handling time per movement | 1 min | 2 min | 3 min | Swiss Post reference; personnel 1.5–2.5 CHF at 36.5/h ≈ 2.5–4 paid min |
| Staff utilisation | 85 % | 70 % | 55 % | Morning waves cause idle time |
| Space per EUP of daily throughput | 1.0 m² | 2.0 m² | 3.5 m² | 0.96 m² footprint × ~2 for lanes, single wave staged at once, empties |
| Fixed hub area | 80 m² | 150 m² | 300 m² | Office, social, charging of pallet trucks, waste |
| Fleet parking/charging | 20 m²/e-van, 3 m²/bike | 30 / 4 | 40 / 6 | Can be yard space at lower rent |
| Loading point throughput | 40 EUP/h | 30 | 20 | 1 worker + e-pallet truck incl. vehicle changeover |
| Dock / bay investment | 15k | 30k | 50k CHF | Leveller + door; 15 y, 4 % → 2.7k/yr base |
| E-pallet truck | 6k | 10k | 15k | Already inside section A "equipment", so add it only on a bottom-up basis |
| Charger | 3k (AC) | 6k | 40k (DC) per e-van; cargo bike 0.3–1k | 10 y, 4 % |
| Operating days | 250 | 300 (Mon–Sat) | 360 | – |
| Hub operating hours | 5 h | 8 h (03:00–11:00) | 16 h (2 shifts) | Inbound 02:30–05:00, tours 04:00–07:00 |
| Transfer funicular → hub | 2 min | 5 min | 15 min | At-grade conveyor / goods lift incl. queue / lift bottleneck |

## 5. Model (`hub_model.py`)
- `hub_chain_cost_per_pallet(steps, basis, level, space_cost_per_m2, m2, daily_volume, operating_days, staff, shift_hours, night_share,
  chilled_share, chilled_surcharge, cold_rent, extra_fixed_annual, count_space, ...)` returns `{"total", "breakdown", "notes"}` in CHF/EUP,
  excluding main haul and the last-mile vehicle.
  Steps: `unload_container`, `movement`, `crossdock`, `goods_receipt_line`, `pick_first`. Predefined `CHAINS`: S0/S1 cross-dock = 2 steps,
  with buffer = 3, with picking = 5. If `staff` is given, personnel is computed bottom-up and the personnel component is removed from the rate.
- `funicular_transit(km)` gives transit, transfer, unloading and loading minutes. `dock_capacity_check(eup_per_h, docks)` checks unloading points and the 1,800/h line limit.
- `infra_annual(...)` annualises docks, pallet trucks and chargers (pass the result as `extra_fixed_annual`).

### Hub chain cost per EUP (2 steps: unload + load; base m² model; 300 days)
| Basis / level | Edge 130, 100 EUP/d | Edge, 300 | Edge, 1000 | Inner 205, 100 | Inner, 300 | Inner, 1000 |
|---|---|---|---|---|---|---|
| Cost low | 5.66 | 5.42 | 5.34 | 6.11 | 5.74 | 5.61 |
| **Cost mid** | **12.07** | **11.63** | **11.48** | **12.94** | **12.26** | **12.02** |
| Cost high | 19.24 | 18.38 | 18.07 | 20.87 | 19.50 | 19.02 |
| Market mid | 12.58 | 12.15 | 12.00 | 13.46 | 12.77 | 12.53 |

(The "low" row is optimistic throughout: low rates and automated unloading at 0.5×.) Other chains, cost mid, edge, 300/d: with buffer 16.91, with picking 20.25.
With 50 % chilled: 12.98 (+1.35).

### Space only, CHF/EUP (fixed 150 m² + 2 m²/EUP·d, 300 days)
| Rent | 20 EUP/d | 50 | 100 | 300 | 1000 |
|---|---|---|---|---|---|
| 90 periphery | 2.85 | 1.50 | 1.05 | 0.75 | 0.65 |
| 130 edge mid | 4.12 | 2.17 | 1.52 | 1.08 | 0.93 |
| 205 inner mid | 6.49 | 3.42 | 2.39 | 1.71 | 1.47 |
| 260 inner high | 8.23 | 4.33 | 3.03 | 2.17 | 1.86 |

## 6. Pitfalls
1. **Double-counting rent:** section A and Citytrans 7 include building. If you count m² × rent, use "excl. building" (5.275) or the market rate excluding building (5.53).
2. **Double-counting staff:** section A personnel (1.5–2.5) is already labour. If you staff the hub bottom-up (FTE × 36.51), remove it, which the model does.
   Equipment is likewise already in the rate: add pallet trucks only bottom-up.
3. **Mixing bases:** do not combine 94 CHF/h or 7 CHF with ASTAG road costs without saying so. Keep one basis.
4. **Unloading the container is a step of its own:** the minimum chain is 2 steps (unload + load vehicle). A cross-dock at 14 does not also include the unload.
   Loading at the consolidation hub happens in both chains (truck or container), so count it on both sides or on neither.
5. "Per EUP handled" is ambiguous: we use per movement (see §3).
6. Goods receipt and picking are per **order line / item**, not per EUP. Convert them using lines per EUP.
7. 60,000/day is system-wide, not per hub. A single line delivers at most 1,800/h.
8. 1,900 h are paid hours, not productive hours. Night work: legal supplement on the cost basis, +50 % only on the market basis.
9. New-build capital cost excludes land, equipment and special civil engineering, so it is not directly comparable with rent without adding them.
10. Cold-storage rent is a minimum (≥200), and inner-city cold space will be higher.

## 7. Key insights for solution designers
1. **The CST chain adds about CHF 11.5–12.5/EUP of hub cost** (cost basis mid, 2 steps incl. space), with a range of 5.5–20. That is the amount the last mile plus
   the avoided road costs must earn back before any main-haul cost. A buffer/storage step adds another ~5.3. Picking adds ~8.6.
2. **The handling rate matters more than rent.** Handling ≈ 10.5 of the ~12 CHF. Getting the container discharge automated (0.5×) is worth ~2.6 CHF/EUP,
   more than moving from the inner city to the city edge (~0.5–0.6 CHF/EUP at 300–1,000 EUP/d).
3. **Space per EUP falls steeply with volume, then flattens.** At city-edge rent it is 4.1 CHF at 20 EUP/d, 1.5 at 100, 1.1 at 300 and 0.9 at 1,000. Below ~50 EUP/d
   the fixed area dominates, so small pilots should share space (S0 portal or rented bays).
4. **Inner city vs city edge costs only ~0.5–0.9 CHF/EUP more in space** (205 vs 130 at 100–1,000 EUP/d). This is small compared with the last-mile km it saves,
   so an inner-city hub can pay off if it shortens tours. The gap grows to 2.4 CHF at 20 EUP/d.
5. **Section A's building share (0.8–2.0 CHF/EUP) equals ~1.8–4.6 m² per daily EUP** at edge rent. Our 2 m² default is consistent with the low end.
6. **Staff basis is the biggest swing:** 36.51 (cost) vs 94 (market) CHF/h. A small hub that is staffed bottom-up (2 workers × 5 h for 20 EUP/d) costs about 29 CHF/EUP,
   so fixed staffing kills small volumes. Share staff with the last mile (drivers load their own vehicles).
7. **Manual unloading is the bottleneck, not the funicular.** One unloading point handles ~21 EUP/h (2 min, 70 % utilisation), so 300 EUP in a 1 h wave needs
   about 15 points. Spread arrivals over the night (the funicular runs continuously) or automate discharge.
8. **Lead time:** 50 km takes 83 min of transit, plus ~5 transfer, 2 unload and 2 load = **~92 min** to vehicle-ready (20 km: ~42 min), plus waiting for the tour departure.
9. **Build vs rent:** renting wins in the periphery (149 vs 70–110). In the city, building competes only with top inner-city rents, but
   complementary space (45 % of the investment, break-even rent ~175) is a revenue stream to pitch.
10. **Chilled:** 50 % chilled adds ~1.35 CHF/EUP (surcharge + cold space). Bundling chilled with ambient barely changes the hub cost, so the cost lies in the vehicles.
