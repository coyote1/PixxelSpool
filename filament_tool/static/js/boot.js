// The loading screen (index.html #boot, boot.css) and how it opens into the page
// ------------------------------------------------------------ start
// The icon flies to the logo in the header and is the logo from then on; the page behind settles at the same time. Where no header is in sight (sign-in, setup wizard) or without motion it only fades.
// Smooth also while the page is busy: it is drawn behind the loading screen before anything takes off, and all that moves is handed to the browser at once.
const BOOT_MS = 1300;
// the spool as boot.css turns it, ms after its start: rolled in, a rest, then a turn with every WIND.turn. Its angle and speed (degrees, degrees per ms)
const WIND = { rolled: 900, from: 1150, turn: 1900, x1: .6, x2: .3 };
function bootTurn(t) {
  if (t <= WIND.from) return [0, 0];
  const p = (t - WIND.from) % WIND.turn / WIND.turn, { x1, x2 } = WIND, x = (u) => 3 * u * (1 - u) ** 2 * x1 + 3 * u * u * (1 - u) * x2 + u ** 3;
  let a = 0, b = 1; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (x(m) < p) a = m; else b = m; }
  return [-360 * (3 * a * a - 2 * a ** 3), -360 * 6 * a * (1 - a) / (3 * (1 - a) ** 2 * x1 + 6 * a * (1 - a) * (x2 - x1) + 3 * a * a * (1 - x2)) / WIND.turn];
}
// from there it runs out: on with the speed it has and to a standstill at the end of the turn, in ms (a little longer where it would have to hurry). The curve starts as steep as the speed
function bootRest(t, ms) {
  const [from, speed] = bootTurn(t), way = 360 + from; ms = Math.max(ms, way / .4);
  const steep = Math.abs(speed) * ms / way, x = Math.min(1 / 3, 1 / steep);
  return { from, ms, easing: `cubic-bezier(${x.toFixed(5)}, ${(x * steep).toFixed(5)}, .66667, 1)` };
}
// a movement that waits first. Safari starts one with a delay only when the page has a moment, one that stands still at first runs on its own
const bootMove = (el, from, to, how, wait = 0, at = document.timeline.currentTime) => {
  const ms = wait + how.duration, a = el.animate([{ ...from, offset: 0 }, { ...from, offset: wait / ms, easing: how.easing || "ease-out" }, { ...to, offset: 1 }], { duration: ms, fill: "both" });
  a.startTime = at; return a;
};
function bootDone() {
  const boot = $("#boot"), body = document.body, now = () => document.timeline.currentTime;
  if (!boot) return body.classList.remove("booting");
  if (boot._done) return;
  boot._done = true;
  const roll = boot.querySelector(".bootroll svg"), wind = roll.getAnimations?.().find((a) => a.animationName === "bootwind");
  const still = () => calmOn() || document.hidden || !wind, page = motion.C.page, leave = 130;
  // without the flight: icon and word go before the page behind them is there
  const fade = () => {
    boot.classList.add("fade"); body.classList.remove("booting", "drawn"); setTimeout(() => boot.remove(), document.hidden ? 0 : 600);
    if (!boot.animate) return;
    bootMove(boot.querySelector(".bootbox"), { opacity: 1 }, { opacity: 0 }, { duration: 140 }, 100);
    bootMove(boot, { opacity: 1 }, { opacity: 0 }, { duration: 300 }, 100).onfinish = () => boot.remove();
  };
  const go = (land) => {
    const logo = $("header img.logo"), word = $("header h1"), to = logo?.getBoundingClientRect();
    if (still() || body.classList.contains("locked") || wiz.open || spoolPage || document.querySelector(".dlgwrap") || !to?.width || to.bottom < 0 || !logo.checkVisibility?.({ visibilityProperty: true })) return fade();
    const badge = boot.querySelector(".booticon"), at = now(), wait = Math.max(0, land - page.duration - at), move = (el, from, to, how, more = 0) => bootMove(el, from, to, how, wait + more, at);
    boot.classList.add("fly"); body.classList.add("landing"); body.classList.remove("booting", "drawn");
    // the word goes first, then the icon takes off: nothing stands there any more when the page appears. It comes back beside the logo, so the two never cross
    bootMove(boot.querySelector(".bootname"), { opacity: 1, transform: "translateY(0px) scale(1)" }, { opacity: 0, transform: "translateY(-5px) scale(.97)" }, { duration: leave }, Math.max(0, wait - leave), at);
    if (word) move(word, { opacity: 0, transform: "translateX(-14px)" }, { opacity: 1, transform: "translateX(0px)" }, { duration: 380, easing: page.easing }, page.duration * .42).onfinish = (e) => e.target.cancel();
    move(boot.querySelector(".bootglow"), { opacity: .5 }, { opacity: 0 }, { duration: 220 });
    move(boot.querySelector(".bootbg"), { opacity: .999 }, { opacity: 0 }, { duration: 320 });
    bootOpen(page, move);
    const down = () => { body.classList.remove("landing"); boot.remove(); };
    move(badge, { transform: "translate(0px,0px) scale(1,1)" }, { transform: motion.shift(badge.getBoundingClientRect(), to) }, page).finished.then(down, down);
  };
  body.classList.add("drawn");
  let start = () => {
    start = () => {};
    if (still()) return fade();
    // the data can be there at once: the spool still rolls in all the way and makes its turn, counted from when it was first seen
    const born = now() - wind.currentTime, t = now() - born, from = Math.max(t, WIND.rolled), rest = bootRest(from, Math.max(t, BOOT_MS) + leave + page.duration - from);
    roll.style.animationName = "bootturn";
    roll.animate([{ transform: `rotate(${rest.from}deg)` }, { transform: "rotate(-360deg)" }], { duration: rest.ms, delay: from - t, easing: rest.easing, fill: "forwards" }).startTime = born + t;
    const land = born + from + rest.ms;
    setTimeout(() => go(land), Math.max(0, land - page.duration - leave - now()));
  };
  requestAnimationFrame(() => setTimeout(() => start())); setTimeout(() => start(), document.hidden ? 0 : 400);      // once the page is drawn (nobody draws a page that is not seen)
}
// the page settles into place, part after part: the strip from its side, the bars of the phone from below, the rest upwards
function bootOpen(s, move) {
  const from = (el, t, i = 0) => { if (el?.checkVisibility?.()) move(el, { transform: t }, { transform: "translate(0px,0px)" }, { duration: s.duration + 90, easing: s.easing }, i * 35).onfinish = (e) => e.target.cancel(); };
  const parts = [...$("#" + view)?.children || []].filter((el) => { const r = el.getBoundingClientRect(); return r.height && r.top < innerHeight; });
  from($("#strip"), "translate(-40px,0px)");
  from($("#stripbar"), "translate(0px,90px)"); from($("#tabbar"), "translate(0px,110px)", 1);
  parts.forEach((el, i) => from(el, `translate(0px,${26 + i * 8}px)`, i));
}
