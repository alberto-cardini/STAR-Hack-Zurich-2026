/* Slide version of the pitch: same numbers (window.DATA from pitch/build.py), one slide at a time. */
(function () {
  const D = window.DATA;
  const C = { truck: "#f47230", cst: "#257de0", good: "#0a7d32", bad: "#c62828", hi: "#f6c445", ink: "#161616",
              ink2: "#5f5f5f", line: "#e4e2da", grey: "#bdbab0", aqua: "#00b894", dieselGrey: "#5b6470" };
  const MONO = "ui-monospace, SF Mono, Menlo, Consolas, monospace";
  const ONLINE = navigator.onLine;
  const LIGHT = ONLINE ? "carto-positron" : "white-bg";
  const DARK = ONLINE ? "carto-darkmatter" : "white-bg";
  const CFG = { displayModeBar: false, responsive: true };
  const fmt = (x, d = 0) => Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const hhmm = (h) => { const m = Math.round(h * 60); return String(Math.floor(m / 60) % 24).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };
  const sum = (a) => a.reduce((s, x) => s + x, 0);
  const ease = (t) => 1 - Math.pow(1 - t, 3);
  function tween(ms, step, done) {           // calls step(0..1) on every frame
    const t0 = performance.now();
    let stop = false;
    (function f(now) {
      if (stop) return;
      const p = Math.min(1, (now - t0) / ms);
      step(ease(p), p);
      if (p < 1) requestAnimationFrame(f); else if (done) done();
    })(t0);
    return () => { stop = true; };
  }

  // ------------------------------------------------------------ numbers
  const m = D.money, env = D.env;
  const truckKm = sum(D.truck_tours.map((t) => t.km)), cstKm = sum(D.cst_tours.map((t) => t.km));
  let breakeven = null;
  for (let i = 1; i < D.curve.length; i++) {
    const [k0, v0] = D.curve[i - 1], [k1, v1] = D.curve[i];
    if (v0 < 0 && v1 >= 0) { breakeven = k0 + (k1 - k0) * (-v0) / (v1 - v0); break; }
  }
  const grid = D.grid.steps || [];
  const gLast = grid[grid.length - 1];
  const NUM = { stops: D.stops, km: D.km, max: m.max, co2Road: env.road_day, co2Hub: env.hub_day };
  const K = {
    stops: D.stops, km: fmt(D.km), win0: hhmm(D.window[0]), win1: hhmm(D.window[1]),
    window: hhmm(D.window[0]).slice(0, 2) + "–" + hhmm(D.window[1]).slice(0, 2),
    truckN: D.truck_tours.length, cstN: D.cst_tours.length, truckKm: fmt(truckKm), cstKm: fmt(cstKm),
    hubName: D.hub.name, max: (m.max >= 0 ? "+" : "") + fmt(m.max, 1), truck: fmt(m.truck, 1), cst: fmt(m.cst, 1),
    marginDay: fmt(m.margin_day), eupDay: fmt(m.eup_day, 1), breakeven: breakeven ? fmt(breakeven) : "–",
    sh2: "+" + fmt(D.shippers[1][3], 1), sh3: "+" + fmt(D.shippers[2][3], 1), c1: D.twin.crew1.kpi.on_time,
    co2Year: fmt(env.year_t), gridEup: gLast ? fmt(gLast.eup) : "–",
    gridShare: gLast ? fmt(100 * gLast.eup / D.grid.capacity_day, 1) + " %" : "–",
  };
  document.querySelectorAll("[data-k]").forEach((el) => { if (K[el.dataset.k] !== undefined) el.textContent = K[el.dataset.k]; });

  function countUp(slide) {
    slide.querySelectorAll("[data-count]").forEach((el) => {
      const to = NUM[el.dataset.count], dec = +(el.dataset.dec || 0), sign = el.dataset.sign && to >= 0 ? "+" : "";
      const from = el.dataset.count === "co2Hub" ? env.road_day : 0;
      tween(1400, (e) => { el.textContent = sign + fmt(from + (to - from) * e, dec); });
    });
  }

  // ------------------------------------------------------------ maps
  function whenStyled(el) {
    return new Promise((ok) => {
      const mp = el._fullLayout && el._fullLayout.map && el._fullLayout.map._subplot && el._fullLayout.map._subplot.map;
      if (!mp || mp.isStyleLoaded()) return ok();
      mp.once("idle", () => ok());
      setTimeout(ok, 4000);
    });
  }
  function lineArrays(tours, frac = 1) {
    const lon = [], lat = [];
    tours.forEach((t) => { const n = Math.max(1, Math.round(t.lon.length * frac)); lon.push(...t.lon.slice(0, n), null); lat.push(...t.lat.slice(0, n), null); });
    return { lon, lat };
  }
  function lines(tours, color, width, opacity) {
    const a = lineArrays(tours);
    return { type: "scattermap", mode: "lines", lon: a.lon, lat: a.lat, line: { color, width }, opacity, hoverinfo: "skip" };
  }
  const pharm = (color, size) => ({ type: "scattermap", mode: "markers", lat: D.pharmacies.map((q) => q[0]),
    lon: D.pharmacies.map((q) => q[1]), marker: { size, color }, hovertemplate: "Pharmacy<extra></extra>" });
  const point = (lat, lon, color, size, text) => ({ type: "scattermap", mode: text ? "markers+text" : "markers", lat: [lat], lon: [lon],
    marker: { size, color }, text: [text], textposition: "bottom right", textfont: { family: MONO, size: 13, color: C.ink },
    hovertemplate: (text || "City hub") + "<extra></extra>" });
  const mapLayout = (style, zoom, center) => ({ map: { style, center, zoom }, margin: { l: 0, r: 0, t: 0, b: 0 },
    showlegend: false, paper_bgcolor: style === "white-bg" ? "#f0eee8" : "rgba(0,0,0,0)" });

  // title background: every round, dark
  Plotly.newPlot("heroMap", [lines(D.truck_tours, C.truck, 1.2, 0.3), lines(D.cst_tours, C.cst, 2.4, 0.95),
    pharm("#ffffff", 5), point(D.hub.lat, D.hub.lon, C.hi, 14, "")],
    mapLayout(DARK, 11.5, { lat: 47.378, lon: 8.47 }), Object.assign({ staticPlot: true }, CFG));

  // shared story map
  const story = document.getElementById("storyMap");
  const tunnel = { type: "scattermap", mode: "lines", lat: [D.hub.lat, D.hub.lat - 0.004, 47.36], lon: [D.hub.lon, D.hub.lon - 0.03, 8.33],
                   line: { color: C.hi, width: 6 }, hoverinfo: "skip" };
  let storyReady = false, mapStep = 0, stopDraw = null;
  Plotly.newPlot(story, [pharm("#3d3d3d", 8), lines(D.truck_tours, C.truck, 3.2, 0.9),
    point(D.entry.lat, D.entry.lon, C.truck, 14, "A1 exit Altstetten"), tunnel,
    point(D.hub.lat, D.hub.lon, C.hi, 18, "City hub · " + D.hub.name), lines(D.cst_tours, C.cst, 3.2, 0.95)],
    mapLayout(LIGHT, 11.7, { lat: 47.374, lon: 8.46 }), Object.assign({ scrollZoom: false }, CFG))
    .then(() => whenStyled(story)).then(() => { storyReady = true; setMap(mapStep, false); });
  const VIS = [[true, false, false, false, false, false], [true, true, true, false, false, false],
               [true, false, false, true, true, false], [true, false, false, true, true, true]];
  const LEG = [
    [["dot", "#3d3d3d", "Pharmacy"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["line", C.truck, "Diesel truck round"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["line", C.hi, "Funicular (50 km, underground)"], ["dot", C.hi, "City hub"]],
    [["dot", "#3d3d3d", "Pharmacy"], ["dot", C.hi, "City hub"], ["line", C.cst, "Electric truck round"]],
  ];
  function setMap(i, animate = true) {
    mapStep = i;
    document.getElementById("mapLegend").innerHTML = LEG[i].map(([k, c, t]) =>
      `<div><i class="${k === "dot" ? "dot" : ""}" style="background:${c}"></i>${t}</div>`).join("");
    if (!storyReady) return;
    if (stopDraw) stopDraw();
    Plotly.restyle(story, { visible: VIS[i] });
    const drawIdx = i === 1 ? 1 : i === 3 ? 5 : null;           // draw the rounds as if they were being driven
    if (drawIdx !== null && animate) {
      const tours = i === 1 ? D.truck_tours : D.cst_tours;
      let last = -1;
      stopDraw = tween(1600, (e) => {
        const k = Math.round(e * 24);
        if (k === last) return;
        last = k;
        const a = lineArrays(tours, Math.max(0.02, k / 24));
        Plotly.restyle(story, { lon: [a.lon], lat: [a.lat] }, [drawIdx]);
      });
    }
  }

  // twin map
  const twinEl = document.getElementById("twinMap");
  let crew = "crew2", twinReady = false, twinStop = null, twinPending = false;
  const f0 = D.twin.crew2.frames[0];
  Plotly.newPlot(twinEl, [pharm("#9a9a9a", 5), lines(D.cst_tours, C.cst, 1.6, 0.4), point(D.hub.lat, D.hub.lon, C.hi, 16, ""),
    { type: "scattermap", mode: "markers", lat: f0.lat, lon: f0.lon, marker: { size: 16, color: "#ffffff" }, hovertemplate: "E-truck<extra></extra>" }],
    mapLayout(DARK, 11.9, { lat: 47.38, lon: 8.505 }), Object.assign({ scrollZoom: false }, CFG))
    .then(() => whenStyled(twinEl)).then(() => { twinReady = true; if (twinPending) playTwin(); });
  function drawFrame(p) {
    const tw = D.twin[crew], fr = tw.frames, f = fr[Math.round(p * (fr.length - 1))], k = tw.kpi;
    Plotly.restyle(twinEl, { lat: [f.lat], lon: [f.lon],
      "marker.color": [f.lat.map((_, i) => (f.t < D.cst_tours[i].start ? "#777" : "#ffffff"))] }, [3]);
    document.getElementById("clock").textContent = hhmm(f.t);
    const phase = f.t < 5 ? "containers arriving · unloading · loading" : (f.t <= D.window[1] ? "rounds on the street" : "window closed at 08:00");
    document.getElementById("clockSub").innerHTML = `${phase}<br>${f.done} of ${D.stops} pharmacies delivered` +
      (p >= 0.99 ? `<br><b style="color:${k.on_time === k.stops ? "#6fd38e" : "#ff8a80"}">${k.on_time}/${k.stops} on time</b>` : "");
    const fill = document.getElementById("twinFill");
    fill.style.width = (100 * p) + "%";
    fill.style.background = f.t > D.window[1] && k.on_time < k.stops ? C.bad : C.hi;
  }
  function playTwin() {
    if (!twinReady) { twinPending = true; return; }
    if (twinStop) twinStop();
    let last = -1;
    const t0 = performance.now(), ms = 14000;
    let stop = false;
    (function f(now) {
      if (stop) return;
      const p = Math.min(1, (now - t0) / ms), idx = Math.round(p * 200);
      if (idx !== last) { last = idx; drawFrame(p); }
      if (p < 1) requestAnimationFrame(f);
    })(t0);
    twinStop = () => { stop = true; };
  }
  document.querySelectorAll("#crewSwitch [data-crew]").forEach((b) => b.addEventListener("click", () => {
    crew = b.dataset.crew;
    document.querySelectorAll("#crewSwitch [data-crew]").forEach((x) => x.classList.toggle("on", x === b));
    playTwin();
  }));
  document.getElementById("replay").addEventListener("click", playTwin);

  // ------------------------------------------------------------ charts (redrawn and animated on every visit)
  const base = (extra) => Object.assign({ margin: { l: 10, r: 10, t: 16, b: 10 }, paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)", font: { family: MONO, size: 13, color: C.ink }, showlegend: false }, extra);
  const grow = (el, data) => Plotly.animate(el, { data }, { transition: { duration: 1000, easing: "cubic-out" }, frame: { duration: 1000, redraw: false } });
  function plot(id, traces, layout) { const el = document.getElementById(id); Plotly.purge(el); return Plotly.newPlot(el, traces, layout, CFG).then(() => el); }

  function hbar(id, labels, values, colors, texts, lmargin, hover) {
    const max = Math.max(...values);
    plot(id, [{ type: "bar", orientation: "h", y: labels, x: values.map(() => 0), marker: { color: colors, cornerradius: 4 },
      text: texts, textposition: "outside", cliponaxis: false, hovertemplate: hover }],
      base({ xaxis: { visible: false, range: [0, max * 1.32] }, yaxis: { autorange: "reversed", tickfont: { size: 13 } },
             bargap: 0.35, margin: { l: lmargin, r: 10, t: 6, b: 6 } })).then((el) => grow(el, [{ x: values }]));
  }

  const ENTER = {
    hero() {},
    flow(s) {
      const f = document.getElementById("flow");
      f.classList.remove("go");
      [...f.children].forEach((c, i) => { c.style.transitionDelay = (0.35 + i * 0.18) + "s"; });
      requestAnimationFrame(() => requestAnimationFrame(() => f.classList.add("go")));
    },
    waterfall() {
      const labels = ["Direct<br>truck", ...m.steps.map((s) => s[0].replace(" ", "<br>")), "Left for the<br>funicular"];
      const bases = [0], heights = [m.truck], text = [fmt(m.truck, 1)];
      let run = m.truck;
      m.steps.forEach(([, v]) => { run -= v; bases.push(run); heights.push(v); text.push("−" + fmt(v, 1)); });
      bases.push(0); heights.push(m.max); text.push((m.max >= 0 ? "+" : "") + fmt(m.max, 1));
      const colors = [C.truck, ...m.steps.map(() => C.grey), m.max >= 0 ? C.good : C.bad];
      plot("waterfall", [{ type: "bar", x: labels, y: heights.map(() => 0), base: bases, marker: { color: colors, cornerradius: 4 },
        text, textposition: "outside", cliponaxis: false, textfont: { size: 14 }, hovertemplate: "%{x}: %{text} CHF<extra></extra>" }],
        base({ yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: false, range: [0, m.truck * 1.15] },
               xaxis: { tickfont: { size: 12 } }, bargap: 0.32, margin: { l: 62, r: 10, t: 20, b: 50 } }))
        .then((el) => grow(el, [{ y: heights, base: bases }]));
    },
    curve() {
      const x = D.curve.map((c) => c[0]), y = D.curve.map((c) => c[1]);
      const lay = base({ xaxis: { ticksuffix: " km", gridcolor: C.line, zeroline: false, range: [x[0] - 2, x[x.length - 1] + 2] },
        yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2, range: [Math.min(...y) - 15, Math.max(...y) * 1.08] },
        margin: { l: 66, r: 16, t: 16, b: 40 } });
      plot("curve", [
        { x: [], y: [], fill: "tozeroy", mode: "none", fillcolor: "rgba(10,125,50,.12)", hoverinfo: "skip" },
        { x: [], y: [], mode: "lines", line: { color: C.ink, width: 3 }, hovertemplate: "%{x} km: %{y:+.1f} CHF per pallet<extra></extra>" },
        { x: [D.km], y: [m.max], mode: "markers+text", marker: { color: C.cst, size: 14, line: { color: "#fff", width: 2 } },
          text: ["case: " + D.km + " km · " + K.max + " CHF"], textposition: "top left", visible: false, hoverinfo: "skip" },
      ], lay).then((el) => {
        let last = 0;
        tween(1500, (e) => {
          const n = Math.max(2, Math.round(e * x.length));
          if (n === last) return;
          last = n;
          Plotly.restyle(el, { x: [x.slice(0, n), x.slice(0, n)], y: [y.slice(0, n).map((v) => Math.max(0, v)), y.slice(0, n)] }, [0, 1]);
        }, () => Plotly.restyle(el, { visible: true }, [2]));
      });
    },
    twin() { playTwin(); },
    twinStop() { if (twinStop) twinStop(); },
    stress() {
      const box = document.getElementById("stress");
      box.classList.remove("go");
      box.innerHTML = D.stress.map((s, i) => {
        const ok = s.crew2 === s.stops;
        return `<div class="sc" style="transition-delay:${0.3 + i * 0.15}s"><div class="l">${s.label}</div>
          <div class="v ${ok ? "ok" : "ko"}">${s.crew2}<small>/${s.stops}</small></div>
          <div class="meter"><div data-w="${100 * s.crew2 / s.stops}" style="background:${ok ? C.good : C.bad};transition-delay:${0.5 + i * 0.15}s"></div></div>
          <div class="s">last delivery ${hhmm(s.last2)}${!ok && s.crew3 === s.crew2 ? " · 3 people: same" : ""}</div></div>`;
      }).join("");
      requestAnimationFrame(() => requestAnimationFrame(() => {
        box.classList.add("go");
        box.querySelectorAll(".meter div").forEach((d) => { d.style.width = d.dataset.w + "%"; });
      }));
    },
    climate() {
      hbar("co2", ["Direct truck", "CST"], [env.road_day, env.hub_day], [C.truck, C.cst],
           [fmt(env.road_day) + " kg", fmt(env.hub_day) + " kg"], 110, "%{y}: %{x:.0f} kg CO₂ per day<extra></extra>");
      const v = env.co2_km;
      hbar("co2km", v.map((r) => r[0]), v.map((r) => r[1]), v.map((r) => (r[2] ? C.dieselGrey : C.aqua)),
           v.map((r) => fmt(r[1], 2)), 130, "%{y}: %{x:.3f} kg CO₂ per km<extra></extra>");
    },
    scale() {
      const r = D.restocks.filter((x) => x.n > 0);
      const gains = r.map((x) => x.gain);
      plot("restocks", [{ type: "bar", x: r.map((x) => x.n + (x.n === 1 ? " wave" : " waves")), y: gains.map(() => 0),
        marker: { color: r.map((x) => (x.gain >= 0 ? C.good : C.bad)), cornerradius: 4 },
        text: gains.map((g) => (g >= 0 ? "+" : "") + fmt(g)), textposition: "outside", cliponaxis: false,
        customdata: r.map((x) => x.ships), hovertemplate: "%{x}: %{customdata} deliveries, %{y:+.0f} CHF per day<extra></extra>" }],
        base({ yaxis: { ticksuffix: " CHF", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2,
                        range: [Math.min(0, ...gains) * 1.4, Math.max(...gains) * 1.18] },
               bargap: 0.4, margin: { l: 66, r: 10, t: 20, b: 36 } })).then((el) => grow(el, [{ y: gains }]));
      if (grid.length) hbar("grid", grid.map((g) => g.label), grid.map((g) => g.margin), grid.map((_, i) => (i === 0 ? C.cst : "#8cb8ec")),
                            grid.map((g) => fmt(g.margin) + " CHF"), 150, "%{y}: %{x:,.0f} CHF per day<extra></extra>");
    },
    close() {},
  };

  // closing stats
  const cut = 100 * (1 - env.hub_day / env.road_day);
  document.getElementById("closeStats").innerHTML = [
    [`+${fmt(m.max, 0)}<small>CHF</small>`, "max funicular price per pallet", "pos"],
    [`${fmt(env.truck_km[0])}<small>→ 0</small>`, "diesel km a day in the city", ""],
    [`−${fmt(cut, 0)}<small>%</small>`, "CO₂, vehicle life cycle", "pos"],
    [`${D.twin.crew2.kpi.on_time}/${D.stops}`, "on time in the digital twin, 2 people", ""],
  ].map(([v, l, c], i) => `<div class="stat" style="transition-delay:${0.5 + i * 0.15}s"><div class="v ${c}">${v}</div><div class="l">${l}</div></div>`).join("");

  // ------------------------------------------------------------ deck navigation
  const slides = [...document.querySelectorAll(".slide")];
  slides.forEach((s) => s.querySelectorAll("[data-a]").forEach((el, i) => el.style.setProperty("--d", (0.15 + i * 0.12) + "s")));
  const dots = document.getElementById("dots");
  dots.innerHTML = slides.map((_, i) => `<button aria-label="Slide ${i + 1}"></button>`).join("");
  dots.querySelectorAll("button").forEach((b, i) => b.addEventListener("click", () => go(i)));
  let cur = -1;
  function go(i) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    if (i === cur) return;
    const prev = slides[cur];
    if (prev) {
      prev.classList.remove("active");
      if (prev.dataset.leave) ENTER[prev.dataset.leave](prev);
    }
    slides.forEach((s, k) => s.classList.toggle("past", k < i));
    const s = slides[i];
    s.classList.add("active");
    cur = i;
    document.body.classList.toggle("on-dark", s.classList.contains("dark"));
    document.body.classList.toggle("map-on", s.dataset.map !== undefined);
    if (s.dataset.map !== undefined) setMap(+s.dataset.map);
    document.getElementById("chapter").textContent = s.dataset.chapter || "";
    document.getElementById("count").textContent = String(i + 1).padStart(2, "0") + " / " + String(slides.length).padStart(2, "0");
    document.getElementById("bar").style.width = (100 * i / (slides.length - 1)) + "%";
    dots.querySelectorAll("button").forEach((b, k) => b.classList.toggle("on", k === i));
    countUp(s);
    if (s.dataset.enter) ENTER[s.dataset.enter](s);
    history.replaceState(null, "", "#" + (i + 1));
  }
  document.getElementById("next").addEventListener("click", () => go(cur + 1));
  document.getElementById("prev").addEventListener("click", () => go(cur - 1));
  window.addEventListener("keydown", (e) => {
    if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); go(cur + 1); }
    else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); go(cur - 1); }
    else if (e.key === "Home") go(0); else if (e.key === "End") go(slides.length - 1);
  });
  let wheelLock = 0, acc = 0;
  window.addEventListener("wheel", (e) => {
    e.preventDefault();
    const now = Date.now();
    if (now < wheelLock) return;
    acc += e.deltaY;
    if (Math.abs(acc) > 40) { go(cur + (acc > 0 ? 1 : -1)); acc = 0; wheelLock = now + 900; }
  }, { passive: false });
  let ty = null;
  window.addEventListener("touchstart", (e) => { ty = e.touches[0].clientY; }, { passive: true });
  window.addEventListener("touchend", (e) => {
    if (ty === null) return;
    const dy = ty - e.changedTouches[0].clientY;
    if (Math.abs(dy) > 50) go(cur + (dy > 0 ? 1 : -1));
    ty = null;
  });
  const start = parseInt(location.hash.slice(1), 10);
  go(Number.isFinite(start) ? start - 1 : 0);
})();
