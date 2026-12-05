
### 10.x Fair road comparison and headline numbers (A1, `python citymodel.py --headline` -> `results/headline.json`)
- Road is now computed in three variants per segment: (a) one shipper from 50 km (chains: own DC 30 km), the handbook rule; (b) 2/3/5 shippers over the same streets; (c) today's network for pharmacy, post and non-food: 40 t semi to a platform ~12 km out [OURS, mentor brief], 2 handling moves at CST rates, city vehicles from there.
- Night rule by goods type [FINDINGS W01, VRV Art. 91a]: bakery and fresh loads are exempt; mixed loads, non-food, pharma, post and construction are not. It only bites the supermarket-chain wave (road 59.4 -> 63.9); exempt bakery is unchanged at 100.7.
- Pharmacies are compared at today's 2 passes on both chains (CST 113.8 vs road c 164.8, a 193.7); the 4-pass case is kept as `pharmacy_at_4_passes` for information only.
- **Headline = "base": road (c) where the platform path exists, else (a).** Why: (c) is how pharma, parcels and non-food actually travel today and is the cheaper realistic road for pharma and non-food, so the margin cannot be accused of a straw-man truck; (a) is still shown because the handbook defines the benchmark that way.
- Interval: low = cheapest of {a, c} with CST handling at the top of the CST 4_Handling range; high = (b) with 3 shippers and CST handling at the bottom. Quote ranges, not points.
- Non-food (the segment carrying ~40 % of the margin) is robust: road 115.4 (a) / 118.7 (b3) / 114.3 (c) vs CST 72.2, margin 38.5 / 42.2 / 50.1 CHF/EUP (low/base/high).
- City margin for the main haul: 49k / 65k / 88k CHF/day (low/base/high) on 3,481 EUP/day. Revenue-maximising main-haul price ~CHF 42/EUP (base; 37 low), ~36.7k CHF/day, served by bakery, non-food and pharmacy (873 EUP/day).
- Negative / weak: gastro 1.7-9.7 and supermarket chains 7.0-14.9 CHF/EUP stay base load; fresh low case 9.5. Variant (b) is sometimes slightly below (a) (bakery b2 96.8, chains b5 62.4): sweep-heuristic lumpiness (FINDINGS W14), not a real effect.
- Not modelled: off-hours surcharge on either chain (so a night departure is never dearer), platform rent, trunk partial loads beyond ceil(EUP/33) per wave.
