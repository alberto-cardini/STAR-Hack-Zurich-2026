# CST × Zurich: a freight funicular for the last mile

START Hack Zurich 2026, CST case (Cargo sous terrain). Goods come into Zurich on the CST funicular, are unloaded at a
city hub and leave on electric rounds; the reference is today's direct diesel truck from a consolidation hub 50 km out.
The model answers two questions: **where the funicular delivers** and **what it is worth**: the most CST can charge
per day and still be cheaper than the truck.

Team: Alberto Cardini, Marco Zirilli (ETH Zurich), Gabriele Lulli, Davide Meta (PoliMi).

> ⚠️ `CST_Data_Pack/` and every page in `out/` contain confidential CST data: keep the repository private, do not
> publish the pages, delete the Data Pack after the event.

## The product

| Open | What it is |
|---|---|
| [`out/hook.html`](out/hook.html) | Two pitch slides: today's pharmacy supply (Galexis, sourced) and same-day with CST |
| [`out/app.html`](out/app.html) | **The demo.** One site, one tab per component: **Map** and **Margin** are the product; Digital twin, Handling, Times, Rules & CO₂, Shifts and Partners are KPIs |
| [`scripts/hook_script.md`](scripts/hook_script.md) | Speaker script for the two slides, with sources and Q&A notes |
| [`scripts/demo_script.md`](scripts/demo_script.md) | Speaker script for the demo (30% map, 60% margin, 10% the rest), with the numbers on screen |

The pages read local files, so serve the repository root and open them from there:

```bash
.venv/bin/python -m http.server 8520 --bind 127.0.0.1
# http://127.0.0.1:8520/out/hook.html   then   http://127.0.0.1:8520/out/app.html
```

Map tiles and Leaflet load from the internet. For the pitch, open the slides and the demo in two full-screen windows
and switch with a three-finger swipe.

Other pages in `out/`: `story.html` (the Italian model page), `whatif.html` / `whatif_en.html` (margin with sliders,
embedded in the app), `twin.html` / `twin_en.html` (digital twin, embedded in the app), `presentation.html` (the
scroll-driven English presentation).

## How the numbers are made

```
data/ (OpenStreetMap POI, road geometry)          CST_Data_Pack/ (costs, handbook rules)
                 \                                  /
                  model/  chain.py · vrp.py (OR-Tools VRPTW) · params.py
                    │
                    ├─ demo_data.py   → out/demo_data.json        restock grid 0–8 per day, products on/off
                    ├─ sensitivity.py → out/sensitivity.csv       one assumption at a time (2–3 points each)
                    ├─ hubs.py        → out/hubs.json             three hub sites
                    ├─ whatif_data.py → out/whatif.html           margin page (after the three above)
                    ├─ story_data.py  → out/story.html, out/twin.html
                    ├─ road_geometry.py → data/road_geometry.json street paths (then story_data.py --html)
                    └─ story_deck.py  → out/app.html, out/hook.html, out/presentation.html, out/*_en.html
```

`story_deck.py` recomputes nothing: it takes the data already in `out/story.html`, `out/whatif.html` and
`out/twin.html`, translates the texts and builds the English pages, so their values match the Italian ones exactly.
After a model change, rebuild in the order above; after a design or text change, `story_deck.py` alone is enough:

```bash
.venv/bin/python model/story_deck.py
```

The method, every assumption and its source: [`docs/overview.md`](docs/overview.md) and [`docs/fonti.md`](docs/fonti.md).

## Setup and tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

.venv/bin/python model/test_model.py           # model self-check
.venv/bin/python -m pytest -q tests            # first-generation cost model, routing, simulation
.venv/bin/python -m pytest -q demo/test_demo.py pitch/test_pitch.py
```

## Repository map

| Folder | What | Status |
|---|---|---|
| `model/` | The model and the page generators (templates `*_template.html`) | **current** |
| `out/` | Generated pages and data (git-ignored, pages added with `git add -f`) | **current** |
| `scripts/` | Speaker scripts for the pitch | **current** |
| `data/` | OpenStreetMap POI, road geometry cache, assumption register `ipotesi.csv`, destinations builder | shared |
| `design/` | Design kit (theme, map, slides); `tourmap.css` is embedded in the pages | shared |
| `docs/` | Analysis, decisions, method, sources: start from [`docs/README.md`](docs/README.md) | shared |
| `CST_Data_Pack/` | The case material from CST (confidential) | input |
| `app/`, `src/cst/`, `tests/` | First generation: Streamlit app on the assumption register (`streamlit run app/streamlit_app.py`) | previous |
| `demo/` | Second generation: Streamlit jury demo on the model engine (`./demo/start.sh`, port 8503) | previous |
| `pitch/` | Second-generation pitch page and slides built from `demo/` (port 8510) | previous |

[`HANDOVER.md`](HANDOVER.md) is the team's running log of what was done and what is open.

## Rules

- Every new number goes into the model with its source (`docs/fonti.md`, or `data/ipotesi.csv` for the first generation).
- Work on your own branch and merge with a pull request.
- Never commit API keys: `demo/.ors_key` is git-ignored.
