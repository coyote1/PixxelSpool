// Strip: the page flows into its new width
// The page is laid out for its new width at once, and everything on it travels from where it was to where it is: with
// transforms only, so nothing is laid out again on the way. A part inside a part that moves only makes up the difference
// (mostly none). Surfaces that change their size are drawn by a stand-in behind the page, text that breaks into other
// lines fades over.
const pageFlow = (() => {
  const { rect, px } = motion, layer = document.createElement("div"); layer.id = "stripskin"; layer.setAttribute("aria-hidden", "true");
  const anims = new Set(), skins = new Map(), main = $("main"), range = document.createRange();
  const words = (e) => { range.selectNodeContents(e); return range.getBoundingClientRect(); };
  const place = (e) => { const s = skins.get(e); return rect(s || e); };      // on its way: what is seen of it
  const PICTURE = "svg, img, canvas, video, input, select, textarea, .swatch, .srring";
  const solid = (cs) => cs.backgroundColor !== "rgba(0, 0, 0, 0)" || cs.backgroundImage !== "none" || cs.boxShadow !== "none" || ["Top", "Right", "Bottom", "Left"].some((x) => parseFloat(cs[`border${x}Width`]) > 0 && cs[`border${x}Style`] !== "none");

  // badges and frames the style sheet draws: they hang on the edges of their element
  const spot = (e, p) => { const c = getComputedStyle(e, p); return c.content !== "none" && c.content !== "normal" && c.position === "absolute" && c.display !== "none" ? { left: c.left, top: c.top, width: c.width, height: c.height } : null; };

  // everything in sight (and a bit beyond, it may come into sight) with its place: [element, its record above]
  function take() {
    const out = [], walk = (e, up) => {
      if (out.length > 4000) return;
      const cs = getComputedStyle(e); if (cs.display === "none" || cs.position === "fixed") return;
      if (cs.display === "contents") { for (const c of e.children) walk(c, up); return; }
      const r = place(e); if (r.bottom < -500 || r.top > innerHeight + 900 || !r.width && !r.height) return;
      if (cs.display === "inline") return;      // moves with the block it is in
      const kids = [...e.children], picture = e.matches(PICTURE);
      // lines of text are one piece: inline parts cannot move on their own
      const flex = /flex|grid/.test(cs.display), lines = !picture && !flex && !kids.some((k) => k.matches("input, select, textarea, img, canvas, video")) && ([...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) || kids.length > 0 && kids.every((k) => /^(inline|none)/.test(getComputedStyle(k).display)));
      const rec = { e, up, r, picture, lines, solid: !picture && solid(cs), t: lines ? words(e) : null, round: cs.borderRadius };
      if (lines && kids.length < 12) rec.look = { html: e.innerHTML, font: cs.font, color: cs.color, letterSpacing: cs.letterSpacing, textAlign: cs.textAlign, textTransform: cs.textTransform, whiteSpace: cs.whiteSpace, padding: cs.padding };
      if (!picture) rec.pseudo = ["::before", "::after"].map((p) => [p, spot(e, p)]).filter((p) => p[1]);
      out.push(rec); if (!picture && !lines) for (const c of kids) walk(c, rec);
    };
    for (const c of main.children) if (!c.matches(".side")) walk(c, null);
    return out;
  }
  // the page keeps the line that stood at its top
  const anchor = (was) => {
    if (scrollY < 4) return null; const top = headBottom();
    const a = was.find((x) => x.r.top >= top && x.r.top < innerHeight * .7 && (x.lines || x.picture)); return a && { e: a.e, top: a.r.top };
  };
  const headBottom = () => rect($("header"))?.bottom || 0;

  const go = (el, frames, how, more = {}) => {
    const o = { fill: "backwards", ...how, ...more }, a = el.animate(frames, { ...o, duration: o.duration * motion.tempo, delay: (o.delay || 0) * motion.tempo });
    anims.add(a); a.finished.then(() => anims.delete(a), () => anims.delete(a)); return a;
  };
  const clear = () => { skins.forEach((s, e) => { e.classList.remove("skinned"); requestAnimationFrame(() => skins.has(e) || e.classList.remove("skinstill")); }); skins.clear(); layer.replaceChildren(); layer.remove(); };
  let turn = 0;
  function stop() { turn++; anims.forEach((a) => a.cancel()); anims.clear(); clear(); }

  function play(was, at, how = motion.S.page) {
    fitCabs();      // the shelf sets the height of its rows itself, otherwise only a frame later
    if (at?.e.isConnected) { const d = rect(at.e).top - at.top; if (Math.abs(d) > 1) scrollBy({ top: d, behavior: "instant" }); }
    // read first: where everything is now
    for (const x of was) {
      x.gone = !x.e.isConnected || x.up?.gone || x.up?.same; if (x.gone) continue;
      x.n = rect(x.e); if (!x.n.width && !x.n.height) { x.gone = true; continue; }
      x.dw = x.r.width - x.n.width; x.dh = x.r.height - x.n.height; x.same = !x.lines && Math.abs(x.dw) < .5 && Math.abs(x.dh) < .5;      // the same inside, too
      if (x.lines) x.tn = words(x.e);
      if (x.solid && !x.same && Math.abs(x.dw) + Math.abs(x.dh) > 1) x.skin = true;
    }
    for (const x of was) if (x.skin) for (let u = x.up; u; u = u.up) if (u.solid && !u.gone) u.skin = true;      // a stand-in behind an opaque surface would not be seen
    // parts that were not there before (hidden in the narrow page, or far away) fade in
    const known = new Set(was.map((x) => x.e)), fresh = [];
    for (const x of was) if (!x.gone && !x.same && !x.lines && !x.picture) for (const c of x.e.children) if (!known.has(c)) { const r = rect(c); if (r.width && r.height && r.bottom > 0 && r.top < innerHeight) fresh.push(c); }
    const me = ++turn, sx = scrollX, sy = scrollY, SET = { x: 0, y: 0 }, styles = [];
    for (const x of was) if (x.skin) { const c = getComputedStyle(x.e); styles.push([x, { background: c.background, borderTop: c.borderTop, borderRight: c.borderRight, borderBottom: c.borderBottom, borderLeft: c.borderLeft, boxShadow: c.boxShadow, outline: c.outline, outlineOffset: c.outlineOffset, borderRadius: c.borderRadius, filter: c.filter, opacity: c.opacity }]); }
    // then write
    for (const e of fresh) go(e, [{ opacity: 0 }, { opacity: 1 }], motion.ease(300), { delay: 120 });
    for (const x of was) {
      const over = x.up?.moved || SET; x.moved = over; if (x.gone) continue;
      const still = x.lines && Math.abs(x.t.height - x.tn.height) < 2 && Math.abs(x.t.width - x.tn.width) < 2, a = still ? x.t : x.r, b = still ? x.tn : x.n;      // by its words, wherever they stand in their box
      const d = { x: a.left - b.left, y: a.top - b.top }, dx = d.x - over.x, dy = d.y - over.y, sized = x.picture && (Math.abs(x.dw) > .5 || Math.abs(x.dh) > .5) && x.n.width && x.n.height;
      if (sized) go(x.e, [{ transformOrigin: "0 0", translate: `${px(dx)} ${px(dy)}`, scale: `${(x.r.width / x.n.width).toFixed(4)} ${(x.r.height / x.n.height).toFixed(4)}` }, { transformOrigin: "0 0", translate: "0px 0px", scale: "1 1" }], how);
      else if (Math.abs(dx) > .4 || Math.abs(dy) > .4) { go(x.e, [{ translate: `${px(dx)} ${px(dy)}` }, { translate: "0px 0px" }], how); x.moved = d; }
      if (!x.same) for (const [p, a] of x.pseudo || []) { const b = spot(x.e, p); if (b && Object.keys(b).some((k) => Math.abs(parseFloat(a[k]) - parseFloat(b[k])) > .5)) go(x.e, [a, b], how, { pseudoElement: p }); }
      if (x.lines && !still && x.look) {      // other line breaks: the old lines fade out where they were, the new ones in
        const g = document.createElement("div"), { html, ...look } = x.look; g.innerHTML = html; g.className = "old"; Object.assign(g.style, look, { left: px(x.r.left + sx), top: px(x.r.top + sy), width: px(x.r.width), height: px(x.r.height) });
        g.querySelectorAll("[id]").forEach((i) => i.removeAttribute("id")); layer.append(g);
        go(g, [{ opacity: 1, translate: "0px 0px" }, { opacity: 0, translate: `${px(x.n.left - x.r.left)} ${px(x.n.top - x.r.top)}` }], motion.ease(200), { fill: "both" }); go(x.e, [{ opacity: 0 }, { opacity: 1 }], motion.ease(240), { delay: 60 });
      }
    }
    for (const [x, look] of styles) {
      const s = document.createElement("i"), at = (r, round) => ({ left: px(r.left + sx), top: px(r.top + sy), width: px(r.width), height: px(r.height), borderRadius: round });
      Object.assign(s.style, look, at(x.n, x.round)); layer.append(s); skins.set(x.e, s); x.e.classList.add("skinned", "skinstill"); go(s, [at(x.r, x.round), at(x.n, x.round)], how);
    }
    if (layer.childNodes.length) document.body.append(layer);
    motion.later(how.duration + 30, () => { if (turn === me) clear(); });
  }
  return { take, anchor, play, stop, place, busy: () => anims.size > 0 };
})();
