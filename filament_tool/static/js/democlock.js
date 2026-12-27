// "Preview" of the pixel clock in the news: the pictures a real clock shows (clock.js), one after the other. A tap on a line shows it
// here and nowhere else: this window knows no clock, and testClock, which shows a view on a real one, is never called.
function openDemoClock() {
  const end = demoStage(); if (!end) return;
  const VIEWS = [["scan", L("Spool scanned"), L("Color and slot, or new, unknown")], ["weight", L("Spool on the scale"), L("First its slot, then what is left and the slot in turn")],
    ["print", L("Print progress"), L("Percent and time")], ["back", L("Put back"), L("It came out of the AMS")], ["done", L("Print finished"), L("Also a pause or stop")], ["attention", L("Printer needs you"), L("Error, filament short, clear the plate")]];
  const STILL = { weight: 14, done: 12, attention: 6 };      // the picture in the list, as in the window with its settings
  const win = winFrame("orderdlg ordnew clockdlg democlock", `<h3>${esc(L("Pixel clock"))}</h3><p class="sub">${esc(L("What happens at your printer and scale shows up on the clock. Tap a line to see it."))}</p>
    <div class="clockface"><canvas width="640" height="160" role="img" aria-label="${esc(L("Preview"))}"></canvas></div>
    <div class="optcard clockcard">${VIEWS.map(([k, t, sub]) => `<div class="clockline" data-cv="${k}"><button type="button" class="clockpick" aria-pressed="false"><canvas width="192" height="48" aria-hidden="true"></canvas><span><b>${esc(t)}</b><small>${esc(sub)}</small></span></button></div>`).join("")}</div>`, { x: true });
  const big = win.box.querySelector(".clockface canvas"), lines = [...win.box.querySelectorAll(".clockline")];
  let px = null, view = 0, frame = 0, own = false, t = 0;
  const look = (i) => { view = i; frame = 0; lines.forEach((l, k) => { l.classList.toggle("on", k === i); l.querySelector("button").setAttribute("aria-pressed", String(k === i)); }); if (px && calmOn()) clockDraw(big, px, VIEWS[i][0], STILL[VIEWS[i][0]] || 30); };
  // ten pictures a second, as on the clock; after its turn the next view, until somebody chooses one
  const step = () => { if (!document.hidden) { clockDraw(big, px, VIEWS[view][0], frame++); if (!own && frame >= CLOCK_FRAMES) look((view + 1) % VIEWS.length); } t = setTimeout(step, 100); };
  clockPixels().then((p) => { px = p; if (!px || win.wrap._gone) return; lines.forEach((l, i) => clockDraw(l.querySelector("canvas"), px, VIEWS[i][0], STILL[VIEWS[i][0]] || 30)); look(view); if (!calmOn()) step(); });
  win.wrap.addEventListener("click", (e) => { const l = e.target.closest(".clockline"); if (l) { own = true; look(lines.indexOf(l)); } });
  look(0); win.then(() => { clearTimeout(t); end(); });
}
(window.NEWS_DEMOS ||= {}).clock = openDemoClock;
