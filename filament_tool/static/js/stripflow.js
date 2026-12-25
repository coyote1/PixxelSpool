// Strip: the page flows into its new width
// The page is laid out for its new width at once, and everything on it travels from where it was to where it is: with
// transforms only, so nothing is laid out again on the way. A part inside a part that moves only makes up the difference
// (mostly none). Surfaces that change their size are drawn by a stand-in behind the page, text that breaks into other
// lines fades over. A storage is one piece, however many spools are in it: it takes its new size as a whole, and a picture
// of how it was fades out on top of it. What stays out of sight does not move at all.
// Only translate, scale and opacity, on plain curves: these the browser moves beside the page, also in Safari (motion.js).
const pageFlow = (() => {
  const { rect, px } = motion, layer = document.createElement("div"); layer.id = "stripskin"; layer.setAttribute("aria-hidden", "true");
  const anims = new Set(), skins = new Map(), olds = new Set(); let turn = 0;
  const main = $("main"), range = document.createRange();
  const words = (e) => { range.selectNodeContents(e); return range.getBoundingClientRect(); };
  const place = (e) => { const s = skins.get(e); return rect(s || e); };      // on its way: what is seen of it
  const PICTURE = "svg, img, canvas, video, input, select, textarea, .swatch, .srring";
  const solid = (cs) => cs.backgroundColor !== "rgba(0, 0, 0, 0)" || cs.backgroundImage !== "none" || cs.boxShadow !== "none" || ["Top", "Right", "Bottom", "Left"].some((x) => parseFloat(cs[`border${x}Width`]) > 0 && cs[`border${x}Style`] !== "none");

  // badges and frames the style sheet draws: they hang on the edges of their element
  const spot = (e, p) => { const c = getComputedStyle(e, p); return c.content !== "none" && c.content !== "normal" && c.position === "absolute" && c.display !== "none" ? { left: c.left, top: c.top, width: c.width, height: c.height } : null; };

  const STORAGE = "#cabs .grid";
  // a storage: where its places start (beside the numbers of the rows), and the rows in sight, for its picture
  function shelf(e) {
    const kids = [...e.children], first = kids.find((k) => k.matches(".slot")); if (!first) return null;
    const at = kids.map((k) => (k.matches(".slot") ? rect(k) : null)), seen = (r) => r && r.bottom > 0 && r.top < innerHeight && r.width;
    let a = at.findIndex(seen), b = at.findLastIndex(seen); if (a < 0) return { x: rect(first).left };
    const top = at[a].top; while (a && !at[a - 1]) a--;      // with the number of the row
    const edge = new Map(kids.slice(a, b + 1).filter((k, i) => at[a + i] && (at[a + i].bottom > innerHeight || at[a + i].top < 0)).map((k) => { const c = getComputedStyle(k); return [k, [c.scale, c.translate]]; }));      // half in sight: as far as slotflow got (forms.css)
    return { x: at.find(Boolean).left, top, edge, kids: kids.slice(a, b + 1), cls: e.className, css: e.style.cssText, wide: e.offsetWidth };
  }

  // everything in sight (and a bit beyond, it may come into sight) with its place: [element, its record above]
  function take() {
    const out = [], walk = (e, up) => {
      if (out.length > 4000) return;
      const cs = getComputedStyle(e); if (cs.display === "none" || cs.position === "fixed" || e.matches(".oldshelf")) return;
      if (cs.display === "contents") { for (const c of e.children) walk(c, up); return; }
      const r = place(e); if (r.bottom < -.1 * innerHeight || r.top > 1.35 * innerHeight || !r.width && !r.height) return;
      if (cs.display === "inline") return;      // moves with the block it is in
      if (e.matches(STORAGE)) { out.push({ e, up, r, shelf: shelf(e) }); return; }
      const kids = [...e.children], picture = e.matches(PICTURE);
      // lines of text are one piece: inline parts cannot move on their own
      const flex = /flex|grid/.test(cs.display), lines = !picture && !flex && !kids.some((k) => k.matches("input, select, textarea, img, canvas, video")) && ([...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) || kids.length > 0 && kids.every((k) => /^(inline|none)/.test(getComputedStyle(k).display)));
      const rec = { e, up, r, picture, lines, t: lines ? words(e) : null, few: kids.length < 12 };
      if (!picture && !lines) rec.pseudo = ["::before", "::after"].map((p) => [p, spot(e, p)]).filter((p) => p[1]);
      out.push(rec); if (!picture && !lines) for (const c of kids) walk(c, rec);
    };
    for (const c of main.children) if (!c.matches(".side")) walk(c, null);
    out.top = rect($("header"))?.bottom || 0; taken = true; return out;
  }
  // Tiles that move with the scroll position (slotflow in forms.css) stand still meanwhile, or every one of them would be
  // worked out anew with each step. Storages far below rest altogether, with their old height: nobody sees them, and with a
  // thousand spools they are most of the work
  const TILES = "#cabs .slot, #catalog .colors > .color", resting = new Set();
  let taken = false;      // only read so far: everything else is read as well before the first change (stop)
  function rest() {
    taken = false;
    const all = [...document.querySelectorAll(STORAGE + ":not(.oldshelf), #catalog .colors")].map((g) => [g, rect(g)]).filter(([, r]) => r.height);
    const cut = (r) => r.height && (r.top < 0 ? r.bottom > 0 : r.top < innerHeight + 20 && r.bottom > innerHeight), edge = [];
    if (!calmOn()) for (const [g, r] of all) if (!g.matches(".still") && cut(r)) for (const e of g.querySelectorAll(TILES)) if (cut(rect(e))) { const c = getComputedStyle(e); if (c.scale !== "none" && c.scale !== "1") edge.push([e, c.scale, c.translate]); }
    for (const [g, r] of all) { g.classList.add("still"); resting.add(g); if (r.top > 1.6 * innerHeight && g.matches(STORAGE)) { g.style.height = px(r.height); g.style.contentVisibility = "hidden"; } }
    for (const [e, scale, translate] of edge) go(e, [{ scale, translate }, { scale: "1", translate: "0px 0px" }], motion.ease(200));      // half in sight: softly into the grid, as in wake
  }
  function wake(me) {      // once everything stands: one after the other, until something moves again
    if (turn !== me) return;
    const some = [], tiles = []; for (const g of resting) { tiles.push(...g.querySelectorAll(TILES)); some.push(g); if (tiles.length > 60) break; }
    if (!some.length) return fitCabs();
    const edge = tiles.filter((e) => { const r = rect(e); return r.height && (r.top < 0 ? r.bottom > 0 : r.top < innerHeight && r.bottom > innerHeight); });
    for (const g of some) { resting.delete(g); g.style.height = g.style.contentVisibility = ""; g.classList.remove("still"); }
    setTimeout(wake, 50, me);
    edge.forEach((e) => e.animate([{ scale: "1", translate: "0px 0px" }, {}], { ...motion.ease(200), duration: 200 * motion.tempo }));      // half in sight: softly to where slotflow has them
  }
  // the page keeps the line that stood at its top
  const anchor = (was) => {
    if (scrollY < 4) return null; const top = was.top;
    const a = was.find((x) => x.r.top >= top && x.r.top < innerHeight * .7 && (x.lines || x.picture)); return a && { e: a.e, top: a.r.top };
  };

  const go = (el, frames, how, more = {}) => {
    const o = { fill: "backwards", ...how, ...more }, a = el.animate(frames, { ...o, duration: o.duration * motion.tempo, delay: (o.delay || 0) * motion.tempo });
    anims.add(a); motion.way?.add(a); a.finished.then(() => anims.delete(a), () => anims.delete(a)); return a;
  };
  // a picture that was turned into a part of the page meanwhile (patchHtml) is none any more
  const clear = () => { olds.forEach((g) => g.matches(".oldshelf") && g.remove()); olds.clear(); skins.forEach((s, e) => { e.classList.remove("skinned"); requestAnimationFrame(() => skins.has(e) || e.classList.remove("skinstill")); }); skins.clear(); layer.replaceChildren(); layer.remove(); };
  // a storage from its old size into the new one, its picture on the same way; over: what the part around it moves
  function moveShelf(x, over, how) {
    const { r, n, k, sn, shelf: s, pic: g, pn } = x, T = (a, b, kx, ky) => ({ transform: `translate(${px(a)},${px(b)}) scale(${kx.toFixed(5)},${ky.toFixed(5)})` });
    const cx = n.left + n.width / 2; go(x.e, [T(s.x - cx - k.x * (sn.left - cx) - over.x, x.dy + x.dh / 2 - over.y, k.x, k.y), T(0, 0, 1, 1)], how);
    if (!g) return;
    const z = r.width / s.wide;      // not 1 when it was still on its way
    go(g, [T(r.left - pn.left - over.x, s.top - pn.top - over.y, z, z), T(sn.left + (r.left - s.x) / k.x - pn.left, n.top + (s.top - r.top) / k.y - pn.top, z / k.x, z / k.y)], how, { fill: "both" });
    go(g, [{ opacity: 1 }, { opacity: 0 }], motion.ease(260), { fill: "both" });
    for (const c of s.kids) if (c.matches(".rowlabel")) go(c, [{ opacity: 0 }, { opacity: 1 }], motion.ease(260));      // beside the places: nothing covers them
  }
  function stop() {
    const me = ++turn; anims.forEach((a) => a.cancel()); anims.clear(); clear(); if (taken) rest();
    if (resting.size) requestAnimationFrame(() => wake(me));      // unless it goes on moving (play)
  }

  function play(was, at, how = motion.C.page) {
    fitCabs();      // the shelf sets the height of its rows itself, otherwise only a frame later
    if (at?.e.isConnected) { const d = rect(at.e).top - at.top; if (Math.abs(d) > 1) scrollBy({ top: d, behavior: "instant" }); }
    // read first: where everything is now
    for (const x of was) {
      x.gone = !x.e.isConnected || x.up?.gone || x.up?.same; if (x.gone) continue;
      x.n = rect(x.e); if (!x.n.width && !x.n.height) { x.gone = true; continue; }
      x.dx = x.r.left - x.n.left; x.dy = x.r.top - x.n.top;
      x.dw = x.r.width - x.n.width; x.dh = x.r.height - x.n.height; x.same = !x.lines && Math.abs(x.dw) < .5 && Math.abs(x.dh) < .5;      // the same inside, too
      x.off = Math.max(x.r.bottom, x.n.bottom) < -20 || Math.min(x.r.top, x.n.top) > innerHeight + 20;      // never in sight
      if (x.off) continue;
      if (x.lines) x.tn = words(x.e);
      if (x.shelf) x.sn = rect(x.e.querySelector(".slot"));
      if (!x.same && !x.picture && !x.shelf) { const c = getComputedStyle(x.e); x.solid = solid(c); x.round = c.borderRadius; if (x.solid && Math.abs(x.dw) + Math.abs(x.dh) > 1) x.skin = true; }
    }
    for (const x of was) if (x.skin) for (let u = x.up; u; u = u.up) if (u.solid && !u.gone) u.skin = true;      // a stand-in behind an opaque surface would not be seen
    // parts that were not there before (hidden in the narrow page, or far away) fade in
    const known = new Set(was.map((x) => x.e)), fresh = [];
    for (const x of was) if (!x.gone && !x.off && !x.same && !x.lines && !x.picture && !x.shelf) for (const c of x.e.children) if (!known.has(c)) { const r = rect(c); if (r.width && r.height && r.bottom > 0 && r.top < innerHeight) fresh.push(c); }
    const sx = scrollX, sy = scrollY, SET = { x: 0, y: 0 }, styles = [], pics = [];
    for (const x of was) {
      if (x.gone || x.off) continue;
      if (x.lines) {
        x.still = Math.abs(x.t.height - x.tn.height) < 2 && Math.abs(x.t.width - x.tn.width) < 2;
        if (!x.still && x.few) { const c = getComputedStyle(x.e); x.look = { font: c.font, color: c.color, letterSpacing: c.letterSpacing, textAlign: c.textAlign, textTransform: c.textTransform, whiteSpace: c.whiteSpace, padding: c.padding }; }
      } else if (x.shelf && x.sn?.width) {      // how much larger or smaller its places were, and where
        const s = x.shelf, k = { x: (x.r.right - s.x) / (x.n.right - x.sn.left), y: x.r.height / x.n.height };
        if (Math.abs(k.x - 1) > .002 || Math.abs(k.y - 1) > .002) { x.k = k; if (s.kids) pics.push(x); }
      }
    }
    for (const x of was) if (x.skin) { const c = getComputedStyle(x.e); styles.push([x, { background: c.background, borderTop: c.borderTop, borderRight: c.borderRight, borderBottom: c.borderBottom, borderLeft: c.borderLeft, boxShadow: c.boxShadow, outline: c.outline, outlineOffset: c.outlineOffset, borderRadius: c.borderRadius, filter: c.filter, opacity: c.opacity }]); }
    // then write
    for (const x of pics) {
      const s = x.shelf, g = x.pic = x.e.cloneNode(false); g.className = s.cls + " oldshelf still"; g.style.cssText = s.css; g.style.width = px(s.wide); g.inert = true; g.setAttribute("aria-hidden", "true");
      g.append(...s.kids.map((c) => { const k = c.cloneNode(true), z = s.edge.get(c); if (z) [k.style.scale, k.style.translate] = z; return k; })); g.querySelectorAll("[id]").forEach((i) => i.removeAttribute("id")); olds.add(g); x.e.after(g);
    }
    for (const x of pics) x.pn = rect(x.pic);
    for (const e of fresh) go(e, [{ opacity: 0 }, { opacity: 1 }], motion.ease(300), { delay: 120 });
    for (const x of was) {
      const over = x.up?.moved || SET; x.moved = over; if (x.gone || x.off) continue;
      if (x.k) { moveShelf(x, over, how); continue; }
      const still = x.lines && x.still, a = still ? x.t : x.r, b = still ? x.tn : x.n;      // by its words, wherever they stand in their box
      const d = { x: a.left - b.left, y: a.top - b.top }, dx = d.x - over.x, dy = d.y - over.y, sized = x.picture && (Math.abs(x.dw) > .5 || Math.abs(x.dh) > .5) && x.n.width && x.n.height;
      if (sized) go(x.e, [{ translate: `${px(dx + x.dw / 2)} ${px(dy + x.dh / 2)}`, scale: `${(x.r.width / x.n.width).toFixed(4)} ${(x.r.height / x.n.height).toFixed(4)}` }, { translate: "0px 0px", scale: "1 1" }], how);      // from its center
      else if (Math.abs(dx) > .4 || Math.abs(dy) > .4) { go(x.e, [{ translate: `${px(dx)} ${px(dy)}` }, { translate: "0px 0px" }], how); x.moved = d; }
      if (!x.same) for (const [p, a] of x.pseudo || []) { const b = spot(x.e, p); if (b && Object.keys(b).some((k) => Math.abs(parseFloat(a[k]) - parseFloat(b[k])) > .5)) go(x.e, [a, b], how, { pseudoElement: p }); }
      if (x.lines && !still && x.look) {      // other line breaks: the old lines fade out where they were, the new ones in
        const g = document.createElement("div"); g.innerHTML = x.e.innerHTML; g.className = "old"; Object.assign(g.style, x.look, { left: px(x.r.left + sx), top: px(x.r.top + sy), width: px(x.r.width), height: px(x.r.height) });
        g.querySelectorAll("[id]").forEach((i) => i.removeAttribute("id")); layer.append(g);
        go(g, [{ opacity: 1, translate: "0px 0px" }, { opacity: 0, translate: `${px(x.n.left - x.r.left)} ${px(x.n.top - x.r.top)}` }], motion.ease(200), { fill: "both" }); go(x.e, [{ opacity: 0 }, { opacity: 1 }], motion.ease(240), { delay: 60 });
      }
    }
    for (const [x, look] of styles) {
      const s = document.createElement("i"), at = (r) => ({ left: px(r.left + sx), top: px(r.top + sy), width: px(r.width), height: px(r.height) }), kx = x.r.width / x.n.width, ky = x.r.height / x.n.height;
      Object.assign(s.style, look, at(x.n), { borderRadius: x.round, transformOrigin: "0 0" }); layer.append(s); skins.set(x.e, s); x.e.classList.add("skinned", "skinstill");
      const fair = (k) => k > .55 && k < 1.8;      // beyond that, round corners would be seen to stretch
      go(s, fair(kx) && fair(ky) ? [{ transform: `translate(${px(x.dx)},${px(x.dy)}) scale(${kx.toFixed(4)},${ky.toFixed(4)})` }, { transform: "translate(0px,0px) scale(1,1)" }] : [at(x.r), at(x.n)], how);
    }
    if (layer.childNodes.length) document.body.append(layer);
    stands(how.duration + 30);
  }
  // everything has arrived in ms: the stand-ins go, the tiles move with the scroll position again. null: not yet, it turned back
  function stands(ms) {
    const me = ++turn; if (ms !== null) motion.later(ms, () => { if (turn === me) { clear(); motion.later(150, () => wake(me)); } });
  }
  return { take, anchor, play, stop, stands, place, busy: () => anims.size > 0 };
})();
