// Strip: it unfolds into the column and back, a spool opens in the column
// The page beside it flows into its new width (stripflow.js).
(() => {
  const X = strip, { el, body } = X, { C: S, run, fly, appear, ease, later, rect, px, inset, box } = motion, { side, rail, back, fx } = el;
  const one = (s, r) => r?.querySelector(s), all = (s, r) => [...r.querySelectorAll(s)], seen = (r, R) => r?.width && r.bottom > R.top && r.top < R.bottom, ORIGIN = { left: 0, top: 0 };
  const END = S.fly.duration + 200, over = (ms) => { const me = ++X.turn; later(ms, () => { if (X.turn === me) { motion.way = null; body.classList.remove("sidemove"); fx.replaceChildren(); } }); };
  // undo: puts everything back to how it was before, without a movement (a tap halfway turns the movement around)
  const moving = (what, undo) => { body.classList.add("sidemove"); Object.assign(motion.begin(), { what, undo }); over(END); };
  const start = () => { X.turn++; X.stopAll(); pageFlow.stop(); fx.replaceChildren(); X.hide(); X.want = null; };
  // halfway: the same movement the other way round. Later than that everything stands almost, and it starts anew
  const turnBack = (what) => {
    const w = motion.way; if (!w?.undo || w.what !== what || w.now() > 380 * motion.tempo) return false;
    const left = w.turn(END * motion.tempo) / motion.tempo; if (w.rate > 0) { pageFlow.stands(left); over(left); return true; }
    pageFlow.stands(null); const me = ++X.turn; later(left + 20, () => { if (X.turn === me) w.undo(); }); return true;
  };
  // on its way back: be there at once, something else starts
  X.arrive = () => { const w = motion.way; if (w?.undo && w.rate < 0) { X.turn++; w.undo(); } };
  X.open = () => X.unfolded() !== (motion.way?.what === "fold" && motion.way.rate < 0);      // where it is, or is going to
  // not cut to anything any more: its shadow, too, is there from the first picture to the last
  const whole = (r) => inset({ left: r.left - 40, top: r.top - 40, right: r.right + 40, bottom: r.bottom + 40 }, r, 62);
  // a surface that turns from a into b
  const glass = (a, b, how, frames) => { const g = document.createElement("div"); g.className = "srglass"; fx.append(g); run(g, [{ ...box(a, ORIGIN, 28), opacity: frames[0] }, { ...box(b, ORIGIN, 24), opacity: frames[1] }], how, { fill: "both" }); };
  // the places of ring, colors and reader: in the strip, and in the column
  const PIC = ".phead > :first-child", COLOR = "li:not(.empty) .swatch, .amsdots .swatch:not(.none)", RD = `[data-strip="${SR_READER}"]`;
  const TEXT = ["font", "letterSpacing", "color", "textAlign", "display", "webkitLineClamp", "webkitBoxOrient", "overflow", "overflowWrap", "hyphens", "whiteSpace"], LOOK = ["background", "borderRadius", "boxShadow", "border", "opacity"];
  const look = (e, props, to = document.createElement("div")) => { const c = getComputedStyle(e); for (const k of props) to.style[k] = c[k]; return to; };
  const put = (n, r) => { Object.assign(n.style, { position: "absolute", boxSizing: "border-box", margin: 0, left: px(r.left), top: px(r.top), width: px(r.width), height: px(r.height) }); return n; };
  // what is there on one side only fades out where it was
  const still = (els, words) => els.map((e) => { const r = rect(e), n = look(e, words ? TEXT.concat(LOOK) : LOOK); if (words) n.textContent = e.textContent; return r.width && put(n, r); }).filter(Boolean);
  const gone = (nodes, ms) => { const g = document.createElement("div"); g.append(...nodes); fx.append(g); run(g, [{ opacity: 1 }, { opacity: 0 }], ease(ms), { fill: "both" }); };
  // what is there on both sides travels as a copy above all surfaces (the list of the strip cuts off whatever leaves it).
  // The one in its place shows in the moment the copy has arrived. shown: how the copy fades in or out on the way
  const svg = (e) => e.cloneNode(true), dot = (e) => look(e, LOOK);
  const carry = (e, from, to, how, { delay = 0, copy = svg, shown = [{ opacity: 1 }, { opacity: 1 }] } = {}) => {
    if (!e || !from?.width || !to?.width) return;
    const w = document.createElement("div"), c = copy(e), all = { duration: delay + how.duration, easing: "linear" };
    w.className = "srfly"; w.append(c); fx.append(put(w, to));
    run(c, [{ transform: motion.shift(to, from) }, { transform: "translate(0px,0px) scale(1,1)" }], how, { delay });
    if (Math.abs(from.width / from.height - to.width / to.height) > .2) {      // the long dot of the slot that prints becomes round: its corners go along
      const round = (r) => `${px(Math.min(r.width, r.height) / 2 * to.width / r.width)} / ${px(Math.min(r.width, r.height) / 2 * to.height / r.height)}`; run(c, [{ borderRadius: round(from) }, { borderRadius: round(to) }], how, { delay });
    }
    run(w, shown, all); run(e, [{ opacity: 0 }, { opacity: 0 }], all);
  };
  // the whole strip as it is, without its surface
  const words = () => [...still(all("hr, .srdot:not(.c)", rail)), ...still(all(".srprinter > b", rail), true)];
  const icons = () => all(".srtool svg", rail).filter((x) => rect(x).width).map((x) => { const w = document.createElement("div"); w.className = "srfly"; w.style.opacity = 1; w.append(x.cloneNode(true)); return put(w, rect(x)); });
  const allOfStrip = () => [...words(), ...still(all(".srdot.c", rail)), ...all(".srring", rail).map((x) => put(x.cloneNode(true), rect(x))), ...icons()];
  // a color travels to the same color: the card of a running print lists its colors in another order than the slots
  const tone = (e) => { const c = getComputedStyle(e); return c.backgroundColor + c.backgroundImage; }, shades = (c) => all(COLOR, c).filter((x) => x.getClientRects().length);
  const pair = (from, to) => { const left = to.slice(); return from.map((c) => { const i = left.indexOf(c); if (i >= 0) left[i] = null; return i; }); };
  const inStrip = () => ({ pill: rect(back), fold: rect(one(".srfold svg", rail)), reader: rect(one(RD, rail)), icon: rect(one(`${RD} svg`, rail)),
    ps: new Map(all(".srprinter", rail).map((b) => [b.dataset.strip, { btn: rect(b), ring: rect(one(".srring", b)), node: one(".srring", b).cloneNode(true), dots: all(".srdot.c", b).map(rect), tones: all(".srdot.c", b).map(tone), stay: all(".srdot.c", b) }])) });
  // the surface of a printer in the column: with a single one it is the box around it
  const face = (c) => { const p = c.closest(".printer"); return p && !p.classList.contains("multi") ? p : c; };
  // how much of something is seen where the column fades out at its edges: a color starts and ends just as pale
  const pale = (r, R) => { const y = r.top + r.height / 2, up = side.scrollTop > 2 ? (y - R.top) / 28 : 1, down = side.scrollHeight - side.clientHeight - side.scrollTop > 2 ? (R.bottom - y) / 40 : 1; return Math.max(0, Math.min(1, up, down)); };
  const inColumn = () => ({ box: rect(side), fold: rect(one(".srfold svg", rail)), reader: rect($("#panel")), icon: rect(one(".big svg", $("#panel"))),
    ps: new Map(all(".pcard", $("#printer")).map((c) => [c.dataset.pid, { card: rect(face(c)), pic: rect(one(PIC, c)), colors: shades(c).map(rect), pale: shades(c).map((x) => pale(rect(x), rect(side))), tones: shades(c).map(tone) }])) });

  // id: that printer opens in the column
  X.unfold = (id = null) => {
    if (!id && !X.open() && turnBack("fold")) return; X.arrive();
    const open = X.folded(), was = open && !calmOn() ? pageFlow.take() : [], top = pageFlow.anchor(was), a = open ? inStrip() : null, blob = X.shown && !el.card.hidden ? rect(el.card) : null, copy = blob && stillCopy(el.card), at = [scrollX, scrollY];
    const leave = a ? words() : [], stay = a ? new Map([...a.ps].map(([k, p]) => [k, still(p.stay)])) : null, asis = !id && !blob && !panel;
    start(); if (panel) { panel = null; $("#panel")._card = false; paintPanel(); highlight(null); }
    if (id) { if (shownPrinter()?.id !== id) cam.open = !camOff(); pOpen = id; setPref("pOpen", id); pSingleOpen = true; }
    body.classList.add("sideopen"); drawPrinter(); X.draw(); side.scrollTop = 0;
    const card = id && one(".pcard.open", $("#printer")); if (card) side.scrollTop = Math.max(0, rect(card).top - rect(side).top - 8);
    if (!open || calmOn()) return;
    const z = inColumn(); moving("fold", asis && (() => { start(); body.classList.remove("sideopen", "sidemove"); X.draw(); syncCam(); fitCabs(); scrollTo({ left: at[0], top: at[1], behavior: "instant" }); }));
    pageFlow.play(was, top); glass(a.pill, z.box, S.page, [1, 0]);
    carry(one(".srfold svg", rail), a.fold, z.fold, S.page); appear([one(".srcap", rail)], 60);
    const pn = $("#panel");
    if (z.reader.width && a.reader?.width) {
      run(pn, [{ clipPath: inset(a.reader, z.reader, 22), opacity: 0 }, { opacity: 1, offset: .25 }, { clipPath: whole(z.reader), opacity: 1 }], S.page);
      carry(one(".big svg", pn), a.icon, z.icon, S.fly);
      appear(all("h3, .byhand", pn), 90);
    }
    all(".pcard", $("#printer")).forEach((c, i) => {
      const s = a.ps.get(c.dataset.pid), t = z.ps.get(c.dataset.pid); if (!s) return; const left = stay.get(c.dataset.pid), here = seen(t.card, z.box);
      if (!here || !seen(t.pic, z.box)) left.push(put(s.node, s.ring)); if (!here) return void leave.push(...left);
      run(face(c), [{ clipPath: inset(blob && c.dataset.pid === id ? blob : s.btn, t.card, 24), opacity: 0 }, { opacity: 1, offset: .2 }, { clipPath: whole(t.card), opacity: 1 }], S.page);
      if (seen(t.pic, z.box)) {      // the ring turns into the picture of the printer
        fx.append(put(s.node, s.ring)); const T = { duration: S.fly.duration, easing: "linear" }, more = { delay: i * 26 }, pic = one(PIC, c);
        run(s.node, [{ transform: "translate(0px,0px) scale(1,1)" }, { transform: motion.shift(s.ring, t.pic) }], S.fly, { fill: "both", ...more }); run(s.node, [{ opacity: 1 }, { opacity: 1, offset: .12 }, { opacity: 0, offset: .42 }, { opacity: 0 }], T, { fill: "both", ...more });
        fly(pic, s.ring, S.fly, { at: t.pic, ...more }); run(pic, [{ opacity: 0 }, { opacity: 0, offset: .12 }, { opacity: 1, offset: .42 }, { opacity: 1 }], T, more);
      }
      const to = shades(c), way = pair(s.tones, t.tones);
      s.dots.forEach((d, k) => { const m = way[k]; if (seen(t.colors[m], z.box)) carry(to[m], d, t.colors[m], S.fly, { delay: i * 26 + k * motion.steps(s.dots.length, 24, 120), copy: dot, shown: [{ opacity: 1 }, { opacity: 1, offset: .4 }, { opacity: t.pale[m] }] }); else leave.push(left[k]); });
      appear([...all(":scope > .phead > .grow, :scope > .phead > .chev", c), ...all(":scope > :not(.phead)", c)], 36 + i * 22, 20);
    });
    gone(leave.filter(Boolean), 120);
    if (copy) {
      put(copy, blob); fx.append(copy);
      run(one(".scbg", copy), [{ opacity: 1 }, { opacity: 0 }], ease(170), { fill: "both" });      // on its own: faded together with the rest it would not blur what is behind it
      run(one(".scin", copy), [{ opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(8px)" }], ease(150), { fill: "both" });
    }
  };
  X.fold = () => {
    if (X.open() && turnBack("fold")) return; X.arrive();
    const quick = calmOn(), was = quick ? [] : pageFlow.take(), line = pageFlow.anchor(was), a = quick ? null : inColumn(), copy = quick ? null : stillCopy(side), top = side.scrollTop, at = [scrollX, scrollY], title = quick ? [] : still([one(".srcap", rail)], true), asis = !panel;
    start(); body.classList.remove("sideopen"); X.draw(); syncCam(); if (quick) return;
    all(".srck path", rail).forEach((x) => x.getAnimations().forEach((m) => m.finish()));      // a finished print stays ticked off, it is not drawn anew
    const z = inStrip(); moving("fold", asis && (() => { start(); body.classList.add("sideopen"); body.classList.remove("sidemove"); X.draw(); syncCam(); fitCabs(); side.scrollTop = top; scrollTo({ left: at[0], top: at[1], behavior: "instant" }); }));
    pageFlow.play(was, line);
    // the column stays as a picture that shrinks into the strip
    copy.classList.add("ghost"); one("#strip", copy)?.remove();
    Object.assign(copy.style, { left: px(a.box.left), top: px(a.box.top), width: px(a.box.width), height: px(a.box.height) }); fx.append(copy); copy.scrollTop = top; gone(title, 130);
    all(".pcard", copy).forEach((c) => {
      const t = z.ps.get(c.dataset.pid), f = face(c), r = rect(f); if (!t) return;
      const own = shades(c); for (const m of pair(t.tones, a.ps.get(c.dataset.pid)?.tones || [])) if (own[m] && seen(rect(own[m]), a.box)) own[m].style.visibility = "hidden";      // they travel
      const pic = one(PIC, c), p = rect(pic), i = [...z.ps.keys()].indexOf(c.dataset.pid); if (seen(p, a.box)) run(pic, [{ transform: "translate(0px,0px) scale(1,1)" }, { transform: motion.shift(p, t.ring) }], S.open, { fill: "both", delay: i * 18 });
      run(f, [{ clipPath: whole(r), opacity: 1 }, { opacity: 1, offset: .25 }, { clipPath: inset(t.btn, r, 24), opacity: 0 }], S.close, { fill: "both" });
      [...c.children].forEach((x) => run(x, [{ opacity: 1 }, { opacity: 0 }], ease(130), { fill: "both" }));
    });
    const pn = one("#panel", copy); if (pn && z.reader?.width) { const r = rect(pn); run(pn, [{ clipPath: whole(r), opacity: 1 }, { clipPath: inset(z.reader, r, 22), opacity: 0 }], S.close, { fill: "both" });
      const ic = one(".big", pn); if (ic) ic.style.visibility = "hidden";      // the one of the strip starts right here
      all("h3, .byhand", pn).forEach((x) => run(x, [{ opacity: 1 }, { opacity: 0 }], ease(130), { fill: "both" })); }
    const cards = one("#ams", copy); if (cards) run(cards, [{ opacity: 1 }, { opacity: 0 }], ease(130), { fill: "both" });
    run(back, [{ width: px(Math.min(a.box.width, 300)), opacity: 0 }, { opacity: 1, offset: .5 }, { width: px(z.pill.width), opacity: 1 }], S.close);
    carry(one(".srfold svg", rail), a.fold, z.fold, S.open); carry(one(`${RD} svg`, rail), a.icon, z.icon, S.open);
    all(".srprinter", rail).forEach((b, i) => {
      const s = a.ps.get(b.dataset.strip), t = z.ps.get(b.dataset.strip), ring = one(".srring", b); if (!s) return;
      if (seen(s.pic, a.box)) carry(ring, s.pic, t.ring, S.open, { delay: i * 18, shown: [{ opacity: 0 }, { opacity: 1, offset: .3 }, { opacity: 1 }] });
      else run(ring, [{ opacity: 0, transform: "scale(.6)" }, { opacity: 1, transform: "none" }], S.open, { delay: 120 });
      const way = pair(t.tones, s.tones); all(".srdot.c", b).forEach((x, k) => (seen(s.colors[way[k]], a.box) ? carry(x, s.colors[way[k]], t.dots[k], S.open, { delay: i * 18 + k * motion.steps(t.dots.length, 18, 90), copy: dot, shown: [{ opacity: s.pale[way[k]] }, { opacity: 1, offset: .35 }, { opacity: 1 }] })
        : run(x, [{ opacity: 0, transform: "scale(0)" }, { opacity: 1, transform: "none" }], S.fly, { delay: 140 + k * 30 })));
    });
    appear(all(".srprinter > b, hr, .srdot:not(.c)", rail), 90, 8, 4);
  };

  // ---- a spool: phones in the card, wide in the column. Its color travels from the shelf (or the card) into it, and back
  X.paint = () => {
    const w = motion.way, sheet = body.classList.contains("sheet");
    if (!panel && sheet && w?.what === "spool" && (w.rate < 0 || turnBack("spool"))) return;      // closed again right away: back the same way
    if (!!panel !== sheet || w?.what === "spool") X.arrive();
    if (X.phone()) {
      if (panel && X.want !== SR_SPOOL) return X.openCard(SR_SPOOL, X.shown === SR_SPOOL && X.full, paintPanel);
      paintPanel(); if (!panel && X.shown === SR_SPOOL) { X.stopAll(); X.want = null; X.hide(); X.draw(); }
      return;
    }
    const on0 = body.classList.contains("sheet"), at = [scrollX, scrollY], quick = calmOn() || on0 === !!panel, pn = $("#panel");
    const was = quick ? [] : pageFlow.take(), top = pageFlow.anchor(was), pill = X.folded() ? rect(back) : null, blob = X.shown && !el.card.hidden ? rect(el.cardbg) : null, pn0 = rect(pn), sw0 = on0 && !quick ? one(".swatch", pn) : null;
    const from0 = sw0 && rect(sw0), color = sw0 ? getComputedStyle(sw0).background : "", tap = quick ? null : X.tapped(), tapAt = tap && rect(one(".scv", tap) || tap);
    const copy = quick ? null : on0 ? stillCopy(pn) : X.unfolded() ? stillCopy(side) : null, at0 = copy && rect(side), top0 = side.scrollTop, strip0 = quick || blob && !pill ? [] : pill ? allOfStrip() : on0 ? [] : [...still([one(".srcap", rail)], true), ...icons()];
    paintPanel(); if (on0 === !!panel) return;
    start(); X.draw(); syncCam(); if (quick) return;
    moving("spool", panel && !blob && (() => {
      const p = panel; panel = null; start(); paintPanel(); panel = p; body.classList.remove("sidemove"); X.draw(); syncCam(); fitCabs(); side.scrollTop = top0; scrollTo({ left: at[0], top: at[1], behavior: "instant" });
    }));
    pageFlow.play(was, top);
    // it lifts off the tile (whose words stay in sight for a moment) and is the swatch of the card once it has arrived
    const line = { duration: S.fly.duration, easing: "linear" }, travel = (a, b, bg, r0, r1, end) => {
      if (!a?.width || !b?.width) return; const d = document.createElement("div"); d.style.background = bg; d.style.opacity = 0; fx.append(d);
      run(d, [{ ...box(a, ORIGIN, r0) }, { ...box(b, ORIGIN, r1) }], S.fly, { fill: "both" }); run(d, [{ opacity: end ? 0 : 1 }, { opacity: 1, offset: .12 }, { opacity: 1, offset: .7 }, { opacity: end }], line);
    };
    if (panel) {
      const P = rect(pn), a = blob || pill;
      if (copy) {      // the open column fades out under the card
        copy.classList.add("ghost"); one("#strip", copy)?.remove(); Object.assign(copy.style, { left: px(at0.left), top: px(at0.top), width: px(at0.width), height: px(at0.height) });
        fx.append(copy); copy.scrollTop = top0; run(copy, [{ opacity: 1 }, { opacity: 0 }], ease(170), { fill: "both" });
      }
      const sw = one(".swatch", pn);
      if (sw && tapAt) { const r = rect(sw); travel(tapAt, r, getComputedStyle(sw).background, 14, r.width / 2, 1); run(sw, [{ opacity: 0 }, { opacity: 0 }], line); }
      if (!a) { gone(strip0, 170); return void run(pn, [{ opacity: 0 }, { opacity: 1 }], ease(200)); }
      const narrow = { left: P.left, top: P.top, right: P.left + 60, bottom: P.bottom }; glass(a, P, S.page, [1, 0]); gone(strip0, 120);
      run(pn, [{ clipPath: inset(narrow, P, 26), opacity: 0 }, { opacity: 1, offset: .3 }, { clipPath: whole(P), opacity: 1 }], S.page);
    } else {
      // the card as it was: its words fade, its surface shrinks into the strip (or gives way to the column)
      if (X.folded()) { const R = rect(rail); run(back, [box(pn0, R, 24), box(rect(back), R, 30)], S.page); } else glass(pn0, pn0, S.page, [1, 0]);
      const w = document.createElement("div"); Object.assign(w.style, { left: px(pn0.left), top: px(pn0.top), width: px(pn0.width), height: px(pn0.height), overflow: "hidden" }); w.append(copy); fx.append(w);
      run(w, [{ opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(5px)" }], ease(150), { fill: "both" });
    }
    if (!panel && X.folded()) {
      appear(all(":scope > *", el.list), 70, 16, 6); if (from0 && tapAt) travel(from0, tapAt, color, from0.width / 2, 14, 0);
    } else if (!panel) appear(all(":scope > *", side).filter((x) => x.getClientRects().length), 0, 16, 8);
  };
  // phones: the card goes back into the reader's button, then the panel is empty (render waits for _leave as in the column)
  X.leave = (pn) => {
    let on = true; pn._card = false; pn._leave = () => { on = false; pn._leave = null; };
    X.closeCard(() => { if (on) { pn._leave = null; paintPanel(); } });
  };
  // turned, unfolded or a window made narrow: the card is in another place there. An open spool stays open
  NARROW_STORAGE.addEventListener?.("change", () => {
    X.turn++; $("#panel")._leave?.(); start(); body.classList.remove("sidemove");
    if (X.phone() && panel) { X.want = X.shown = X.last = SR_SPOOL; el.card.hidden = false; body.classList.add("cardopen", "cardup"); X.lend($("#panel")); }
    X.draw(); drawPrinter();
  });
})();
