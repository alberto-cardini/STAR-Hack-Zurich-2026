"""Presentation version of out/story.html, in English, that animates as you scroll.
Writes out/presentation.html and out/whatif_en.html (the what-if embedded in section 2).

Recomputes nothing. It takes the data blocks already in out/story.html and out/whatif.html, and the code of
model/story_template.html and model/whatif_template.html, and changes only:
  - the texts (Italian -> English);
  - the layout (full-height chapters, top bar with progress);
  - the animations (reveal on scroll, bars that grow, numbers that count up, map tours drawn one after the other).
The formulas are those of the template, so the values are the same as in story.html.
Each text replacement must be found exactly once: if the template changes, the script stops and says where.

Usage: python model/story_deck.py   (after story_data.py / whatif_data.py)"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL, OUT = ROOT / "model", ROOT / "out"


def data_of(page):
    """The JSON after `const D = ` in a generated page, as it is (same bytes)."""
    s = (OUT / page).read_text(encoding="utf-8")
    i = s.index("const D = ") + len("const D = ")
    _, end = json.JSONDecoder().raw_decode(s[i:])
    return s[i:i + end]


def apply(text, pairs, name):
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{name}: text found {n} times instead of once:\n{old[:160]}")
        text = text.replace(old, new)
    return text


# ============================================================================ what-if (iframe of section 2)
WHATIF_EN = r"""
// English labels: only the texts shown change, the numbers in D stay as they are
{
  const T = { "Catena del freddo": "Cold chain", "Domanda": "Demand", "Hub e manipolazioni": "Hub and handling",
    "Mercato e rete": "Market and network", "Restock": "Restock",
    "Costo reale del camion diretto": "Real cost of the direct truck", "Distanza stazione di partenza": "Distance of the origin station",
    "Costo flotta elettrica dell'hub": "Cost of the hub's electric fleet", "Velocità in città": "Speed in the city",
    "Velocità del camion in autostrada": "Truck speed on the motorway", "Tortuosità delle strade": "Street detour factor",
    "Preparazione veicolo per giro": "Vehicle preparation per round", "Pallet per fermata": "Pallets per stop",
    "Volume giornaliero": "Daily volume", "Mittenti negli stessi giri": "Shippers sharing the same rounds",
    "Manipolazione alla stazione di partenza": "Handling at the origin station", "Minuti per movimento in hub": "Minutes per move in the hub",
    "Minuti per scaricare un container": "Minutes to unload a container", "Costi di manipolazione non di personale": "Non-staff handling costs",
    "Salario orario hub": "Hourly wage in the hub", "Personale minimo in hub": "Minimum hub crew", "Affitto e spazio hub": "Hub rent and space",
    "Parcheggi e ricarica per veicolo": "Parking and charging per vehicle", "Supplemento veicolo refrigerato": "Refrigerated vehicle premium",
    "Costo box isotermici": "Cost of insulated boxes", "Domanda e ricavo dei restock": "Restock demand and revenue",
    "Sosta in hub prima del giro": "Dwell in the hub before the round", "Tempo massimo di consegna": "Maximum delivery time",
    "Apertura hub dopo l'ultima richiesta": "Hub open after the last request",
    "CHF a movimento": "CHF per move", "persone": "people", "m² a pallet": "m² per pallet", "m² a veicolo": "m² per vehicle",
    "CHF/anno ricarica": "CHF/yr charging", "% richieste": "% requested", "CHF a consegna": "CHF per delivery",
    "Schlachthofareal (city edge, scelto)": "Schlachthofareal (city edge, chosen)", "Swissmill (centro)": "Swissmill (city centre)",
    "Periferia ovest (Dietikon)": "West periphery (Dietikon)" };
  const tr = x => T[x] ?? x;
  D.sliders.forEach(s => { s.label = tr(s.label); s.group = tr(s.group);
    if (s.disp.unit) s.disp.unit = tr(s.disp.unit); (s.disp.parts || []).forEach(p => p.unit = tr(p.unit)); });
  D.hubs.forEach(h => h.label = tr(h.label));
}
"""

WHATIF_PAIRS = [
    ('<html lang="it">', '<html lang="en">'),
    ("<title>CST Zurigo – what-if sulle assunzioni</title>", "<title>CST Zurich – what if the assumptions change</title>"),
    ('content: "scorri per le altre assunzioni ↓"', 'content: "scroll for more assumptions ↓"'),
    ('<span class="brand">CST Zurigo</span>', '<span class="brand">CST Zurich</span>'),
    ("<h1>Cosa succede se cambiano le assunzioni</h1>", "<h1>What happens if the assumptions change</h1>"),
    ("<dd>costi pieni · margine = massimo che la funicolare può costare</dd>",
     "<dd>full costs · margin = the most the funicular can cost</dd>"),
    ("<dt>Stima</dt><dd>effetti delle singole assunzioni interpolati dalle sensitività e sommati, senza interazioni</dd>",
     "<dt>Estimate</dt><dd>effects of single assumptions interpolated from the sensitivities and added up, no interactions</dd>"),
    ("<h2>Assunzioni</h2><button id=\"reset\">Ripristina base</button>", "<h2>Assumptions</h2><button id=\"reset\">Reset to base</button>"),
    ("<summary>Prodotti</summary>", "<summary>Products</summary>"),
    ('<div class="k">Margine massimo al giorno</div>', '<div class="k">Maximum margin per day</div>'),
    ('<div class="k">Margine massimo all\'anno</div>', '<div class="k">Maximum margin per year</div>'),
    ('<div class="k">CO₂ al giorno, camion → CST</div>', '<div class="k">CO₂ per day, truck → CST</div>'),
    ('<div class="k">CO₂ evitata all\'anno</div>', '<div class="k">CO₂ avoided per year</div>'),
    ("<h2>Sito dell'hub</h2><p style=\"margin:0\">Base calcolata col modello completo per ogni sito</p>",
     "<h2>Hub site</h2><p style=\"margin:0\">Base computed with the full model for each site</p>"),
    ("<h2>Margine al giorno per prodotto</h2>\n          <p>CHF al giorno, stima con l'hub e le assunzioni scelte</p>",
     "<h2>Margin per day by product</h2>\n          <p>CHF per day, estimate with the chosen hub and assumptions</p>"),
    ("<h2>Cosa sposta il margine</h2>\n          <p>Contributo di ogni assunzione rispetto alla base, CHF al giorno</p>",
     "<h2>What moves the margin</h2>\n          <p>Contribution of each assumption against the base, CHF per day</p>"),
    ("Ogni assunzione ha 2–3 punti calcolati con il modello completo (OR-Tools VRPTW, una assunzione alla volta, sull'hub Schlachthofareal). Fra un punto e l'altro l'effetto segue una retta e gli effetti si sommano; per gli altri due hub la base è calcolata col modello completo e le variazioni sono quelle dello Schlachthofareal. Muovendo insieme due assunzioni forti la somma esagera. Margine = massimo che la funicolare può costare restando competitiva con il camion diretto, base a costi pieni. CO₂: ciclo di vita (mobitool), funicolare esclusa. Dati CST riservati: non pubblicare.",
     "Each assumption has 2–3 points computed with the full model (OR-Tools VRPTW, one assumption at a time, on the Schlachthofareal hub). Between two points the effect follows a straight line, and effects add up; for the other two hubs the base comes from the full model and the changes are those of Schlachthofareal. Moving two strong assumptions together, the sum overstates. Margin = the most the funicular can cost and still compete with the direct truck, base at full costs. CO₂: life cycle (mobitool), funicular excluded. Confidential CST data: do not publish."),
    ('const NAME = { pharmacy: "Farmacie", restock: "Restock extra", food: "Alimenti", parcels: "Posta",\n  construction: "Edilizia", auto_parts: "Ricambi auto", gastro: "Gastronomia" };',
     'const NAME = { pharmacy: "Pharmacies", restock: "Extra restock", food: "Fresh food", parcels: "Post",\n  construction: "Construction", auto_parts: "Auto parts", gastro: "Food service" };'),
    ('const RS = { id: "rs", group: "Restock", label: "Restock extra al giorno", base: D.restock_base,\n  disp: { t: "abs", unit: "al giorno", dec: 1 }',
     'const RS = { id: "rs", group: "Restock", label: "Extra restocks per day", base: D.restock_base,\n  disp: { t: "abs", unit: "per day", dec: 1 }'),
    ("Farmacie e restock sempre attivi.", "Pharmacies and restocks are always on."),
    ("· 250-300 giorni per prodotto`", "· 250-300 days per product`"),
    ("</span> rispetto al camion diretto`", "</span> vs the direct truck`"),
    ("<br>stima ${chf(est[k][0])}/g · base ${chf(base[k][0])}/g<br>${fmt(est[k][1])} pallet al giorno",
     "<br>estimate ${chf(est[k][0])}/day · base ${chf(base[k][0])}/day<br>${fmt(est[k][1])} pallets per day"),
    ("Nessuna assunzione cambiata: siamo nel caso base. Muovi uno slider.", "No assumption changed: this is the base case. Move a slider."),
    ("<br>${sgn(c.d)} CHF al giorno`", "<br>${sgn(c.d)} CHF per day`"),
    ('$("sub").textContent = `hub a ${D.km} km dalla città`;', '$("sub").textContent = `hub ${D.km} km from the city`;'),
    ("const D = /*DATA*/null;\n", "const D = /*DATA*/null;\n" + WHATIF_EN),
]


# ============================================================================ presentation (story)
BODY = r"""<body>
<header class="dtop"><div class="in">
  <a class="dbrand" href="#start">CST <span>×</span> Zurich</a>
  <nav><a href="#map">Map</a><a href="#margin">Margin</a><a href="#handling">Handling</a><a href="#times">Times</a>
    <a href="#rules-s">Rules</a><a href="#shifts">Shifts</a><a href="#partners-s">Partners</a></nav></div>
  <div class="dprog"><div id="dbar"></div></div></header>

