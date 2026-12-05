/* CSTViz: the pitch's maps and charts, without data. Needs Plotly (>= 2.35, for "scattermap") loaded first.
   Every function takes plain arrays; feed it your model's output.

   Shapes:
     point  = {lat, lon, label?}
     tour   = {lat: [...], lon: [...]}          one round, in driving order (street geometry or just the stops)
     stops  = [[lat, lon], ...]

   Map
     CSTViz.map(el, {stops, hub, entry, truck, cst, tunnel}, {dark, zoom, center, show, legendEl})  → Promise<ctl>
       ctl.show(["stops","truck","entry","tunnel","hub","cst"], {draw: "truck" | "cst"})   switch layers, draw a layer
       ctl.vehicles(points, colors?)                                                       move the e-truck dots
   Charts
     CSTViz.waterfall(el, {start: [label, value], steps: [[label, value], ...], end: label, unit})
     CSTViz.hbar(el, [[label, value, color, text], ...], {unit, left})
     CSTViz.bars(el, [[label, value, color?], ...], {unit})
     CSTViz.curve(el, xs, ys, {xunit, yunit, mark: [x, y, text]})
   Animation
     CSTViz.countUp(el, to, {from, dec, sign, ms});  CSTViz.tween(ms, step, done) */
(function () {
  const C = { truck: "#f47230", cst: "#257de0", hi: "#f6c445", good: "#0a7d32", bad: "#c62828", ink: "#161616",
              ink2: "#5f5f5f", line: "#e4e2da", grey: "#bdbab0", electric: "#00b894", diesel: "#5b6470",
              stop: "#3d3d3d", paper: "#f5f4ef" };
  const MONO = "ui-monospace, SF Mono, Menlo, Consolas, monospace";
  const CFG = { displayModeBar: false, responsive: true };
  const fmt = (x, d = 0) => Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const ease = (t) => 1 - Math.pow(1 - t, 3);

  function tween(ms, step, done) {            // step(0..1, eased) on every frame; returns stop()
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
  function countUp(el, to, o = {}) {
    const from = o.from || 0, dec = o.dec || 0;
    return tween(o.ms || 1400, (e) => {
      const v = from + (to - from) * e;
      el.textContent = (o.sign && v >= 0 ? "+" : "") + fmt(v, dec);
    });
  }

  // ------------------------------------------------------------------ maps
  // Online: CARTO tiles (positron light, darkmatter dark). Offline: plain background, routes still drawn.
  const style = (dark) => (navigator.onLine ? (dark ? "carto-darkmatter" : "carto-positron") : "white-bg");
  function whenStyled(el) {                   // restyle before the map style has loaded throws in maplibre
    return new Promise((ok) => {
      const mp = el._fullLayout && el._fullLayout.map && el._fullLayout.map._subplot && el._fullLayout.map._subplot.map;
      if (!mp || mp.isStyleLoaded()) return ok();
      mp.once("idle", () => ok());
      setTimeout(ok, 4000);
    });
  }
  function joined(tours, frac = 1) {          // many tours → one trace, separated by nulls
    const lon = [], lat = [];
    (tours || []).forEach((t) => {
      const n = Math.max(1, Math.round(t.lon.length * frac));
      lon.push(...t.lon.slice(0, n), null); lat.push(...t.lat.slice(0, n), null);
    });
    return { lon, lat };
  }
  const lineTrace = (tours, color, width, opacity = 1) => Object.assign(
    { type: "scattermap", mode: "lines", line: { color, width }, opacity, hoverinfo: "skip" }, joined(tours));
  const dotsTrace = (stops, color, size, name) => ({ type: "scattermap", mode: "markers",
    lat: (stops || []).map((s) => s[0]), lon: (stops || []).map((s) => s[1]), marker: { size, color },
    hovertemplate: (name || "Stop") + "<extra></extra>" });
  const pinTrace = (p, color, size, dark) => ({ type: "scattermap", mode: p && p.label ? "markers+text" : "markers",
    lat: p ? [p.lat] : [], lon: p ? [p.lon] : [], marker: { size, color }, text: [p && p.label],
    textposition: "bottom right", textfont: { family: MONO, size: 13, color: dark ? "#fff" : C.ink },
    hovertemplate: ((p && p.label) || "") + "<extra></extra>" });

  const LAYERS = ["stops", "truck", "entry", "tunnel", "hub", "cst", "vehicles"];
  const LEGEND = {
    stops: ["dot", C.stop, "Pharmacy"], truck: ["line", C.truck, "Diesel truck round"], entry: ["dot", C.truck, "Motorway exit"],
    tunnel: ["line", C.hi, "Funicular, underground"], hub: ["dot", C.hi, "City hub"], cst: ["line", C.cst, "Electric truck round"],
  };

  function map(el, d, o = {}) {
    el = typeof el === "string" ? document.getElementById(el) : el;
    const dark = !!o.dark;
    const traces = [
      dotsTrace(d.stops, dark ? "#9a9a9a" : C.stop, dark ? 5 : 8, o.stopName),
      lineTrace(d.truck, C.truck, dark ? 1.2 : 3.2, dark ? 0.35 : 0.9),
      pinTrace(d.entry, C.truck, 14, dark),
      lineTrace(d.tunnel ? [d.tunnel] : [], C.hi, 6),
      pinTrace(d.hub, C.hi, 18, dark),
      lineTrace(d.cst, C.cst, dark ? 2.4 : 3.2, 0.95),
      { type: "scattermap", mode: "markers", lat: [], lon: [], marker: { size: 16, color: "#fff" }, hovertemplate: "E-truck<extra></extra>" },
    ];
    const s = style(dark);
    const center = o.center || (d.hub ? { lat: d.hub.lat, lon: d.hub.lon } : { lat: 47.376, lon: 8.53 });
    const layout = { map: { style: s, center, zoom: o.zoom || 11.7 }, margin: { l: 0, r: 0, t: 0, b: 0 }, showlegend: false,
                     paper_bgcolor: s === "white-bg" ? (dark ? "#1a1a1a" : "#f0eee8") : "rgba(0,0,0,0)" };
    let stopDraw = null;
    const ctl = {
      el,
      show(names, opt = {}) {
        if (stopDraw) stopDraw();
        Plotly.restyle(el, { visible: LAYERS.map((n) => names.includes(n) || n === "vehicles") });
        if (o.legendEl) {
          const lg = typeof o.legendEl === "string" ? document.getElementById(o.legendEl) : o.legendEl;
          lg.innerHTML = names.filter((n) => LEGEND[n]).map((n) => {
            const [k, c, t] = LEGEND[n];
            return `<div><i class="${k === "dot" ? "dot" : ""}" style="background:${c}"></i>${(o.labels && o.labels[n]) || t}</div>`;
          }).join("");
        }
        if (opt.draw) {                        // draw the rounds as if they were being driven
          const idx = LAYERS.indexOf(opt.draw), tours = d[opt.draw];
          let last = -1;
          stopDraw = tween(opt.ms || 1600, (e) => {
            const k = Math.round(e * 24);
            if (k === last) return;
            last = k;
            const a = joined(tours, Math.max(0.02, k / 24));
            Plotly.restyle(el, { lon: [a.lon], lat: [a.lat] }, [idx]);
          });
        }
      },
      vehicles(points, colors) {
        Plotly.restyle(el, { lat: [points.map((p) => p[0])], lon: [points.map((p) => p[1])],
                             "marker.color": [colors || points.map(() => "#fff")] }, [6]);
      },
    };
    return Plotly.newPlot(el, traces, layout, Object.assign({ scrollZoom: false, staticPlot: !!o.static }, CFG))
      .then(() => whenStyled(el)).then(() => { ctl.show(o.show || ["stops", "truck", "entry", "tunnel", "hub", "cst"]); return ctl; });
  }

  // ------------------------------------------------------------------ charts
  const base = (extra) => Object.assign({ margin: { l: 10, r: 10, t: 16, b: 10 }, paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)", font: { family: MONO, size: 13, color: C.ink }, showlegend: false }, extra);
  const grow = (el, data) => Plotly.animate(el, { data }, { transition: { duration: 1000, easing: "cubic-out" }, frame: { duration: 1000, redraw: false } });
  function plot(el, traces, layout) {
    el = typeof el === "string" ? document.getElementById(el) : el;
    Plotly.purge(el);
    return Plotly.newPlot(el, traces, layout, CFG).then(() => el);
  }

  // start bar, the costs taken off one by one, what is left (green if positive)
  function waterfall(el, w) {
    const unit = w.unit || "CHF";
    const [l0, v0] = w.start;
    const labels = [l0, ...w.steps.map((s) => s[0]), w.end || "Left"];
    const bases = [0], heights = [v0], text = [fmt(v0, 1)];
    let run = v0;
    w.steps.forEach(([, v]) => { run -= v; bases.push(run); heights.push(v); text.push("−" + fmt(v, 1)); });
    bases.push(0); heights.push(run); text.push((run >= 0 ? "+" : "") + fmt(run, 1));
    const colors = [C.truck, ...w.steps.map(() => C.grey), run >= 0 ? C.good : C.bad];
    return plot(el, [{ type: "bar", x: labels, y: heights.map(() => 0), base: bases, marker: { color: colors, cornerradius: 4 },
      text, textposition: "outside", cliponaxis: false, textfont: { size: 14 }, hovertemplate: "%{x}: %{text} " + unit + "<extra></extra>" }],
      base({ yaxis: { ticksuffix: " " + unit, gridcolor: C.line, zeroline: false, range: [Math.min(0, run) * 1.2, v0 * 1.15] },
             xaxis: { tickfont: { size: 12 } }, bargap: 0.32, margin: { l: 62, r: 10, t: 20, b: 50 } }))
      .then((p) => grow(p, [{ y: heights, base: bases }]));
  }

  function hbar(el, rows, o = {}) {
    const values = rows.map((r) => r[1]), max = Math.max(...values);
    return plot(el, [{ type: "bar", orientation: "h", y: rows.map((r) => r[0]), x: values.map(() => 0),
      marker: { color: rows.map((r) => r[2] || C.cst), cornerradius: 4 }, text: rows.map((r) => r[3] || fmt(r[1])),
      textposition: "outside", cliponaxis: false, hovertemplate: "%{y}: %{x} " + (o.unit || "") + "<extra></extra>" }],
      base({ xaxis: { visible: false, range: [0, max * 1.32] }, yaxis: { autorange: "reversed", tickfont: { size: 13 } },
             bargap: 0.35, margin: { l: o.left || 120, r: 10, t: 6, b: 6 } })).then((p) => grow(p, [{ x: values }]));
  }

  function bars(el, rows, o = {}) {
    const ys = rows.map((r) => r[1]), unit = o.unit || "";
    return plot(el, [{ type: "bar", x: rows.map((r) => r[0]), y: ys.map(() => 0),
      marker: { color: rows.map((r) => r[2] || (r[1] >= 0 ? C.good : C.bad)), cornerradius: 4 },
      text: ys.map((v) => (v >= 0 ? "+" : "") + fmt(v)), textposition: "outside", cliponaxis: false,
      hovertemplate: "%{x}: %{y:+.0f} " + unit + "<extra></extra>" }],
      base({ yaxis: { ticksuffix: unit ? " " + unit : "", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2,
                      range: [Math.min(0, ...ys) * 1.4, Math.max(0, ...ys) * 1.18] },
             bargap: 0.4, margin: { l: 66, r: 10, t: 20, b: 36 } })).then((p) => grow(p, [{ y: ys }]));
  }

  // line drawn left to right, green area above zero, optional highlighted point
  function curve(el, x, y, o = {}) {
    const lay = base({ xaxis: { ticksuffix: o.xunit ? " " + o.xunit : "", gridcolor: C.line, zeroline: false },
      yaxis: { ticksuffix: o.yunit ? " " + o.yunit : "", gridcolor: C.line, zeroline: true, zerolinecolor: C.ink2,
               range: [Math.min(0, ...y) * 1.15 - 5, Math.max(...y) * 1.1] }, margin: { l: 66, r: 16, t: 16, b: 40 } });
    const mk = o.mark || [null, null, ""];
    return plot(el, [
      { x: [], y: [], fill: "tozeroy", mode: "none", fillcolor: "rgba(10,125,50,.12)", hoverinfo: "skip" },
      { x: [], y: [], mode: "lines", line: { color: C.ink, width: 3 }, hovertemplate: "%{x}: %{y:+.1f}<extra></extra>" },
      { x: [mk[0]], y: [mk[1]], mode: "markers+text", marker: { color: C.cst, size: 14, line: { color: "#fff", width: 2 } },
        text: [mk[2]], textposition: "top left", visible: false, hoverinfo: "skip" },
    ], lay).then((p) => {
      let last = 0;
      tween(1500, (e) => {
        const n = Math.max(2, Math.round(e * x.length));
        if (n === last) return;
        last = n;
        Plotly.restyle(p, { x: [x.slice(0, n), x.slice(0, n)], y: [y.slice(0, n).map((v) => Math.max(0, v)), y.slice(0, n)] }, [0, 1]);
      }, () => { if (o.mark) Plotly.restyle(p, { visible: true }, [2]); });
    });
  }

  window.CSTViz = { C, MONO, fmt, ease, tween, countUp, style, whenStyled, map, waterfall, hbar, bars, curve, layout: base };
})();
