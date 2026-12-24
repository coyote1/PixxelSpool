// Folds: boxes that open and shut
// ------------------------------------------------------------ folds
// The box takes its new size at once (its height is not animated: WebKit would blur every glass card below it again on
// each frame), what lies below glides to its new place on its own layer. Opening fades the new content in, closing first
// fades it out. A fold tapped again mid-way first jumps to the end of the last glide.
function slideHeight(el, h0, h1, done, parts = []) {
  el._foldEnd?.();
  const list = parts.filter((x) => x?.animate), calm = CALM.matches || !el.isConnected;
  if (h1 >= h0 - 2 || calm || !list.length) { done?.(); if (!calm && h1 > h0 + 2) glideBelow(el, h0 - h1); return; }
  const anims = list.map((x) => x.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(-4px)" }],
    { duration: 110, easing: "cubic-bezier(.4,0,1,1)", fill: "forwards" }));
  const end = (e) => {
    if (el._foldEnd !== end) return; el._foldEnd = null;
    const list = below(el), next = list[0], y = next?.getBoundingClientRect().top;
    done?.(); anims.forEach((x) => x.cancel());
    if (e?.type === "finish" && next) glideBelow(el, y - next.getBoundingClientRect().top, list);      // looked up before: a box now hidden has no place
  };
  el._foldEnd = end; anims[0].onfinish = end;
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
  const h0 = box.getBoundingClientRect().height;
  box.classList.toggle(cls, open);
  const h1 = box.getBoundingClientRect().height;
  if (!open) box.classList.add(cls);
  const parts = [...box.querySelectorAll(":scope > .foldbody, :scope > ul, :scope > #log")];
  slideHeight(box, h0, h1, () => { if (!open) box.classList.remove(cls); }, parts);
  if (open) fadeInParts(parts);
}
// <details> the same way (hotend rack, external spools, serial number, help texts …)
document.addEventListener("click", (e) => {
  const sm = e.target.closest("summary"), d = sm?.parentElement;
  if (!d || d.tagName !== "DETAILS" || d.querySelector(":scope > summary") !== sm || CALM.matches) return;
  const ctl = e.target.closest("a, button, input, select, label");
  if (ctl && sm.contains(ctl)) return;
  e.preventDefault();
  d._foldEnd?.();
  const h0 = d.getBoundingClientRect().height, open = !d.open;
  d.open = open;
  const h1 = d.getBoundingClientRect().height;
  if (!open) d.open = true;
  const parts = [...d.children].filter((x) => x !== sm);
  slideHeight(d, h0, h1, () => { if (!open) d.open = false; }, parts);
  if (open) fadeInParts(parts);
});
// a section of the storage: redraw() shows or hides its body, the sections after it glide to their new place
function foldSection(body, open, redraw) {
  const go = () => {
    const was = new Map([...document.querySelectorAll("#cabs > *, #storage > *")].map((x) => [x, x.getBoundingClientRect().top]));
    const list = open ? [] : below(body());
    redraw();
    const b = body(), after = open ? below(b) : list, next = after[0];
    if (CALM.matches || !next || !was.has(next)) return;
    glideBelow(b, was.get(next) - next.getBoundingClientRect().top, after);
    if (open) fadeInParts([b]);
  };
  if (open || CALM.matches || !body()?.offsetHeight) return go();
  body().animate([{ opacity: 1 }, { opacity: 0 }], { duration: 110, easing: "cubic-bezier(.4,0,1,1)" }).onfinish = go;
}
