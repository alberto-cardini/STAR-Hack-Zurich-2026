# CST × Pharma wholesale: idea and first numbers (for mentor feedback)

*START Hack Zurich 2026, CST case. Draft for discussion: all figures are first estimates; assumptions are listed below.*

## The idea in one paragraph
CST is infrastructure, not a last-mile carrier. Our question is: **would a pharma wholesaler earn more by using the freight funicular instead of today's road setup?** Pharmacies are a good fit: small, high-value, time-critical drops, several deliveries a day, and a large daily return flow (empty totes, cool boxes, returns, expired medicines). Our thesis: the funicular's main value for pharma is not cutting today's cost. It is making **more delivery waves per day affordable**, because containers arrive continuously (one every 2 s), with no extra truck per wave and no night or Sunday restrictions.

## How the market works today (public sources)
- Galexis (Galenica) holds ~50 % of pharma wholesale for pharmacies; avosano (Amedis-UE + Voigt) holds ~35 %.
- Galexis picks orders in **Niederbipp**, trucks them to **platforms (Sirnach, Regensdorf)**, and runs the final van tours from there. It serves 8,000+ customers "up to twice a day" and ships up to 35,000 totes a day (galexis.com, 2024).
- Amedis-UE (Unterentfelden) delivers to pharmacies "several times a day".
- Niederbipp is next to Härkingen, which we believe is on CST's first planned axis to Zurich (**to confirm**).

## Comparison we modeled
| | Today (road) | With CST |
|---|---|---|
| Main haul | truck Niederbipp → Regensdorf platform, one per wave | funicular, continuous |
| City hub | Regensdorf, ~12 km from the districts | CST hub inside the city, ~4 km |
| Last mile | vans, every pharmacy served within a 2 h window per wave | same vans and same stops |
| Handling | platform unloads and re-sorts | CST hub unloads and re-sorts (treated as equal) |

## First numbers (Zurich city, ~120 pharmacies, CHF per year, before the funicular fee)
**1. Cost saving at equal frequency**

| Deliveries per pharmacy per day | 2 (today) | 3 | 4 | 6 |
|---|---|---|---|---|
| Today's road setup | 1.51 M | 2.26 M | 3.02 M | 4.52 M |
| With CST | 1.03 M | 1.55 M | 2.07 M | 3.10 M |
| **Saving** | **0.48 M** | 0.71 M | 0.95 M | 1.43 M |

About half of the saving comes from removing the trucks, and half from vans starting closer to the districts.

**2. Value of a higher frequency (2 → 4 deliveries per day)**
Pharmacies gain from less stock, fewer lost sales when an item is missing, and fewer paid urgent courier runs. These values are not public, so we assume CHF 5k / 12k / 25k per pharmacy per year (low / mid / high).

| Value per pharmacy | Doubling frequency on road | Doubling frequency with CST |
|---|---|---|
| low (5k) | −0.91 M | −0.43 M |
| **mid (12k)** | **−0.07 M (not worth it)** | **+0.41 M (worth it)** |
| high (25k) | +1.49 M | +1.97 M |

**Headline (mid case):** a wholesaler moving from today's road setup with 2 deliveries to CST with 4 deliveries is **~CHF 0.9 M per year better off** before the funicular fee. On these numbers CST could charge **up to ~CHF 49 per EUP-equivalent** (about 18,000 EUP-eq per year, both directions) and the wholesaler would still come out ahead.

## Main assumptions (all adjustable in `src/cst/pharma_delta.py`)
- 120 pharmacies; 0.25 EUP-equivalent per pharmacy per day; 80 % of the volume returns (totes, returns).
- 11 min per stop; each wave completed within 2 h; 3.5 t vans; Regensdorf 12 km from the districts and the CST hub 4 km.
- Vehicle costs: CST data pack (ASTAG rates including the driver).
- The Regensdorf truck is fully attributed to Zurich city, which **overstates** that part of the saving.
- Not included: cold-chain or GDP costs for CST containers; revenue from new services such as "medicine within 2 h".

## Questions for the mentors
1. Does CST's first axis start in the Härkingen/Niederbipp area? Where would the Zurich hub(s) be?
2. Has CST talked to Galexis or avosano? Is a pharma wholesaler a realistic pilot partner?
3. Can CST containers and hubs meet GDP rules (temperature, traceability, segregating waste from medicines)?
4. Is our "frequency" framing convincing, or should the pitch lead with cost savings?
5. How should we value higher frequency? Do you know pharmacy stock levels, out-of-stock rates, or urgent-delivery costs?
6. Should return flows (totes, returns, expired medicines) travel back on the funicular, which is otherwise empty outbound?

**Sources:**
- Galexis, "Hinter den Kulissen" parts 1 and 3: galexis.com/de/news/2024/virtueller-betriebsrundgang.php and virtueller-betriebsrundgang-3.php
- NZZ on Galenica/avosano market shares (2023–2024)
- Amedis-UE company profile
