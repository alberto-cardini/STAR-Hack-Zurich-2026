# Demo: speaker script

Right after the hook (`scripts/hook_script.md`): swipe to `out/app.html`, which opens on **Map**.
The product is **Map + Margin**. Everything else is a KPI the jury can open on their own: list it, don't show it.

| Part | Share | In a 3-minute demo |
|---|---|---|
| Problem and Map | 30% | ~55 s |
| Margin | 60% | ~1 min 50 s |
| The other tabs, listed | 10% | ~15 s |

**Before going on stage:** app open on **Map**, product **Pharmacies**, hub **Schlachthofareal**, **CST chain**
selected. Open the **Margin** tab once beforehand so its frame is loaded, then go back to Map. Do not move any slider
before the demo: start from the base case (**Reset to base** if needed).

---

## 1 · Problem and Map (30%, ~55 s)

> This is the product. It answers two questions for CST: **where does the funicular deliver, and what is it worth?**
>
> Let's start with *where*. This is Zurich on a normal morning: **1,042 stops a day** across seven kinds of goods.
> Every line is a real delivery round, solved by a vehicle-routing model with time windows and driven on the real streets.

*Click: product **Pharmacies** is already on.*

> Our 101 pharmacies. From the city hub, the CST chain serves them with **8 electric rounds, 122 km in total**.

*Click: **Direct truck** in the list on the right.*

> Today's alternative: the same 101 pharmacies, the same 8 rounds, but **942 km**, because every truck starts
> 50 km outside the city and has to come in first. That gap is the business case.

*Hover a stop, then click one round in the list.*

> Each stop tells you who it is and when the goods arrive. Each round can be followed on its own.

*Click: **CST chain**, then hub site **Dietikon · periphery**.*

> And the hub is a choice. Move it to the periphery and the rounds stretch out across the city.
> How much that costs is the second question. *→ Margin*

---

## 2 · Margin (60%, ~1 min 50 s)

*Click: **Margin** in the sidebar.*

### 2a · The headline (~25 s)

> This is the number CST needs: **CHF 24,968 a day, CHF 7.27 million a year**.
> It is the **most the funicular can charge** and still be cheaper than the direct truck, at full costs.
> And on top of it: CO₂ goes from **16 tonnes a day to half a tonne**.

### 2b · Where the money is (~25 s)

*Point at "Margin per day by product".*

> Not every product pays the same. **Post and food service bring about CHF 7,000 a day each.**
> Pharmacies bring CHF 2,300, plus **CHF 1,200 from same-day restocks**: the market from the hook is already in the number.

*Point at "Hub site".*

> And the hub matters: Schlachthofareal **CHF 25,000**, Swissmill in the centre **CHF 24,000**,
> the periphery in Dietikon **CHF 4,000**. Put the hub in the wrong place and the business is gone.

### 2c · Three moves live (~50 s)

> Every assumption is a slider. Here are the three that decide everything.

*Slider **Real cost of the direct truck** → **−20%**.*

> If carriers are 20% cheaper than the market rates we used, because they fill trucks better, the margin drops to
> **CHF 3,500 a day, −86%**. This is the assumption to validate first with CST.

*Reset to base. Slider **Distance of the origin station** → **70 km**, then **30 km**.*

> Distance: at 70 km the margin is **CHF 43,700, +75%**; at 30 km only **CHF 5,300**.
> The margin is the motorway the truck no longer drives.

*Reset to base. Slider **Handling at the origin station** → **3 min**.*

> And the open question: someone has to load the container at the origin station. If that takes 3 minutes per pallet,
> the margin drops to **CHF 16,200, −41%**. The chart on the right shows exactly which assumption moved it.

*Reset to base.*

### 2d · Close (~10 s)

> So in a few seconds the product tells CST **what it can charge, for which goods, from which hub**, and which assumption
> to check before signing anything.

---

## 3 · The other tabs (10%, ~15 s)

*Point at the sidebar, don't open them.*

> Behind these two, the KPIs you can explore yourselves:
> the **Digital twin** replays the morning minute by minute, with a demand peak, a breakdown and a CST outage;
> **Handling**, the cost of each pallet in the hub; **Times**, minutes per pallet against the truck;
> **Rules & CO₂**, the legal constraints and emissions; **Shifts**, vehicles, drivers and hub staff;
> and **Partners**, who carries these goods today.
>
> Thank you.

---

## Numbers on screen (base case)

| Where | Value |
|---|---|
| Map · stops per day | 1,042 (7 products) |
| Map · pharmacies, CST chain | 8 rounds, 122 km, 101 pharmacies |
| Map · pharmacies, direct truck | 8 rounds, 942 km |
| Margin · per day / per year | CHF 24,968 / CHF 7.27 M (250–300 days per product) |
| Margin · CO₂ per day | 16.1 t → 0.50 t (−97%) |
| Margin · by product (CHF/day) | Post +7,023 · Food service +7,010 · Fresh food +2,987 · Auto parts +2,641 · Pharmacies +2,282 · Construction +1,818 · Extra restock +1,207 |
| Margin · hub site | Schlachthofareal 24,968 · Swissmill 23,982 · Dietikon 4,146 |
| Real cost of the direct truck −20% / +20% | CHF 3,487 (−86%) / CHF 46,356 (+86%) |
| Distance of the origin station 30 / 70 km | CHF 5,333 (−79%) / CHF 43,652 (+75%) |
| Handling at the origin station 3 min | CHF 16,192 (−41%) |
| Other moves, if asked | Daily volume +50%: +22% · Pallets per stop ×1.5: +11% · 8 extra restocks a day: +12% · Hub wage at the top of the range: −9% |

## Notes for the Q&A

- **What "margin" means:** the maximum CST can charge per day and still be cheaper than the direct truck, with full
  costs on both sides. It is a price ceiling, not CST's profit.
- **How the sliders work:** each assumption has 2–3 points computed with the full model (one assumption at a time,
  Schlachthofareal hub); between points the effect is a straight line and effects are added up. Moving two strong
  sliders together exaggerates the result: say so if someone combines them.
- **Direct-truck km** include the 50 km motorway in and out; CST km are only the electric last mile in the city.
- **Handling at the origin station:** the base case does not count it; the team's own analysis says CST's handbook
  rule 5 requires it. Expect the question "who loads the container at the origin, and who pays?".
- **Data:** CST Data Pack figures are confidential; the app runs locally, do not share the link.
