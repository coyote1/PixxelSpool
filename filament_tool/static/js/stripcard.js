// Strip: its card opens, closes and follows the finger
(() => {
  const X = strip, { el, body } = X, { S, run, fly, appear, ease, later, stop, rect, px, inset, box } = motion;
  const one = (s, r) => r?.querySelector(s), all = (s, r) => [...r.querySelectorAll(s)];
  const SPOOL_PARTS = "#panel > *:not(.sheetclose)";
  // what the card is cut to while it grows; wide its shadow and the lifted slots may stand out at the top and left
  const cut = (r, R, round) => X.phone() ? inset(r, R, round) : `inset(-300px ${px(R.right - r.right)} ${px(R.bottom - r.bottom)} -300px round ${px(round)})`;
  const slotsOf = (root) => new Map(all("[data-tray]", root).map((e) => [e.dataset.tray, rect(e)]));
  const texts = () => all(".schead .grow, .plight, .scx, .scmsg, .scjob, .scunit h5, .scslot small, .sctext, .sctemps, .scacts, .screader > b, .screader > .sub", el.parts).concat(X.lent() ? el.host : []);
  const stopAll = () => { stop(); all(":scope > .gone", el.card).forEach((e) => e.remove()); if (page) { sideways(0); noPage(); } };
  // while it flies nothing is clipped at its own edges; fresh: the slots are not there yet, no frame around the active one
  const flight = (me, fresh) => {
    const mid = one(".scmid", el.parts); el.card.classList.toggle("long", !!mid && mid.scrollHeight > mid.clientHeight + 2);
    el.card.classList.remove("going"); el.card.classList.add("air"); el.card.classList.toggle("fresh", fresh);
    later(330, () => X.turn === me && el.card.classList.remove("fresh"));
    later(S.fly.duration + 150, () => X.turn === me && el.card.classList.remove("air"));
  };
  X.stopAll = stopAll;
  const headOf = () => all(".schead > :not(.srring)", el.parts);
  let cameFrom = null;      // the tile a spool was opened from gets the focus back
  X.hide = () => {
    const focus = el.card.contains(document.activeElement);
    X.shown = null; X.full = false; el.card.hidden = true; el.card.classList.remove("tall", "air", "fresh", "long", "going");
    body.classList.remove("cardopen", "cardup", "cardfull"); X.lend(null);
    const back = cameFrom; cameFrom = null;
    if (focus) (back && winAgain(back) || X.button(X.last))?.focus({ preventScroll: true });
  };
  // a spool that is leaving, or is pushed away by something else, has to leave the app, too
  let leaving = null;
  const dropSpool = () => {
    if (leaving) { const f = leaving; leaving = null; f(); }
    else if (X.phone() && X.shown === SR_SPOOL && panel) { panel = null; $("#panel")._card = false; paintPanel(); highlight(null); }
  };
  let tapped = null, tapAt = 0, before = null;      // the slot a spool is opened from: its color travels. before: the card that was open when the tap came
  addEventListener("click", (e) => { before = X.want; const t = e.target.closest?.(".slot, .scslot"); if (t) { tapped = t; tapAt = performance.now(); } }, true);
  X.tapped = () => { const t = tapped; tapped = null; return t?.isConnected && performance.now() - tapAt < 4000 ? t : null; };

  // full: all details. fill: draws what the card borrows (the spool). Turned back halfway it goes on from where it is
  // the column still moves: its flying copies go at once, else they would stay on the page
  const settle = () => { if (body.classList.contains("sidemove")) { motion.stop(); pageFlow.stop(); el.fx.replaceChildren(); body.classList.remove("sidemove"); motion.way = null; } };
  X.openCard = (id, full = false, fill = null) => {
    landing?.(); X.arrive(); if (!X.phone() && !X.folded()) return;
    settle();
    const me = ++X.turn, was = X.shown, r0 = was && !el.card.hidden ? rect(el.cardbg) : null, again = was === id && X.full === full, grown = was === id && !again;
    const old = r0 && !again && !calmOn() && !X.sliding ? stillCopy(el.inner) : null, oldAt = r0 && rect(el.card), scrolled = [el.host.scrollTop, one(".scmid", el.parts)?.scrollTop || 0], pulledBy = pull;
    const mid = was === id && r0 ? { ring: rect(one(".srring", el.parts)), head: headOf().map(rect), slots: slotsOf(el.parts) } : null;
    const from = X.tapped(), tap = from && el.card.contains(from) ? rect(one(".scv", from)) : null;
    stopAll(); pulled(0); if (was !== id) dropSpool(); else leaving = null;
    X.want = X.shown = X.last = id; X.full = full; el.card.hidden = false; el.card.classList.toggle("tall", full);
    body.classList.add("cardopen", "cardup"); body.classList.toggle("cardfull", full && id[0] !== "~");
    if (id[0] !== "~") { if (full && pOpen !== id) cam.open = !camOff(); pOpen = id; setPref("pOpen", id); }
    if (X.phone()) { X.lend(id === SR_SPOOL ? $("#panel") : full ? $("#printer") : null); if (full && id !== SR_SPOOL) drawPrinter(); }
    if (was !== id) el.host.scrollTop = 0;
    if (was !== id) el.inner.scrollTop = 0;      // on a phone on its side the card itself scrolls
    fill?.(); X.draw(); X.place(); syncCam();
    // a spool opened in the card: the focus goes along (without a ring), unless somebody is typing or a window is open
    const at = document.activeElement;
    if (id === SR_SPOOL && was !== id && !winTop() && !winField(at)) { if (!el.card.contains(at)) { cameFrom = at?.matches(".slot, .chip") ? at : null; el.card.focus({ preventScroll: true }); } }
    const b = X.button(id), R = rect(el.card), start = r0 || rect(b), round = r0 ? 28 : X.phone() ? 23 : 24;
    if (!b || !start?.width || calmOn() || X.sliding) return;
    run(el.cardbg, [box(start, R, round), box(R, R, 28)], S.open); run(el.inner, [{ clipPath: cut(start, R, round) }, { clipPath: cut(R, R, 28) }], S.open); flight(me, true);
    const lift = (r0?.top ?? R.top) - R.top, glide = (e, dx, dy) => run(e, [{ transform: `translate(${px(dx)},${px(dy)})` }, { transform: "translate(0px,0px)" }], S.open);
    if (X.phone() && lift) glide(one(".scgrab", el.inner), 0, lift);      // the grip stays at the upper edge
    if (!r0 && !X.phone()) {      // out of its button, whose words stay in sight for a moment: what flies is not there twice
      run(el.cardbg, [{ opacity: 0 }, { opacity: 1 }], ease(100));
      all(".srring, .srdots, svg", b).forEach((e) => { const o = getComputedStyle(e).opacity; run(e, [{ opacity: 0 }, { opacity: 0, offset: .25 }, { opacity: o }], ease(180)); });
    }
    if (old && !(grown && id === SR_SPOOL)) {      // what was in it before fades out on top
      old.className = "scin gone";
      old.style.cssText = `position:absolute;left:${px(oldAt.left - R.left)};top:${px(oldAt.top - R.top + pulledBy)};width:${px(oldAt.width)};height:${px(oldAt.height)};max-height:none;pointer-events:none`;
      el.card.append(old); one(".schost", old).scrollTop = scrolled[0]; if (one(".scmid", old)) one(".scmid", old).scrollTop = scrolled[1];
      one(".scgrab", old).style.visibility = "hidden"; if (grown && one(".schead", old)) one(".schead", old).style.visibility = "hidden";
      run(old, [{ clipPath: inset(start, oldAt, 28) }, { clipPath: inset(R, oldAt, 28) }], S.open, { fill: "both" });      // not above a card that gets lower
      run(old, [{ opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(6px)" }], ease(150), { fill: "both" }); later(170, () => old.remove());
    }
    if (grown) {      // the same one, only taller or shorter: its head glides along, the rest is exchanged
      if (id === SR_SPOOL) return run(el.host, [{ transform: `translateY(${px(r0.top - R.top)})` }, { transform: "none" }], S.open);
      fly(one(".srring", el.parts), mid.ring, S.open); const h = headOf();
      h.map(rect).forEach((n, i) => { const m = mid.head[h.length === mid.head.length ? i : -1]; if (n.width) m?.width ? glide(h[i], m.left - n.left, m.top - n.top) : glide(h[i], 0, lift); });
      run(one(".scacts", el.parts), [{ opacity: 0 }, { opacity: 1 }], ease(180));      // the same place, another word
      // the rest comes along under the head
      return [...all(".scmsg, .scjob, .scunit, .sctemps", el.parts), X.lent() ? el.host : null].filter(Boolean).forEach((e, i) => { glide(e === el.host ? e.firstElementChild : e, 0, lift); run(e, [{ opacity: 0, filter: "blur(5px)" }, { opacity: 1, filter: "blur(0px)" }], ease(240), { delay: 40 + i * 22 }); });
    }
    // ring and colors come from the button, the slots fill up on arrival
    const src = mid?.slots || slotsOf(b), ring = rect(one(".srring", b)), icon = rect(one("svg", b)), dot = ring && { left: ring.left + ring.width / 2 - 3, top: ring.bottom - 6, width: 6, height: 6 };
    fly(one(".srring", el.parts), mid?.ring || ring, S.fly); fly(one(".scbig", el.parts), icon, S.fly);
    const sw = id === SR_SPOOL && !again && one("#panel .swatch", el.host);
    if (sw) fly(sw, tap?.width ? tap : { left: icon.left + icon.width / 2 - 5, top: icon.top + icon.height / 2 - 5, width: 10, height: 10 }, motion.C.soft);      // without swinging past its place: the edge of what scrolls would cut it off
    all(".scv", el.parts).forEach((v, k, l) => {
      const i = k * motion.steps(l.length, 26, 210) / 26;
      fly(v, src.get(v.dataset.tray)?.width ? src.get(v.dataset.tray) : dot, S.fly, { delay: again ? 0 : 20 + i * 26 });
      if (again) return;
      if (!src.get(v.dataset.tray)?.width || src.get(v.dataset.tray).width < 24) run(v, [{ borderRadius: "50%" }, { borderRadius: "17px" }], S.fly, { delay: 20 + i * 26 });      // a dot becomes a bar
      const level = one("i", v); if (level) run(level, [{ height: "100%" }, { height: level.style.height }], S.fill, { delay: 210 + i * 50 });
      run(one("em", v), [{ opacity: 0 }, { opacity: 1 }], ease(220), { delay: 330 + i * 40 });
    });
    if (!again) appear(id === SR_SPOOL ? [one(".scx", el.parts), ...all(SPOOL_PARTS, el.host).slice(0, 9)] : texts(), 70, 20);
  };
  // gone: called when it is back in its button (or something else took its place)
  X.closeCard = (gone = null) => {
    if (!X.shown) return gone?.();
    landing?.(); settle();
    const me = ++X.turn, id = X.shown, pulledBy = pull, at = rect(el.cardbg), ringAt = rect(one(".srring", el.parts)), bigAt = rect(one(".scbig", el.parts)), slotsAt = slotsOf(el.parts);
    const sw = id === SR_SPOOL && one("#panel .swatch", el.host), swAt = sw && rect(sw);
    X.want = null; leaving = gone; stopAll(); pulled(0); body.classList.remove("cardup"); X.draw();
    const b = X.button(id), to = rect(b), R = rect(el.card);
    if (!to?.width || calmOn()) { X.hide(); return dropSpool(); }
    el.card.classList.add("going");      // the frame around the slot in use does not stay behind
    const both = { fill: "both" }, icon = rect(one("svg", b)), ring = rect(one(".srring", b)), slots = slotsOf(b);
    run(el.cardbg, [{ ...box(at, R, 28), opacity: 1 }, { opacity: 1, offset: .93 }, { ...box(to, R, X.phone() ? 23 : 24), opacity: 0 }], S.close, both);
    run(el.inner, [{ clipPath: cut(at, R, 28) }, { clipPath: cut(to, R, 24) }], S.close, both); flight(me, false);
    // everything that is only read fades out first, of a spool everything but its color
    const around = (x) => (x.contains(sw) ? all("*", x).filter((y) => y !== sw && !y.contains(sw) && !sw.contains(y)) : [x]), moved = pulledBy ? { translate: `0px ${px(pulledBy)}` } : {};
    const fading = [...(sw ? [one(".scx", el.parts), ...all("#panel > *", el.host).flatMap(around)] : texts()), ...all(".scv em, .scplus", el.parts)].filter(Boolean);
    fading.forEach((e) => run(e, [{ opacity: getComputedStyle(e).opacity, ...moved }, { opacity: 0, ...moved }], ease(110), both));
    // the rest travels from where it is to its place in the button
    const back = (e, now, there, delay = 0) => {
      const r = rect(e); if (!r?.width || !now?.width || !there?.width) return;
      run(e, [{ transform: motion.shift(r, now) }, { transform: motion.shift(r, there) }], S.close, { delay, fill: "both" });
    };
    if (sw && icon) {
      back(sw, swAt, { left: icon.left + icon.width / 2 - 4.5, top: icon.top + icon.height / 2 - 4.5, width: 9, height: 9 * swAt.height / swAt.width });
      run(one("svg", b), [{ transform: "scale(1)" }, { transform: "scale(1.22)" }, { transform: "scale(1)" }], S.nudge, { delay: S.close.duration * .62 });
    }
    back(one(".srring", el.parts), ringAt, ring); back(one(".scbig", el.parts), bigAt, icon);
    const bars = all(".scv", el.parts);
    const each = motion.steps(bars.length, 10, 80);
    bars.forEach((v, i) => {
      const level = one("i", v), there = slots.get(v.dataset.tray); if (level) run(level, [{ height: level.style.height }, { height: "100%" }], ease(140), both); run(v, [{ borderRadius: "17px" }, { borderRadius: "50%" }], S.close, { delay: (bars.length - 1 - i) * each, fill: "both" });
      back(v, slotsAt.get(v.dataset.tray), there?.width ? there : ring, (bars.length - 1 - i) * each);
    });
    run(el.inner, [{ opacity: 1 }, { opacity: 1, offset: .97 }, { opacity: 0 }], S.close, both);
    later(S.close.duration * .82, () => { if (X.turn === me) { stopAll(); X.hide(); dropSpool(); } });
  };
  // the open card goes: a spool the way its × does it
  X.away = () => (X.shown === SR_SPOOL ? $("#panel .sheetclose")?.click() : X.closeCard());

  // ---- the finger: the card follows it, down into the bar, up to all details, sideways to the next one
  // the card beside this one: the next printer of the bar, or the next spool as they stand on the page
  const beside = (way) => {
    if (X.shown === SR_READER) return null;
    const ids = X.shown === SR_SPOOL ? [...new Set(all("[data-spool]", $("#" + view)).filter((e) => e.getClientRects().length).map((e) => e.dataset.spool))] : srPrinters().map((p) => p.id);
    const i = ids.indexOf(String(X.shown === SR_SPOOL ? panel?.spool?.id : X.shown)); return i < 0 ? null : ids[i + way] ?? null;
  };
  // Side by side as pages: the one beside is built as a picture when the finger begins to go sideways, stands next to this
  // one and comes along with it. Let go, both only travel on (which the graphics chip does alone), and once they have
  // arrived the real card takes the place of its picture
  const PAGE = { duration: 420, easing: "cubic-bezier(.22,.7,.2,1)" }, far = (x) => ({ transform: `translate3d(${px(x)},0,0)` });
  let page = null, landing = null;      // landing: ends the travel at once
  const sideways = (x) => {
    for (const e of [el.cardbg, el.inner]) e.style.transform = x ? far(x).transform : "";
    if (page) page.e.style.transform = far(x + page.way * page.w).transform;
  };
  const noPage = () => { page?.e.remove(); page = null; el.card.classList.remove("paging"); };
  // s: the data of the spool beside
  const paged = (way, to, s = null) => {
    page?.e.remove(); const e = document.createElement("div"), inner = el.inner.cloneNode(false), parts = el.parts.cloneNode(false), host = el.host.cloneNode(false), p = !s && srPrinters().find((x) => x.id === to);
    e.className = "scpage"; e.setAttribute("aria-hidden", "true"); inner.style.cssText = host.style.cssText = "";
    parts.innerHTML = s ? scX(" own") : scPrinter(p, X.full && p.connected); inner.append(one(".scgrab", el.inner).cloneNode(true), parts, host); e.append(el.cardbg.cloneNode(false), inner); e.firstChild.style.cssText = "";
    if (s) { const pn = $("#panel").cloneNode(false); renderSpool(pn, { kind: "spool", spool: s }, true); pn.insertAdjacentHTML("afterbegin", '<button class="sheetclose"></button>'); host.append(pn); }
    else if (X.full && p.connected && X.lent()) {      // all details: the room of the camera stays, its picture comes later
      const all2 = X.lent().cloneNode(false), cam2 = one(".pcard.open .pcamslot", X.lent()); all2.innerHTML = `<div class="pcard open"><div class="pcamslot"></div><div class="pinfo">${pfull(p)}</div></div>`;
      if (cam2) one(".pcamslot", all2).append(...[...cam2.children].map(stillCopy)); all(".camstill", all2).forEach((c) => c.getContext?.("2d").clearRect(0, 0, c.width, c.height)); host.append(all2);
    }
    page = { e, way, to, s, w: el.card.offsetWidth + 16 }; e.style.transform = far(way * page.w).transform; el.card.classList.add("paging"); el.card.append(e); if (s) fitRows(e);
  };
  const sideBack = (x) => {
    sideways(0); if (!x || calmOn()) return noPage();
    const P = page; [el.cardbg, el.inner].forEach((e) => run(e, [far(x), far(0)], motion.C.close));
    if (P) run(P.e, [far(x + P.way * P.w), far(P.way * P.w)], motion.C.close)?.finished.then(() => page === P && noPage(), () => {});
  };
  // the data of the spools beside, asked for when a finger touches the card: they are there when it moves
  let near = { of: null, got: new Map() };
  const askNear = (to) => {
    const of = X.shown === SR_SPOOL ? panel?.spool : null; if (near.of !== of) near = { of, got: new Map() };
    if (to == null || !of) return null;
    if (!near.got.has(to)) { const n = { s: null }; n.ready = api(`api/spools/${to}`).then((s) => (n.s = s)); n.ready.catch(() => near.got.delete(to)); near.got.set(to, n); }
    return near.got.get(to);
  };
  // way: 1 the next one comes from the right, -1 the one before from the left. x: how far the finger has moved this one already
  const slideTo = (way, x = 0) => {
    const P = page, spool = P.s, wide = X.full;
    const land = (held = false) => {
      if (landing !== land) return; landing = null;
      moves.forEach((a) => a?.cancel()); page = null; sideways(0); X.sliding = true; el.card.classList.add("landed");      // nothing of it moves once more: the ring, the levels
      try { if (spool) { showSpool(spool); el.host.scrollTop = 0; if (view === "storage") highlight(spool.slot_id, true, spool.id); } else X.openCard(P.to, wide && !!srPrinters().find((p) => p.id === P.to)?.connected); } finally { X.sliding = false; }
      void el.card.offsetWidth; el.card.classList.remove("paging", "landed"); P.e.firstChild.remove(); P.e.style.transform = ""; P.e.style.pointerEvents = "none";
      // what differs (the picture of the camera) fades over. A finger that is on it already goes on from here: it needs what it touched
      if (held || calmOn()) { P.e.style.visibility = "hidden"; return setTimeout(() => P.e.remove(), held ? 5000 : 0); }
      const over = () => P.e.remove(); P.e.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 120, fill: "forwards" }).finished.then(over, over);
    };
    landing = land; X.want = spool ? SR_SPOOL : P.to; X.mark();
    const go = (e, from, to) => run(e, [far(from), far(to)], PAGE, { fill: "both" });
    const moves = calmOn() ? [] : [go(el.cardbg, x, -way * P.w), go(el.inner, x, -way * P.w), go(P.e, x + way * P.w, 0)];
    if (!moves.length) land(); else moves[2].finished.then(() => land(), () => {});
  };
  // a slow line: the card goes back, and leaves once the next one is here
  const slideLater = async (way, to, n) => {
    const id = X.shown, of = panel?.spool, no = spoolAsked; let s;
    try { s = await n.ready; } catch (e) { return toast(tr(e.message)); }
    if (X.shown !== id || panel?.spool !== of || no !== spoolAsked || drag || landing || page) return;
    paged(way, to, s); requestAnimationFrame(() => requestAnimationFrame(() => page && !drag && !landing && slideTo(way)));
  };
  let pull = 0, drag = null;
  function pulled(y) {
    pull = y;
    const bg = el.cardbg.style, inner = el.inner.style, dim = el.dim.style;
    bg.top = bg.height = inner.transform = inner.clipPath = dim.opacity = dim.transition = ""; if (!y) return;
    bg.top = px(y); bg.height = px(el.card.offsetHeight - y); inner.transform = `translateY(${px(y)})`;
    if (y > 0) { inner.clipPath = `inset(0 0 ${px(y)} 0 round 28px)`; dim.transition = "none"; dim.opacity = Math.max(0, 1 - y / el.card.offsetHeight); }
  }
  const spring = () => {      // let go too early: back to its place
    const y = pull, h = el.card.offsetHeight; pulled(0); if (!y) return;
    run(el.cardbg, [{ top: px(y), height: px(h - y) }, { top: "0px", height: px(h) }], S.open);
    run(el.inner, [{ transform: `translateY(${px(y)})`, clipPath: `inset(0 0 ${px(Math.max(0, y))} 0 round 28px)` }, { transform: "translateY(0px)", clipPath: "inset(0 0 0 0 round 28px)" }], S.open);
  };
  const grows = () => !X.full && X.shown !== SR_READER && (X.shown === SR_SPOOL || printersShown().find((p) => p.id === X.shown)?.connected);
  // free: at the grip and the head it moves at once; on the content only down, and only once that is scrolled to its top
  const down = (x, y, t, free) => {
    drag = null; if (landing) { landing(true); t = document.elementFromPoint(x, y) || t; }      // the next swipe begins before the last one has arrived
    if (!X.phone() || el.card.hidden || !X.want || t.closest("input, select, textarea, [role=slider]") || free && t.closest("button, a")) return;
    // sideways: not from the edge (there the browser goes back), not on what moves sideways itself
    let side = x > 24 && x < innerWidth - 24 && X.shown !== SR_READER && !t.closest("canvas, video, .pcam, .phsvg, .campip, [draggable=true]");
    for (let n = t; side && n && n !== el.card; n = n.parentElement) if (n.scrollWidth > n.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(n).overflowX)) side = false;
    if (side && X.shown === SR_SPOOL) [1, -1].forEach((w) => askNear(beside(w)));
    drag = { x, y, free, side, on: false, speed: 0, ly: y, lt: performance.now(), scroll: t.closest(".scmid, .schost") };
  };
  const move = (x, y) => {
    if (!drag) return false;
    const dy = y - drag.y, now = performance.now();
    if (!drag.on) {
      if (Math.abs(dy) < 6 && Math.abs(x - drag.x) < 6) return false;
      if (Math.abs(x - drag.x) > Math.abs(dy)) {
        if (!drag.side) { drag = null; return false; }
        if (Math.abs(x - drag.x) < 10) return false;
        stopAll(); Object.assign(drag, { on: true, across: true, x, lx: x, by: 0, near: {} }); return true;
      }
      if (!drag.free && (dy < 0 || (drag.scroll?.scrollTop || 0) > 0)) { drag = null; return false; }
      drag.on = true; drag.y = y; stopAll(); return true;
    }
    if (drag.across) {
      const dx = x - drag.x, way = dx < 0 ? 1 : -1; if (!(way in drag.near)) drag.near[way] = beside(way);
      const to = drag.near[way], n = X.shown === SR_SPOOL ? askNear(to) : null;
      if (to != null && page?.to !== to && (!n || n.s)) paged(way, to, n?.s); else if (page && page.way !== way) noPage();
      if (now > drag.lt) drag.speed = drag.speed * .4 + (x - drag.lx) / (now - drag.lt) * .6;
      drag.lx = x; drag.lt = now; drag.by = to != null ? dx : 60 * Math.sign(dx) * (1 - Math.exp(-Math.abs(dx) / 120)); sideways(drag.by); return true;
    }
    if (now > drag.lt) drag.speed = drag.speed * .4 + (y - drag.ly) / (now - drag.lt) * .6;
    drag.ly = y; drag.lt = now;
    const more = grows(); pulled(dy > 0 ? dy : -(more ? 90 : 26) * (1 - Math.exp(dy / (more ? 160 : 90))));      // upwards it gives way less and less
    return true;
  };
  // broken: nobody let go (a call, another app, the page went to the background): back to its place, however far it was
  const up = (broken = false) => {
    const d = drag; drag = null; if (!d?.on) return;
    if (broken) { if (!d.across) spring(); else if (d.by) sideBack(d.by); return; }
    if (d.across) {
      const way = d.by < 0 ? 1 : -1, end = d.by + (performance.now() - d.lt > 80 ? 0 : d.speed) * 160;
      if (d.near[way] != null && Math.sign(end) === Math.sign(d.by) && Math.abs(end) > Math.min(120, el.card.offsetWidth * .3)) {
        const to = d.near[way]; if (page?.to === to) slideTo(way, d.by); else { sideBack(d.by); const n = askNear(to); if (n) slideLater(way, to, n); }
      }
      else if (d.by) sideBack(d.by);
      return;
    }
    const h = el.card.offsetHeight, far = pull + (performance.now() - d.lt > 80 ? 0 : d.speed) * 160;
    if (pull > 0 && far > Math.min(150, h * .3)) { if (X.full && X.shown !== SR_SPOOL && far < h * .62) X.openCard(X.shown); else X.away(); }
    else if (pull < 0 && far < -44 && grows()) X.openCard(X.shown, true);
    else spring();
  };
  const grip = (t) => !!t.closest(".scgrab, .schead");
  const ON = { touchmove: (e) => { if (move(e.touches[0].clientX, e.touches[0].clientY) && e.cancelable) e.preventDefault(); }, touchend: () => up(), touchcancel: () => up(true) };
  el.card.addEventListener("touchstart", (e) => {
    if (e.touches.length > 1) { if (drag?.on) up(); return; }
    const t = e.target; down(e.touches[0].clientX, e.touches[0].clientY, t, grip(t));
    // new data may draw anew what the finger touched: a touch stays with the element it began on, and out of the page the card hears no more of it
    if (drag && !t._out) { t._out = true; for (const n in ON) t.addEventListener(n, (x) => { if (!el.card.contains(t)) ON[n](x); }, { passive: false }); }
  }, { passive: true });
  for (const n in ON) el.card.addEventListener(n, ON[n], { passive: false });
  document.addEventListener("visibilitychange", () => { if (document.hidden) up(true); });
  el.card.addEventListener("pointerdown", (e) => {      // a narrow window with a mouse
    if (e.pointerType !== "mouse" || e.button || !grip(e.target)) return;
    down(e.clientX, e.clientY, e.target, true); if (!drag) return;
    const go = (x) => move(x.clientX, x.clientY), end = () => { removeEventListener("pointermove", go); removeEventListener("pointerup", end); removeEventListener("pointercancel", end); up(); };
    addEventListener("pointermove", go); addEventListener("pointerup", end); addEventListener("pointercancel", end);
  });

  // ---- taps and keys
  document.addEventListener("click", (e) => {
    const t = e.target, b = t.closest("[data-strip]"), sp = t.closest("[data-scspool]");
    if (t.closest("[data-stripfold]")) { const open = X.open(); setPref("sideOpen", open ? "0" : "1"); return open ? X.fold() : X.unfold(); }
    if (b) {
      const id = b.dataset.strip, own = X.want === id || X.want === SR_SPOOL && id === SR_READER;
      if (own) return X.away();
      X.openCard(id); if (!e.detail) one(".scx", el.parts)?.focus({ preventScroll: true });      // opened with the keyboard: go on in the card
      return;
    }
    if (t.closest("[data-scclose]")) return X.away();
    if (t.closest("[data-scbyhand]")) { X.closeCard(); return openOpt("manualtool"); }
    if (t.closest("[data-scfull]")) {
      const id = X.shown; X.phone() ? X.openCard(id, !X.full) : X.unfold(id);
      // with the keyboard: go on where the details are now
      if (!e.detail) (X.phone() ? one("[data-scfull]", el.parts) || one(".scx", el.parts) : one(".pcard.open :is(button, [tabindex='0'])", $("#printer")))?.focus({ preventScroll: true });
      return;
    }
    if (sp) return void openSpool(sp.dataset.scspool);
    // beside the card: another spool on the shelf opens at once, everything else closes it
    if (t === el.dim) {
      el.dim.style.pointerEvents = "none"; const below = document.elementFromPoint(e.clientX, e.clientY)?.closest(".slot:not(.free)"); el.dim.style.pointerEvents = "";
      return below ? below.click() : X.away();
    }
    if (X.want && X.want === before && t.isConnected && e.isTrusted && !t.closest("#stripcard, #stripbar, .side, .dlgwrap, .swzoom, #toast, .ihelppop, .pickmenu, #tour")) X.away();
  });
  document.addEventListener("keydown", (e) => {      // a spool has its own Escape (dialogs.js)
    if (e.key === "Escape" && X.want && X.want !== SR_SPOOL && !e.defaultPrevented && !document.querySelector(".dlgwrap, #tour, .swzoom, #wizard:not([hidden])")) X.away();
  });
})();
