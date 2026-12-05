/* SAMPLE DATA, made up (see design/INTEGRATION_NOTES.md): random points around Zurich and round numbers, only to show the design.
   Replace window.SAMPLE with your model's output (same shapes, see cstviz.js). */
(function () {
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const hub = { lat: 47.386, lon: 8.505, label: "City hub (sample)" };
  const entry = { lat: 47.392, lon: 8.47, label: "Motorway exit (sample)" };
  const stops = Array.from({ length: 60 }, () => [47.345 + rnd() * 0.07, 8.47 + rnd() * 0.13]);

  // split the stops into sectors around a start point, then visit each sector nearest-first
  function rounds(from, n) {
    const ang = (s) => Math.atan2(s[0] - from.lat, s[1] - from.lon);
    const sorted = stops.slice().sort((a, b) => ang(a) - ang(b));
    const size = Math.ceil(sorted.length / n), out = [];
    for (let k = 0; k < n; k++) {
      let left = sorted.slice(k * size, (k + 1) * size), at = [from.lat, from.lon];
      const lat = [from.lat], lon = [from.lon];
      while (left.length) {
        left.sort((a, b) => Math.hypot(a[0] - at[0], a[1] - at[1]) - Math.hypot(b[0] - at[0], b[1] - at[1]));
        at = left.shift(); lat.push(at[0]); lon.push(at[1]);
      }
      out.push({ lat, lon });
    }
    return out;
  }

  window.SAMPLE = {
    hub, entry, stops,
    truck: rounds(entry, 4),
    cst: rounds(hub, 6),
    tunnel: { lat: [hub.lat, hub.lat - 0.01, 47.36], lon: [hub.lon, hub.lon - 0.08, 8.33] },
    waterfall: { start: ["Direct<br>truck", 100], steps: [["Last<br>mile", 30], ["Hub<br>handling", 15], ["Space", 10]],
                 end: "Left for the<br>funicular", unit: "CHF" },
    curve: { x: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100], y: [-20, -8, 4, 16, 28, 40, 52, 64, 76, 88] },
    co2: [["Direct truck", 900, "#f47230", "900 kg"], ["CST", 60, "#257de0", "60 kg"]],
    restocks: [["1 wave", 300], ["2 waves", 500], ["3 waves", 600], ["4 waves", 550]],
    stress: [["Normal", 60, 60], ["Line stops 60 min", 60, 60], ["Demand +40 %", 58, 60], ["Traffic −30 %", 45, 60]],
  };
})();
