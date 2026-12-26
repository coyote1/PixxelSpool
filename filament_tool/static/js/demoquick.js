// "Preview" of "Faster to the print" in the news: a print file comes into the queue, its plates are chosen by their pictures, and in the
// window that starts a print a spool without a tag gets its slot. All of it the real windows (queueup.js, queueAdd, printAgain) with made-up
// data (demostage.js): no file is sent, no printer is told.
function openDemoQuick() {
  const world = demoPrinter({ file: { name: "PixxelSpool", plates: [{ plate: 1, grams: 46, minutes: 95 }, { plate: 2, grams: 31, minutes: 70 }, { plate: 3, grams: 18, minutes: 42 }] }, pics: { 1: "static/news/part1.webp", 2: "static/news/part2.webp", 3: "static/news/part3.webp" } });
  let first = 0, going = false;
  const START = L("Add a print file: it goes into the queue and shows how far it is.");
  const hint = () => !world.entries().length ? world.busy() ? "" : START : world.busy() ? L("The next plate is up as soon as the printer is free.") : L("Tap Start. The spool in slot 2 has no Bambu tag, you assign it right there.");
  const q = demoQueue(world, { hint: START, added: () => arrive(), closed: () => clearTimeout(first) }); if (!q) return;
  new MutationObserver(() => { if (!going) q.say(hint()); }).observe(q.box, { childList: true });
  q.box.addEventListener("click", (e) => { if (going && e.target.closest("[data-qup]")) { queueUps = []; going = false; drawUps(); q.say(hint()); } });
  // the file on its way, as qupRun shows a real one
  async function arrive() {
    if (going) return; going = true; clearTimeout(first); q.say("");
    const u = { id: 1, file: { name: world.meta.name, size: world.meta.size }, step: "up", part: 0, why: "" }, wait = (ms) => new Promise((r) => setTimeout(r, ms)), gone = () => queueUps[0] !== u; queueUps = [u]; drawUps();      // gone: closed, or stopped
    for (let t0 = performance.now(), x = 0; x < 1;) { await wait(80); if (gone()) return; x = Math.min(1, (performance.now() - t0) / 2600); u.part = x * x * (3 - 2 * x); drawUps(); }
    u.step = "work"; drawUps(); await wait(800); if (gone()) return;
    u.step = "ask"; drawUps(); await queueAdd({ ...world.meta }); if (gone()) return;
    queueUps = []; going = false; drawUps(); drawQueue();
    q.say(hint());
  }
  first = setTimeout(arrive, 1300);
}
(window.NEWS_DEMOS ||= {}).quick = openDemoQuick;
