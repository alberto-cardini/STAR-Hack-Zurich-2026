/* Pitch page: every number comes from window.DATA (pitch/build.py, team engine). */
(function () {
  const D = window.DATA;
  const C = { truck: "#f47230", cst: "#257de0", good: "#0a7d32", bad: "#c62828", hi: "#f6c445", ink: "#161616",
              ink2: "#5f5f5f", line: "#e4e2da", grey: "#bdbab0", aqua: "#00b894", dieselGrey: "#5b6470" };
  const MONO = "ui-monospace, SF Mono, Menlo, Consolas, monospace";
  const ONLINE = navigator.onLine;
  const LIGHT = ONLINE ? "carto-positron" : "white-bg";
  const DARK = ONLINE ? "carto-darkmatter" : "white-bg";
  const CENTER = { lat: 47.378, lon: 8.528 };
  const CFG = { displayModeBar: false, responsive: true };
  const fmt = (x, d = 0) => Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const hhmm = (h) => { const m = Math.round(h * 60); return String(Math.floor(m / 60) % 24).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };
  const sum = (a) => a.reduce((s, x) => s + x, 0);

  // ------------------------------------------------------------ numbers in the text
  const m = D.money, env = D.env;
  const truckKm = sum(D.truck_tours.map((t) => t.km)), cstKm = sum(D.cst_tours.map((t) => t.km));
  let breakeven = null;
  for (let i = 1; i < D.curve.length; i++) {
    const [k0, v0] = D.curve[i - 1], [k1, v1] = D.curve[i];
    if (v0 < 0 && v1 >= 0) { breakeven = k0 + (k1 - k0) * (-v0) / (v1 - v0); break; }
  }
  const grid = (D.grid.steps || []);
  const gLast = grid[grid.length - 1];
  const K = {
    stops: D.stops, km: fmt(D.km), win0: hhmm(D.window[0]), win1: hhmm(D.window[1]),
    truckN: D.truck_tours.length, cstN: D.cst_tours.length, truckKm: fmt(truckKm), cstKm: fmt(cstKm),
    hubName: D.hub.name, max: (m.max >= 0 ? "+" : "") + fmt(m.max, 1), truck: fmt(m.truck, 1), cst: fmt(m.cst, 1),
    marginDay: fmt(m.margin_day), eupDay: fmt(m.eup_day, 1), breakeven: breakeven ? fmt(breakeven) : "–",
    sh2: "+" + fmt(D.shippers[1][3], 1), sh3: "+" + fmt(D.shippers[2][3], 1),
    c1: D.twin.crew1.kpi.on_time, co2Road: fmt(env.road_day), co2Hub: fmt(env.hub_day), co2Year: fmt(env.year_t),
    gridEup: gLast ? fmt(gLast.eup) : "–", gridShare: gLast ? fmt(100 * gLast.eup / D.grid.capacity_day, 1) + " %" : "–",
    leadCst: fmt(D.lead.cst), leadTruck: fmt(D.lead.truck),
  };
  document.querySelectorAll("[data-k]").forEach((el) => { if (K[el.dataset.k] !== undefined) el.textContent = K[el.dataset.k]; });

  // ------------------------------------------------------------ hero stats
  const cut = 100 * (1 - env.hub_day / env.road_day);
  document.getElementById("heroStats").innerHTML = [
    [`+${fmt(m.max, 0)}<small>CHF</small>`, "max funicular price per pallet, still cheaper than the truck", "pos"],
    [`${fmt(env.truck_km[0])}<small>→ 0</small>`, "diesel km a day in the city (8 diesel trucks → 8 e-trucks)", ""],
    [`−${fmt(cut, 0)}<small>%</small>`, "CO₂, vehicle life cycle (funicular power and hub not counted)", "pos"],
    [`${D.twin.crew2.kpi.on_time}/${D.stops}`, "pharmacies on time in the digital twin, 2 people at the hub", ""],
  ].map(([v, l, c]) => `<div class="stat"><div class="v ${c}">${v}</div><div class="l">${l}</div></div>`).join("");

  // ------------------------------------------------------------ map helpers
  function whenStyled(el) {           // restyle before the map style has loaded throws in maplibre
    return new Promise((ok) => {
      const mp = el._fullLayout && el._fullLayout.map && el._fullLayout.map._subplot && el._fullLayout.map._subplot.map;
      if (!mp || mp.isStyleLoaded()) return ok();
      mp.once("idle", () => ok());
      setTimeout(ok, 4000);
    });
  }
  function lines(tours, color, width, opacity, name) {
    const lon = [], lat = [];
    tours.forEach((t) => { lon.push(...t.lon, null); lat.push(...t.lat, null); });
    return { type: "scattermap", mode: "lines", lon, lat, line: { color, width }, opacity, name, hoverinfo: "skip" };
  }
  const pharm = (color, size) => ({ type: "scattermap", mode: "markers", lat: D.pharmacies.map((q) => q[0]),
    lon: D.pharmacies.map((q) => q[1]), marker: { size, color }, name: "Pharmacy", hovertemplate: "Pharmacy<extra></extra>" });
  const point = (lat, lon, color, size, text) => ({ type: "scattermap", mode: "markers+text", lat: [lat], lon: [lon],
    marker: { size, color }, text: [text], textposition: "bottom right", textfont: { family: MONO, size: 12, color: C.ink },
    hovertemplate: text + "<extra></extra>" });
  const mapLayout = (style, zoom, extra = {}, center = CENTER) => Object.assign({
    map: { style, center, zoom }, margin: { l: 0, r: 0, t: 0, b: 0 }, showlegend: false,
    paper_bgcolor: style === "white-bg" ? "#f0eee8" : "rgba(0,0,0,0)" }, extra);

  // hero: every CST round on a dark map
  Plotly.newPlot("heroMap", [
    lines(D.truck_tours, C.truck, 1.2, 0.35, "Truck"),
    lines(D.cst_tours, C.cst, 2.4, 0.95, "CST"),
    pharm("#ffffff", 5),
    Object.assign(point(D.hub.lat, D.hub.lon, C.hi, 14, ""), { mode: "markers" }),
  ], mapLayout(DARK, 11.4), Object.assign({ scrollZoom: false, staticPlot: true }, CFG));

  // ------------------------------------------------------------ scrolly map
  const story = document.getElementById("storyMap");
  const tunnel = { type: "scattermap", mode: "lines", lat: [D.hub.lat, D.hub.lat - 0.004, 47.36], lon: [D.hub.lon, D.hub.lon - 0.03, 8.36],
                   line: { color: C.hi, width: 5 }, name: "Funicular", hoverinfo: "skip" };
  let storyReady = false, pendingStep = 0;
  Plotly.newPlot(story, [
    pharm("#3d3d3d", 7),                                                // 0
    lines(D.truck_tours, C.truck, 3, 0.9, "Diesel truck"),              // 1
    point(D.entry.lat, D.entry.lon, C.truck, 13, "A1 exit Altstetten"), // 2
    tunnel,                                                             // 3
    point(D.hub.lat, D.hub.lon, C.hi, 16, "City hub · " + D.hub.name),  // 4
    lines(D.cst_tours, C.cst, 3, 0.95, "E-truck"),                      // 5
  ], mapLayout(LIGHT, 11.6, {}, { lat: 47.372, lon: 8.47 }), Object.assign({ scrollZoom: false }, CFG))
    .then(() => whenStyled(story)).then(() => { storyReady = true; curStep = -1; setStep(pendingStep); });
  const VIS = [
    [true, false, false, false, false, false],
    [true, true, true, false, false, false],
    [true, false, false, true, true, false],
    [true, false, false, true, true, true],
  ];
  const LEG = [
    [["dot", "#3d3d3d", "Pharmacy"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["line", C.truck, "Diesel truck round"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["line", C.hi, "Funicular (50 km, underground)"], ["dot", C.hi, "City hub"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["dot", C.hi, "City hub"], ["line", C.cst, "Electric truck round"]],
  ];
  const ZOOM = [11.6, 11.3, 11.6, 11.6];
  let curStep = -1;
  function setStep(i) {
    pendingStep = i;
    document.querySelectorAll(".step").forEach((s) => s.classList.toggle("on", +s.dataset.step === i));
    if (!storyReady || i === curStep) return;
    curStep = i;
    Plotly.restyle(story, { visible: VIS[i] });
    Plotly.relayout(story, { "map.zoom": ZOOM[i] });
    document.getElementById("mapLegend").innerHTML = LEG[i].map(([k, c, t]) =>
      `<div><i class="${k === "dot" ? "dot" : ""}" style="background:${c}"></i>${t}</div>`).join("");
  }
  setStep(0);
  const so = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) setStep(+e.target.dataset.step); }),
                                      { rootMargin: "-45% 0px -45% 0px" });
  document.querySelectorAll(".step").forEach((s) => so.observe(s));

  // ------------------------------------------------------------ charts (drawn when they scroll into view)
  const base = (extra) => Object.assign({ margin: { l: 10, r: 10, t: 16, b: 10 }, paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)", font: { family: MONO, size: 12, color: C.ink }, showlegend: false }, extra);
  const charts = {
    waterfall(el) {
      const labels = ["Direct<br>truck", ...m.steps.map((s) => s[0].replace(" ", "<br>")), "Left for the<br>funicular"];
      const bases = [0], heights = [m.truck], text = [fmt(m.truck, 1)];
      let run = m.truck;
      m.steps.forEach(([, v]) => { run -= v; bases.push(run); heights.push(v); text.push("−" + fmt(v, 1)); });
      bases.push(0); heights.push(m.max); text.push((m.max >= 0 ? "+" : "") + fmt(m.max, 1));
      const colors = [C.truck, ...m.steps.map(() => C.grey), m.max >= 0 ? C.good : C.bad];
      Plotly.newPlot(el, [{ type: "bar", x: labels, y: heights, base: bases, marker: { color: colors, cornerradius: 4 },
        text, textposition: "outside", cliponaxis: false, textfont: { size: 13 },
        hovertemplate: "%{x}: %{text} CHF<extra></extra>" }],
        base({ yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: false, range: [0, m.truck * 1.15] },
               xaxis: { tickfont: { size: 11.5 } }, bargap: 0.35, margin: { l: 60, r: 10, t: 20, b: 40 } }), CFG);
    },
    curve(el) {
      const x = D.curve.map((c) => c[0]), y = D.curve.map((c) => c[1]);
      Plotly.newPlot(el, [
        { x, y: y.map((v) => Math.max(0, v)), fill: "tozeroy", mode: "none", fillcolor: "rgba(10,125,50,.12)", hoverinfo: "skip" },
        { x, y: y.map((v) => Math.min(0, v)), fill: "tozeroy", mode: "none", fillcolor: "rgba(198,40,40,.15)", hoverinfo: "skip" },
        { x, y, mode: "lines", line: { color: C.ink, width: 2.5 }, hovertemplate: "%{x} km: %{y:+.1f} CHF per pallet<extra></extra>" },
        { x: [D.km], y: [m.max], mode: "markers+text", marker: { color: C.cst, size: 12, line: { color: "#fff", width: 2 } },
          text: ["case: " + D.km + " km"], textposition: "top left", hoverinfo: "skip" },
      ], base({ xaxis: { ticksuffix: " km", gridcolor: C.line, zeroline: false },
                yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2 },
                margin: { l: 64, r: 16, t: 16, b: 40 } }), CFG);
    },
    co2(el) {
      Plotly.newPlot(el, [{ type: "bar", orientation: "h", y: ["Direct truck", "CST"], x: [env.road_day, env.hub_day],
        marker: { color: [C.truck, C.cst], cornerradius: 4 }, text: [fmt(env.road_day) + " kg", fmt(env.hub_day) + " kg"],
        textposition: "outside", cliponaxis: false, hovertemplate: "%{y}: %{x:.0f} kg CO₂ per day<extra></extra>" }],
        base({ xaxis: { visible: false, range: [0, env.road_day * 1.25] }, yaxis: { autorange: "reversed", tickfont: { size: 14 } },
               bargap: 0.4, margin: { l: 110, r: 10, t: 10, b: 10 } }), CFG);
    },
    co2km(el) {
      const v = env.co2_km;
      Plotly.newPlot(el, [{ type: "bar", orientation: "h", y: v.map((r) => r[0]), x: v.map((r) => r[1]),
        marker: { color: v.map((r) => (r[2] ? C.dieselGrey : C.aqua)), cornerradius: 4 },
        text: v.map((r) => fmt(r[1], 2)), textposition: "outside", cliponaxis: false,
        hovertemplate: "%{y}: %{x:.3f} kg CO₂ per km<extra></extra>" }],
        base({ xaxis: { visible: false, range: [0, Math.max(...v.map((r) => r[1])) * 1.3] }, yaxis: { autorange: "reversed" },
               bargap: 0.35, margin: { l: 130, r: 10, t: 10, b: 10 } }), CFG);
    },
    restocks(el) {
      const r = D.restocks.filter((x) => x.n > 0);
      Plotly.newPlot(el, [{ type: "bar", x: r.map((x) => x.n + (x.n === 1 ? " wave" : " waves")), y: r.map((x) => x.gain),
        marker: { color: r.map((x) => (x.gain >= 0 ? C.good : C.bad)), cornerradius: 4 },
        text: r.map((x) => (x.gain >= 0 ? "+" : "") + fmt(x.gain)), textposition: "outside", cliponaxis: false,
        customdata: r.map((x) => [x.ships, x.eup]),
        hovertemplate: "%{x}: %{customdata[0]} deliveries, %{y:+.0f} CHF per day<extra></extra>" }],
        base({ yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2 }, bargap: 0.4,
               margin: { l: 64, r: 10, t: 20, b: 36 } }), CFG);
    },
    grid(el) {
      if (!grid.length) { el.innerHTML = "<p style='font-family:monospace'>Team grid not available (out/demo_scenarios.csv).</p>"; return; }
      Plotly.newPlot(el, [{ type: "bar", orientation: "h", y: grid.map((g) => g.label), x: grid.map((g) => g.margin),
        marker: { color: grid.map((_, i) => (i === 0 ? C.cst : "#8cb8ec")), cornerradius: 4 },
        text: grid.map((g) => fmt(g.margin) + " CHF"), textposition: "outside", cliponaxis: false,
        customdata: grid.map((g) => g.eup),
        hovertemplate: "%{y}: %{x:,.0f} CHF per day, %{customdata:,.0f} pallets<extra></extra>" }],
        base({ xaxis: { visible: false, range: [0, Math.max(...grid.map((g) => g.margin)) * 1.35] },
               yaxis: { autorange: "reversed", ticklabelstandoff: 6 }, bargap: 0.3, margin: { l: 150, r: 10, t: 10, b: 10 } }), CFG);
    },
  };
  const co = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting && charts[e.target.id] && !e.target.dataset.done) { e.target.dataset.done = 1; charts[e.target.id](e.target); }
  }), { rootMargin: "200px 0px" });
  Object.keys(charts).forEach((id) => co.observe(document.getElementById(id)));

  // ------------------------------------------------------------ stress cards
  document.getElementById("stress").innerHTML = D.stress.map((s) => {
    const ok = s.crew2 === s.stops, pct = 100 * s.crew2 / s.stops;
    return `<div class="sc"><div class="l">${s.label}</div><div class="v ${ok ? "ok" : "ko"}">${s.crew2}<small>/${s.stops}</small></div>
      <div class="meter"><div style="width:${pct}%;background:${ok ? C.good : C.bad}"></div></div>
      <div class="s">last delivery ${hhmm(s.last2)}${!ok && s.crew3 === s.crew2 ? " · 3 people: same" : ""}</div></div>`;
  }).join("");

  // ------------------------------------------------------------ digital twin, driven by scroll
  const twinEl = document.getElementById("twinMap");
  let crew = "crew2";
  const tw = () => D.twin[crew];
  const f0 = tw().frames[0];
  Plotly.newPlot(twinEl, [
    pharm("#9a9a9a", 5),
    lines(D.cst_tours, C.cst, 1.5, 0.35, "Rounds"),
    Object.assign(point(D.hub.lat, D.hub.lon, C.hi, 16, ""), { mode: "markers" }),
    { type: "scattermap", mode: "markers", lat: f0.lat, lon: f0.lon, marker: { size: 15, color: "#ffffff" },
      hovertemplate: "E-truck<extra></extra>" },
  ], mapLayout(DARK, 11.8), Object.assign({ scrollZoom: false }, CFG))
    .then(() => whenStyled(twinEl)).then(() => { twinReady = true; drawTwin(true); });
  let twinReady = false;
  const scrub = document.getElementById("twinScroll");
  let lastIdx = -1;
  function drawTwin(force) {
    if (!twinReady) return;
    const r = scrub.getBoundingClientRect(), span = scrub.offsetHeight - window.innerHeight;
    const p = Math.min(1, Math.max(0, -r.top / Math.max(1, span)));
    const fr = tw().frames, idx = Math.round(p * (fr.length - 1));
    if (idx === lastIdx && !force) return;
    lastIdx = idx;
    const f = fr[idx];
    const late = f.t > D.window[1];
    Plotly.restyle(twinEl, { lat: [f.lat], lon: [f.lon], "marker.color": [f.lat.map((_, i) => {
      const a = D.cst_tours[i].start; return f.t < a ? "#777" : "#ffffff"; })] }, [3]);
    document.getElementById("clock").textContent = hhmm(f.t);
    const k = tw().kpi;
    let phase = f.t < 5 ? "containers arriving · unloading · loading" : (f.t <= D.window[1] ? "rounds on the street" : "window closed at 08:00");
    document.getElementById("clockSub").innerHTML = `${phase}<br>${f.done} of ${D.stops} pharmacies delivered` +
      (f.t >= 9 ? `<br><b style="color:${k.on_time === k.stops ? "#6fd38e" : "#ff8a80"}">${k.on_time}/${k.stops} on time</b>` : "");
    document.getElementById("twinFill").style.width = (100 * p) + "%";
    document.getElementById("twinFill").style.background = late && k.on_time < k.stops ? C.bad : C.hi;
  }
  document.querySelectorAll("#crewSwitch button").forEach((b) => b.addEventListener("click", () => {
    crew = b.dataset.crew;
    document.querySelectorAll("#crewSwitch button").forEach((x) => x.classList.toggle("on", x === b));
    drawTwin(true);
  }));

  // ------------------------------------------------------------ progress bar, active nav, twin
  const navs = [...document.querySelectorAll("nav a")];
  let ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      const h = document.documentElement;
      document.getElementById("bar").style.width = (100 * h.scrollTop / (h.scrollHeight - h.clientHeight)) + "%";
      let cur = null;
      navs.forEach((a) => { const s = document.querySelector(a.getAttribute("href")); if (s && s.getBoundingClientRect().top < 160) cur = a; });
      navs.forEach((a) => a.classList.toggle("on", a === cur));
      drawTwin(false);
      ticking = false;
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
})();
