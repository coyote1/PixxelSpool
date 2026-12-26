// "Preview" of "Prints at the time you want" in the news: the real window to plan a print (planAsk) and the real queue, with made-up data
// (demostage.js). It opens by itself, the wheels turn to a morning and the AMS dries before; every bit can be changed, nothing is planned.
function openDemoPlan() {
  const world = demoPrinter({ file: { name: L("Key tag"), plates: [{ plate: 1, grams: 84, minutes: 215 }] }, pics: { 1: "static/news/part3.webp" }, queued: true });
  let first = 0, own = false;
  const q = demoQueue(world, { hint: L("Tap the clock and choose when it starts."), closed: () => clearTimeout(first) }); if (!q) return;
  const planned = () => world.entries()[0]?.start_at;
  // the queue is drawn anew after every change: what it says now
  new MutationObserver(() => { const e = world.entries()[0]; q.say(!e ? "" : e.start_at ? L("It starts by itself, while you sleep or are out. Tap the clock to change it.") : L("Tap the clock and choose when it starts.")); }).observe(q.box, { childList: true });
  q.win.box.addEventListener("pointerdown", () => clearTimeout(first)); q.win.box.addEventListener("keydown", () => clearTimeout(first));
  first = setTimeout(async () => {
    if (q.win.wrap._gone || planned() || winTop() !== q.win.wrap) return;
    planAsk(queueData.entries[0]); const w = document.querySelector(".plandlg").closest(".dlgwrap"), stop = () => { own = true; };
    for (const e of ["pointerdown", "wheel", "keydown"]) w.addEventListener(e, stop, { passive: true, capture: true });
    // half past six on the first morning that leaves the AMS its hours
    const d = new Date(); d.setHours(6, 30, 0, 0); while (d - Date.now() < 10 * 36e5) d.setDate(d.getDate() + 1);
    const days = Math.round((new Date(d).setHours(12) - new Date().setHours(12, 0, 0, 0)) / 864e5), step = (ms) => new Promise((r) => setTimeout(r, ms));
    // tapped like a finger would: the line of the value, the nearest one in a wheel that goes round
    const turn = (i, k, n) => { const el = w.querySelectorAll(".wheel")[i], lines = [...el.firstElementChild.children], now = Math.round(el.scrollTop / WHEEL_H); lines.map((x, j) => [Math.abs(j - now), j]).filter(([, j]) => j % n === k).sort((a, b) => a[0] - b[0]).slice(0, 1).forEach(([, j]) => lines[j].click()); };
    for (const [ms, f] of [[900, () => turn(0, days, 99)], [500, () => turn(1, 6, 24)], [500, () => turn(2, 6, 12)], [1500, () => { const s = w.querySelector("[data-pdry]"); if (!s.querySelector('[value="8"]')) return; s.value = "8"; s.dispatchEvent(new Event("input", { bubbles: true })); }]]) {
      await step(ms); if (own || w._gone || winTop() !== w) return; f();
    }
  }, 1100);
}
(window.NEWS_DEMOS ||= {}).plan = openDemoPlan;
