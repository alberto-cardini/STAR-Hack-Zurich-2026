/* Slide engine for <body class="cst-deck">. No data, no charts: it moves between .slide sections and calls you back.
   CSTDeck.init({
     enter: { name(slide) {...} },   // run when a slide with data-enter="name" opens (draw / animate its chart here)
     leave: { name(slide) {...} },   // run when a slide with data-leave="name" closes (stop an animation)
     map(step) {...},                // run when a slide with data-map="step" opens; the .d-mapstage is shown meanwhile
   })
   Keys (arrows, space, PgUp/PgDn, Home/End), mouse wheel, swipe, dots, ← → buttons; slides.html#4 opens slide 4.
   Elements with data-count="1234" (and data-dec, data-sign) count up from 0 each time their slide opens. */
(function () {
  function init(o = {}) {
    const slides = [...document.querySelectorAll(".cst-deck .slide")];
    const $ = (s) => document.querySelector(s);
    slides.forEach((s) => s.querySelectorAll("[data-a]").forEach((el, i) => el.style.setProperty("--d", (0.15 + i * 0.12) + "s")));
    const dots = $(".d-dots");
    if (dots) {
      dots.innerHTML = slides.map((_, i) => `<button aria-label="Slide ${i + 1}"></button>`).join("");
      dots.querySelectorAll("button").forEach((b, i) => b.addEventListener("click", () => go(i)));
    }
    let cur = -1;
    function go(i) {
      i = Math.max(0, Math.min(slides.length - 1, i));
      if (i === cur) return;
      const prev = slides[cur];
      if (prev) {
        prev.classList.remove("active");
        const l = prev.dataset.leave;
        if (l && o.leave && o.leave[l]) o.leave[l](prev);
      }
      slides.forEach((s, k) => s.classList.toggle("past", k < i));
      const s = slides[i];
      s.classList.add("active");
      cur = i;
      document.body.classList.toggle("on-dark", s.classList.contains("dark"));
      document.body.classList.toggle("map-on", s.dataset.map !== undefined);
      if (s.dataset.map !== undefined && o.map) o.map(+s.dataset.map, s);
      if ($(".d-chapter")) $(".d-chapter").textContent = s.dataset.chapter || "";
      if ($(".d-count")) $(".d-count").textContent = String(i + 1).padStart(2, "0") + " / " + String(slides.length).padStart(2, "0");
      if ($(".d-progress div")) $(".d-progress div").style.width = (100 * i / Math.max(1, slides.length - 1)) + "%";
      if (dots) dots.querySelectorAll("button").forEach((b, k) => b.classList.toggle("on", k === i));
      if (window.CSTViz) s.querySelectorAll("[data-count]").forEach((el) =>
        CSTViz.countUp(el, +el.dataset.count, { dec: +(el.dataset.dec || 0), sign: !!el.dataset.sign }));
      const e = s.dataset.enter;
      if (e && o.enter && o.enter[e]) o.enter[e](s);
      history.replaceState(null, "", "#" + (i + 1));
    }
    const nx = $(".d-nav.next"), pv = $(".d-nav.prev");
    if (nx) nx.addEventListener("click", () => go(cur + 1));
    if (pv) pv.addEventListener("click", () => go(cur - 1));
    window.addEventListener("keydown", (e) => {
      if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); go(cur + 1); }
      else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); go(cur - 1); }
      else if (e.key === "Home") go(0); else if (e.key === "End") go(slides.length - 1);
    });
    let lock = 0, acc = 0;
    window.addEventListener("wheel", (e) => {
      e.preventDefault();
      const now = Date.now();
      if (now < lock) return;
      acc += e.deltaY;
      if (Math.abs(acc) > 40) { go(cur + (acc > 0 ? 1 : -1)); acc = 0; lock = now + 900; }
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
    return { go, get current() { return cur; } };
  }
  window.CSTDeck = { init };
})();
