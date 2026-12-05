# Hook: speaker script

Two slides (`out/hook.html`), about 70 seconds, then swipe to the demo (`out/app.html`).
Navigation: two-finger swipe, arrows, space or a clicker; `F` for full screen.

---

## Slide 1: "One or two deliveries a day."

> Think about the last time your pharmacy said: *"We don't have it. Come back tomorrow."*
>
> That's not because the supply chain is bad. It's very good.
> Galexis supplies **two-thirds of all Swiss pharmacies, every day**. **450,000 packs a day**, from two automated
> centres. **99% of medicines available within one day.**
>
> Ordered yesterday, delivered today. Up to **twice a day**.
>
> But that's the ceiling. Every extra delivery means another diesel truck driving **50 kilometres** into Zurich,
> for a handful of packs. And that trip never pays off.

**→ next slide**

## Slide 2: "Every pharmacy within 3 hours."

> Now add the CST funicular.
> Goods reach a hub inside the city, and small electric vans go out in **three waves a day**.
>
> Our model: **94 same-day restocks a day** for Zurich's **101 pharmacies**.
> **146 minutes** from order to door, on average. Every request within three hours. **None missed.**
>
> And it's not just pharmacies. Add garages waiting for spare parts, and it's **203 same-day deliveries a day**:
> a market a truck simply cannot serve.
> People want it: three out of four Germans say same-day delivery of pharmacy products matters to them.
>
> So the funicular doesn't just take trucks off the road. **It turns next-day into same-day.**
>
> Let me show you how we got there.

**→ swipe to the demo**

---

## Short version (about 45 seconds)

- Slide 1: drop the line on 450,000 packs.
- Slide 2: drop the survey sentence.

The thread still holds: one or two deliveries a day today, every pharmacy within 3 hours with CST, a new market.

## Notes for the Q&A

- **Galexis is not a partner**, it is the benchmark: say "Galexis already does…", never "with Galexis we…".
- **"Up to twice a day"** comes from a 2025 Galenica article and refers to customers in general. If pressed:
  "up to twice a day, according to Galenica".
- **75% is a German figure**: YouGov survey of 2,123 people, commissioned by a delivery company (Fleetlery).
  That is why the script says "Germans".
- **"Never pays off"** is the conclusion of our cost model, not a Galexis statement. If needed: "in our cost model,
  a 50 km truck trip for a few packs doesn't pay".
- **94, 146 min, 0 missed and 203** are the model's base case (Schlachthofareal hub, consolidation 50 km away,
  3-hour deadline): the same numbers shown in the demo.

## Sources

1. Galenica, *Galenica Logistics – we ensure basic medical care*: two-thirds of Swiss pharmacies and drugstores
   supplied daily, "ordered yesterday, delivered today", 450,000 packs a day.
   <https://jobs.galenica.com/en/working-at-galenica/working-environments/logistics.php>
2. Galenica, *Between conveyor belts and barcode scanners: a self-experiment in the logistics centre*, 28 May 2025:
   "Companies can have products delivered up to twice a day."
   <https://www.galenica.com/en/news/entries/20250521-4692779319-news.php>
3. Galenica, *700 medicines are missing: How supply works despite shortages*, 14 January 2026: 99% of available
   medicines within one day; two-thirds of Swiss pharmacies supplied through Galexis.
   <https://www.galenica.com/en/news/entries/20260113-6399860776-news.php>
4. Pharmazeutische Zeitung, *75 Prozent wollen Arzneimittellieferung am selben Tag*, 23 April 2026: YouGov survey
   for Fleetlery, Germany, n = 2,123, December 2025.
   <https://www.pharmazeutische-zeitung.de/75-prozent-wollen-arzneimittellieferung-am-selben-tag-164710/>
5. Supporting case, not on the slides: CHEManager, *Apotheken dreimal täglich beliefern*, 2 October 2018. The Swiss
   wholesaler Voigt delivers pharmacies up to three times a day, because patients cannot wait for their medicine.
   <https://chemanager-online.com/de/themen/apotheken-dreimal-taeglich-beliefern>
6. Model: VRP with time windows (OR-Tools) on 101 Zurich pharmacies from OpenStreetMap, costs from the CST Data
   Pack (`model/`, base case in `out/story.html`).
