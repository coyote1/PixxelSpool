// A number runs from one value to another; text(v) is how one is written. A later run takes over where this one is
function runNumber(el, from, to, text, ms = 900) {
  const no = el._run = (el._run || 0) + 1, t0 = performance.now(); el._at = from;
  const step = (t) => {
    if (el._run !== no || !el.isConnected && t > t0 + 200) return;
    const x = calmOn() ? 1 : Math.max(0, Math.min(1, (t - t0) / ms)); el._at = from + (to - from) * (1 - (1 - x) ** 4); el.textContent = text(el._at); if (x < 1) requestAnimationFrame(step);
  };
  step(t0);
}
// Movement of the strip and its card
// Surfaces grow out of what was tapped, rings and colors travel to their new place, everything on springs that can turn
// back halfway. motion.tempo = 5 in the console shows it five times slower.
const motion = (() => {
  const LINEAR = CSS.supports("transition-timing-function", "linear(0, 1)");
  // a spring as in SwiftUI: how fast (seconds) and how much it swings (1 = not at all), written down as a curve
  function spring(response, damping) {
    const w = 2 * Math.PI / response, z = Math.min(damping, .9999), wd = w * Math.sqrt(1 - z * z);
    const x = (t) => 1 - Math.exp(-z * w * t) * (Math.cos(wd * t) + z * w / wd * Math.sin(wd * t));
    let end = 0;
    for (let t = 0; t < 3; t += 1 / 240) if (Math.abs(1 - x(t)) > .0012) end = t;
    const n = Math.max(24, Math.round(end * 70)), pts = Array.from({ length: n + 1 }, (_, i) => (i === n ? 1 : +x(end * i / n).toFixed(4)));
    return { duration: Math.round(end * 1000), easing: LINEAR ? `linear(${pts.join(",")})` : "cubic-bezier(.2,.9,.25,1)" };
  }
  const S = { open: spring(.44, .8), close: spring(.36, .92), fly: spring(.5, .76), soft: spring(.5, .95), snap: spring(.3, .68), page: spring(.5, 1), fill: spring(.7, .9), nudge: spring(.5, .7) };
  // the same springs as plain curves (never more than 1.4 % off). Safari moves nothing with linear(...) on its own: every step
  // waits for the page and comes at 60 Hz at most. Curves run beside the page there, at 120 Hz: for whatever moves far or in large numbers
  const curve = (duration, ...p) => ({ duration, easing: `cubic-bezier(${p.join(",")})` });
  const C = { open: curve(467, .244, .18, .17, 1.199), close: curve(334, .227, .111, .219, .994), fly: curve(510, .201, .031, .186, 1.269), soft: curve(536, .224, .149, .167, 1.039), page: curve(573, .193, .086, .136, 1.031) };
  // the same springs for the transitions in strip.css
  for (const [name, s] of [["--spring-snap", S.snap], ["--spring-fly", S.fly]]) document.documentElement.style.setProperty(name, `${s.duration}ms ${s.easing}`);

  // live: running now. held: over, but with fill "both" they keep their last picture until the next movement
  const live = new Set(), held = new Set();
  const M = { S, C, live, tempo: 1 };
  M.ease = (ms) => ({ duration: ms, easing: "cubic-bezier(.3,0,.3,1)" });
  M.later = (ms, f) => setTimeout(f, ms * M.tempo);
  M.run = (el, frames, how, more = {}) => {
    if (calmOn() || !el) return null;
    const o = { ...how, fill: "backwards", ...more };
    const a = el.animate(frames, { ...o, duration: o.duration * M.tempo, delay: (o.delay || 0) * M.tempo });
    live.add(a); M.way?.add(a);
    a.finished.then(() => { live.delete(a); if (o.fill === "both") held.add(a); }, () => live.delete(a));
    return a;
  };
  M.stop = () => { for (const set of [live, held, M.way?.all || []]) set.forEach((a) => a.cancel()); live.clear(); held.clear(); M.way = null; };
  // a movement somebody may turn back halfway: everything that starts in this moment. turn() plays all of it the other way
  // from where it is, so nothing can jump, and says how many ms are left until it is back at its start (or at its end)
  M.way = null;
  M.begin = () => {
    const all = new Set(), W = M.way = { all, rate: 1, t: 0, at: null, add: (a) => all.add(a) };
    queueMicrotask(() => { W.add = () => {}; });
    W.now = () => { const now = document.timeline.currentTime; if (W.at === null) W.at = Math.max(...[...all].map((a) => a.startTime ?? now)); return Math.max(0, W.t + (now - W.at) * W.rate); };
    W.turn = (end) => {
      W.t = W.now(); W.at = document.timeline.currentTime; W.rate = W.rate > 0 ? -1.2 : 1;
      all.forEach((a) => { a.playbackRate = W.rate; a.startTime = W.at - W.t / W.rate; });
      return W.rate < 0 ? W.t / 1.2 : Math.max(0, end - W.t);
    };
    return W;
  };
  M.rect = (el) => el?.getBoundingClientRect();
  M.px = (n) => n.toFixed(2) + "px";
  // the frame that shows el (its own place: r) at the place "at". From its center, as elements are without a transform-origin:
  // one more property in the frames and the browser would work out every step on the page
  M.shift = (r, at) => `translate(${M.px(at.left - r.left + (at.width - r.width) / 2)},${M.px(at.top - r.top + (at.height - r.height) / 2)}) scale(${(at.width / r.width).toFixed(4)},${(at.height / r.height).toFixed(4)})`;
  // el travels from a place on the screen to its own. more.at: its own place, where it is known already
  M.fly = (el, from, how, { at, delay = 0 } = {}) => {
    const r = at || M.rect(el); if (!el || !from?.width || !r?.width) return null;
    return M.run(el, [{ transform: M.shift(r, from) }, { transform: "translate(0px,0px) scale(1,1)" }], how, { delay });
  };
  // steps of a row that starts one after the other: a long one (four AMS) does not take longer than a short one
  M.steps = (n, step, all = 240) => Math.min(step, all / Math.max(1, n));
  // one after the other: up into place and out of a slight blur
  M.appear = (els, first = 60, step = 24, y = 9) => els.filter(Boolean).forEach((el, i, list) => {
    if (!i) step = M.steps(list.length, step);
    M.run(el, [{ transform: `translateY(${y}px)` }, { transform: "none" }], C.soft, { delay: first + i * step });
    M.run(el, [{ opacity: 0, filter: "blur(5px)" }, { opacity: 1, filter: "blur(0px)" }], M.ease(240), { delay: first + i * step });
  });
  // a part r of the box R: as a clip path, and as the place of a surface inside it
  M.inset = (r, R, round) => `inset(${M.px(r.top - R.top)} ${M.px(R.right - r.right)} ${M.px(R.bottom - r.bottom)} ${M.px(r.left - R.left)} round ${M.px(round)})`;
  M.box = (r, R, round) => ({ left: M.px(r.left - R.left), top: M.px(r.top - R.top), width: M.px(r.width), height: M.px(r.height), borderRadius: M.px(round) });
  return M;
})();
