// Wheels for day and time
// ------------------------------------------------------------ wheels
// A set of wheels as on a phone: swipe, turn the mouse wheel, drag, click a line, arrow keys or type the number.
// cols: [{ name, items: [[value, text], …], value, loop, cls }]; change(values) after every turn. Returns { el, get }.
const WHEEL_H = 36, WHEEL_ROUNDS = 7;      // height of a line (css: --wh); a looping wheel is laid out this many times
function wheels(cols, change) {
  const el = document.createElement("div"); el.className = "wheels";
  el.innerHTML = cols.map((c, i) => `<div class="wheel ${c.cls || ""}" data-w="${i}" role="spinbutton" tabindex="0" aria-label="${esc(c.name)}"><div>${Array(c.loop ? WHEEL_ROUNDS : 1).fill(c.items.map((x) => `<span><i>${esc(x[1])}</i></span>`).join("")).join("")}</div></div>`).join("");
  const now = cols.map((c) => Math.max(0, c.items.findIndex((x) => x[0] === c.value)));
  const sts = [...el.children].map((w, i) => {
    const c = cols[i], n = c.items.length, line = [...w.firstElementChild.children], mid = c.loop ? n * (WHEEL_ROUNDS >> 1) : 0;
    let typed = "", typedAt = 0, idle = 0, raf = 0, goal = null;
    const at = () => Math.min(line.length - 1, Math.max(0, Math.round(w.scrollTop / WHEEL_H)));
    // the lines lie on a drum: further away they turn out of sight
    const turn = () => {
      raf = 0; const p = w.scrollTop / WHEEL_H;
      for (let k = Math.max(0, Math.floor(p) - 5); k <= Math.min(line.length - 1, Math.ceil(p) + 5); k++) {
        const d = k - p, a = d * .36, s = line[k].firstElementChild.style;      // (not on the line itself: Safari would snap to where it is drawn)
        if (Math.abs(a) > 1.45) { s.visibility = "hidden"; continue; }
        s.visibility = ""; s.transform = `translateY(${((Math.sin(a) / .36 - d) * WHEEL_H).toFixed(2)}px) scaleY(${Math.cos(a).toFixed(3)})`;
        s.opacity = Math.abs(d) < .5 ? "1" : (Math.cos(a) * .55).toFixed(3);
      }
    };
    const say = () => { const v = c.items[now[i]]; w.setAttribute("aria-valuetext", v[1]); w.setAttribute("aria-valuenow", now[i]); };
    const put = (k) => { w.scrollTop = k * WHEEL_H; turn(); };
    const go = (k) => { goal = Math.min(line.length - 1, Math.max(0, k)); w.scrollTo({ top: goal * WHEEL_H, behavior: calmOn() ? "auto" : "smooth" }); };
    const rest = () => { goal = null; if (!w._drag && Math.abs(w.scrollTop - at() * WHEEL_H) > 1) return go(at()); if (c.loop) { const k = mid + now[i]; if (Math.abs(at() - k) >= n) put(k); } };      // back to the middle round, unseen
    w.addEventListener("scroll", () => {
      raf ||= requestAnimationFrame(turn); clearTimeout(idle); idle = setTimeout(rest, 160);
      const v = at() % n; if (v !== now[i]) { now[i] = v; say(); change(get()); }
    }, { passive: true });
    w.addEventListener("click", (e) => { const k = line.indexOf(e.target.closest("span")); if (k >= 0 && !w._drag) go(k); });
    w.addEventListener("keydown", (e) => {
      const from = goal ?? at(), step = { ArrowDown: 1, ArrowUp: -1, PageDown: 5, PageUp: -5 }[e.key];
      if (step) { e.preventDefault(); go(from + step); }
      else if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); el.children[i + (e.key === "ArrowLeft" ? -1 : 1)]?.focus(); }
      else if (/^\d$/.test(e.key) && c.loop) {      // typed: 1, then 3 is 13; the nearest one there is
        e.preventDefault(); typed = performance.now() - typedAt < 1200 && typed.length < 2 ? typed + e.key : e.key; typedAt = performance.now();
        const best = c.items.map((x, k) => [Math.abs(x[0] - +typed), k]).sort((a, b) => a[0] - b[0])[0]; if (best) go(mid + best[1]);
        if (typed.length === 2) el.children[i + 1]?.focus();
      }
    });
    // with a mouse it can be dragged, too (a finger scrolls by itself)
    w.addEventListener("pointerdown", (e) => {
      w._drag = false; if (e.pointerType !== "mouse" || e.button) return;
      const y0 = e.clientY, top = w.scrollTop;
      const move = (m) => { if (!w._drag && Math.abs(m.clientY - y0) < 4) return; w._drag = true; w.classList.add("drag"); w.scrollTop = top + y0 - m.clientY; };
      const up = () => { removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); if (w._drag) { const k = at(); w.classList.remove("drag"); go(k); setTimeout(() => { w._drag = false; }); } };
      addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
    });
    say(); return () => put(mid + now[i]);
  });
  const get = () => cols.map((c, i) => c.items[now[i]][0]);
  // it has its place only once it is on the page
  const start = () => sts.forEach((f) => f()); requestAnimationFrame(start);
  return { el, get, start };
}
