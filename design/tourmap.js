/* VISUALIZATION ONLY: see design/INTEGRATION_NOTES.md. Feed it the model's mini-hubs, tours and street geometry;
   the example page uses made-up data.

   CSTTourMap: the "delivery tours on the map" view of the jury demo (demo/app.py, Map tab), without data.
   One colour per vehicle, a dot per stop with "Tour n · stop k/N, name, arrival", grey dots for stops nobody serves,
   the hub as a black dot on a white halo, and the tour list beside the map: click a tour to highlight it.
   Needs Plotly (>= 2.35). Styles: .cst-tourmap in tourmap.css.

   CSTTourMap.draw(mapEl, listEl, chains, opts) → Promise<ctl>
     chains = { "CST e-trucks": chain, "Direct truck": chain }     one or more; a switch appears with two or more
     chain  = {
       hubs:   [{lat, lon, label: "Hub · Name", hover: "CST city hub: pallets arrive by funicular"}, ...],
               one or more (mini-hubs); `origin: {...}` is accepted for a single one
       tours:  [{ hub: 0,                                          index in hubs[] the tour leaves from (default 0)
                  path: {lat: [...], lon: [...]},                   street geometry (or just the stops, in order)
                  stops: [{lat, lon, name, arrival}],               arrival in hours (6.55) or "06:33"
                  start, end,                                       hours, for the list
                  km, eup }],                                       for the list (eup optional)
       idle:   [{lat, lon, name}],                                  optional: stops no tour serves
       summary: "101 pharmacies"                                    optional, in the list header
     }
     opts = { zoom: 11.6, center: {lat, lon}, height: 640, unitLoad: "EUP" }
   ctl.select(i | null), ctl.chain(name) */
