# Pitch page

> **Previous generation.** The current demo is `out/app.html`, built by `model/story_deck.py`: see the root README. Commands below are from this folder's old location: prefix `archive/v2_demo/`.

One long scrolling page for the pitch: story, maps and charts that change as you scroll.
Separate from the interactive demo in `demo/` (which is unchanged).

```bash
.venv/bin/python pitch/build.py                                   # numbers from the engine → pitch/data.js
cd pitch && ../.venv/bin/python -m http.server 8510 --bind 127.0.0.1   # open http://127.0.0.1:8510 (scroll) or /slides.html (slides)
.venv/bin/python -m pytest -q pitch/test_pitch.py
```

| File | What |
|---|---|
| `index.html`, `style.css`, `app.js` | The page: hero, scroll-driven map (4 steps), cost waterfall, distance curve, scroll-driven digital twin (1 or 2 people at the hub), stress test, CO₂, restocks, other goods, method |
| `slides.html`, `slides.css`, `slides.js` | Same story as slides (14): arrow keys, space, scroll or the dots; maps draw the rounds, charts grow, the digital twin plays by itself. `slides.html#8` opens slide 8 |
| `build.py` | Exports every number from the team engine (`demo/engine.py`, precomputed solves only) and the street geometry (`demo/cache/roads.json`) |
| `data.js` | Generated, do not edit |
| `vendor/plotly.min.js` | Plotly, copied from the venv: the page needs no CDN |

- Map tiles (CARTO) need internet; offline the routes are drawn on a plain background.
- "Other goods" numbers come from the team grid `out/demo_scenarios.csv` (solver 4 s) and are labelled as such.
- Contains numbers derived from the CST Data Pack: keep it local, do not publish.