<section class="col hero" id="start">
  <div class="q rv">START Hack Zurich 2026 · CST case</div>
  <h1 class="rv" style="--d:.08s">A funicular for freight: when does it pay off in Zurich?</h1>
  <dl class="meta rv" style="--d:.16s"><dt>Model</dt><dd>OpenStreetMap + OR-Tools VRPTW, 7 products</dd>
    <dt>Base</dt><dd>full costs, consolidation hub 50 km away, morning round</dd>
    <dt>Hub</dt><dd id="m-hub"></dd></dl>
  <div class="scrollhint rv" style="--d:.3s">Scroll ↓</div>
</section>

<section class="col chapter" id="idea">
  <p class="big rv">Cargo Sous Terrain carries goods from a consolidation hub outside town to a hub in the city. From there,
  electric vehicles do the last mile. We compare it with the diesel truck that drives the whole way on its own.</p>
  <p class="rv" style="--d:.1s">The CST chain has one extra step, the transhipment in the hub, but it skips the motorway and uses smaller
  vehicles in town. For each product the model computes how much of the saving is left after transhipment: that is the
  <b>most the funicular can cost per pallet</b> and still be competitive.</p>
</section>
<div class="wide"><figure class="box rv">
  <div class="chain stag">
    <div class="node"><b>Consolidation hub</b>shippers deliver here<br><span class="mono">50 km out of town</span></div>
    <div class="arrow">→</div>
    <div class="node"><b>CST funicular</b>2 roll containers per container<br><span class="mono" id="d-funi"></span></div>
    <div class="arrow">→</div>
    <div class="node"><b>City hub</b>unloading + 1 move per pallet<br><span class="mono" id="d-hub"></span></div>
    <div class="arrow">→</div>
    <div class="node"><b>Last mile</b>e-truck, e-van, e-cargo bike<br><span class="mono">optimised rounds with time windows</span></div>
    <div class="arrow">→</div>
    <div class="node"><b>Recipients</b><span id="d-stops"></span><br><span class="mono">pharmacies, supermarkets, Post…</span></div>
  </div>
  <div class="road"><b>Reference:</b> direct diesel truck from the consolidation hub, motorway at 70 km/h, then city at 20 km/h.</div>
</figure></div>

<!-- 1 MAP -->
<section class="col chapter" id="map"><div class="num rv">01</div><div class="q rv">Map</div>
  <h2 class="rv" style="--d:.08s">Where the hub and the recipients are</h2>
  <p class="rv" style="--d:.16s">The morning rounds computed by the model, product by product. Each colour is one vehicle; hover a stop to
  see its name and arrival time, click a round in the list to highlight it. The switch at the top of the list goes
  from the CST chain, which starts at the hub, to the direct truck, which comes in from the A1 exit. In grey, the
  recipients that get no goods today.</p></section>
<div class="wide"><figure class="box rv" id="mapfig">
  <div class="ctrls" id="tm-prod"><span class="lab">Product</span></div>
  <div class="cst-tourmap"><div class="tm-map" id="tm-map"></div><div class="tm-list" id="tm-list"></div></div>
  <figcaption>Street routes computed with OSRM (car profile) on the model's rounds. Esri base map (needs internet).</figcaption>
</figure></div>

<!-- 2 MARGIN -->
<section class="col chapter" id="margin"><div class="num rv">02</div><div class="q rv">Margin</div>
  <h2 class="rv" style="--d:.08s">How much the funicular can cost, if the assumptions change</h2>
  <p class="rv" style="--d:.16s">The margin is the saving against the direct truck after last mile, transhipment, hub space and staff:
  the ceiling on what CST can charge for the funicular leg. Each slider is an assumption of the model and the bars
  update at once. The effects of several sliders add up, so it is an estimate.</p></section>
<div class="wide"><div class="box rv"><iframe class="whatif" id="wf" src="whatif_en.html?embed" title="Margin with adjustable assumptions"></iframe></div></div>