(function () {
  const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647", "#00a3c4", "#a05a2c"];
  const INK = "#191919", OFF = "#cfd4da", IDLE = "#9aa3ad";
  const FONT = "Inter, -apple-system, Segoe UI, sans-serif";
  const hhmm = (h) => {
    if (typeof h === "string") return h;
    const m = Math.round(h * 60);
    return String(Math.floor(m / 60) % 24).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const hubsOf = (ch) => ch.hubs || (ch.origin ? [ch.origin] : []);

  function traces(ch, sel) {
    const out = [];
    if (ch.idle && ch.idle.length)
      out.push({ type: "scattermap", mode: "markers", lat: ch.idle.map((x) => x.lat), lon: ch.idle.map((x) => x.lon),
                 marker: { size: 6, color: IDLE }, hovertext: ch.idle.map((x) => esc(x.name)), hoverinfo: "text" });
    // the selected tour is drawn last, so it stays on top
    const order = ch.tours.map((_, i) => i).filter((i) => i !== sel).concat(sel == null ? [] : [sel]);
    order.forEach((i) => {
      const t = ch.tours[i], on = sel == null || sel === i, colour = on ? PALETTE[i % PALETTE.length] : OFF;
      out.push({ type: "scattermap", mode: "lines", lat: t.path.lat, lon: t.path.lon,
                 line: { color: colour, width: sel === i ? 4 : 3 }, hoverinfo: "skip" });
      out.push({ type: "scattermap", mode: "markers", lat: t.stops.map((s) => s.lat), lon: t.stops.map((s) => s.lon),
                 marker: { size: on ? 10 : 7, color: colour }, hoverinfo: "text",
                 hovertext: t.stops.map((s, k) => `<b>Tour ${i + 1} · stop ${k + 1}/${t.stops.length}</b><br>` +
                   `${esc(s.name || "stop")}` + (s.arrival != null ? `<br>arrival ${hhmm(s.arrival)}` : "")) });
    });
    const hubs = hubsOf(ch);
    out.push({ type: "scattermap", mode: "markers", lat: hubs.map((o) => o.lat), lon: hubs.map((o) => o.lon),
               marker: { size: 24, color: "white" }, hoverinfo: "skip" });
    out.push({ type: "scattermap", mode: "markers+text", lat: hubs.map((o) => o.lat), lon: hubs.map((o) => o.lon),
               marker: { size: 16, color: INK }, text: hubs.map((o) => esc(o.label || "Hub")), textposition: "top right",
               textfont: { size: 14, color: INK }, hovertext: hubs.map((o) => esc(o.hover || o.label || "")), hoverinfo: "text" });
    return out;
  }

  function list(listEl, names, current, ch, sel, unitLoad, onPick, onChain) {
    const km = ch.tours.reduce((s, t) => s + (t.km || 0), 0);
    const sw = names.length > 1 ? `<div class="tm-switch">${names.map((n) =>
      `<button data-chain="${esc(n)}" class="${n === current ? "on" : ""}">${esc(n)}</button>`).join("")}</div>` : "";
    listEl.innerHTML = sw +
      `<div class="tm-head">${hubsOf(ch).length > 1 ? hubsOf(ch).length + " hubs · " : ""}${ch.tours.length} tours · ${Math.round(km)} km${ch.summary ? " · " + esc(ch.summary) : ""}` +
      `<button class="tm-all${sel == null ? " on" : ""}">All tours</button></div>` +
      ch.tours.map((t, i) => {
        const on = sel == null || sel === i;
        return `<div class="tm-tour${on ? "" : " off"}${sel === i ? " sel" : ""}" data-i="${i}">` +
          `<span class="tm-sw" style="background:${PALETTE[i % PALETTE.length]}"></span><b>Tour ${i + 1}</b>` +
          (hubsOf(ch).length > 1 ? ` <span class="tm-hub">from ${esc(hubsOf(ch)[t.hub || 0].label || "hub " + ((t.hub || 0) + 1))}</span>` : "") +
          (t.start != null ? `<span class="tm-time">${hhmm(t.start)} → ${hhmm(t.end)}</span>` : "") +
          `<div class="tm-meta">${t.stops.length} stops` + (t.km != null ? ` · ${t.km.toFixed(1)} km` : "") +
          (t.eup != null ? ` · ${t.eup.toFixed(1)} ${unitLoad}` : "") + `</div></div>`;
      }).join("");
    listEl.querySelectorAll(".tm-tour").forEach((d) => d.addEventListener("click", () => onPick(+d.dataset.i)));
    listEl.querySelector(".tm-all").addEventListener("click", () => onPick(null));
    listEl.querySelectorAll("[data-chain]").forEach((b) => b.addEventListener("click", () => onChain(b.dataset.chain)));
  }

  function draw(mapEl, listEl, chains, opts = {}) {
    mapEl = typeof mapEl === "string" ? document.getElementById(mapEl) : mapEl;
    listEl = typeof listEl === "string" ? document.getElementById(listEl) : listEl;
    const names = Object.keys(chains);
    let current = names[0], sel = null;
    const style = navigator.onLine ? "carto-positron" : "white-bg";
    const all = names.flatMap((n) => chains[n].tours.flatMap((t) => t.stops));
    const center = opts.center || { lat: all.reduce((s, p) => s + p.lat, 0) / all.length, lon: all.reduce((s, p) => s + p.lon, 0) / all.length };
    const layout = { map: { style, center, zoom: opts.zoom || 11.6 }, height: opts.height || undefined,
                     margin: { l: 0, r: 0, t: 0, b: 0 }, showlegend: false, paper_bgcolor: "white", font: { family: FONT },
                     hoverlabel: { bgcolor: "white", bordercolor: "#d6d9dd", font: { family: FONT, size: 13, color: INK } },
                     uirevision: "keep" };                        // keeps the user's pan and zoom on every redraw
    const cfg = { displayModeBar: false, responsive: true, scrollZoom: true };
    function render() {
      const ch = chains[current];
      list(listEl, names, current, ch, sel, opts.unitLoad || "EUP",
           (i) => { sel = sel === i ? null : i; render(); },
           (n) => { current = n; sel = null; render(); });
      return Plotly.react(mapEl, traces(ch, sel), layout, cfg);
    }
    const ctl = { select(i) { sel = i; return render(); }, chain(n) { current = n; sel = null; return render(); } };
    return render().then(() => ctl);
  }

  window.CSTTourMap = { draw, PALETTE };
})();
