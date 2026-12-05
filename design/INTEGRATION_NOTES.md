# READ FIRST: this folder is a visualization only

Note for whoever integrates `design/` into the team demo, people or AI coding agents (Claude, Copilot, …).

**Nothing in `design/` is a result.** Every map and chart here runs on `sample-data.js`: random points around
Zurich, made-up tours, round numbers. The look is final. The data is not. Do not quote, screenshot or present any
number or route from the examples.

## What you have to do to get a correct map

1. **Use the team model's mini-hubs.** The example puts two hubs ("Mini-hub A/B") at made-up coordinates. Replace
   them with the real mini-hubs from the city network model (Marco's `--merged` model / `merge-modelli` branch) or the
   hub chosen in `model/`. Then set each tour's `hub` to the index of the mini-hub it leaves from. A tour must start
   and end at its own hub.
2. **Use the model's tours, stop order and times.** One `tours[]` entry per route: stops in driving order with real
   names and arrival times, plus `start`/`end`, `km` and `eup` from the same run. Do not keep any sample tour.
3. **Stops nobody serves** go in `idle` (grey), so the map shows every pharmacy/customer.
4. **Streets, not straight lines.** In the example the lines are straight on purpose, because the stops are fake. For
   real tours, `path` must be the street geometry from OpenRouteService:
   - `demo/cache/roads.json` already holds the geometry of the tours the jury demo solved (no key needed to read it).
     It is keyed by profile + exact stop sequence (`demo/roads.py`, `roads.cached`), so different tours miss it.
   - For new tours you need an ORS key in `demo/.ors_key` or `ORS_API_KEY`. The key is personal and git-ignored:
     never commit it, never put it in a page. Or ask Davide to fetch the geometry and commit it to the cache.
   - With no geometry, pass the stops as `path`. The map works, but the lines cut across blocks.
5. **Check before showing it.** Hover a few stops: the name, the stop number and the arrival must match the model's
   output. The hub labels must be the real sites. The list header must show the real number of hubs, tours and km.

## Data shape

See the header of `tourmap.js` (tour map) and `cstviz.js` (pitch maps and charts), and `README.md`.