<!-- 3 HANDLING -->
<section class="col chapter" id="handling"><div class="num rv">03</div><div class="q rv">Handling costs</div>
  <h2 class="rv" style="--d:.08s">What it costs to move goods from the container to the van</h2>
  <p class="rv" style="--d:.16s">Each pallet in the hub goes through two operations, done by people with an electric pallet truck:
  <b>unloading the funicular container</b> and <b>one move</b> to the bay of its round. We pay the wage, 25% more for
  the hours before 06:00, and the other per-move items of the CST Data Pack: equipment, energy, materials, IT,
  administration, safety and contingency. Chilled goods cost 20% more on their share. Loading the container at the
  origin station is not counted in the base case: the last slider switches it on.</p>
  <p class="rv" style="--d:.22s">Pick a scenario or move the sliders. The calculation is the model's own formula.</p></section>
<div class="wide"><figure class="box rv grow">
  <div class="ctrls" id="ha-scen"><span class="lab">Scenario</span></div>
  <div id="ha-sliders"></div>
  <div style="margin-top:18px" id="ha-bars"></div>
  <div class="legend" id="ha-leg"></div>
  <div class="tiles" style="margin:22px 0 0" id="ha-tiles"></div>
  <figcaption>CHF per pallet (EUP). Optimistic and pessimistic are the extremes tried in the sensitivities: minutes per
  move 2–6, unloading 1–4 min, lohncheck wage ±30%, CST items at the bottom or top of their range.</figcaption>
</figure></div>
<div class="col"><div class="answer rv" id="ha-answer"></div></div>

<!-- 4 TIMES -->
<section class="col chapter" id="times"><div class="num rv">04</div><div class="q rv">Transport times</div>
  <h2 class="rv" style="--d:.08s">Slower in the morning, faster during the day</h2>
  <p class="rv" style="--d:.16s">Time runs from when the goods leave the station outside town until delivery, averaged per pallet.
  The truck drives motorway and city. With CST the goods ride the funicular, wait their turn to be unloaded, dwell in
  the hub until the round is ready, and then leave on the last mile.</p></section>
<div class="wide"><figure class="box rv grow">
  <div class="ctrls" id="ti-km"><span class="lab">Station distance</span></div>
  <div id="ti-bars"></div>
  <div class="legend" id="ti-leg"></div>
  <figcaption>Minutes, average per pallet, morning round. For each product: truck on top, CST below. On the right the
  difference, green if CST is faster and red if it is slower.</figcaption>
</figure></div>
<div class="wide" style="margin-top:0"><div class="grid3 stag" id="ti-verdict"></div></div>
<div class="col"><p class="rv" id="ti-text"></p></div>

<!-- 5 RULES + EMISSIONS -->
<section class="col chapter" id="rules-s"><div class="num rv">05</div><div class="q rv">Regulations, driving rules and emissions</div>
  <h2 class="rv" style="--d:.08s">What we comply with, and how much CO₂ we save</h2>
  <p class="rv" style="--d:.16s">Each rule below is a constraint of the model, not a footnote: rounds and costs are computed while
  respecting it.</p></section>
<div class="wide"><figure class="box rv"><div class="tbl"><table class="stag" id="rules"></table></div></figure></div>
<div class="wide"><figure class="box rv grow">
  <div class="tiles stag" id="co2-tiles"></div>
  <div class="sub">CO₂ per day by product, direct truck against CST chain (kg CO₂-eq)</div>
  <div id="co2-bars"></div>
  <div class="legend"><span><span class="sw" style="background:#4f5559"></span>Direct diesel truck</span><span><span class="sw" style="background:#7a9a2e"></span>CST chain (electric last mile)</span></div>
  <figcaption>Full life cycle (mobitool v3.1), electricity from the ewz Zurich mix. The energy of the funicular and of
  the hub building is left out, because the Data Pack gives no consumption figures: the comparison favours CST by
  that much.</figcaption>
</figure></div>

<!-- 6 SHIFTS -->
<section class="col chapter" id="shifts"><div class="num rv">06</div><div class="q rv">Vehicles, staff and shifts</div>
  <h2 class="rv" style="--d:.08s">Who drives, who works in the hub, and when</h2>
  <p class="rv" style="--d:.16s">Each bar is a vehicle of the morning round, from departure to return; the light part before it is the
  paid preparation (loading, checks, charging). Below, the hub staff shifts. Compare with the trucks of direct
  transport.</p></section>
<div class="wide"><figure class="box rv grow">
  <div class="ctrls" id="sh-mode"><span class="lab">Fleet</span></div>
  <div class="chart" id="sh-gantt"></div>
  <div class="legend" id="sh-leg"></div>
  <div class="tbl" style="margin-top:22px"><table class="stag" id="sh-table"></table></div>
  <figcaption>One round per vehicle in the morning. Grey band: night ban for vehicles over 3.5 t (22–05). Diagonal
  lines: night hours with a premium (05–06). Dashed box: the product's delivery window.</figcaption>
</figure></div>
<div class="col"><p class="rv" id="sh-text"></p></div>

<!-- 7 PARTNERS -->
<section class="col chapter" id="partners-s"><div class="num rv">07</div><div class="q rv">Partners and technologies</div>
  <h2 class="rv" style="--d:.08s">Who already carries these goods, and what they gain</h2>
  <p class="rv" style="--d:.16s">The model does not replace the distributors: it brings their goods closer to town with fewer trucks.
  They are the shippers who pay for transport. Here, who supplies the modelled recipients today and what the CST
  chain offers them.</p></section>
<div class="wide"><div class="partners stag" id="partners"></div></div>
<div class="col">
  <h3 class="rv" style="margin-top:48px">Technologies</h3>
  <div class="tbl rv"><table class="stag" id="tech"></table></div>
</div>
<footer class="dend col rv"><div class="q">The team · START Hack Zurich 2026</div>
  <div class="team stag">
    <div><b>Alberto Cardini</b><span>ETH Zurich</span></div>
    <div><b>Gabriele Lulli</b><span>PoliMi</span></div>
    <div><b>Davide Meta</b><span>PoliMi</span></div>
    <div><b>Marco Zirilli</b><span>ETH Zurich</span></div>
  </div></footer>
