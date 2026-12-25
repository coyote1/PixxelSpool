// Folds: boxes that open and shut
// ------------------------------------------------------------ folds
// The box takes its new size at once (its height is not animated: WebKit would blur every glass card below it again on
// each frame), what lies below glides along on its own layer, and the box and the cards around it are cut off at the edge
// that moves: nothing lies over anything else and no hole opens. Closing keeps the content until it is covered. A fold
// tapped again mid-way goes on from where the edge is.
const lastCut = { el: null, d: 0, lost: 0 };
function slideHeight(el, h0, h1, done, parts = []) {
  el._foldEnd?.(); const at = lastCut.el === el ? lastCut.d : null, held = at ? lastCut.lost : 0; lastCut.el = null;
  const list = parts.filter((x) => x?.animate), open = h1 > h0, d = Math.abs(h1 - h0);
  if (d < 2 || CALM.matches || !el.isConnected) return void done?.();
  if (!open && !list.length) { done?.(); glideBelow(el, d); return; }      // what was in it is gone already
  const from = at ?? (open ? d : 0), to = open ? 0 : d, how = motion.C[open ? "soft" : "close"], more = { fill: "both", composite: "add" };
  const under = below(el), next = under[0], anims = [], y = (v) => ({ transform: `translateY(${-v}px)` }), [cards, less] = shells(el, d), top = cards[cards.length - 1][0];
  // near its end the page gets too short to stay where it is: what stands above comes down by that much meanwhile
  const lost = open ? held : less, part = (v) => lost * v / d;
  for (const x of under) { const t = x.getBoundingClientRect().top, k = top.contains(x) ? 0 : 1; if (t - d < innerHeight) anims.push(x.animate([y(from - k * part(from)), y(to - k * part(to))], { ...how, ...more })); }
  if (lost) for (const x of [top, ...above(top)]) if (x.getBoundingClientRect().bottom + lost > 0) x.animate && anims.push(x.animate([y(-part(from)), y(-part(to))], { ...how, ...more }));
  for (const [x, r] of cards) { const cut = (v) => ({ clipPath: `inset(0px 0px ${v}px 0px round ${r})` }); anims.push(x.animate([cut(from), cut(to)], { ...how, fill: "both" })); }
  if (!open) list.forEach((x) => anims.push(x.animate([{ opacity: 1 - from / d }, { opacity: 0 }], { duration: 200, easing: "ease-out", fill: "both" })));
  const main = anims.find((a) => a.effect.getKeyframes()[0].clipPath);
  const end = (e) => {
    if (el._foldEnd !== end) return null; el._foldEnd = null;
    const cut = from + (to - from) * (main?.effect.getComputedTiming().progress ?? 1), was = e && next?.getBoundingClientRect().top;
    done?.(); anims.forEach((x) => x.cancel());
    if (e && next?.isConnected) glideBelow(el, was - next.getBoundingClientRect().top, under);
    lastCut.el = el; lastCut.d = cut; lastCut.lost = lost; queueMicrotask(() => { if (lastCut.el === el) lastCut.el = null; });
    return cut;
  };
  el._foldEnd = end; if (main) main.onfinish = end; else end();
}
// the box and the cards around it that get as much taller, each with the corners it has; and by how much the page scrolls
// back by itself once the box is shut
function shells(el, d) {
  const up = []; for (let x = el; x && !x.matches("main, body, section, #strip, #stripcard, .side, .dlg"); x = x.parentElement) up.push(x);
  const tall = (x) => x.offsetHeight, was = up.map(tall), css = el.style.cssText, y = scrollY, side = el.closest(".side"), sy = side?.scrollTop;
  el.style.cssText += `;height:${Math.max(0, was[0] - d)}px;min-height:0;box-sizing:border-box;overflow:hidden`;
  const now = up.map(tall), less = side ? sy - side.scrollTop : y - scrollY; el.style.cssText = css;
  if (scrollY !== y) scrollTo({ top: y, behavior: "instant" });
  if (side && side.scrollTop !== sy) side.scrollTop = sy;
  return [up.filter((x, i) => x === el || Math.abs(was[i] - now[i] - d) < 3 && !/^(rgba\(0, 0, 0, 0\)|transparent)$/.test(getComputedStyle(x).backgroundColor))
    .map((x) => [x, getComputedStyle(x).borderTopLeftRadius || "0px"]), Math.max(0, less)];
}
// what lies below a box: its next neighbours and those of the boxes around it, in the same column
function below(el) {
  if (el.closest(".dlg")) return [];
  const box = el.getBoundingClientRect(), list = [];
  for (let x = el; x && !x.matches("main, body, #strip, #stripcard"); x = x.parentElement)
    for (let s = x.nextElementSibling; s; s = s.nextElementSibling) {
      const r = s.getBoundingClientRect();
      if (r.height && r.top >= box.bottom - 2 && r.left < box.right && r.right > box.left && getComputedStyle(s).position !== "fixed") list.push(s);
    }
  return list;
}
// what stands above it, the other way round
function above(el) {
  const list = [];
  for (let x = el; x && !x.matches("main, body, .side"); x = x.parentElement)
    for (let s = x.previousElementSibling; s; s = s.previousElementSibling) if (!/fixed|sticky/.test(getComputedStyle(s).position)) list.push(s);
  return list;
}
// from: how far above (-) or below (+) its new place it was a moment ago
function glideBelow(el, from, list = below(el)) {
  if (Math.abs(from) < 2) return;
  for (const s of list) {
    const y = s.getBoundingClientRect().top;
    if (Math.min(y, y + from) < innerHeight) s.animate([{ transform: `translateY(${from}px)` }, { transform: "none" }], { ...motion.S.soft, composite: "add" });
  }
}
function fadeInParts(parts) {
  if (CALM.matches) return;
  parts.forEach((x, i) => x?.animate?.([{ opacity: 0, transform: "translateY(-6px)" }, { opacity: 1, transform: "none" }],
    { duration: 300, delay: 40 + i * 30, easing: "cubic-bezier(.2,.8,.3,1)", fill: "backwards" }));
}
// a box that shows its body with a class (AMS, climate, shopping list, options …)
function foldTo(box, open, cls = "open") {
  if (!box) return;
  box._foldEnd?.();
  if (box.classList.contains(cls) === open) return;
  if (CALM.matches || !box.getClientRects().length) { box.classList.toggle(cls, open); return; }
  const tall = () => box.getBoundingClientRect().height, h0 = tall(), parts = [...box.querySelectorAll(":scope > .foldbody, :scope > ul, :scope > #log")];
  const shown = parts.map((x) => getComputedStyle(x).display), hold = (on) => parts.forEach((x, i) => { x.style.display = on ? shown[i] : ""; if (!on) x.style.marginTop = ""; });
  box.classList.toggle(cls, open);
  const h1 = tall();
  let late = false;
  // the head already says "shut" while the content is still being covered; where that would change the height, it waits
  if (!open) {
    hold(true); const less = h0 - tall(), x = parts[0];
    if (x && less > 0 && less < 12) x.style.marginTop = parseFloat(getComputedStyle(x).marginTop) + less + "px";      // the head of an open box keeps a little more room below it
    if (Math.abs(tall() - h0) > 1) { late = true; hold(false); box.classList.add(cls); }
  }
  slideHeight(box, h0, h1, () => { if (late) box.classList.remove(cls); else if (!open) hold(false); }, parts);
  if (open) fadeInParts(parts);
}
// <details> the same way (hotend rack, external spools, serial number, help texts …)
document.addEventListener("click", (e) => {
  const sm = e.target.closest("summary"), d = sm?.parentElement;
  if (!d || d.tagName !== "DETAILS" || d.querySelector(":scope > summary") !== sm || CALM.matches) return;
  const ctl = e.target.closest("a, button, input, select, label");
  if (ctl && sm.contains(ctl)) return;
  e.preventDefault();
  const shut = d.classList.contains("shutting"); d._foldEnd?.();
  const h0 = d.getBoundingClientRect().height, open = shut || !d.open;
  d.open = open;
  const h1 = d.getBoundingClientRect().height;
  if (!open) { d.open = true; d.classList.add("shutting"); }      // its arrow turns right away
  const parts = [...d.children].filter((x) => x !== sm);
  slideHeight(d, h0, h1, () => { if (!open) { d.open = false; d.classList.remove("shutting"); } }, parts);
  if (open) fadeInParts(parts);
});
// a section of the storage: redraw() shows or hides its body, the sections after it glide to their new place
function foldSection(body, open, redraw) {
  const old = body(), calm = CALM.matches, last = foldSection.last, cut = last?.isConnected || last === old ? last?._foldEnd?.() ?? null : null; foldSection.last = null;
  const lost = lastCut.lost, y = scrollY;
  const go = (x, ...a) => { foldSection.last = x; if (cut !== null) { lastCut.el = x; lastCut.d = cut; lastCut.lost = lost; } slideHeight(x, ...a); };      // tapped again mid-way: on from there
  const top = (x) => x.getBoundingClientRect().top, was = new Map([...document.querySelectorAll("#cabs > *, #storage > *")].map((x) => [x, top(x)]));
  const copy = !open && !calm && old?.offsetHeight && old.id !== "overflow" && old.cloneNode(true);
  redraw();
  const b = body(); if (calm || !b) return;
  if (open) {
    const next = below(b)[0], d = next && was.has(next) ? top(next) - was.get(next) : b.offsetHeight;
    go(b, b.offsetHeight - d, b.offsetHeight); fadeInParts([b]); return;
  }
  // it stays in sight, without its content being redrawn, until it is covered
  const x = copy || b; if (copy) { copy.removeAttribute("id"); copy.inert = true; b.after(copy); }
  x.hidden = false;
  const next = below(x)[0], from = next && top(next); x.hidden = true; const d = next ? from - top(next) : x.offsetHeight; x.hidden = false;
  if (scrollY !== y) scrollTo({ top: y, behavior: "instant" });
  go(x, x.offsetHeight, x.offsetHeight - d, () => { if (copy) copy.remove(); else x.hidden = true; }, [x]);
}
