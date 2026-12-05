# Design kit: the pitch look, without data

The style of `pitch/` (colours, type, map, charts, slide transitions) as files that take your own numbers.
Nothing in here comes from the model or the Data Pack: `sample-data.js` is random points and round numbers.

```bash
.venv/bin/python -m http.server 8520 --bind 127.0.0.1    # from the repo root
# http://127.0.0.1:8520/design/example.html          page components
# http://127.0.0.1:8520/design/slides-example.html   slide deck (arrow keys)
```

| File | What |
|---|---|
| `theme.css` | Tokens (`--cst-*`), a theme for pages built on the `.viz-root` variables, and `.cst-*` components |
| `cstviz.js` | `CSTViz.map` (CARTO light/dark map, layers, rounds drawn as if driven, moving vehicles) and charts that grow: `waterfall`, `hbar`, `bars`, `curve`; `countUp`, `tween`. Needs Plotly |
| `deck.css`, `deck.js` | Slide engine, only for `<body class="cst-deck">` (it stops page scrolling) |
| `example.html`, `slides-example.html` | Every component, with sample data |
| `sample-data.js` | Made-up data in the shapes `cstviz.js` expects |

## On `out/demo.html`

1. After its `<style>` block add `<link rel="stylesheet" href="../design/theme.css">`.
   This restyles `.tile`, `.card`, `.controls` and the headings, and keeps series 1 = CST blue, series 2 = truck orange.
   The pitch look is light only, so the theme also overrides the page's dark-mode block.
2. For a map, load Plotly (`../pitch/vendor/plotly.min.js`, or a CDN) and `../design/cstviz.js`, then:

```js
CSTViz.map("mapDiv", {
  stops: [[lat, lon], ...],                          // pharmacies / customers
  hub: {lat, lon, label: "City hub"},
  entry: {lat, lon, label: "A1 exit"},               // optional
  truck: [{lat: [...], lon: [...]}, ...],            // diesel rounds, in driving order
  cst: [{lat: [...], lon: [...]}, ...],              // e-truck rounds from the hub
  tunnel: {lat: [...], lon: [...]},                  // optional
}, {dark: false, zoom: 11.7, legendEl: "legendDiv"})
  .then((m) => m.show(["stops", "hub", "cst"], {draw: "cst"}));
```

The `routes` in `model/` already carry the stop order. For street geometry use `demo/cache/roads.json`, as `pitch/build.py` does.

## Rules the look depends on

- One colour per chain on every chart: truck `#f47230`, CST `#257de0`, hub/funicular `#f6c445`. Green `#0a7d32` and red `#c62828` only for good/bad.
- Serif for words and big numbers, mono for labels, captions and axes.
- Map tiles (CARTO) need internet. Offline the routes are drawn on a plain background.
