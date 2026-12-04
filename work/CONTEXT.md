# Shared brief for all agents (START Hack Zurich 2026, CST case)

Repo root: `/Users/marco/Desktop/ETH/First Year/Hackaton/STAR-Hack-Zurich-2026`
Case files: `CST_Data_Pack/` (handbook PDF, data pack XLSX EN/DE, pitch, mobitool emission factors DOCX)
Python with openpyxl, pandas, pypdf, python-docx, ortools, simpy, numpy, requests, matplotlib:
`/private/tmp/claude-501/s/715623156870/scratchpad/venv/bin/python`
(Do NOT pip install anything; use this interpreter. Formula cells in the XLSX read as None with data_only=True: compute them yourself.)

## The case in one paragraph
Cargo sous terrain (CST): goods are bundled at a consolidation hub on the periphery (~50 km from the city,
CST reference), carried by a cable-hauled freight funicular (1 container = 1 Euro-pallet (EUP) or 2 roll
containers, one every 2 s, 10 m/s, 1,800 containers/h/direction, 60,000/day system-wide) to a distribution
point in the city, then delivered on the last mile to B2B customers. The chain adds two handling steps
versus a direct truck from the consolidation hub to the customer. Task: design the last mile so the
whole chain is competitive PER PALLET with direct trucking, in cost AND lead time. There are no figures
for the main haul (funicular): derive the MAXIMUM ALLOWABLE main-haul cost per pallet
(= road cost per pallet − hub-chain cost per pallet excluding main haul).

## Rules the jury checks (handbook section 5)
1. Everything per Euro-pallet (1200 x 800 mm). 2. One CST container = 1 EUP or 2 roll containers.
3. Both chains start at the consolidation hub; pre-carriage excluded. 4. Main haul is a variable.
5. Every transfer counts; unloading the CST container is its own handling step.
6. Separate CST data from own assumptions; label every assumption with source/reasoning.
   Some CST data are full COSTS, some are MARKET PRICES incl. margin: use one basis consistently and say which.
7. Sensitivity analysis (pallets per stop, wage, daily volume, ...).
8. Today's vehicles and Swiss rules: HGV >3.5 t night ban 22:00–05:00, Sunday ban, driver hours,
   night work 23:00–06:00 gets 10% time supplement, city delivery windows.
Judging: economic validity 35%, practical feasibility 25%, prototype 15%, innovation 15%, pilot 10%.

## Common base scenario (all scenario/location agents use this so results are comparable)
- City: Zurich (city of Zurich, Kreise 1–12).
- Product groups / customers: gastronomy & food retail B2B —
  (a) a café/bakery chain, ~10 shops in central Zurich, ~2 EUP per shop delivered before 07:00 daily (ambient + some chilled);
  (b) a fruit & vegetable wholesaler joining, supplying restaurants and shops in the same areas (chilled, smaller drops, partly the same addresses);
  (c) optional growth flow: gastronomy supplies (ambient, beverages/dry goods) to restaurants.
  Agents may scale volumes (e.g. 20 → 100 → 300 EUP/day) to show the bundling effect, but must label the assumption.
- Consolidation hub: periphery ~50 km from Zurich (CST reference); justify any other distance.
- Road baseline: direct truck (18 t diesel as main reference, also 18 t electric / 3.5 t van) from consolidation hub to each customer.

## The three hub-design scenarios
- **S0 "No hub"**: no distribution hub building in the city. The funicular ends at a CST portal/transfer point
  and containers are cross-docked straight from the portal onto last-mile vehicles (no storage, no picking,
  minimal footprint, just a loading area). Also report the pure road baseline next to it.
- **S1 "One hub"**: one distribution hub (rented or new-build) serving the whole service area.
- **S2 "Two hubs"**: two distribution hubs splitting the service area (e.g. one at the city edge + one inner-city,
  or two edges), each fed by the funicular.

## Output conventions
- Work folder: `work/`. Phase 1 data: `work/01_data/`. Scenarios: `work/02_scenarios/S0|S1|S2/`.
  Locations: `work/03_locations/<scenario>_<location>/`. Validation: `work/04_validation/`.
- Write only inside your own folder. Write a `README.md` summary plus any scripts/JSON you used.
- CST data are confidential to the hack: never upload them or paste them into web services.
- Web use: allowed for public data (OpenStreetMap/Overpass, Nominatim, OSRM/OpenRouteService demo servers,
  opendata.swiss, Stadt Zürich open data, BFS, prices of e-cargo bikes/e-vans). Send only coordinates/place
  names/generic queries. Be polite to free APIs (few requests, small batches). If a service fails, fall back
  to straight-line distance × a stated detour factor (e.g. 1.3) and an average urban speed, and say so.
- Every number: mark it [CST] (from data pack), [CALC] (derived) or [ASSUMPTION: reason/source].
