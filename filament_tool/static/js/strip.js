// Strip: the printers and the reader on every page
// Wide: a narrow strip at the left. A tap on a printer opens a small card beside it, the button on top unfolds the strip
// into the column with everything (camera, control, AMS). A spool opens in the column. Phones: one bar above the tab bar
// and one card above that (stripcard.js); printer, all details, spool and reader are the same card, it grows out of its
// place in the bar and goes back into it. Both show the same parts (stripparts.js).
const SR_READER = "~r", SR_SPOOL = "~s";      // beside the ids of the printers
const strip = (() => {
  const make = (id, cls = "", ...kids) => { const e = document.createElement("div"); if (id) e.id = id; if (cls) e.className = cls; e.append(...kids); return e; };
  const body = document.body, side = $(".side");
  const el = {
    side, back: make("", "srback srglass"), mark: make("", "srmark"), list: make("", "srlist"),      // the strip
    barmark: make("", "srmark"), barlist: make("", "srlist"), bar: make("stripbar", "srglass"), dim: make("stripdim"),      // the bar of the phone
    cardbg: make("", "scbg"), parts: make("", "scparts"), host: make("", "schost"), fx: make("stripfx"),      // the card, and what travels
  };
  el.back.append(el.mark);      // it ends where the strip ends, also when the list is longer
  el.rail = make("strip", "", el.back, el.list); el.rail.hidden = el.bar.hidden = true;
  el.bar.append(el.barmark, el.barlist);
  el.inner = make("", "scin", make("", "scgrab"), el.parts, el.host);
  el.card = make("stripcard", "", el.cardbg, el.inner); el.card.hidden = true; el.card.setAttribute("role", "group"); el.card.tabIndex = -1;
  side.prepend(el.rail); body.append(make("stripfloor"), el.fx, el.dim, el.card, el.bar);

  const X = { el, body, want: null, shown: null, full: false, turn: 0 };      // want: the open card, shown: the drawn one (a card that leaves is drawn until it is gone)
  X.phone = () => NARROW_STORAGE.matches;
  X.unfolded = () => body.classList.contains("sideopen");
  X.folded = () => !X.phone() && !X.unfolded() && !body.classList.contains("sheet");
  X.button = (id) => (X.phone() ? el.barlist : el.list).querySelector(`[data-strip="${CSS.escape(id === SR_SPOOL ? SR_READER : id)}"]`);
  // new data waits until everything has arrived: a shelf drawn anew would jump to its end
  X.settled = async () => { for (let i = 0; i < 20 && (motion.live.size || pageFlow.busy() || body.classList.contains("sidemove")); i++) await new Promise((r) => setTimeout(r, 60)); };

  // the spool panel and the printer cards live in the column; on phones the card borrows them
  let lent = null;
  X.lend = (what) => {
    if (lent?.what === what) return;
    if (lent) { lent.place.replaceWith(lent.what); lent = null; }
    if (what) { const place = document.createComment("lent to the card"); what.before(place); lent = { what, place }; el.host.append(what); el.host.scrollTop = 0; }
  };
  X.lent = () => lent?.what || null;

  X.draw = () => {
    if (!overview || !printerData) return;
    const ps = srPrinters(), open = (id) => id === X.want, phone = X.phone();
    el.rail.hidden = el.bar.hidden = false;
    body.classList.toggle("noprinter", !ps.length);
    if (!ps.length && X.unfolded() && !overview.ams?.length) body.classList.remove("sideopen");
    const label = noReader() ? L("Add manually") : T("idleTitle");
    const btn = (p, inner, cls) => `<button type="button" class="${cls}" data-strip="${esc(p.id)}" aria-expanded="${open(p.id)}" aria-label="${esc(srLabel(p))}" title="${esc(srLabel(p))}">${inner}</button>`;
    el.bar.className = `srglass${!ps.length ? " none" : ps.length < 2 ? " solo" : ps.length > 3 ? " crowd" : ""}`;
    patchHtml(el.barlist, ps.map((p) => btn(p, `${srRing(p)}<span class="srtext"><b>${esc(srName(p))}</b>${ps.length < 2 ? `<span class="sub">${esc(srState(p))}</span>` : srDots(p)}</span>${ps.length < 2 ? srDots(p) : ""}`, "srprinter")).join("")
      + `<button type="button" class="srreader" data-strip="${SR_READER}" aria-expanded="${open(SR_READER) || open(SR_SPOOL)}" aria-label="${esc(label)}">${SR_ICO.reader}${ps.length ? "" : `<b>${esc(label)}</b>`}</button>`);
    const fold = L(X.unfolded() ? "Fold the printers" : "Unfold the printers");
    // the reader comes first, as in the unfolded column: a short way when it opens
    patchHtml(el.list, (ps.length ? `<button type="button" class="srtool srfold" data-stripfold aria-label="${esc(fold)}" title="${esc(fold)}" aria-expanded="${X.unfolded()}"><span class="srcap">${esc(L("Printers"))}</span>${SR_ICO.fold}</button><hr>` : "")
      + `<button type="button" class="srtool srscan" data-strip="${SR_READER}" aria-expanded="${open(SR_READER)}" aria-label="${esc(label)}" title="${esc(label)}">${SR_ICO.reader}</button>`
      + ps.map((p) => "<hr>" + btn(p, `${srRing(p)}<b>${esc(srName(p))}</b>${srDots(p)}`, "srprinter")).join(""));
    if (X.shown) {
      const p = X.shown[0] !== "~" && ps.find((x) => x.id === X.shown);
      if (X.shown[0] !== "~" && !p) { X.want = null; return X.hide(); }      // deleted, or the only one and switched off
      if (X.full && p && !p.connected) { X.full = false; X.lend(null); body.classList.remove("cardfull"); el.card.classList.remove("tall"); }
      patchHtml(el.parts, X.shown === SR_SPOOL ? scX(" own") : p ? scPrinter(p, X.full) : scReader(phone));
      el.card.style.setProperty("--cardw", p ? (srUnits(p).filter(([, ts]) => ts.length >= 4).length > 1 ? "640px" : "344px") : "316px");
      const sp = X.shown === SR_SPOOL && panel?.spool;
      el.card.setAttribute("aria-label", p ? srName(p) : sp ? `${sp.line} ${cname(sp)}` : L("Reader"));
      if (!motion.live.size) X.place();
    }
    X.mark();
  };
  // the mark behind the open one slides from one to the next, as the lens of the tab bar
  X.mark = (scrolled) => {
    el.list.classList.toggle("over", X.folded() && el.list.scrollHeight > el.list.clientHeight + 2);      // low window: the printers scroll, the reader stays
    const phone = X.phone(), m = phone ? el.barmark : el.mark, b = X.want && (phone || X.folded()) ? X.button(X.want) : null;
    if (!b) { m.style.opacity = 0; m._on = false; return; }
    if (phone && !m._on) { const l = el.barlist, r = b.offsetLeft + b.offsetWidth; if (b.dataset.strip !== SR_READER && (b.offsetLeft < l.scrollLeft || r + 46 > l.scrollLeft + l.clientWidth)) l.scrollLeft = b.offsetLeft - l.clientWidth / 2; }
    if (!m._on || scrolled === true) m.style.transition = "opacity .22s";      // it lights up at its place and scrolls with it, sliding is for the way to another one
    if (phone) { m.style.width = b.offsetWidth + "px"; m.style.transform = `translateX(${b.offsetLeft - el.barlist.scrollLeft}px)`; }
    else { m.style.height = b.offsetHeight + "px"; m.style.transform = `translateY(${b.offsetTop - el.list.scrollTop}px)`; m.style.borderRadius = Math.min(24, b.offsetHeight / 2) + "px"; }
    void m.offsetWidth; m.style.transition = ""; m.style.opacity = 1; m._on = true;
  };
  // wide: beside its button, always whole on the screen. Phones: the place is in stripcard.css
  X.place = () => {
    const c = el.card.style; if (X.phone()) { c.left = c.top = c.maxWidth = ""; return; }
    const b = X.shown && motion.rect(X.button(X.shown)); if (!b?.width) return;
    const r = motion.rect(el.rail);
    c.left = r.right + 10 + "px"; c.maxWidth = innerWidth - r.right - 24 + "px"; c.top = Math.round(Math.max(Math.max(r.top, 8), Math.min(innerHeight - el.card.offsetHeight - 14, b.top - 12))) + "px";
  };
  for (const list of [el.list, el.barlist]) list.addEventListener("scroll", () => X.mark(true), { passive: true });
  addEventListener("scroll", () => { if (X.shown && !X.phone() && !motion.live.size) X.place(); }, { passive: true });
  new ResizeObserver(() => X.mark()).observe(el.bar);      // it shrinks between the two round buttons
  addEventListener("resize", () => X.draw());
  if (pref("sideOpen", "0") === "1") body.classList.add("sideopen");
  return X;
})();
// the card of a printer, from anywhere (also as links: "view:printerview", "view:control", "printer:p2"): phones all details in the card,
// wide the unfolded column. ctl: and its window "Control", of a printer that can be controlled
function showPrinter(ctl = false, id = pOpen) {
  if (!printerData) return loadPrinter().then(() => { if (printerData) showPrinter(ctl, id); });      // a tapped message opened the page: the printers may come after the storage
  const can = (p) => p.connected && lanCtl(p.id) && p.ctl, all = printersShown(), list = ctl ? all.filter(can) : all;
  const p = list.find((x) => x.id === id) || list[0] || all[0]; if (!p) return;
  if (strip.phone()) strip.openCard(p.id, p.connected); else strip.unfold(p.id);
  if (ctl && can(p)) openCtl(p.id);
}