<div class="tip" id="tip"></div>
"""

DECK_CSS = r"""
/* ===== presentation: chapters, top bar, reveal on scroll (same look as pitch/) ===== */
:root { --ease: cubic-bezier(.22, .61, .36, 1); }
html { scroll-behavior: smooth; }
section[id], #mapfig { scroll-margin-top: 70px; }
.dtop { position: sticky; top: 0; z-index: 1000; background: rgba(245, 244, 239, .9); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); }
.dtop .in { max-width: 1180px; margin: 0 auto; padding: 0 24px; height: 62px; display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.dbrand { font: 22px var(--serif); color: var(--text); text-decoration: none; white-space: nowrap; }
.dbrand span { color: var(--accent); }
.dtop nav { display: flex; flex-wrap: wrap; justify-content: flex-end; }
.dtop nav a { font: 12px var(--mono); color: var(--text-2); text-decoration: none; margin-left: 16px; padding-bottom: 2px;
  border-bottom: 1px solid transparent; transition: color .2s, border-color .2s; }
.dtop nav a:hover, .dtop nav a.on { color: var(--text); border-color: var(--text); }
.dprog { height: 2px; } #dbar { height: 2px; width: 0; background: var(--accent); }
.hero { min-height: calc(100vh - 64px); display: flex; flex-direction: column; justify-content: center; padding-bottom: 40px; }
.hero h1 { font-size: clamp(46px, 6.2vw, 88px); margin: 14px 0 40px; }
.hero .meta { margin-bottom: 0; }
.scrollhint { font: 12px var(--mono); letter-spacing: .1em; text-transform: uppercase; color: var(--text-2); margin-top: 56px; }
.scrollhint.in { animation: bob 1.8s ease-in-out infinite; }
@keyframes bob { 50% { transform: translateY(7px); } }
.chapter { min-height: 78vh; display: flex; flex-direction: column; justify-content: center; padding-top: 90px; padding-bottom: 24px; }
.chapter .num { font: 400 clamp(84px, 10vw, 150px)/.9 var(--serif); color: var(--accent); letter-spacing: -.03em; margin-bottom: 8px; }
.chapter .q { margin: 0 0 6px; }
.chapter h2 { font-size: clamp(34px, 3.8vw, 54px); line-height: 1.1; margin-bottom: 26px; }
.chapter p { font-size: 20px; line-height: 1.6; }
.chapter p.big { font-size: clamp(22px, 2vw, 28px); line-height: 1.45; }
#idea { min-height: 64vh; }
.dend { padding: 140px 24px 160px; max-width: 1080px; }
.dend .q { margin: 0 0 22px; text-align: center; }
.team { display: grid; grid-template-columns: repeat(4, 1fr); gap: 32px; border-top: 1px solid var(--line); padding-top: 10px; }
.team > div { padding: 18px 0 4px; text-align: center; }
.team b { display: block; font: 400 24px/1.2 var(--serif); color: var(--text); white-space: nowrap; }
.team span { display: block; font: 13px/1.6 var(--mono); letter-spacing: .03em; color: var(--text-2); margin-top: 8px; }
@media (max-width: 700px) { .team { grid-template-columns: 1fr 1fr; } }
/* reveal */
.rv { opacity: 0; transform: translateY(30px); transition: opacity .9s var(--ease), transform .9s var(--ease); transition-delay: var(--d, 0s); }
.rv.in { opacity: 1; transform: none; }
.stag > *, .stag tr { opacity: 0; transform: translateY(18px); transition: opacity .7s var(--ease), transform .7s var(--ease);
  transition-delay: calc(var(--i, 0) * 80ms + .15s); }
.stag.in > *, .stag.in tr { opacity: 1; transform: none; }
.chain.stag .arrow { transform: translateX(-10px); }
.chain.stag.in .arrow { transform: none; }
/* bars grow from zero the first time they are seen */
.seg { transition: left 1s var(--ease), width 1s var(--ease); }
.grow:not(.in) .seg { width: 0 !important; }
#sh-gantt rect[data-tip] { transform-box: fill-box; transform-origin: left center; transition: transform 1s var(--ease); }
.grow:not(.in) #sh-gantt rect[data-tip] { transform: scaleX(0); }
@media (prefers-reduced-motion: reduce) {
  .rv, .stag > *, .stag tr { opacity: 1 !important; transform: none !important; transition: none !important; }
  .grow:not(.in) .seg { width: auto; } .scrollhint.in { animation: none; }
}
@media (max-width: 900px) { .dtop nav { display: none; } }
"""

DECK_JS = r"""
// ===== presentation: reveal on scroll, bars that grow, numbers that count up, progress bar
(() => {
  // count up every number of an element and end on exactly the text it had (same values, same format)
  function countUp(el) {
    if (el.dataset.counted) return;             // once per element: a second start would take a half-way number as final
    el.dataset.counted = "1";
    const final = el.textContent, parts = [...final.matchAll(/\d[\d'’]*(?:\.\d+)?/g)].map(m => ({
      s: m[0], i: m.index, dec: (m[0].split(".")[1] || "").length, v: parseFloat(m[0].replace(/['’]/g, "")) }));
    if (!parts.length) return;
    const t0 = performance.now(), dur = 1200;
    let done = false;
    setTimeout(() => { done = true; el.textContent = final; }, dur + 150);   // exact text even if frames are paused
    (function step(now) {
      const p = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      if (done || p >= 1) { el.textContent = final; return; }
      let out = "", last = 0;
      parts.forEach(q => { out += final.slice(last, q.i) + fmt(q.v * e, q.dec); last = q.i + q.s.length; });
      el.textContent = out + final.slice(last);
      requestAnimationFrame(step);
    })(t0);
  }
  const index = el => {
    const kids = el.tagName === "TABLE" ? el.querySelectorAll("tr") : el.children;
    [...kids].forEach((c, i) => c.style.setProperty("--i", Math.min(i, 12)));
  };
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const el = e.target; io.unobserve(el);
    el.querySelectorAll(".stag").forEach(index);
    if (el.classList.contains("stag")) index(el);
    el.querySelectorAll("#sh-gantt rect[data-tip]").forEach((r, i) => r.style.transitionDelay = Math.min(i * 5, 900) + "ms");
    void el.offsetWidth;                       // starting state applied, then the transition runs
    el.classList.add("in");
    el.querySelectorAll(".tile .v, .verdict .v").forEach(countUp);
    if (el.id === "mapfig") startMap();
  }), { threshold: 0.12, rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv, .grow, .stag").forEach(el => io.observe(el));

  const bar = $("dbar"), links = [...document.querySelectorAll(".dtop nav a")];
  const secs = links.map(a => document.querySelector(a.getAttribute("href")));
  function onScroll() {
    const h = document.documentElement;
    bar.style.width = (100 * h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) + "%";
    let cur = -1;
    secs.forEach((s, i) => { if (s.getBoundingClientRect().top < innerHeight * 0.45) cur = i; });
    links.forEach((a, i) => a.classList.toggle("on", i === cur));
  }
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();
})();
"""

STORY_PAIRS = [
    ('<html lang="it">', '<html lang="en">'),
    ("<title>CST Zurigo – il modello</title>", "<title>CST × Zurich – a funicular for freight</title>"),
    ("</style>\n</head>", DECK_CSS + "</style>\n</head>"),
    # --- names and labels
    ('const NAME = { pharmacy: "Farmacie", food: "Alimenti freschi", parcels: "Posta", construction: "Edilizia",\n  auto_parts: "Ricambi auto", gastro: "Gastronomia", horeca: "Ristoranti e bar", institutions: "Ospedali e mense" };',
     'const NAME = { pharmacy: "Pharmacies", food: "Fresh food", parcels: "Post", construction: "Construction",\n  auto_parts: "Auto parts", gastro: "Food service", horeca: "Restaurants and bars", institutions: "Hospitals and canteens" };'),
    ('"diesel truck 18t": "camion 18 t", "diesel van 3.5t": "furgone 3.5 t"', '"diesel truck 18t": "truck 18 t", "diesel van 3.5t": "van 3.5 t"'),
    ("(margine della città), affitto ${fmt(base.hub.rent)} CHF/m² all'anno`", "(city edge), rent ${fmt(base.hub.rent)} CHF/m² per year`"),
    ("${fmt(K.per_hour)} pallet/h`", "${fmt(K.per_hour)} pallets/h`"),
    ('" fermate al giorno"', '" stops a day"'),
    # --- 1 map
    ("${ch.tours.length} giri · ", "${ch.tours.length} rounds · "),
    ('">Tutti</button>', '">All</button>'),
    ("<b>Giro ${i + 1}</b>", "<b>Round ${i + 1}</b>"),
    ("${t.stops.length} fermate · ${fmt(t.km, 1)} km · ${fmt(t.eup, 1)} pallet · ", "${t.stops.length} stops · ${fmt(t.km, 1)} km · ${fmt(t.eup, 1)} pallets · "),
    ('"<br>oggi senza consegna"', '"<br>no delivery today"'),
    ("<b>Giro ${i + 1} · fermata ${k + 1}/${t.stops.length}</b><br>${esc(x.name)}<br>arrivo ${hh(x.arrival)}",
     "<b>Round ${i + 1} · stop ${k + 1}/${t.stops.length}</b><br>${esc(x.name)}<br>arrival ${hh(x.arrival)}"),
    ("Mappa non disponibile: serve internet per caricare Leaflet.", "Map not available: Leaflet needs an internet connection."),
    ("label: `Uscita A1 (camion da ${base.x} km)`", "label: `A1 exit (truck from ${base.x} km)`"),
    ('{ "Catena CST": tourChain(k, "routes_cst", hub), "Camion diretto": tourChain(k, "routes_road", exit) }',
     '{ "CST chain": tourChain(k, "routes_cst", hub), "Direct truck": tourChain(k, "routes_road", exit) }'),
    # map: tours appear one after the other (only the order in time changes)
    ("  function paint(ch, sel) {\n    if (layer) layer.remove();",
     "  let GEN = 0;\n  function paint(ch, sel) {\n    const gen = ++GEN, slow = sel == null;\n    if (layer) layer.remove();"),
    ("    order.forEach(i => {\n      const t = ch.tours[i]",
     "    order.forEach((i, n) => setTimeout(() => { if (gen !== GEN) return;\n      const t = ch.tours[i]"),
    ("    });\n    ch.hubs.forEach(h => {", "    }, slow ? 150 + n * 110 : 0));\n    ch.hubs.forEach(h => {"),
    ('pills($("tm-prod"), MP.map(k => [k, NAME[k]]), "pharmacy", tmRender);\ntmRender("pharmacy");',
     'pills($("tm-prod"), MP.map(k => [k, NAME[k]]), "pharmacy", tmRender);\nlet mapOn = false;\nconst startMap = () => { if (!mapOn) { mapOn = true; tmRender("pharmacy"); } };'),
    # --- 3 handling
    ('label: "Minuti per movimento in hub"', 'label: "Minutes per move in the hub"'),
    ('label: "Minuti per scaricare un container"', 'label: "Minutes to unload a container"'),
    ('label: "Salario orario in hub"', 'label: "Hourly wage in the hub"'),
    ('label: "Altre voci CST (min → max)"', 'label: "Other CST items (min → max)"'),
    ('label: "Carico alla stazione di partenza"', 'label: "Loading at the origin station"'),
    ('"Personale"]', '"Staff"]'),
    ('"Supplemento notturno"]', '"Night premium"]'),
    ('"Altre voci CST"]', '"Other CST items"]'),
    ('"Supplemento freddo"]', '"Cold-chain premium"]'),
    ('["Handling al giorno", ', '["Handling per day", '),
    ('["Media per pallet", ', '["Average per pallet", '),
    ("`${fmt(eupAll)} pallet al giorno`", "`${fmt(eupAll)} pallets a day`"),
    ('["Quota del costo CST", ', '["Share of the CST cost", '),
    ('"il resto è ultimo miglio e spazio"', '"the rest is last mile and space"'),
    ('["Ore di lavoro in hub", `${fmt(staffH)} h/g`, `≈ ${fmt(staffH / 8, 1)} persone a 8 h`]',
     '["Hours of work in the hub", `${fmt(staffH)} h/day`, `≈ ${fmt(staffH / 8, 1)} people at 8 h`]'),
    ("`Il trasbordo costa da ${fmt(Math.min(...rows.map(r => r.h.tot)), 1)} a ${fmt(Math.max(...rows.map(r => r.h.tot)), 1)} CHF per pallet, `",
     "`Transhipment costs ${fmt(Math.min(...rows.map(r => r.h.tot)), 1)} to ${fmt(Math.max(...rows.map(r => r.h.tot)), 1)} CHF per pallet, `"),
    ("`circa il ${fmt(100 * day / cst)}% del costo della catena CST. Le altre voci del Data Pack pesano più del salario `",
     "`about ${fmt(100 * day / cst)}% of the cost of the CST chain. The other Data Pack items weigh more than the wage `"),
    ("`(${fmt(p.other, 1)} contro ${fmt(p.staff, 1)} CHF per un pallet della Posta). Contare anche il carico alla stazione di partenza aggiunge un terzo movimento.`",
     "`(${fmt(p.other, 1)} against ${fmt(p.staff, 1)} CHF for a Post pallet). Counting the loading at the origin station too adds a third move.`"),
    ('[["base", "Base"], ["opt", "Ottimista"], ["pes", "Pessimista"], ["origin", "+ carico alla partenza"]]',
     '[["base", "Base"], ["opt", "Optimistic"], ["pes", "Pessimistic"], ["origin", "+ loading at origin"]]'),
    # --- 4 times
    ('hw: ["#f47230", "Autostrada (camion)"], city: ["#f9b48f", "Città (camion)"], funi: ["#f6c445", "Funicolare"],',
     'hw: ["#f47230", "Motorway (truck)"], city: ["#f9b48f", "City (truck)"], funi: ["#f6c445", "Funicular"],'),
    ('wait: ["#c9c6bb", "Coda di scarico + sosta in hub"], lm: ["#257de0", "Ultimo miglio elettrico"]',
     'wait: ["#c9c6bb", "Unloading queue + hub dwell"], lm: ["#257de0", "Electric last mile"]'),
    ("<br>totale ${fmt(t.tot)} min", "<br>total ${fmt(t.tot)} min"),
    ('segs: segsOf(k, t.road, "camion") }', 'segs: segsOf(k, t.road, "truck") }'),
    ('["Peggio · giro del mattino", `${sgn(gap(base))} min`, `In media la merce arriva ${fmt(gap(base))} minuti dopo, perché fa funicolare (${fmt(base.funicular_min)} min), coda di scarico e ${fmt(K.dwell_min)} minuti di sosta in hub. Basta caricarla prima alla stazione: le finestre di consegna sono rispettate per tutti.`, "bad"],',
     '["Worse · morning round", `${sgn(gap(base))} min`, `On average the goods arrive ${fmt(gap(base))} minutes later, because they ride the funicular (${fmt(base.funicular_min)} min), queue to be unloaded and dwell ${fmt(K.dwell_min)} minutes in the hub. Loading them earlier at the station is enough: every delivery window is met.`, "bad"],'),
    ('["Meglio · consegne in giornata", `${fmt(rl)} min`, `Dalla richiesta alla consegna, per i restock di farmacie e officine: ${fmt(ships)} consegne al giorno con 3 onde, entro ${fmt(K.deadline_h)} ore. Il camion da ${base.x} km oggi non le fa: un giro per pochi pezzi non si ripaga.`, "good"],',
     '["Better · same-day deliveries", `${fmt(rl)} min`, `From request to delivery, for the restocks of pharmacies and garages: ${fmt(ships)} deliveries a day in 3 waves, within ${fmt(K.deadline_h)} hours. The truck from ${base.x} km does not make them today: a round for a few items does not pay.`, "good"],'),
    ('["Meglio · meno ore su strada", `${sgn(100 * (span("routes_cst") / span("routes_road") - 1))}%`, `Ore-veicolo in giro al mattino: ${fmt(span("routes_cst"))} con CST contro ${fmt(span("routes_road"))} col camion diretto. I giri partono dall\'hub in città, quindi ogni veicolo resta meno tempo sulle strade di Zurigo nelle ore di punta.`, "good"],',
     '["Better · fewer hours on the road", `${sgn(100 * (span("routes_cst") / span("routes_road") - 1))}%`, `Vehicle-hours on the morning rounds: ${fmt(span("routes_cst"))} with CST against ${fmt(span("routes_road"))} with the direct truck. The rounds start at the hub in town, so each vehicle spends less time on Zurich\'s streets at rush hour.`, "good"],'),
    ("`Lo svantaggio del mattino dipende dalla distanza: a ${c20.x} km la catena CST è in media a ${sgn(gap(c20))} min rispetto al camion, a ${c70.x} km a ${sgn(gap(c70))} min, perché la funicolare a 36 km/h è più lenta del camion in autostrada. `",
     "`The morning handicap depends on the distance: at ${c20.x} km the CST chain is on average ${sgn(gap(c20))} min against the truck, at ${c70.x} km ${sgn(gap(c70))} min, because the funicular at 36 km/h is slower than the truck on the motorway. `"),
    ("`In città invece l'ultimo miglio parte dall'hub e non dalla stazione: i giri sono corti, con veicoli piccoli. Il modello usa velocità fisse e non conta le code in autostrada, che la funicolare non ha: il vantaggio reale del camion è quindi minore.`",
     "`In town, though, the last mile starts at the hub and not at the station: rounds are short, with small vehicles. The model uses fixed speeds and does not count motorway queues, which the funicular does not have: the truck's real advantage is therefore smaller.`"),
    # --- 5 rules + CO2
    ('  ["Divieto di circolazione notturna 22–05 per i veicoli oltre 3.5 t", "ONC / VRV art. 91", "Camion ed e-truck partono dalle 05:00. Furgoni ed e-cargo bike possono partire prima.", "vincolo dei giri"],',
     '  ["Night driving ban 22–05 for vehicles over 3.5 t", "ONC / VRV art. 91", "Trucks and e-trucks leave from 05:00. Vans and e-cargo bikes may leave earlier.", "routing constraint"],'),
    ('  ["Esenzione per gli alimenti freschi (consumo entro 30 giorni; deperibili entro 24 h dal 1.7.2026)", "VRV art. 91a cpv. 1 lett. g, i", "Solo gli alimenti freschi circolano di notte. Farmaci, Posta, edilizia, ricambi e gastronomia no; i carichi misti con farmaci restano sotto divieto.", "vincolo dei giri"],',
     '  ["Exemption for fresh food (consumed within 30 days; perishable within 24 h from 1.7.2026)", "VRV art. 91a para. 1 let. g, i", "Only fresh food drives at night. Medicines, Post, construction, parts and food service do not; mixed loads with medicines stay under the ban.", "routing constraint"],'),
    ('  ["Guida giornaliera massima 9 ore", "OLR 1 (ARV 1)", "Ogni giro dura al massimo 9 ore, preparazione esclusa; un giro per veicolo al mattino.", "vincolo dei giri"],',
     '  ["Maximum daily driving 9 hours", "OLR 1 (ARV 1)", "Each round lasts at most 9 hours, preparation excluded; one round per vehicle in the morning.", "routing constraint"],'),
    ('  ["Lavoro notturno (23–06): permesso e supplemento", "Legge sul lavoro art. 10, 17, 17b; OLL 1 art. 31", "L\'hub lavora dalle 03:00 tutti i giorni: è lavoro notturno regolare (25 notti o più all\'anno), con il permesso della SECO e la visita medica. Le ore prima delle 06:00 sono pagate il 25% in più.", "nei costi"],',
     '  ["Night work (23–06): permit and premium", "Labour Act art. 10, 17, 17b; OLL 1 art. 31", "The hub works from 03:00 every day: it is regular night work (25 nights or more a year), with the SECO permit and the medical check. Hours before 06:00 are paid 25% more.", "in the costs"],'),
    ('  ["Buona pratica di distribuzione dei farmaci (GDP)", "Linee guida UE 2013/C 343/01, Swissmedic", "Farmaci su veicoli a temperatura controllata; la quota a 2–8 °C viaggia in box isotermici nella funicolare non refrigerata, con controllo alla consegna.", "nei costi"],',
     '  ["Good distribution practice for medicines (GDP)", "EU guidelines 2013/C 343/01, Swissmedic", "Medicines on temperature-controlled vehicles; the 2–8 °C share travels in insulated boxes in the unrefrigerated funicular, checked on delivery.", "in the costs"],'),
    ('  ["Nessun robot e nessun veicolo autonomo", "OAC (VZV) art. 3, OAOA (CZV)", "Ogni veicolo ha un autista. Per gli e-truck da 18 t serve la patente C (oltre 3.5 t) più il certificato di capacità per il trasporto di merci; per gli e-van basta la B (fino a 3.5 t, fino a 4.25 t se elettrici). In hub lavorano persone con transpallet elettrici: nessuna automazione da autorizzare o da finanziare.", "scelta del modello"],',
     '  ["No robots and no autonomous vehicles", "OAC (VZV) art. 3, OAOA (CZV)", "Every vehicle has a driver. 18 t e-trucks need a C licence (over 3.5 t) plus the certificate of competence for goods transport; e-vans need only a B (up to 3.5 t, up to 4.25 t if electric). People with electric pallet trucks work in the hub: no automation to license or fund.", "model choice"],'),
    ('  ["Costi a prezzi di mercato", "ASTAG, lohncheck, Data Pack CST", "Costi pieni per camion ed e-truck, salari reali con oneri sociali (×1.19): nessun costo stimato sotto il mercato.", "nei costi"],',
     '  ["Costs at market prices", "ASTAG, lohncheck, CST Data Pack", "Full costs for trucks and e-trucks, real wages with social charges (×1.19): no cost estimated below market.", "in the costs"],'),
    ("<tr><th>Regola</th><th>Base legale</th><th>Come la rispettiamo</th><th>Dove entra</th></tr>",
     "<tr><th>Rule</th><th>Legal basis</th><th>How we comply</th><th>Where it enters</th></tr>"),
    ('["CO₂ al giorno", ', '["CO₂ per day", '),
    ('"camion diretto → catena CST"]', '"direct truck → CST chain"]'),
    ('["Riduzione", ', '["Reduction", '),
    ('"sul trasporto su strada"]', '"on road transport"]'),
    ('["CO₂ evitata all\'anno", `${fmt(year)} t`, "250–300 giorni per prodotto"]', '["CO₂ avoided per year", `${fmt(year)} t`, "250–300 days per product"]'),
    ('["Camion diesel evitati", fmt(truckCount), "veicoli al giorno sulla strada per Zurigo"]',
     '["Diesel trucks avoided", fmt(truckCount), "vehicles a day on the road to Zurich"]'),
    ("</b> · camion diretto<br>${fmt(B[k].co2[0])} kg CO₂ al giorno<br>${B[k].trucks} veicoli diesel`",
     "</b> · direct truck<br>${fmt(B[k].co2[0])} kg CO₂ per day<br>${B[k].trucks} diesel vehicles`"),
    ("</b> · CST<br>${fmt(B[k].co2[1])} kg CO₂ al giorno (−", "</b> · CST<br>${fmt(B[k].co2[1])} kg CO₂ per day (−"),
    # --- 6 shifts
    ('[["Hub · mattino", ', '[["Hub · morning", '),
    (">divieto &gt; 3.5 t</text>", ">ban &gt; 3.5 t</text>"),
    ("· almeno ${K.hub_min_crew} persona\"", "· at least ${K.hub_min_crew} person\""),
    ('aria-label="turni dei veicoli e del personale"', 'aria-label="vehicle and staff shifts"'),
    ('[["routes_cst", "Catena CST"], ["routes_road", "Camion diretto"]]', '[["routes_cst", "CST chain"], ["routes_road", "Direct truck"]]'),
    ('[["#e5e4dc", "Divieto > 3.5 t"], ["#f6c445", "Personale in hub"], ', '[["#e5e4dc", "Ban > 3.5 t"], ["#f6c445", "Hub staff"], '),
    ("<tr><th>Prodotto</th><th>Catena CST</th><th>Camion diretto</th><th>Finestra</th></tr>",
     "<tr><th>Product</th><th>CST chain</th><th>Direct truck</th><th>Window</th></tr>"),
    ('`<tr><td><b>Totale</b></td><td><b>${drivers("routes_cst")} autisti · ${fmt(hours("routes_cst"))} h</b></td><td><b>${drivers("routes_road")} autisti · ${fmt(hours("routes_road"))} h</b></td><td></td></tr>`',
     '`<tr><td><b>Total</b></td><td><b>${drivers("routes_cst")} drivers · ${fmt(hours("routes_cst"))} h</b></td><td><b>${drivers("routes_road")} drivers · ${fmt(hours("routes_road"))} h</b></td><td></td></tr>`'),
    ('`<b>Autisti.</b> La catena CST usa ${drivers("routes_cst")} veicoli elettrici contro ${drivers("routes_road")} camion e furgoni diesel; in tutto ${fmt(hours("routes_cst"))} ore di guida e preparazione al giorno contro ${fmt(hours("routes_road"))}. `',
     '`<b>Drivers.</b> The CST chain uses ${drivers("routes_cst")} electric vehicles against ${drivers("routes_road")} diesel trucks and vans; in all ${fmt(hours("routes_cst"))} hours of driving and preparation a day against ${fmt(hours("routes_road"))}. `'),
    ("`Ogni autista fa un giro al mattino, al massimo ${K.max_shift_h} ore, più ${fmt(K.prep_h * 60)} minuti di preparazione pagata. Gli autisti dei restock sono a chiamata e pagati a ore di giro. `",
     "`Each driver does one round in the morning, at most ${K.max_shift_h} hours, plus ${fmt(K.prep_h * 60)} minutes of paid preparation. Restock drivers are on call and paid by round hours. `"),
    ("`<b>Hub.</b> Aperto dalle ${hh(K.morning_ops[0])} alle ${hh(K.morning_ops[1])} per il mattino e dalle ${hh(CREW[1][1])} alle ${hh(CREW[1][2])} per i restock, sempre con almeno ${K.hub_min_crew} persona presente, anche per il controllo GDP dei farmaci. Il lavoro di scarico e movimento vale circa ${fmt(fte)} posti a tempo pieno.`",
     "`<b>Hub.</b> Open from ${hh(K.morning_ops[0])} to ${hh(K.morning_ops[1])} for the morning and from ${hh(CREW[1][1])} to ${hh(CREW[1][2])} for restocks, always with at least ${K.hub_min_crew} person on site, also for the GDP check of medicines. The unloading and moving work is worth about ${fmt(fte)} full-time jobs.`"),
    # --- 7 partners
    ('role: "Grossisti farmaceutici", name: "Galexis, Amedis, Voigt",\n    who: "Galexis (gruppo Galenica) ha più della metà del mercato, Amedis (Phoenix) circa il 30%. Voigt rifornisce farmacie e drogherie fino a tre volte al giorno.",\n    how: () => `${fmt(B.pharmacy.eup)} pallet al mattino per ${B.pharmacy.stops} farmacie, più ${fmt(B.restock.pharmacy.ships)} consegne in giornata con 3 restock. Veicoli GDP e box isotermici inclusi.`,',
     'role: "Pharmaceutical wholesalers", name: "Galexis, Amedis, Voigt",\n    who: "Galexis (Galenica group) has more than half of the market, Amedis (Phoenix) about 30%. Voigt supplies pharmacies and drugstores up to three times a day.",\n    how: () => `${fmt(B.pharmacy.eup)} pallets in the morning for ${B.pharmacy.stops} pharmacies, plus ${fmt(B.restock.pharmacy.ships)} same-day deliveries with 3 restocks. GDP vehicles and insulated boxes included.`,'),
    ('role: "Commercio al dettaglio", name: "Coop, Migros e produttori regionali",\n    who: "I due maggiori distributori svizzeri sono anche fra gli azionisti di CST. Riforniscono i supermercati con flotte proprie.",\n    how: () => `${fmt(B.food.eup)} pallet freschi al giorno per ${B.food.stops} punti vendita, consegnati prima dell\'apertura grazie all\'esenzione per i freschi.`,',
     'role: "Retail", name: "Coop, Migros and regional producers",\n    who: "The two largest Swiss retailers are also among the shareholders of CST. They supply supermarkets with their own fleets.",\n    how: () => `${fmt(B.food.eup)} fresh pallets a day for ${B.food.stops} stores, delivered before opening thanks to the fresh-food exemption.`,'),
    ('role: "Grossisti food service", name: "Transgourmet (con Saviva), Pistor",\n    who: "Transgourmet, del gruppo Coop, è il primo grossista per la ristorazione e ha rilevato Saviva; Pistor è il secondo.",\n    how: () => `${fmt(B.gastro.eup)} pallet al giorno per ristoranti, ospedali e mense, fresco e surgelato in un\'unica consegna prima del servizio.`,',
     'role: "Food service wholesalers", name: "Transgourmet (with Saviva), Pistor",\n    who: "Transgourmet, of the Coop group, is the largest wholesaler for catering and has taken over Saviva; Pistor is second.",\n    how: () => `${fmt(B.gastro.eup)} pallets a day for restaurants, hospitals and canteens, fresh and frozen in a single delivery before service.`,'),
    ('role: "Ricambi auto", name: "Swiss Automotive Group (Derendinger, Technomag), ESA",\n    who: "Derendinger e Technomag formano il primo distributore indipendente di ricambi; ESA è la cooperativa d\'acquisto del commercio auto.",\n    how: () => `${fmt(B.auto_parts.eup)} pallet al mattino per ${B.auto_parts.stops} officine, più ${fmt(B.restock.auto_parts.ships)} consegne di pezzi in giornata, entro 3 ore.`,',
     'role: "Auto parts", name: "Swiss Automotive Group (Derendinger, Technomag), ESA",\n    who: "Derendinger and Technomag form the largest independent parts distributor; ESA is the purchasing cooperative of the car trade.",\n    how: () => `${fmt(B.auto_parts.eup)} pallets in the morning for ${B.auto_parts.stops} garages, plus ${fmt(B.restock.auto_parts.ships)} same-day parts deliveries, within 3 hours.`,'),
    ('role: "Commercio edile", name: "Debrunner Acifer, Würth, Sanitas Troesch",\n    who: "Ferramenta, fissaggi, idraulica e materiale elettrico: oggi arrivano in cantiere con furgoni e camion leggeri dei fornitori.",\n    how: () => `${fmt(B.construction.eup)} pallet al giorno per ${B.construction.stops} cantieri attivi, senza depositi in cantiere.`,',
     'role: "Building supplies", name: "Debrunner Acifer, Würth, Sanitas Troesch",\n    who: "Hardware, fasteners, plumbing and electrical supplies: today they reach the site on the suppliers\' vans and light trucks.",\n    how: () => `${fmt(B.construction.eup)} pallets a day for ${B.construction.stops} active sites, with no storage on site.`,'),
    ('role: "Posta e logistica", name: "La Posta Svizzera",\n    who: "Azionista di CST; dalla fine del 2025 il 70% dei suoi veicoli di consegna è elettrico.",\n    how: () => `${fmt(B.parcels.eup)} pallet al giorno di pacchi, lettere e giornali per ${B.parcels.stops} uffici postali, prima della partenza dei postini.`,',
     'role: "Post and logistics", name: "Swiss Post",\n    who: "Shareholder of CST; since the end of 2025, 70% of its delivery vehicles are electric.",\n    how: () => `${fmt(B.parcels.eup)} pallets a day of parcels, letters and newspapers for ${B.parcels.stops} post offices, before the postmen set out.`,'),
    ('role: "Trasportatori", name: "Planzer, Galliker, Camion Transport, Cargo Domizil",\n    who: "I trasportatori che oggi fanno la tratta su strada. Con Cargo Domizil hanno formato un consorzio entrato fra gli azionisti di CST.",\n    how: () => `Restano i vettori fino alla stazione e possono gestire l\'ultimo miglio elettrico dall\'hub: ${truckCount} camion diesel al giorno in meno verso Zurigo.`,',
     'role: "Hauliers", name: "Planzer, Galliker, Camion Transport, Cargo Domizil",\n    who: "The hauliers that drive the road leg today. With Cargo Domizil they formed a consortium that joined the shareholders of CST.",\n    how: () => `They stay the carriers up to the station and can run the electric last mile from the hub: ${truckCount} fewer diesel trucks a day into Zurich.`,'),
    ("<b>Con CST:</b>", "<b>With CST:</b>"),
    ('src: [["La Posta", ', 'src: [["Swiss Post", '),
    ('["E-truck 18 t", "Ultimo miglio pesante dall\'hub. Costruttori svizzeri come Designwerk riforniscono già la città di Zurigo e i corrieri."',
     '["E-truck 18 t", "Heavy last mile from the hub. Swiss makers such as Designwerk already supply the City of Zurich and couriers."'),
    ('["E-van 3.5 t ed e-cargo bike", "Partono prima delle 05:00 ed entrano nelle vie strette. Planzer usa già piccoli veicoli elettrici Kyburz per la distribuzione."',
     '["E-van 3.5 t and e-cargo bike", "They leave before 05:00 and get into narrow streets. Planzer already uses small Kyburz electric vehicles for distribution."'),
    ('["Roll container", "L\'unità di carico dalla funicolare al veicolo: entra nel container e nel furgone senza riaprire la merce."',
     '["Roll container", "The load unit from the funicular to the vehicle: it fits the container and the van without reopening the goods."'),
    ('["Box isotermici con piastre eutettiche", "Tengono a 2–8 °C farmaci e alimenti nella funicolare, che non è refrigerata."',
     '["Insulated boxes with eutectic plates", "They keep medicines and food at 2–8 °C in the funicular, which is not refrigerated."'),
    ('["Google OR-Tools", "Ottimizza i giri con finestre orarie, capacità e flotta mista (VRPTW)."',
     '["Google OR-Tools", "Optimises the rounds with time windows, capacity and a mixed fleet (VRPTW)."'),
    ('["OpenStreetMap", "Tutte le fermate e i 100 siti candidati per l\'hub."', '["OpenStreetMap", "All stops and the 100 candidate hub sites."'),
    ('["mobitool v3.1", "Fattori di emissione sul ciclo di vita di ogni veicolo."', '["mobitool v3.1", "Life-cycle emission factors for each vehicle."'),
    ("<tr><th>Tecnologia</th><th>A cosa serve</th></tr>", "<tr><th>Technology</th><th>What it does</th></tr>"),
    # --- presentation layer
    ('let rt; addEventListener("resize"', DECK_JS + 'let rt; addEventListener("resize"'),
]


def main():
    # what-if in English
    w = apply((MODEL / "whatif_template.html").read_text(encoding="utf-8"), WHATIF_PAIRS, "whatif")
    (OUT / "whatif_en.html").write_text(w.replace("/*DATA*/null", data_of("whatif.html"), 1), encoding="utf-8")

    # presentation: new body (same ids as story.html), translated code, then the same marks and data as story_data.py
    s = (MODEL / "story_template.html").read_text(encoding="utf-8")
    a, b = s.index("<body>"), s.index('<div class="tip" id="tip"></div>') + len('<div class="tip" id="tip"></div>')
    s = apply(s[:a] + BODY + s[b:], STORY_PAIRS, "story")
    for mark, path in (("/*TOURMAP_CSS*/", "design/tourmap.css"),):
        s = s.replace(mark, (ROOT / path).read_text(encoding="utf-8").replace("</script>", "<\\/script>"))
    (OUT / "presentation.html").write_text(s.replace("/*DATA*/null", data_of("story.html"), 1), encoding="utf-8")
    print("Written out/presentation.html and out/whatif_en.html")


if __name__ == "__main__":
    main()
