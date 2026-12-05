# Jury demo (Agent 3)

> **Previous generation.** The current demo is `out/app.html`, built by `model/story_deck.py`: see the root README. Commands below are from this folder's old location: prefix `archive/v2_demo/`.

Interactive cost model: pharmacy deliveries in Zurich via the freight funicular + city hub, against a direct truck.
CHF per pallet (EUP), COST basis, every number from the team engine in `model/` (`chain.compare()`).

## Start (one command, works offline)

```bash
./demo/start.sh
```

Opens http://localhost:8503. Streamlit and Plotly serve everything locally; the map has no tiles.

## How it works

- **Every input of the team engine is a control** (sidebar, grouped): demand, window, restocks, fresh food,
  distance, speeds, night ban, fleets, hub site (all 100 OSM plots), rent, handling, wage, crew, cold chain, price.
- The engine re-solves a VRP (OR-Tools) for every chain. `demo/engine.py` wraps `vrp.solve` with a disk cache
  (`demo/cache/solves.json`) keyed on the solver's exact inputs plus a hash of `model/*.py`:
  - cost-only inputs (price, wage, rent, handling, crew, cool boxes…) never re-solve: the update is instant;
  - inputs that change the routes hit the cache if that plan was seen before; otherwise the page **never blocks**:
    the plans are solved in a background process (2 s limit each), the page keeps the previous routes with the new
    cost inputs, a floating note says what is being routed, and the page refreshes by itself when they arrive;
  - the "max price vs distance" curve fills its missing distances in the background the same way
    (the user's latest change always goes first);
  - `precompute.py` solves the ~90 most likely combinations (incl. every 5 km from 10 to 120) at the full 10 s limit.
- All numbers come from `chain.compare()` and `chain.food_on_shared_fleet()`. Nothing in `model/` is edited.

## Files

| File | What |
|---|---|
| `app.py` | Streamlit page, tabs: Overview, Costs, Map (real streets), Day plan, Digital twin, Restocks, Fresh food, Sources |
| `twin.py` | Digital twin: SimPy replay of one pharmacy morning at the hub (funicular, unloading, loading, tours) with outage, demand peak, staff and traffic scenarios |
| `roads.py` | Street geometry from OpenRouteService (key in `demo/.ors_key`, git-ignored), cached in `cache/roads.json` |
| `engine.py` | Bridge to `model/`: cache, parameters, cost breakdown |
| `precompute.py` | Solves the likely combinations at full time limit (about 10 min on 4 cores). Rerun after any change in `model/` |
| `build_excel.py` | Spreadsheet fallback `CST_demo_cost_model.xlsx`: default case, routes as values, costs as live formulas |
| `test_demo.py` | Demo = engine (default and after slider changes), breakdown sums, Excel formulas = engine, speed |

```bash
.venv/bin/python demo/precompute.py      # after model/ changes
.venv/bin/python demo/build_excel.py     # rebuild the Excel fallback
.venv/bin/python -m pytest -q demo/test_demo.py
```

## Limits

- 0.25 EUP per pharmacy cannot be shown: the engine rounds stops to whole roll containers (0.5 EUP).
- Background solves use a 2 s limit, the precomputed ones 10 s: such a plan can be a few CHF/EUP worse.
- Solver noise is about ±4 CHF/EUP: read the headline as a range.
- Distances are straight line × 1.3; the truck benchmark is a direct truck from the consolidation hub
  (Agent 1 is adding today's real network, e.g. via the Regensdorf platform).
- Default case = the team model's case (`model/demo_data.py` → `out/demo_scenarios.csv`, 50 km, 0 restocks):
  hub Schlachthofareal, fresh food exempt from the night ban (VRV 91a), CO₂ from mobitool v3.1.
  `test_default_case_matches_team_model_export` checks pharmacy and food cost per pallet against that export
  (±6 CHF/EUP: the team solves at 4 s, the demo at 10 s).
- The team grid also has Posta, construction, auto parts and gastronomy; this demo shows pharmacies (+ restocks,
  + fresh food) only.
