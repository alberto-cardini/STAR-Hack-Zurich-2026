"""English pages built from out/story.html, out/whatif.html and out/twin.html:
  out/app.html (the demo, one tab per component), out/hook.html (two pitch slides), out/presentation.html
  (scroll-driven presentation), out/whatif_en.html and out/twin_en.html (embedded in the app and the presentation).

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
# ============================================================================ digital twin in English (out/twin_en.html)
LIGHT_CSS = r"""
/* ===== white cards everywhere; the dark fill stays only on the active buttons ===== */
.tile.box { background: #fff; color: var(--text); border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 1px 2px rgba(0, 0, 0, .03); }
.tile .k, .tile .d { color: var(--text-2); }
.tile .v { color: var(--text); }
.tile .good, .tile .v.good { color: var(--good); } .tile .bad, .tile .v.bad { color: var(--bad); }
#co2-tiles .tile:nth-child(2) .v, #co2-tiles .tile:nth-child(3) .v { color: #5f7a1f; }
"""

TWIN_CSS = r"""
/* ===== pitch theme (same as app.html): only graphics, the model does not change ===== */
:root { --bg: #f5f4ef; --bg-hover: #efede6; --card: #fbfaf7; --line: #dedcd3; --text: #161616; --text-2: #5f5f5f;
  --good: #0a7d32; --bad: #c62828; --accent: #257de0;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace; }
body { font-family: var(--serif); color: var(--text); }
h1 { font-weight: 400; letter-spacing: -.015em; }
.lab, th { font: 400 11px/1.6 var(--mono); color: var(--text-2); letter-spacing: .08em; }
.box { background: var(--card); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 6px 24px rgba(0, 0, 0, .05); }
#map.box { overflow: hidden; }
button { font: 12.5px var(--mono); border: 1px solid var(--line); border-radius: 999px; background: #fff; color: var(--text);
  box-shadow: none; padding: 6px 13px; transition: background .15s, border-color .15s; }
button:hover { background: var(--bg-hover); border-color: #c9c6bb; }
button.on, #play { background: #161616; border-color: #161616; color: #fff; }
#play { padding: 7px 18px; min-width: 104px; } #play:hover { background: #333; }
button:focus-visible, input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
input[type=range] { accent-color: #161616; }
.hint { font: 11px var(--mono); color: #8a8a85; margin-left: auto; }
.side { gap: 16px; }
#clock { font: 400 58px/1 var(--serif); letter-spacing: -.02em; font-variant-numeric: tabular-nums; margin-top: 2px; }
.tile { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 9px 12px 10px; }
.tile .lab { display: block; }
.tile b { font: 400 30px/1.15 var(--serif); font-variant-numeric: tabular-nums; }
.tile.bad b { color: var(--bad); }
td, th { border-bottom-color: var(--line); padding: 4px; }
.sw { border: 0; border-radius: 3px; }
#prod tr { cursor: pointer; transition: opacity .15s; } #prod tr:hover td { background: var(--bg-hover); }
#prod tr.off { opacity: .35; } #prod tr.on td { font-weight: 600; }
#log li { border-bottom-color: var(--line); cursor: pointer; padding: 3px 4px; border-radius: 4px; } #log li:hover { background: var(--bg-hover); }
#log .bad { color: var(--bad); }
.note { font-size: 14px; line-height: 1.5; margin: 0; color: var(--text-2); }
.focus { background: #fff; border: 1px solid var(--line); border-left: 3px solid #161616; border-radius: 10px; padding: 10px 12px; font-size: 15px; }
.focus b { display: block; font-weight: 600; margin: 2px 0; }
.focus .fmeta { font: 12px/1.6 var(--mono); color: var(--text-2); } .focus .bad { color: var(--bad); }
.fbar { height: 6px; background: #ecebe5; border-radius: 3px; margin: 7px 0 5px; overflow: hidden; }
.fbar i { display: block; height: 100%; background: #161616; border-radius: 3px; transition: width .2s; }
.leaflet-container { font: 12px/1.5 var(--mono); }
.leaflet-tooltip.tip { border: 1px solid var(--line); border-radius: 10px; box-shadow: 0 8px 28px rgba(0, 0, 0, .12); }
.leaflet-tooltip.hub { border: 0; border-radius: 6px; box-shadow: 0 2px 8px rgba(0, 0, 0, .12); font: 600 13px var(--mono); }
/* inside app.html: no page header, map and panel fill the frame */
.embed body { background: var(--card); }
.embed .wrap { max-width: none; padding: 0; }
.embed header.site, .embed h1, .embed .intro { display: none; }
.embed .layout { grid-template-columns: minmax(0, 1fr) 380px; }
.embed #map { height: calc(100vh - 104px); min-height: 460px; }
.embed .side { max-height: calc(100vh - 104px); min-height: 460px; overflow-y: auto; }
"""

TWIN_UI = r"""
// ---------- interaction (app only): filter by product, follow a vehicle, jump to an event; the model does not change
let lines = [], only = null, focus = null;
const vis = tr => !only || tr.k === only;
function restyle() {
  lines.forEach(({ tr, l }) => {
    const f = focus === tr;
    l.setStyle({ opacity: !vis(tr) ? 0 : focus ? (f ? 1 : .08) : tr.spare ? .9 : .35, weight: f ? 4 : tr.spare ? 3 : 1.5 });
    if (f) l.bringToFront();
  });
  stopDots.forEach(d => vis(d.tr) && (!focus || d.tr === focus) ? stopLayer.addLayer(d.c) : stopLayer.removeLayer(d.c));
  cars.forEach(({ tr, c }) => c.setRadius(focus === tr ? 10 : tr.broken || tr.spare ? 8 : 6));
  $("focus").hidden = !focus;
}
function focusCard(t) {
  if (!focus) return;
  const tr = focus, done = tr.stops.filter(s => t >= s.arr).length, next = tr.stops.find(s => t < s.arr),
    nl = tr.stops.filter(s => t >= s.arr && late(s)).length;
  $("focus").innerHTML = `<div class="lab">Selected vehicle</div><b>${esc(tr.vehicle)}${tr.spare ? " (spare)" : ""} · ${PRODS[tr.k][0]}</b>` +
    `<div class="fmeta">${hh(tr.start)} → ${hh(tr.end)} · ${fmt(tr.km, 1)} km · ${fmt(tr.eup, 1)} pallets</div>` +
    `<div class="fbar"><i style="width:${tr.stops.length ? 100 * done / tr.stops.length : 0}%"></i></div>` +
    `<div class="fmeta">${done}/${tr.stops.length} stops${nl ? `, <span class="bad">${nl} late</span>` : ""}` +
    `${next ? ` · next ${esc(next.name) || "stop"} at ${hh(next.arr)}` : ""}</div>`;
}

"""

TWIN_LISTEN = r"""
  $("prod").onclick = e => { const r = e.target.closest("tr[data-k]"); if (!r) return;
    only = only === r.dataset.k ? null : r.dataset.k; if (focus && !vis(focus)) focus = null; restyle(); draw(t); };
  $("log").onclick = e => { const li = e.target.closest("li[data-t]"); if (li) { t = +li.dataset.t; draw(t); } };
  map.on("click", () => { if (focus) { focus = null; restyle(); draw(t); } });
  addEventListener("keydown", e => {
    if (e.target.closest && e.target.closest("button, input")) return;
    if (e.key === " ") { e.preventDefault(); $("play").click(); }
    else if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault();
      t = Math.max(+$("t").min, Math.min(+$("t").max, t + (e.key === "ArrowRight" ? 5 : -5) / 60)); draw(t); }
  });"""

TWIN_PAIRS = [
    ('<html lang="it">', '<html lang="en">'),
    ("<title>CST Zurigo – digital twin dell'ultimo miglio</title>", "<title>CST Zurich – last-mile digital twin</title>"),
    ("<style>", '<script>if (location.search.includes("embed")) document.documentElement.classList.add("embed");</script>\n<style>'),
    ("</style>\n</head>", TWIN_CSS + "</style>\n</head>"),
    ('<a href="story.html" class="lab">← il modello</a>', '<a href="app.html#map" class="lab">← the model</a>'),
    ("<h1>Digital twin dell'ultimo miglio</h1>", "<h1>Last-mile digital twin</h1>"),
    ("I giri del mattino calcolati dal modello (VRP con finestre orarie) partono dall'hub e consegnano fermata per fermata,\n"
     "    sulle strade vere. Scegli uno scenario e guarda cosa cambia: mezzi in strada, consegne, ritardi.",
     "The morning rounds computed by the model (VRP with time windows) leave the hub and deliver stop by stop,\n"
     "    on the real streets. Pick a scenario and see what changes: vehicles on the road, deliveries, delays."),
    ('<button id="play">▶ Avvia</button><span class="lab">Velocità</span>', '<button id="play">▶ Play</button><span class="lab">Speed</span>'),
    ('aria-label="Ora del giorno"></div>', 'aria-label="Time of day">\n    <span class="hint">space ▶ · ← → 5 min · click a vehicle or a product</span></div>'),
    ('<div id="clock">--:--</div></div>', '<div id="clock">--:--</div></div>\n      <p class="note" id="note"></p>'),
    ("Mezzi in strada", "Vehicles on the road"), ("Consegne fatte", "Deliveries done"),
    ('<span class="lab">In ritardo</span>', '<span class="lab">Late</span>'), ("Non servite", "Not served"),
    ("<th>Prodotto</th><th>Giri</th><th>Fatte</th><th>Ritardo</th>", "<th>Product</th><th>Rounds</th><th>Done</th><th>Late</th>"),
    ('<table><thead>', '<div class="focus" id="focus" hidden></div>\n      <table><thead>'),
    ('<div class="lab">Eventi</div>', '<div class="lab">Events</div>'),
    ('  <p class="note" id="note"></p>\n</div>\n<script>', '</div>\n<script>'),
    # product names as in app.html, colours from the pitch palette
    ('const PRODS = { pharmacy: ["Farmacie", "#87aa88"], food: ["Alimentari", "#df9f8f"], parcels: ["Pacchi", "#b9a9d6"],\n'
     '  construction: ["Edilizia", "#9cbe70"], auto_parts: ["Ricambi auto", "#a39a7e"], horeca: ["Ristoranti", "#80aeca"],\n'
     '  institutions: ["Case di cura", "#4f7fa0"] };',
     'const PRODS = { pharmacy: ["Pharmacies", "#00b894"], food: ["Fresh food", "#ee7fac"], parcels: ["Post", "#6a4ce2"],\n'
     '  construction: ["Construction", "#008a17"], auto_parts: ["Auto parts", "#a05a2c"], horeca: ["Restaurants and bars", "#00a3c4"],\n'
     '  institutions: ["Hospitals and canteens", "#4f5d75"] };'),
    ("`Guasto: ${v.vehicle} (${PRODS[v.k][0]}) fermo a metà del giro, ${v.stops.length - i} fermate ancora da fare`",
     "`Breakdown: ${v.vehicle} (${PRODS[v.k][0]}) stopped halfway through its round, ${v.stops.length - i} stops still to do`"),
    ("`Parte il mezzo di riserva dall'hub (${fmt(K.prep_h * 60)} min di preparazione)`",
     "`The spare vehicle leaves the hub (${fmt(K.prep_h * 60)} min of preparation)`"),
    ("`Carico trasbordato, il giro riprende con ${fmt(shift * 60)} min di ritardo`",
     "`Load transferred, the round resumes ${fmt(shift * 60)} min late`"),
    ('label: "Normale"', 'label: "Normal"'),
    ('"Il giro del mattino del modello: hub Schlachthofareal, flotta elettrica, finestre orarie di ogni prodotto."',
     '"The model\'s morning round: Schlachthofareal hub, electric fleet, time windows of every product."'),
    ("label: `Picco di domanda +", "label: `Demand peak +"),
    ("`Volume × ${fmt(D.twin.factor, 1)}: più punti serviti e più pallet per punto. I giri sono risolti di nuovo dal VRP con gli stessi vincoli (finestre, turno massimo ${fmt(K.max_shift_h)} h); servono ${nTours(D.twin.res)} giri invece di ${nTours(D.base)}",
     "`Volume × ${fmt(D.twin.factor, 1)}: more points served and more pallets per point. The VRP solves the rounds again with the same constraints (windows, maximum shift ${fmt(K.max_shift_h)} h); it takes ${nTours(D.twin.res)} rounds instead of ${nTours(D.base)}"),
    ('"; le consegne che non ci stanno restano non servite" : ": il modello copre il picco con più mezzi, non lascia consegne indietro"',
     '"; the deliveries that do not fit stay unserved" : ": the model covers the peak with more vehicles and leaves no delivery behind"'),
    ('label: "Guasto di un mezzo"', 'label: "Vehicle breakdown"'),
    ("`Stima, non un nuovo calcolo del VRP: il mezzo con il giro più lungo si ferma a metà; un mezzo di riserva uguale parte dall'hub dopo ${fmt(K.prep_h * 60)} min di preparazione, viaggia a ${fmt(K.v_urban)} km/h (strada = linea d'aria × ${DETOUR}), trasborda in ${fmt(SPARE_TRANSFER_H * 60)} min e finisce il giro. Gli altri giri non cambiano.`",
     "`An estimate, not a new VRP run: the vehicle with the longest round stops halfway; an identical spare leaves the hub after ${fmt(K.prep_h * 60)} min of preparation, drives at ${fmt(K.v_urban)} km/h (road = straight line × ${DETOUR}), transfers the load in ${fmt(SPARE_TRANSFER_H * 60)} min and finishes the round. The other rounds do not change.`"),
    ('label: "Blocco CST"', 'label: "CST outage"'),
    ('"La funicolare è ferma: la merce torna su camion e furgoni diesel che arrivano dall\'autostrada (ingresso in città sulla A1) e fanno i giri come oggi. Orari e mezzi sono quelli del giro diretto del modello."',
     '"The funicular is down: the goods go back on diesel trucks and vans coming from the motorway (city entry on the A1), doing the rounds as today. Times and vehicles are those of the model\'s direct round."'),
    # interaction hooks
    ("  S.tours.forEach(tr => L.polyline(tr.path,", "  lines = S.tours.map(tr => ({ tr, l: L.polyline(tr.path,"),
    ('dashArray: tr.spare ? "6 5" : null, interactive: false }).addTo(routeLayer));',
     'dashArray: tr.spare ? "6 5" : null, interactive: false }).addTo(routeLayer) }));'),
    ("${PRODS[s.k][0]} · arrivo ${hh(s.arr)}<br>finestra fino alle ${hh(D.products[s.k].window[1])}",
     "${PRODS[s.k][0]} · arrival ${hh(s.arr)}<br>window until ${hh(D.products[s.k].window[1])}"),
    ('    return { s, c, st: "" };', '    return { s, c, st: "", tr };'),
    ('"Ingresso A1 (dall\'autostrada)"', '"A1 entry (from the motorway)"'),
    ('color: tr.broken ? "#aa5c48" : "#000",', 'color: tr.broken ? "#c62828" : "#161616",'),
    ("weight: tr.broken ? 3 : 1.5, fillColor: PRODS[tr.k][1], fillOpacity: 1 })",
     "weight: tr.broken ? 3 : 1.5, fillColor: PRODS[tr.k][1], fillOpacity: 1, bubblingMouseEvents: false })"),
    ('${tr.spare ? " di riserva" : ""}', '${tr.spare ? " (spare)" : ""}'),
    ("${tr.stops.length} fermate`, { className: \"tip\" }) }));",
     "${tr.stops.length} stops`, { className: \"tip\" }) }));\n"
     "  cars.forEach(o => o.c.on(\"click\", () => { focus = focus === o.tr ? null : o.tr; restyle(); draw(t);\n    if (focus) map.fitBounds(L.latLngBounds(focus.path), { padding: [40, 40], maxZoom: 14 }); }));\n"
     "  focus = null; restyle();"),
    ('${s.name || "fermata"}: ${fmt((s.arr - D.products[s.k].window[1]) * 60)} min oltre la finestra',
     '${s.name || "stop"}: ${fmt((s.arr - D.products[s.k].window[1]) * 60)} min past the window'),
    ("console.warn(`${splitWarn} fermate a più di 300 m dal percorso su strada`)", "console.warn(`${splitWarn} stops more than 300 m from the road path`)"),
    ("    if (p) { c.setLatLng(p);", "    if (p && vis(tr)) { c.setLatLng(p);"),
    # display fix: c.remove() left the car in the group, so hasLayer stayed true and it never came back when going back in time
    ("else if (carLayer.hasLayer(c)) c.remove();", "else if (carLayer.hasLayer(c)) carLayer.removeLayer(c);"),
    ('fillColor: bad ? "#aa5c48" :', 'fillColor: bad ? "#c62828" :'),
    ('`<tr><td><span class="sw" style="background:${c}"></span>${n}</td>`',
     '`<tr data-k="${k}" class="${only ? (only === k ? "on" : "off") : ""}"><td><span class="sw" style="background:${c}"></span>${n}</td>`'),
    ('`<li class="${bad ? "bad" : ""}">${hh(h)} ${esc(txt)}</li>`', '`<li class="${bad ? "bad" : ""}" data-t="${h}">${hh(h)} ${esc(txt)}</li>`'),
    ('|| "<li>Nessun evento finora</li>";', '|| "<li>No events yet</li>";\n  focusCard(t);'),
    ("// ---------- controlli", TWIN_UI + "// ---------- controls"),
    ('$("play").textContent = on ? "❚❚ Pausa" : "▶ Avvia";', '$("play").textContent = on ? "❚❚ Pause" : "▶ Play";'),
    ("Mappa non disponibile: serve internet per caricare Leaflet.", "Map not available: Leaflet needs an internet connection."),
    ('  $("t").oninput = e => { t = +e.target.value; draw(t); };', '  $("t").oninput = e => { t = +e.target.value; draw(t); };' + TWIN_LISTEN),
]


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
    ("</style>\n</head>", LIGHT_CSS + "</style>\n</head>"),
]


# ============================================================================ presentation (story)
BODY = r"""<body>
<header class="dtop"><div class="in">
  <a class="dbrand" href="#start">CST <span>×</span> Zurich</a>
  <nav><a href="#hook">Why</a><a href="#demo">Model</a><a href="#map">Map</a><a href="#margin">Margin</a><a href="#handling">Handling</a>
    <a href="#times">Times</a><a href="#rules-s">Rules</a><a href="#shifts">Shifts</a><a href="#partners-s">Partners</a></nav></div>
  <div class="dprog"><div id="dbar"></div></div></header>
<nav class="ddots" id="ddots" aria-label="chapters"></nav>
<div class="dhint" id="dhint">↓ scroll or use the arrow keys</div>

<!-- HOOK: one idea, one number per slide -->
<section class="slide hook" id="start" data-title="Today"><div class="col">
  <div class="q rv">Zurich · today</div>
  <h1 class="rv" style="--d:.1s">One delivery a day.</h1>
  <p class="hsub rv" style="--d:.25s">Medicines reach the pharmacies once, in the morning, by diesel truck.</p>
</div></section>
<section class="slide hook" id="hook" data-title="Same day"><div class="col">
  <div class="q rv">With the funicular</div>
  <div class="hn rv" style="--d:.1s" data-v="phShips"></div>
  <p class="hsub rv" style="--d:.25s">same-day deliveries to pharmacies, every day, in 3 waves from the city hub.</p>
</div></section>
<section class="slide hook" data-title="Fast"><div class="col">
  <div class="q rv">From order to door</div>
  <div class="hn rv" style="--d:.1s"><span data-v="phLead"></span><small>min</small></div>
  <p class="hsub rv" style="--d:.25s">on average. Every request within <span data-v="deadline"></span> hours: <span data-v="phMissed"></span> missed.</p>
</div></section>
<section class="slide hook" data-title="Market"><div class="col">
  <div class="q rv">A new market</div>
  <h1 class="rv" style="--d:.1s">Same-day, in the city.</h1>
  <p class="hsub rv" style="--d:.25s">Pharmacies first, then garages: <b data-v="allShips"></b> deliveries a day, within
  <span data-v="deadline"></span> hours.</p>
</div></section>

<!-- THE PRODUCT: the model and its demo -->
<section class="col hero slide" id="demo" data-title="The model">
  <div class="q rv">START Hack Zurich 2026 · CST case</div>
  <h1 class="rv" style="--d:.08s">A funicular for freight: when does it pay off in Zurich?</h1>
  <dl class="meta rv" style="--d:.16s"><dt>Model</dt><dd>OpenStreetMap + OR-Tools VRPTW, 7 products</dd>
    <dt>Base</dt><dd>full costs, consolidation hub 50 km away, morning round</dd>
    <dt>Hub</dt><dd id="m-hub"></dd></dl>
</section>

<section class="slide" id="idea" data-title="The chain"><div class="col">
  <h2 class="rv">One extra step, no motorway.</h2>
  <p class="lede rv" style="--d:.1s">What is left of the saving after transhipment is the most the funicular can cost per pallet.</p></div>
  <div class="wide"><figure class="box rv" style="--d:.2s">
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
</figure></div></section>

<section class="slide" id="method" data-title="Method"><div class="wide">
  <h2 class="rv">How we built it.</h2>
  <div class="mgrid stag">
    <div class="mcard"><div class="tag">Demand</div><b>OpenStreetMap</b><span>every real stop, 7 products</span></div>
    <div class="mcard"><div class="tag">Rounds</div><b>OR-Tools VRPTW</b><span>time windows, capacity, mixed fleet</span></div>
    <div class="mcard"><div class="tag">Streets</div><b>OSRM</b><span>each round on the real road network</span></div>
    <div class="mcard"><div class="tag">Costs</div><b>CST Data Pack</b><span>full costs, market wages</span></div>
    <div class="mcard"><div class="tag">Climate</div><b>mobitool v3.1</b><span>life-cycle CO₂ per vehicle</span></div>
    <div class="mcard"><div class="tag">Rules</div><b>Swiss law</b><span>night ban, driving time, GDP</span></div>
  </div></div></section>

<!-- 1 MAP: centre stage, nothing written over it -->
<section class="col chapter slide" id="map" data-title="Map"><div class="num rv">01</div><div class="q rv">Map</div>
  <h2 class="rv" style="--d:.08s">Every round, on real streets.</h2></section>
<section class="slide mapslide"><div class="wide"><figure class="box rv" id="mapfig">
  <div class="ctrls" id="tm-prod"><span class="lab">Product</span></div>
  <div class="ctrls" id="tm-hub"><span class="lab">Hub site</span></div>
  <div class="cst-tourmap"><div class="tm-map" id="tm-map"></div><div class="tm-list" id="tm-list"></div></div>
</figure></div></section>

<!-- 2 MARGIN -->
<section class="col chapter slide" id="margin" data-title="Margin"><div class="num rv">02</div><div class="q rv">Margin</div>
  <h2 class="rv" style="--d:.08s">How much can the funicular cost?</h2>
  <p class="lede rv" style="--d:.16s">Move any assumption. The margin updates at once.</p></section>
<section class="slide fit"><div class="wide"><div class="box rv"><iframe class="whatif" id="wf" src="whatif_en.html?embed" title="Margin with adjustable assumptions"></iframe></div></div></section>

<!-- 3 HANDLING: the chart stays, the scenarios change as you scroll -->
<section class="col chapter slide" id="handling" data-title="Handling"><div class="num rv">03</div><div class="q rv">Handling costs</div>
  <h2 class="rv" style="--d:.08s">From container to van.</h2>
  <p class="lede rv" style="--d:.16s">Two moves per pallet, done by people.</p></section>
<div class="scrolly">
  <div class="stage"><figure class="box grow" id="hafig">
    <div class="ctrls" id="ha-scen"><span class="lab">Scenario</span></div>
    <div id="ha-sliders"></div>
    <div style="margin-top:14px" id="ha-bars"></div>
    <div class="legend" id="ha-leg"></div>
    <div class="tiles" style="margin:18px 0 0" id="ha-tiles"></div>
  </figure></div>
  <div class="steps">
    <div class="step" data-act="ha-base"><div class="card"><div class="tag">Base</div><h3>The base case.</h3>
      <p><b data-v="move"></b> min per move · <b data-v="wage"></b> CHF/h</p></div></div>
    <div class="step" data-act="ha-opt"><div class="card"><div class="tag good">Optimistic</div><h3>Everything goes well.</h3></div></div>
    <div class="step" data-act="ha-pes"><div class="card"><div class="tag bad">Pessimistic</div><h3>Everything goes badly.</h3></div></div>
    <div class="step" data-act="ha-origin"><div class="card"><div class="tag">+ loading at origin</div><h3>One more move.</h3></div></div>
  </div>
</div>
<div class="hidden" id="ha-answer"></div>

<!-- 4 TIMES -->
<section class="col chapter slide" id="times" data-title="Times"><div class="num rv">04</div><div class="q rv">Transport times</div>
  <h2 class="rv" style="--d:.08s">Slower in the morning. Faster all day.</h2></section>
<div class="scrolly">
  <div class="stage"><figure class="box grow" id="tifig">
    <div class="ctrls" id="ti-km"><span class="lab">Station distance</span></div>
    <div id="ti-bars"></div>
    <div class="legend" id="ti-leg"></div>
  </figure></div>
  <div class="steps">
    <div class="step" data-act="ti-truck"><div class="card"><div class="tag truck">Direct truck</div><h3>Motorway, then city.</h3></div></div>
    <div class="step" data-act="ti-cst"><div class="card"><div class="tag cst">CST chain</div><h3>Funicular, hub, last mile.</h3></div></div>
    <div class="step" data-act="ti-near"><div class="card"><div class="tag">Station closer</div><h3>The gap narrows.</h3></div></div>
    <div class="step" data-act="ti-far"><div class="card"><div class="tag">Station farther</div><h3>The gap grows.</h3></div></div>
    <div class="step" data-act="ti-base"><div class="card"><div class="tag">Base · 50 km</div><h3>Slower in the morning.</h3></div></div>
  </div>
</div>
<section class="slide"><div class="wide"><div class="grid3 stag bigverdict" id="ti-verdict"></div></div>
  <div class="hidden" id="ti-text"></div></section>

<!-- 5 RULES + EMISSIONS -->
<section class="col chapter slide" id="rules-s" data-title="Rules"><div class="num rv">05</div><div class="q rv">Rules and emissions</div>
  <h2 class="rv" style="--d:.08s">Every rule is a constraint.</h2></section>
<section class="slide fit"><div class="wide"><figure class="box rv"><div class="tbl lock slim"><table class="stag" id="rules"></table></div></figure></div></section>
<div class="scrolly">
  <div class="stage"><figure class="box grow" id="cofig">
    <div class="tiles stag" id="co2-tiles"></div>
    <div class="sub">CO₂ per day by product (kg CO₂-eq)</div>
    <div id="co2-bars"></div>
    <div class="legend"><span><span class="sw" style="background:#4f5559"></span>Direct diesel truck</span><span><span class="sw" style="background:#7a9a2e"></span>CST chain (electric last mile)</span></div>
  </figure></div>
  <div class="steps">
    <div class="step" data-act="co-truck"><div class="card"><div class="tag diesel">Direct truck</div><h3>Diesel, the whole way.</h3></div></div>
    <div class="step" data-act="co-cst"><div class="card"><div class="tag olive">CST chain</div><h3>Electric from the hub.</h3></div></div>
    <div class="step" data-act="co-tiles"><div class="card"><div class="tag olive">Added up</div><h3>Per day, per year.</h3></div></div>
  </div>
</div>

<!-- 6 SHIFTS -->
<section class="col chapter slide" id="shifts" data-title="Shifts"><div class="num rv">06</div><div class="q rv">Vehicles, staff and shifts</div>
  <h2 class="rv" style="--d:.08s">Who drives, and when.</h2></section>
<section class="slide fit"><div class="wide"><figure class="box rv grow">
  <div class="ctrls" id="sh-mode"><span class="lab">Fleet</span></div>
  <div class="lock tall">
  <div class="chart" id="sh-gantt"></div>
  <div class="legend" id="sh-leg"></div>
  <div class="tbl" style="margin-top:22px"><table class="stag" id="sh-table"></table></div>
  </div>
  <div class="hidden" id="sh-text"></div>
</figure></div></section>

<!-- 7 PARTNERS -->
<section class="col chapter slide" id="partners-s" data-title="Partners"><div class="num rv">07</div><div class="q rv">Partners and technologies</div>
  <h2 class="rv" style="--d:.08s">Who already carries these goods.</h2></section>
<section class="slide fit"><div class="wide"><div class="lock pad"><div class="partners stag slimp" id="partners"></div></div></div></section>
<section class="slide fit"><div class="col">
  <h3 class="rv">Technologies</h3>
  <div class="tbl rv lock"><table class="stag" id="tech"></table></div>
</div></section>
<footer class="dend col rv slide" data-title="Team"><div class="q">The team · START Hack Zurich 2026</div>
  <div class="team stag">
    <div><b>Alberto Cardini</b><span>ETH Zurich</span></div>
    <div><b>Gabriele Lulli</b><span>PoliMi</span></div>
    <div><b>Davide Meta</b><span>PoliMi</span></div>
    <div><b>Marco Zirilli</b><span>ETH Zurich</span></div>
  </div></footer>
<div class="tip" id="tip"></div>
"""

SLIDES_CSS = r"""
/* ===== slides: every block fills the screen, snap, chapter dots, anchored charts with scrolling cards ===== */
html { scroll-snap-type: y proximity; }
.slide { min-height: calc(100vh - 64px); display: flex; flex-direction: column; justify-content: center;
  scroll-snap-align: start; scroll-margin-top: 64px; padding: 40px 0; }
.slide.fit { min-height: 0; padding: 70px 0; }
.slide.short { min-height: 50vh; }
.slide > .wide, .slide > .col { width: 100%; }
#idea .wide { margin-top: 30px; }
.chapter.slide { padding-top: 40px; }
.dend.slide { min-height: 70vh; }
/* chapter dots on the right */
.ddots { position: fixed; right: 22px; top: 50%; transform: translateY(-50%); z-index: 900; display: flex; flex-direction: column; gap: 12px; }
.ddots a { position: relative; width: 9px; height: 9px; border-radius: 50%; background: #cfccc1; display: block; transition: background .25s, transform .25s; }
.ddots a.on { background: var(--accent); transform: scale(1.35); }
.ddots a span { position: absolute; right: 18px; top: 50%; transform: translateY(-50%); font: 11px var(--mono); white-space: nowrap;
  color: var(--text-2); opacity: 0; transition: opacity .2s; pointer-events: none; }
.ddots a:hover span, .ddots a.on span { opacity: 1; }
.dhint { position: fixed; left: 50%; bottom: 18px; transform: translateX(-50%); z-index: 900; font: 11px var(--mono); letter-spacing: .08em;
  text-transform: uppercase; color: var(--text-2); background: rgba(245, 244, 239, .9); padding: 6px 12px; border-radius: 999px;
  transition: opacity .5s; }
.dhint.off { opacity: 0; pointer-events: none; }
/* anchored chart + cards that scroll */
.scrolly { position: relative; max-width: 1260px; margin: 0 auto; padding: 0 24px; display: grid; grid-template-columns: 330px 1fr; gap: 36px; }
.scrolly .stage { grid-column: 2; grid-row: 1; position: sticky; top: 76px; height: calc(100vh - 92px); display: flex; align-items: center; z-index: 1; }
.scrolly .stage > figure { width: 100%; max-height: 100%; overflow: hidden; }
.scrolly .steps { grid-column: 1; grid-row: 1; padding: 22vh 0 30vh; z-index: 2; }
.scrolly .step { min-height: 78vh; display: flex; align-items: center; scroll-snap-align: center; }
.step .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 20px 22px 18px;
  box-shadow: 0 10px 34px rgba(0, 0, 0, .08); opacity: .35; transform: translateY(10px); transition: opacity .45s, transform .45s var(--ease), border-color .45s; }
.step.on .card { opacity: 1; transform: none; border-color: #c9c6bb; }
.step .card h3 { font: 400 27px/1.15 var(--serif); margin: 8px 0 10px; }
.step .card p { font-size: 17px; line-height: 1.55; margin: 0; }
.tag { font: 11.5px var(--mono); text-transform: uppercase; letter-spacing: .07em; color: var(--text-2); }
.tag.cst { color: var(--accent); } .tag.truck { color: #f47230; } .tag.good { color: var(--good); } .tag.bad { color: var(--bad); }
.tag.olive { color: #55701f; } .tag.diesel { color: #4f5559; }
/* map: full-width stage, cards over its left side */
.scrolly.over { grid-template-columns: 1fr; }
.scrolly.over .stage { grid-column: 1; }
.scrolly.over .steps { grid-column: 1; width: 360px; margin-left: 22px; pointer-events: none; }
.scrolly.over .step .card { pointer-events: auto; }
.scrolly.over .cst-tourmap .tm-map, .scrolly.over .cst-tourmap .tm-list { height: calc(100vh - 230px); max-height: none; }
.scrolly.over .cst-tourmap { grid-template-columns: 3fr 1fr; }
.scrolly.over #tm-map { margin-left: 0; }
/* the cards point at a part of the chart: the rest fades */
#tifig .hrow, #cofig .hrow, #co2-bars, #co2-tiles { transition: opacity .5s; }
[data-hl="truck"] #ti-bars .hrow:nth-child(even), [data-hl="truck"] #co2-bars .hrow:nth-child(even),
[data-hl="cst"] #ti-bars .hrow:nth-child(odd), [data-hl="cst"] #co2-bars .hrow:nth-child(odd) { opacity: .16; }
[data-hl="truck"] #co2-tiles, [data-hl="cst"] #co2-tiles { opacity: .35; }
[data-hl="tiles"] #co2-bars { opacity: .25; }
#hafig #ha-sliders .range { margin-bottom: 2px; }
.lock { max-height: calc(100vh - 150px); overflow-y: auto; scrollbar-width: thin; scroll-behavior: smooth; }
.lock.tall { max-height: calc(100vh - 215px); padding-right: 8px; }
.lock.pad { padding: 4px 8px 10px 4px; margin: -4px -8px 0 -4px; }
.shtext { margin: 22px 0 6px; font-size: 17px; line-height: 1.6; max-width: 900px; }
.card.ans p { font-size: 17px; }

/* hook (dark, one idea and one number per slide), method grid, map centre stage, less text */
.hidden { display: none !important; }
.hook { background: #121212; color: #fff; }
.hook .q { color: #9a9a95; }
.hook h1 { font-size: clamp(56px, 8vw, 120px); line-height: 1.02; margin: 14px 0 26px; color: #fff; }
.hook .hn { font: 400 clamp(110px, 16vw, 230px)/1 var(--serif); letter-spacing: -.03em; color: #f6c445; margin: 6px 0 18px; }
.hook .hn small { font-size: .24em; color: #9a9a95; margin-left: 14px; letter-spacing: 0; }
.hook .hsub { font-size: clamp(20px, 2vw, 28px); line-height: 1.4; color: #c9c9c4; max-width: 780px; margin: 0; }
.hook .hsub b { color: #fff; font-weight: 400; }
.lede, .chapter p.lede { font-size: clamp(20px, 1.8vw, 26px); line-height: 1.4; color: var(--text-2); }
#idea h2, #method h2 { font-size: clamp(36px, 4vw, 56px); line-height: 1.1; margin: 0 0 14px; }
.mgrid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 30px; }
.mcard { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 22px 22px 20px; }
.mcard b { display: block; font: 400 30px/1.15 var(--serif); margin: 10px 0 6px; }
.mcard span { font: 13px/1.5 var(--mono); color: var(--text-2); }
@media (max-width: 900px) { .mgrid { grid-template-columns: 1fr 1fr; } }
.mapslide { padding: 12px 0; }
.mapslide .cst-tourmap { grid-template-columns: 3.2fr 1fr; }
.mapslide .cst-tourmap .tm-map, .mapslide .cst-tourmap .tm-list { height: calc(100vh - 190px); max-height: none; }
.slim th:nth-child(3), .slim td:nth-child(3) { display: none; }
.slimp .partner > div:not(.k):not(.how), .slimp .partner .src { display: none; }
.slimp .partner .how { border-top: 0; margin-top: 6px; padding-top: 0; }
.bigverdict .verdict { padding: 24px 26px; }
.bigverdict .verdict p { display: none; }
.bigverdict .verdict .v { font-size: clamp(48px, 5vw, 72px); margin: 12px 0 2px; }
.step .card h3 { margin-bottom: 0; }
.step .card p { margin-top: 10px; }
.scrolly .tiles { gap: 10px; } .scrolly .tile { padding: 12px 14px; }
.scrolly .tile .v { font-size: 27px; white-space: nowrap; } .scrolly .tile .d { font-size: 11px; }
@media (max-width: 900px) {
  html { scroll-snap-type: none; }
  .scrolly { display: block; } .scrolly .stage { position: relative; top: 0; height: auto; }
  .scrolly .steps, .scrolly.over .steps { width: auto; margin: 0; padding: 20px 0; } .scrolly .step { min-height: 0; margin-bottom: 14px; }
  .step .card { opacity: 1; transform: none; } .ddots, .dhint { display: none; }
}
"""

SLIDES_JS = r"""
// ===== slides: steps that drive the anchored charts, chapter dots, arrow keys
(() => {
  const V = { hub: base.hub.name, km: base.x, phCst: B.pharmacy.routes_cst.length, phRoad: B.pharmacy.routes_road.length,
    phStops: B.pharmacy.stops, foodCst: B.food.routes_cst.length, foodStops: B.food.stops,
    move: fmt(K.min_per_move, 1), unload: fmt(K.unload_min, 1), wage: fmt(K.staff_h, 2),
    phShips: fmt(B.restock.pharmacy.ships), phLead: fmt(B.restock.pharmacy.lead), phMissed: fmt(B.restock.pharmacy.unserved),
    allShips: fmt(B.restock.pharmacy.ships + B.restock.auto_parts.ships), deadline: fmt(K.deadline_h) };
  document.querySelectorAll("[data-v]").forEach(el => el.textContent = V[el.dataset.v]);
  const click = sel => { const b = document.querySelector(sel); if (b) b.click(); };
  const hl = (id, v) => $(id).dataset.hl = v || "";
  const mapShow = (k, chain) => { mapOn = true; click(`#tm-prod button[data-k="${k}"]`); if (chain) click(`#tm-list [data-chain="${chain}"]`); };
  const km = which => { const bs = [...document.querySelectorAll("#ti-km button")];
    (which === "first" ? bs[0] : which === "last" ? bs.at(-1) : bs.find(b => b.dataset.k === "50") || bs[0]).click(); };
  const ACT = {
    "map-cst": () => mapShow("pharmacy"), "map-truck": () => mapShow("pharmacy", "Direct truck"),
    "map-food": () => mapShow("food"), "map-free": () => {},
    "ha-base": () => click('#ha-scen button[data-k="base"]'), "ha-opt": () => click('#ha-scen button[data-k="opt"]'),
    "ha-pes": () => click('#ha-scen button[data-k="pes"]'), "ha-origin": () => click('#ha-scen button[data-k="origin"]'),
    "ti-truck": () => { km("base"); hl("tifig", "truck"); }, "ti-cst": () => { km("base"); hl("tifig", "cst"); },
    "ti-near": () => { hl("tifig"); km("first"); }, "ti-far": () => { hl("tifig"); km("last"); }, "ti-base": () => { hl("tifig"); km("base"); },
    "co-truck": () => hl("cofig", "truck"), "co-cst": () => hl("cofig", "cst"), "co-tiles": () => hl("cofig", "tiles"),
  };
  let last = null;
  const so = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting || e.target === last) return;
    last = e.target;
    e.target.parentNode.querySelectorAll(".step").forEach(s => s.classList.toggle("on", s === e.target));
    (ACT[e.target.dataset.act] || (() => {}))();
  }), { rootMargin: "-45% 0px -45% 0px" });
  document.querySelectorAll(".step").forEach(s => so.observe(s));

  // chapter dots
  const chapters = [...document.querySelectorAll("[data-title]")], dots = $("ddots");
  dots.innerHTML = chapters.map((c, i) => `<a href="#" data-i="${i}"><span>${c.dataset.title}</span></a>`).join("");
  const dl = [...dots.children];
  dl.forEach((a, i) => a.onclick = e => { e.preventDefault(); chapters[i].scrollIntoView({ behavior: "smooth" }); });
  const hint = $("dhint");
  addEventListener("scroll", () => {
    let cur = 0; chapters.forEach((c, i) => { if (c.getBoundingClientRect().top < innerHeight * 0.5) cur = i; });
    dl.forEach((a, i) => a.classList.toggle("on", i === cur));
    hint.classList.toggle("off", scrollY > 80);
  }, { passive: true });

  // arrow keys / page keys / space: next or previous slide or step
  const stops = () => [...document.querySelectorAll(".slide, .step")].map(el => {
    const r = el.getBoundingClientRect();
    return el.classList.contains("step") ? r.top + scrollY + r.height / 2 - innerHeight / 2 : r.top + scrollY - 64;
  }).sort((a, b) => a - b);
  addEventListener("keydown", e => {
    if ((e.target.closest && e.target.closest("input, textarea, select, iframe")) || e.metaKey || e.ctrlKey || e.altKey) return;
    const down = ["ArrowDown", "PageDown", " "].includes(e.key) && !e.shiftKey, up = ["ArrowUp", "PageUp"].includes(e.key) || (e.key === " " && e.shiftKey);
    if (!down && !up) return;
    e.preventDefault();
    const box = [...document.querySelectorAll(".lock")].find(b => { const r = b.getBoundingClientRect();
      return b.scrollHeight > b.clientHeight + 4 && r.top < innerHeight * 0.6 && r.bottom > innerHeight * 0.4; });
    if (box && (down ? box.scrollTop + box.clientHeight < box.scrollHeight - 4 : box.scrollTop > 4)) {
      box.scrollBy({ top: (down ? 1 : -1) * box.clientHeight * 0.75, behavior: "smooth" }); return;   // the frame stays, the chart scrolls
    }
    const y = scrollY, s = stops();
    let to = down ? s.find(v => v > y + 8) : [...s].reverse().find(v => v < y - 8);
    if (to !== undefined && Math.abs(to - y) > innerHeight * 1.05) to = y + (down ? 1 : -1) * innerHeight * 0.8;   // tall slide: walk through it
    if (to !== undefined) scrollTo({ top: Math.max(0, to), behavior: "smooth" });
  });
})();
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
    el.querySelectorAll(".tile .v, .verdict .v, .hn [data-v]").forEach(countUp);
    if (el.matches(".hn[data-v]")) countUp(el);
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
    ("</style>\n</head>", DECK_CSS + SLIDES_CSS + LIGHT_CSS + "</style>\n</head>"),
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
    ('{ "Catena CST": cst, "Camion diretto": tourChain(k, "routes_road", exit) }',
     '{ "CST chain": cst, "Direct truck": tourChain(k, "routes_road", exit) }'),
    ('const ZONE = { "city edge": "margine della città", "inner city": "centro", "periphery": "periferia" };',
     'const ZONE = { "city edge": "city edge", "inner city": "inner city", "periphery": "periphery" };'),
    # map: tours appear one after the other (only the order in time changes)
    ("  function paint(ch, sel) {\n    if (layer) layer.remove();",
     "  let GEN = 0;\n  function paint(ch, sel) {\n    const gen = ++GEN, slow = sel == null;\n    if (layer) layer.remove();"),
    ("    order.forEach(i => {\n      const t = ch.tours[i]",
     "    order.forEach((i, n) => setTimeout(() => { if (gen !== GEN) return;\n      const t = ch.tours[i]"),
    ("    });\n    ch.hubs.forEach(h => {", "    }, slow ? 150 + n * 110 : 0));\n    ch.hubs.forEach(h => {"),
    ('tmRender(true); });\ntmRender();',
     'tmRender(true); });\nlet mapOn = false;\nconst startMap = () => { if (!mapOn) { mapOn = true; tmRender(); } };'),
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
    ('let rt; addEventListener("resize"', DECK_JS + SLIDES_JS + 'let rt; addEventListener("resize"'),
    ("scrollWheelZoom: true", "scrollWheelZoom: false"),   # the wheel scrolls the slides, not the map
]


# ============================================================================ product app (out/app.html)
I = {  # 16 px line icons
    "twin": '<path d="M2 12h4l3-8 4 16 3-8h6"/>',
    "map": '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14"/>',
    "margin": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "handling": '<path d="M3 7h13v10H3zM16 10h3l2 3v4h-5M7 20a2 2 0 1 0 0-.1M18 20a2 2 0 1 0 0-.1"/>',
    "times": '<path d="M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z"/>',
    "rules": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3z"/>',
    "shifts": '<path d="M3 6h10M3 12h16M3 18h7"/>',
    "partners": '<path d="M8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM17 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM2 20c0-3 3-5 6-5s6 2 6 5M14 15c1-.6 2-1 3-1 3 0 5 2 5 5"/>',
}
NAV = [("map", "Map"), ("twin", "Digital twin"), ("margin", "Margin"), ("handling", "Handling"), ("times", "Times"),
       ("rules", "Rules & CO₂"), ("shifts", "Shifts"), ("partners", "Partners")]
SIDE = "".join(f'<a href="#{k}" data-nav="{k}"><svg viewBox="0 0 24 24">{I[k]}</svg>{t}</a>' for k, t in NAV)

APP_BODY = r"""<body class="app">
<aside class="side">
  <a class="sbrand" href="#map">CST <span>×</span> Zurich</a>
  <div class="ssub">Freight funicular model</div>
  <nav>""" + SIDE + r"""</nav>
  <div class="sfoot">Alberto Cardini<br>Gabriele Lulli<br>Davide Meta<br>Marco Zirilli<br><span>ETH Zurich · PoliMi</span></div>
</aside>
<main class="main">
  <header class="bar"><div><div class="crumb" id="crumb"></div><h1 id="vtitle"></h1></div>
    <div class="chips"><span class="chip2">Hub <b id="d-hub"></b></span><span class="chip2">Consolidation <b>50 km</b></span>
      <span class="chip2">Base <b>full costs</b></span></div></header>

  <div class="hidden"><span id="d-stops"></span><span id="d-funi"></span><span id="m-hub"></span></div>

  <section class="view" id="v-map" data-title="Map" data-sub="Morning rounds by product. Hover a stop, click a round.">
    <figure class="box mapbox">
      <div class="ctrls" id="tm-prod"><span class="lab">Product</span></div>
  <div class="ctrls" id="tm-hub"><span class="lab">Hub site</span></div>
      <div class="cst-tourmap"><div class="tm-map" id="tm-map"></div><div class="tm-list" id="tm-list"></div></div>
    </figure>
  </section>

  <section class="view" id="v-twin" data-title="Digital twin" data-sub="The morning rounds minute by minute, in four scenarios.">
    <div class="box twinbox"><iframe class="twin" id="tw" data-src="twin_en.html?embed" title="Last-mile digital twin"></iframe></div>
  </section>

  <section class="view" id="v-margin" data-title="Margin" data-sub="Move an assumption, the margin updates at once.">
    <div class="box"><iframe class="whatif" id="wf" src="whatif_en.html?embed" title="Margin with adjustable assumptions"></iframe></div>
  </section>

  <section class="view" id="v-handling" data-title="Handling" data-sub="Cost of moving a pallet from container to van.">
    <figure class="box">
      <div class="ctrls" id="ha-scen"><span class="lab">Scenario</span></div>
      <div id="ha-sliders"></div>
      <div style="margin-top:16px" id="ha-bars"></div>
      <div class="legend" id="ha-leg"></div>
      <div class="tiles" style="margin:20px 0 0" id="ha-tiles"></div>
    </figure>
    <div class="note2" id="ha-answer"></div>
  </section>

  <section class="view" id="v-times" data-title="Times" data-sub="Minutes per pallet, from the station to the door.">
    <figure class="box">
      <div class="ctrls" id="ti-km"><span class="lab">Station distance</span></div>
      <div id="ti-bars"></div>
      <div class="legend" id="ti-leg"></div>
    </figure>
    <div class="grid3 verdicts" id="ti-verdict"></div>
    <div class="hidden" id="ti-text"></div>
  </section>

  <section class="view" id="v-rules" data-title="Rules & CO₂" data-sub="Every rule is a constraint of the model.">
    <figure class="box"><div class="tbl"><table class="slim" id="rules"></table></div></figure>
    <figure class="box">
      <div class="tiles" id="co2-tiles"></div>
      <div class="sub">CO₂ per day by product (kg CO₂-eq)</div>
      <div id="co2-bars"></div>
      <div class="legend"><span><span class="sw" style="background:#4f5559"></span>Direct diesel truck</span><span><span class="sw" style="background:#7a9a2e"></span>CST chain (electric last mile)</span></div>
    </figure>
  </section>

  <section class="view" id="v-shifts" data-title="Shifts" data-sub="One bar per vehicle, plus hub staff.">
    <figure class="box">
      <div class="ctrls" id="sh-mode"><span class="lab">Fleet</span></div>
      <div class="chart" id="sh-gantt"></div>
      <div class="legend" id="sh-leg"></div>
      <div class="tbl" style="margin-top:22px"><table id="sh-table"></table></div>
    </figure>
    <div class="hidden" id="sh-text"></div>
  </section>

  <section class="view" id="v-partners" data-title="Partners" data-sub="Who carries these goods today, and what CST offers.">
    <div class="partners slimp" id="partners"></div>
    <figure class="box"><div class="ptitle">Technologies</div><div class="tbl"><table id="tech"></table></div></figure>
  </section>
</main>
<div class="tip" id="tip"></div>
"""

APP_CSS = LIGHT_CSS + r"""
/* ===== product app: sidebar, views, panels (same look as the pitch) ===== */
body.app { display: grid; grid-template-columns: 236px minmax(0, 1fr); min-height: 100vh; font-size: 16px; }
.hidden { display: none !important; }
.side { position: sticky; top: 0; height: 100vh; background: var(--card); border-right: 1px solid var(--line);
  padding: 22px 14px 18px; display: flex; flex-direction: column; }
.sbrand { font: 24px var(--serif); color: var(--text); text-decoration: none; padding: 0 10px; }
.sbrand span { color: var(--accent); }
.ssub { font: 11px var(--mono); text-transform: uppercase; letter-spacing: .08em; color: var(--text-2); padding: 4px 10px 22px; }
.side nav { display: flex; flex-direction: column; gap: 2px; }
.side nav a { display: flex; align-items: center; gap: 11px; padding: 9px 10px; border-radius: 10px; color: var(--text-2);
  text-decoration: none; font: 14px/1.2 var(--mono); transition: background .15s, color .15s; }
.side nav a svg { width: 17px; height: 17px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; flex: none; }
.side nav a:hover { background: var(--bg-hover); color: var(--text); }
.side nav a.on { background: #161616; color: #fff; }
.sfoot { margin-top: auto; font: 10.5px/1.7 var(--mono); color: var(--text-2); padding: 0 10px; }
.sfoot span { color: #9a9a95; }
.main { padding: 22px 34px 60px; max-width: 1440px; width: 100%; }
.bar { display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap; margin-bottom: 20px;
  padding-bottom: 16px; border-bottom: 1px solid var(--line); }
.crumb { font: 11.5px var(--mono); text-transform: uppercase; letter-spacing: .08em; color: var(--text-2); }
.bar h1 { font-size: 36px; margin: 4px 0 0; letter-spacing: -.01em; }
.chips { display: flex; gap: 8px; flex-wrap: wrap; }
.chip2 { font: 12px var(--mono); color: var(--text-2); background: var(--card); border: 1px solid var(--line); border-radius: 999px; padding: 5px 12px; }
.chip2 b { color: var(--text); font-weight: 600; }
.view { display: none; animation: vin .35s ease; }
.view.on { display: block; }
@keyframes vin { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
.view > figure, .view > .box, .view > .panel, .view > .grid3, .view > .partners, .view > .kpis, .view > .mods { margin: 0 0 18px; }
.view figure.box, .panel { padding: 18px 20px 16px; }
.ptitle { font: 11.5px var(--mono); text-transform: uppercase; letter-spacing: .08em; color: var(--text-2); margin: 0 0 12px; }
.mapbox .cst-tourmap { grid-template-columns: 3.2fr 1fr; }
.mapbox .cst-tourmap .tm-map, .mapbox .cst-tourmap .tm-list { height: calc(100vh - 220px); min-height: 460px; max-height: none; }
iframe.whatif { height: 1100px; }
.twinbox { padding: 16px; }
iframe.twin { display: block; width: 100%; border: 0; height: calc(100vh - 168px); min-height: 600px; }
.note2 { font-size: 15.5px; line-height: 1.55; color: var(--text-2); border-left: 3px solid var(--accent); padding: 2px 0 2px 14px; max-width: 900px; }
.verdicts .verdict p { display: none; }
.verdicts .verdict .v { font-size: 46px; margin: 10px 0 0; }
.slim th:nth-child(3), .slim td:nth-child(3) { display: none; }
.slimp .partner > div:not(.k):not(.how), .slimp .partner .src { display: none; }
.slimp .partner .how { border-top: 0; margin-top: 6px; padding-top: 0; }
@media (max-width: 820px) {
  body.app { grid-template-columns: 1fr; }
  .side { position: static; height: auto; } .side nav { flex-direction: row; flex-wrap: wrap; } .sfoot { display: none; }
  .main { padding: 18px 16px 50px; } .mapbox .cst-tourmap { grid-template-columns: 1fr; }
}
"""

APP_JS = r"""
// ===== product app: one view at a time, chosen from the sidebar (#hash)
(() => {
  const views = [...document.querySelectorAll(".view")], links = [...document.querySelectorAll(".side nav a")];
  function go(id) {
    if (!views.some(v => v.id === "v-" + id)) id = "map";
    const view = $("v-" + id);
    views.forEach(v => v.classList.toggle("on", v === view));
    links.forEach(a => a.classList.toggle("on", a.dataset.nav === id));
    $("vtitle").textContent = view.dataset.title; $("crumb").textContent = view.dataset.sub;
    document.title = view.dataset.title + " · CST × Zurich";
    if (id === "map") startMap();
    if (id === "twin" && !$("tw").src) $("tw").src = $("tw").dataset.src;   // loaded when first shown, so its map has a size
    if (id === "shifts") shRender();          // the chart takes the width of its panel, measurable only once shown
    scrollTo(0, 0);
  }
  addEventListener("hashchange", () => go(location.hash.slice(1)));
  go(location.hash.slice(1));
})();
"""

_SKIP = {"</style>\n</head>", 'let rt; addEventListener("resize"', "scrollWheelZoom: true", "<title>CST Zurigo – il modello</title>"}
APP_PAIRS = [pq for pq in STORY_PAIRS if pq[0] not in _SKIP] + [
    ("<title>CST Zurigo – il modello</title>", "<title>CST × Zurich</title>"),
    ("</style>\n</head>", APP_CSS + "</style>\n</head>"),
    ('let rt; addEventListener("resize"', APP_JS + 'let rt; addEventListener("resize"'),
]


# ============================================================================ hook: two slides before the demo (out/hook.html)
HOOK = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CST × Zurich</title>
<style>
:root { --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace; --dim: #8d8d88; --line: #2a2a28; }
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; background: #0e0e0d; color: #f5f4ef; overscroll-behavior: none; }
body { font-family: var(--serif); -webkit-font-smoothing: antialiased; }
/* the two slides sit side by side: a two-finger swipe, the arrows or a clicker move between them */
.deck { display: flex; height: 100vh; overflow-x: auto; overflow-y: hidden; scroll-snap-type: x mandatory;
  overscroll-behavior-x: contain; scrollbar-width: none; }
.deck::-webkit-scrollbar { display: none; }
.slide { flex: 0 0 100vw; height: 100vh; scroll-snap-align: start; display: flex; flex-direction: column;
  justify-content: center; padding: 6vh 8vw 0; position: relative; }
.eye { font: 13px var(--mono); text-transform: uppercase; letter-spacing: .14em; color: var(--dim); margin-bottom: 2.4vh; }
h1 { font-weight: 400; font-size: clamp(44px, 6.6vw, 104px); line-height: 1.02; letter-spacing: -.025em; margin: 0; max-width: 15ch; }
.sub { font-size: clamp(19px, 1.7vw, 27px); line-height: 1.4; color: #c9c8c2; max-width: 46ch; margin: 3vh 0 0; }
.nums { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 3vw; margin-top: 7vh; max-width: 1180px;
  border-top: 1px solid var(--line); padding-top: 3.2vh; }
.n b { display: block; font-weight: 400; font-size: clamp(40px, 5vw, 80px); line-height: 1; letter-spacing: -.02em;
  font-variant-numeric: tabular-nums; white-space: nowrap; }
.n b i { font-style: normal; }
.n b small { font-size: .42em; letter-spacing: 0; margin-left: .15em; color: #c9c8c2; }
.n span { display: block; font: 13.5px/1.5 var(--mono); color: var(--dim); margin-top: 1.3vh; max-width: 30ch; }
.n.go b { color: #7bd88f; }
.line { font-size: clamp(18px, 1.5vw, 24px); color: #c9c8c2; margin: 5vh 0 0; max-width: 60ch; }
.line b { color: #f5f4ef; font-weight: 400; }
sup { font: 10px var(--mono); color: var(--dim); margin-left: 2px; }
.src { position: absolute; left: 8vw; right: 8vw; bottom: 3.2vh; font: 11px/1.7 var(--mono); color: #6f6f6a;
  display: flex; flex-wrap: wrap; gap: 4px 22px; }
.src a { color: inherit; text-decoration: none; border-bottom: 1px solid #3a3a37; }
.src a:hover { color: #c9c8c2; }
.count { position: fixed; right: 3vw; top: 3.4vh; font: 12px var(--mono); color: #5d5d59; letter-spacing: .1em; }
/* reveal on entering a slide */
.rv { opacity: 0; transform: translateY(18px); transition: opacity .7s ease, transform .7s cubic-bezier(.2, .7, .2, 1); transition-delay: var(--d, 0s); }
.on .rv { opacity: 1; transform: none; }
@media (prefers-reduced-motion: reduce) { .rv { transition: none; opacity: 1; transform: none; } }
</style>
</head>
<body>
<main class="deck" id="deck">

<section class="slide" aria-label="Today">
  <div class="eye rv">Zurich · today</div>
  <h1 class="rv" style="--d:.08s">One or two deliveries a day.</h1>
  <p class="sub rv" style="--d:.18s">Galexis already runs a top supply chain: ordered yesterday, delivered today<sup>1</sup>,
    up to twice a day<sup>2</sup>. A diesel truck from 50&nbsp;km cannot pay for a trip with a few packs.</p>
  <div class="nums rv" style="--d:.3s">
    <div class="n"><b>2/3</b><span>of Swiss pharmacies supplied every day by Galexis<sup>1</sup></span></div>
    <div class="n"><b>450'000</b><span>packs a day from two automated centres<sup>1</sup></span></div>
    <div class="n"><b>99%</b><span>of medicines available within one day<sup>3</sup></span></div>
  </div>
  <div class="src">
    <a href="https://jobs.galenica.com/en/working-at-galenica/working-environments/logistics.php" target="_blank" rel="noopener">1 Galenica, Galenica Logistics, 2026</a>
    <a href="https://www.galenica.com/en/news/entries/20250521-4692779319-news.php" target="_blank" rel="noopener">2 Galenica, “A self-experiment in the logistics centre”, May 2025</a>
    <a href="https://www.galenica.com/en/news/entries/20260113-6399860776-news.php" target="_blank" rel="noopener">3 Galenica, “700 medicines are missing”, Jan 2026</a>
  </div>
</section>

<section class="slide" aria-label="With the funicular">
  <div class="eye rv">With the funicular</div>
  <h1 class="rv" style="--d:.08s">Every pharmacy within {deadline} hours.</h1>
  <div class="nums rv" style="--d:.2s">
    <div class="n"><b data-to="{ph_ships}">{ph_ships}</b><span>same-day restocks a day, in 3 waves from the city hub</span></div>
    <div class="n"><b><i data-to="{ph_lead}">{ph_lead}</i><small>min</small></b><span>from order to door, on average</span></div>
    <div class="n go"><b data-to="{ph_missed}">{ph_missed}</b><span>requests missed, across {ph_stops} pharmacies</span></div>
  </div>
  <p class="line rv" style="--d:.34s">Pharmacies first, then garages: <b>{all_ships} same-day deliveries a day</b>, a market the
    truck cannot serve. 75% of Germans call same-day delivery of pharmacy products important<sup>4</sup>.</p>
  <div class="src">
    <a href="https://www.pharmazeutische-zeitung.de/75-prozent-wollen-arzneimittellieferung-am-selben-tag-164710/" target="_blank" rel="noopener">4 Pharmazeutische Zeitung, YouGov survey for Fleetlery, Germany, n = 2123, Apr 2026</a>
    <span>Model: VRP with time windows (OR-Tools) on {ph_stops} Zurich pharmacies, OpenStreetMap, CST Data Pack costs</span>
  </div>
</section>

</main>
<div class="count" id="count">1 / 2</div>
<script>
const deck = document.getElementById("deck"), slides = [...deck.children];
let cur = -1;
function countUp(el) {   // the number runs up to its value (the value itself is already in the page)
  const to = +el.dataset.to, t0 = performance.now();
  const step = now => { const f = Math.min(1, (now - t0) / 900), e = 1 - Math.pow(1 - f, 3);
    el.textContent = Math.round(to * e).toLocaleString("de-CH"); if (f < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
function show(i) {
  if (i === cur) return; cur = i;
  slides.forEach((s, k) => s.classList.toggle("on", k === i));
  slides[i].querySelectorAll("[data-to]").forEach(countUp);
  document.getElementById("count").textContent = `${i + 1} / ${slides.length}`;
}
const go = i => deck.scrollTo({ left: Math.max(0, Math.min(slides.length - 1, i)) * deck.clientWidth, behavior: "smooth" });
deck.addEventListener("scroll", () => show(Math.round(deck.scrollLeft / deck.clientWidth)), { passive: true });
addEventListener("keydown", e => {
  if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); go(cur + 1); }
  else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); go(cur - 1); }
  else if (e.key === "f" || e.key === "F") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
});
deck.addEventListener("wheel", e => {   // a vertical scroll (mouse wheel) also moves to the next slide
  if (Math.abs(e.deltaY) > Math.abs(e.deltaX) && Math.abs(e.deltaY) > 30) { e.preventDefault(); go(cur + Math.sign(e.deltaY)); }
}, { passive: false });
addEventListener("resize", () => deck.scrollTo({ left: cur * deck.clientWidth }));
show(0);
</script>
</body>
</html>
"""


def write_hook():
    """The two hook slides: numbers from the base case (story.html), the rest from the cited sources."""
    D = json.loads(data_of("story.html"))
    base = next(c for c in D["cases"] if c["kind"] == "base")["res"]
    R = base["restock"]
    v = dict(deadline=f"{D['consts']['deadline_h']:.0f}", ph_ships=R["pharmacy"]["ships"], ph_lead=round(R["pharmacy"]["lead"]),
             ph_missed=R["pharmacy"]["unserved"], ph_stops=base["pharmacy"]["stops"],
             all_ships=R["pharmacy"]["ships"] + R["auto_parts"]["ships"])
    html = HOOK
    for k, x in v.items():
        html = html.replace("{" + k + "}", str(x))
    assert "{" not in html.split("<script>")[0].split("<body>")[1], "placeholder left"
    (OUT / "hook.html").write_text(html, encoding="utf-8")


def main():
    # what-if in English
    w = apply((MODEL / "whatif_template.html").read_text(encoding="utf-8"), WHATIF_PAIRS, "whatif")
    (OUT / "whatif_en.html").write_text(w.replace("/*DATA*/null", data_of("whatif.html"), 1), encoding="utf-8")
    t = apply((MODEL / "twin_template.html").read_text(encoding="utf-8"), TWIN_PAIRS, "twin")
    (OUT / "twin_en.html").write_text(t.replace("/*DATA*/null", data_of("twin.html"), 1), encoding="utf-8")

    # presentation: new body (same ids as story.html), translated code, then the same marks and data as story_data.py
    s = (MODEL / "story_template.html").read_text(encoding="utf-8")
    a, b = s.index("<body>"), s.index('<div class="tip" id="tip"></div>') + len('<div class="tip" id="tip"></div>')
    s = apply(s[:a] + BODY + s[b:], STORY_PAIRS, "story")
    for mark, path in (("/*TOURMAP_CSS*/", "design/tourmap.css"),):
        s = s.replace(mark, (ROOT / path).read_text(encoding="utf-8").replace("</script>", "<\\/script>"))
    (OUT / "presentation.html").write_text(s.replace("/*DATA*/null", data_of("story.html"), 1), encoding="utf-8")

    # product app: same code and data, one view per component
    s = (MODEL / "story_template.html").read_text(encoding="utf-8")
    s = apply(s[:a] + APP_BODY + s[b:], APP_PAIRS, "app")
    for mark, path in (("/*TOURMAP_CSS*/", "design/tourmap.css"),):
        s = s.replace(mark, (ROOT / path).read_text(encoding="utf-8").replace("</script>", "<\\/script>"))
    (OUT / "app.html").write_text(s.replace("/*DATA*/null", data_of("story.html"), 1), encoding="utf-8")
    write_hook()
    print("Written out/presentation.html, out/app.html, out/whatif_en.html, out/twin_en.html and out/hook.html")


if __name__ == "__main__":
    main()
