// The page of one spool on the phone: opened by its NFC sticker or its label. The spool large, a few big buttons, and
// "Assign to the AMS" with every slot as a bar in the color of its spool, filled as far as what is left.
let spoolPage = null;      // { id, s, el, step: "spool" | "ams" | "wait" | "in", data, slot, t }, of the example also { win, trays }
const PAGE_KIND = { ams: "AMS", pro: "AMS 2 Pro", lite: "AMS lite", ht: "AMS HT" };
let pageGrad = 0;
// what Bambu Lab ships on its dark spool, which stands up to 90 °C; the light grey one is made for 70 °C
const pageHeat = (o) => /\b(ABS|ASA|PA\d*|PAHT|PC|PET-CF|PPA|PPS|PVA|TPU)\b/i.test(o?.line || o?.type || "");
const PAGE_GREY = [["#eceae5", "#cfcdc7", "#b4b2ac", "#9d9b95"], ["#5b5c5a", "#434442", "#333433", "#262726"]];      // of a spool: light, face, shade, holes
const pageStops = (list) => list.map(([at, c, o]) => `<stop offset="${at}" stop-color="${c}"${o == null ? "" : ` stop-opacity="${o}"`}/>`).join("");
// the paint of a spool in a drawing, from x0 to x1: one color, or a gradient with an id of its own
function pagePaint(o, x0, x1) {
  const cs = colsOf(o), one = cssCol(o?.hex || String(o?.color || "").slice(0, 7));
  if (!cs.length) return { defs: "", fill: one === "transparent" ? "#c9c9c4" : one };
  const id = `spg${++pageGrad}`;
  return { defs: `<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${x0}" y1="0" x2="${x1}" y2="0">${pageStops(cs.map((c, i) => [i / (cs.length - 1), cssCol(c)]))}</linearGradient>`, fill: `url(#${id})` };
}
// The share of the flange the filament reaches to: its cross-section shrinks evenly with the grams, from .91 when full to the hub at .41
const pageWound = (pct) => Math.sqrt(.168 + .66 * Math.max(0, Math.min(1, (pct ?? 100) / 100)));
// the round holes in the flange of a Bambu Lab spool: a square grid, large in the middle of the flange and tiny at its edges.
// Drawn as dots, one path per size: [size, those with filament behind, those without]
const pageHoles = {};
function pageDots(R, pitch, f, label) {
  return pageHoles[[R, pitch, f.toFixed(1), label]] ||= (() => {
    const step = (a, b, v) => { const k = Math.max(0, Math.min(1, (v - a) / (b - a))); return k * k * (3 - 2 * k); }, by = {}, n = Math.ceil(1 / pitch);
    for (let i = -n; i < n; i++) for (let j = -n; j < n; j++) {
      const x = (i + .5) * pitch, y = (j + .5) * pitch, r = Math.hypot(x, y); if (r < .47 || r > .89) continue;
      if (label && Math.abs(y) < .12 && x < -.44 && x > -.9) continue;
      const s = Math.ceil(step(.40, .60, r) * step(.95, .74, r) * 5); if (!s) continue;
      (by[s] ||= ["", ""])[r * R < f - 1 ? 0 : 1] += `M${(x * R).toFixed(1)} ${(y * R).toFixed(1)}h0`;
    }
    return Object.entries(by).map(([s, d]) => [(pitch * R * .74 * (.24 + .7 * s / 5)).toFixed(2), ...d]);
  })();
}
// a spool turned to the side: the filament between two flanges, as thick as what is left
function pageDisc(o, pct, x, y, R) {
  const g = PAGE_GREY[+pageHeat(o)], d = R * .36, e = .03, f = R * pageWound(pct), p = pct < 1 ? { defs: "", fill: g[1] } : pagePaint(o, -R - d, R), id = `spd${++pageGrad}`, C = (cx, r, more) => `<circle cx="${cx.toFixed(1)}" r="${r.toFixed(1)}" ${more}/>`, n = 13;
  const dots = pageDots(R, .0525, f, true), at = (k, paint) => dots.map((q) => q[k] ? `<path d="${q[k]}" stroke="${paint}" stroke-width="${q[0]}"/>` : "").join(""), name = o?.line || "", cut = name.length > 11 ? name.lastIndexOf(" ") : 0, lines = cut > 0 ? [name.slice(0, cut), name.slice(cut + 1)] : [name];      // the label: two lines for a long name
  return `<g class="sprol"><defs>${p.defs}<linearGradient id="${id}f" x1=".15" y1="0" x2=".8" y2="1">${pageStops([[0, g[0]], [1, g[1]]])}</linearGradient><linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[1]], [1, g[2]]])}</linearGradient>
      <linearGradient id="${id}s" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, "#fff", .1], [.22, "#fff", .26], [.5, "#fff", 0], [1, "#000", .3]])}</linearGradient><linearGradient id="${id}h" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[3]], [1, g[0]]])}</linearGradient><linearGradient id="${id}d" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[2], .8], [1, "#fff", pageHeat(o) ? .12 : .55]])}</linearGradient>
      <clipPath id="${id}c"><circle r="${(R * .262).toFixed(1)}"/></clipPath><mask id="${id}m" maskUnits="userSpaceOnUse" x="${-3 * R}" y="${-1.2 * R}" width="${4.4 * R}" height="${2.4 * R}"><rect x="${-3 * R}" y="${-1.2 * R}" width="${4.4 * R}" height="${2.4 * R}" fill="#fff"/><g clip-path="url(#${id}c)">${C(-d, R * .262, 'fill="#000"')}</g></mask></defs>
    <g transform="translate(${x} ${y}) scale(.93 1)"><g mask="url(#${id}m)">
      ${C(-d - R * e, R, `fill="${g[2]}"`)}${C(-d, R, `fill="url(#${id}b)"`)}
      <path d="M${-d} ${-f}H0V${f}H${-d}A${f} ${f} 0 0 1 ${-d} ${-f}z" fill="${p.fill}"/>${[...Array(n)].map((_, i) => `<path d="M${(-d + d * (i + .5) / n).toFixed(1)} ${(-f).toFixed(1)}a${f.toFixed(1)} ${f.toFixed(1)} 0 0 0 0 ${(2 * f).toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".1" stroke-width="${(R * .012).toFixed(2)}"/>`).join("")}
      <path d="M${-d} ${-f}H0V${f}H${-d}A${f} ${f} 0 0 1 ${-d} ${-f}z" fill="url(#${id}s)"/>${C(-R * .07, R, 'fill="#000" fill-opacity=".13"')}
      ${C(-R * e, R, `fill="${g[2]}"`)}${C(0, R, `fill="url(#${id}f)"`)}${C(0, R - .6, `fill="none" stroke="#fff" stroke-opacity="${pageHeat(o) ? .18 : .45}" stroke-width="1.2"`)}
      <g class="spface" fill="none" stroke-linecap="round">${at(2, g[3])}${at(1, g[3])}<g transform="translate(0 ${(R * .0075).toFixed(2)})">${at(1, p.fill)}</g>
        ${[[.155, .93], [-.155, .93], [.155, -.93], [-.155, -.93], [.93, .155], [.93, -.155], [-.93, .155], [-.93, -.155]].map(([a, b]) => `<path d="M${a * R} ${b * R}h0" stroke="${g[3]}" stroke-width="${R * .036}"/>`).join("")}
        <g stroke="none" class="spprint"><rect x="${-R * .875}" y="${-R * .1}" width="${R * .43}" height="${R * .2}" rx="${R * .1}" fill="${g[0]}" stroke="${g[2]}" stroke-width=".6"/>${lines.map((q, i) => `<text x="${-R * .66}" y="${(R * (lines.length > 1 ? -.01 + i * .062 : .026)).toFixed(1)}" font-size="${(R * Math.min(lines.length > 1 ? .058 : .078, .58 / q.length)).toFixed(2)}" text-anchor="middle" fill="${pageHeat(o) ? "#eee" : "#222"}">${esc(q)}</text>`).join("")}</g></g>
      ${C(0, R * .42, `fill="url(#${id}d)"`)}${C(0, R * .33, `fill="url(#${id}f)"`)}${C(0, R * .262, `fill="url(#${id}h)"`)}</g></g></g>`;
}
const pageNo = (t) => (String(t.name).match(/Slot (\d)$/) || [])[1] || "";
const pageMine = (t) => t.spool?.id === spoolPage?.s?.id;
// what a slot shows: the spool of this page where it is or is about to go, else what lies there
const pageHere = (t) => { const c = spoolPage; return !!c.slot && c.slot.entity === t.entity && c.slot.printer === t.printer; };
const pageWaits = (t) => spoolPage.step === "wait" && pageHere(t);
const pageRollOf = (t) => pageMine(t) || pageWaits(t) ? spoolPage.s : isEmptyTray(t) ? null : t.spool || t;
// a spool the AMS read by its tag says itself how much is left; of one that is not in the storage nothing is known (null)
const pagePct = (t, o) => o === t ? (t.remain >= 0 ? t.remain : null) : restOf(o).pct ?? null;
// one slot: a bar in the color of the spool, filled as far as what is left, the percent in it, below it number and material.
// Not known how much is left: filled, without a number
function pageSlot(t, no, low) {
  const mine = pageMine(t), wait = pageWaits(t), o = pageRollOf(t), bad = !mine && (t.against || []).some((e) => e.level === "no");
  const what = mine ? L("this spool") : !o || wait ? L("free") : t.spool ? `${t.spool.line} ${cname(t.spool)}` : t.type || L("unknown");
  const cs = colsOf(o), one = cssCol(o?.hex || String(o?.color || "").slice(0, 7)), col = one === "transparent" ? "#c9c9c4" : one, pct = o ? pagePct(t, o) : null, fill = Math.round(pct ?? 100);
  const ink = fill > (low ? 32 : 20) ? textOnSp({ hex: /^#[0-9a-f]{6}/i.test(col) ? col.slice(0, 7) : "#c9c9c4", colors: o?.colors }) : `bottom:calc(${fill}% + 8px)`;      // little left: the number stands above the color
  const mark = mine ? '<svg class="spmark" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10" class="spok"/><path d="M5.5 10.2l3 3.2 6-6.4" class="spokt"/></svg>'
    : bad ? '<svg class="spmark" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2 18.5 17h-17z" class="spbad"/><path d="M10 7.5V12M10 14.6v.1" class="spbadt"/></svg>' : "";
  return `<button type="button" class="spslot${mine ? " mine" : ""}${wait ? " wait" : ""}${low ? " low" : ""}" data-pageslot="${esc(t.entity)}" data-printer="${esc(t.printer)}" aria-label="${esc(`${traySlot(t.name, t.printer)}: ${what}${pct == null ? "" : `, ${fill} %`}`)}">
    <span class="spbar${o ? "" : " free"}"${o ? ` style="--c:${cs.length ? cssCol(cs[Math.floor(cs.length / 2)]) : col}"` : ""}>${o ? `<i style="height:${fill}%;background:${cs.length ? `linear-gradient(90deg, ${cs.map(cssCol).join(", ")})` : col}"></i>${pct == null ? "" : `<em style="${ink}">${fill} %</em>`}` : '<svg class="spplus" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="16"/><path d="M10 16h12M16 10v12"/></svg>'}${mark}</span>
    ${no ? `<b>${esc(no)}</b>` : ""}<small>${esc(o ? (o === t ? t.type : o.material || o.line) || "?" : L("free"))}</small></button>`;
}
// the slots of a unit: beside each other, on an AMS lite two and two as they hang there, 1 and 4 at the top
function pageArt(kind, ts) {
  const bar = (i) => ts[i] ? pageSlot(ts[i], ts.length > 1 ? pageNo(ts[i]) || String(i + 1) : "", kind === "lite") : "";
  return kind === "lite" ? `<div class="spslots two">${[0, 3, 1, 2].map(bar).join("")}</div>` : `<div class="spslots" style="--n:${Math.min(4, ts.length)}">${ts.slice(0, 4).map((_, i) => bar(i)).join("")}</div>`;
}
const pageBig = (s, pct) => `<svg viewBox="0 0 220 220" aria-hidden="true">${pageDisc(s, pct, 126, 108, 96)}</svg>`;
const pageStill = () => calmOn() || SYS_CALM.matches;
// every printer with its units, the narrow ones beside each other
function pageUnits(trays, heads = true) {
  const ps = [...new Set(trays.map((t) => t.printer))];
  return ps.map((pid) => {
    const mine = trays.filter((t) => t.printer === pid), units = [...new Set(mine.map((t) => isExt(t) ? t.name : unitOf(t)))];
    // the AMS first, the external holders last
    const card = (u) => {
      const ts = mine.filter((t) => (isExt(t) ? t.name : unitOf(t)) === u), kind = isExt(ts[0]) ? "ext" : ts[0].kind || "ams", one = kind === "ht" || kind === "ext";
      const name = isExt(ts[0]) ? traySlot(u, pid) : tr(u), type = PAGE_KIND[kind];
      return `<div class="spunit${one ? " one" : ""}"><div class="spunith"><b>${esc(name)}</b>${type && !u.startsWith(type) ? `<span class="sub">${esc(type)}</span>` : ""}</div>${pageArt(kind, ts)}</div>`;
    };
    const order = [...units.filter((u) => u.startsWith("AMS ") && !u.startsWith("AMS HT")), ...units.filter((u) => u.startsWith("AMS HT")), ...units.filter((u) => !u.startsWith("AMS "))];
    return `<section class="spprn">${heads && ps.length > 1 ? `<h3>${esc(mine[0].printer_name || "")}</h3>` : ""}<div class="spunits${order.filter((u) => !/^AMS \d/.test(u)).length % 3 ? "" : " three"}">${order.map(card).join("")}</div></section>`;
  }).join("");
}
const pageTrays = () => (spoolPage?.data?.trays || []).filter(extShown);
const pageWhere = (s) => s.ams_slot ? amsWhere(s) : s.slot_id || "–";
// the same step again (every live update comes by here): only what is different changes, so the focus and a finger on a
// button stay where they are. Another step is drawn anew and says its title
function pageShow(c, body, html) {
  const same = html.replace(/\bsp([gd])\d+/g, "sp$1");      // the gradients get new ids every time
  if (c.drawn === c.step) { if (c.html !== same) { patchHtml(body, html); c.html = same; } return; }
  const first = !c.drawn, lost = body.contains(document.activeElement) || !c.el.contains(document.activeElement);
  body.innerHTML = html; c.html = same; c.drawn = c.step;
  const h = body.querySelector("h2"); h.id = "sptitle"; h.tabIndex = -1;
  if (!first && lost && winTop()?.contains(c.el)) h.focus({ preventScroll: true });
}
function drawSpoolPage() {
  const c = spoolPage; if (!c) return;
  if (c.drawn !== c.step) c.turns = !c.drawn && !pageStill();
  const s = c.s, r = restOf(s), empty = s.status === "empty", gone = usedUp(s), body = c.el.querySelector(".spbody"), top = body.scrollTop;
  c.el.style.setProperty("--spcol", cssCol(s.hex || colsOf(s)[0] || "#888"));
  c.el.querySelector("[data-pageback]").hidden = c.step === "spool";
  const big = (act, ico, text, cls = "") => `<button type="button" class="${cls}" data-pageact="${act}">${icon(ico)}<span>${esc(text)}</span></button>`;
  const small = `<div class="spsmall">${sw(s, "lg")}<div><b>${esc(cname(s))}</b><span class="sub">${esc(s.line)}</span></div></div>`;
  if (c.step === "spool") {
    const anyAms = !!c.trays || (overview?.ams || []).some(extShown), acts = [];
    if (s.status === "in_use" || empty) acts.push(big("return", "shelf", empty ? T("restore") : T("ret")));
    if (!empty && !s.is_refill) acts.push(big("weigh", "weigh", L("Weigh")));
    if (!empty && s.opened_at && SET().dry_on !== false) acts.push(big(s.dryer_until ? "dryerstop" : "dryer", "heat", L(s.dryer_until ? "Take out now" : "Dry now")));
    if (!empty && !(s.is_refill && !s.ams_slot && !s.opened_at)) acts.push(big("empty", "empty", T("markEmpty")));
    const rest = empty || s.ran_out ? fmtW(0) : r.g != null ? gkg(r.g) : L("unknown");
    pageShow(c, body, `<div class="sphero${c.turns ? " turns" : ""}">${pageBig(s, empty || gone ? 0 : r.pct)}</div>
      <h2 id="sptitle" tabindex="-1">${esc(cname(s))}</h2><p class="sub spline">${esc([s.brand, s.line].filter(Boolean).join(" · "))} · #${s.id}</p>
      <div class="spfacts"><div><span class="sub">${L("Remaining")}</span><b>${rest}</b>${r.pct != null && !empty ? `<span class="dbar"><i class="${remainCls(r.pct)}" style="width:${r.pct}%"></i></span>` : ""}</div>
        <div><span class="sub">${L(s.ams_slot ? "Is in" : "Place")}</span><b>${esc(empty ? T("empty") : pageWhere(s))}</b></div></div>
      ${s.dryer_until ? `<div class="msg">${esc(L("In the dryer until {0}.", dateTimeShort(s.dryer_until)))}</div>` : ""}
      ${!empty && anyAms ? `<button type="button" class="primary spmain" data-pageact="ams">${icon("ams")}<span>${L(s.ams_slot ? "Another AMS slot" : "Assign to the AMS")}</span></button>` : ""}
      <div class="spacts">${acts.join("")}</div>
      <button type="button" class="plain spall" data-pageact="all">${L("All details")}</button>`);
  } else {
    const chip = c.data?.chip, where = c.slot ? traySlot(c.slot.name, c.slot.printer) : "", ht = c.slot?.kind === "ht";
    const full = c.step === "wait" && c.slot && !isEmptyTray(c.slot);
    pageShow(c, body, c.step === "in" ? `<div class="spdone">${pageUnits(pageTrays().filter((t) => { const m = pageTrays().find(pageMine); return m && t.printer === m.printer && (isExt(m) ? t.name === m.name : unitOf(t) === unitOf(m)); }), false) || `<div class="sphero">${pageBig(s, r.pct)}</div>`}</div>
        <h2 id="sptitle" tabindex="-1">${esc(amsWhere(s))}</h2><p class="spline">${esc(L("{0} is assigned.", `${s.line} ${cname(s)}`))}</p>
        <button type="button" class="primary spmain" data-pageact="done"><span>${L("Done")}</span></button>
        ${s.ams_bound ? `<button type="button" class="plain spall" data-pageact="undo">${L("Undo")}</button>` : ""}`
      : `${small}<h2 class="spq" id="sptitle" tabindex="-1">${L("Which slot?")}</h2>${chip && c.step === "ams" ? `<p class="sub spline">${esc(L("This spool has a Bambu tag. Just put it into the AMS: it recognizes the slot by itself."))}</p>` : ""}
        ${pageUnits(pageTrays())}
        ${c.step === "wait" ? `<div class="spwait" role="status"><b>${esc(L("Now put the spool into {0}.", where))}</b><span class="sub">${esc(full ? L("Take out the spool that is in there first.") : ht && !chip ? L("The AMS HT reports a spool without a Bambu tag once its material is set on the printer.") : L("PixxelSpool notices when it is in, in another slot too."))}</span>
          <button type="button" data-pageact="stop">${L("Cancel")}</button></div>` : ""}`);
  }
  if (body.scrollTop !== top) body.scrollTop = top;
}
function pageShell(tag = "") {
  const el = document.createElement("div"); el.className = "spage"; el.addEventListener("click", pageClick);
  el.innerHTML = `<div class="sptop"><button type="button" class="spback" data-pageback hidden aria-label="${esc(L("Back"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg></button>${tag ? `<span class="spdemotag">${esc(tag)}</span>` : ""}<button type="button" class="sheetx" data-pagex aria-label="${esc(L("Close"))}">${icoSvg("x")}</button></div><div class="spbody"></div>`;
  return el;
}
async function openSpoolPage(id) {
  const me = spoolPage && spoolPage.id === id ? spoolPage : null;
  if (me) return pageLoad();
  closeSpoolPage();
  const from = document.activeElement, el = pageShell(); el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", L("Spool"));
  const c = spoolPage = { id, s: null, el, step: "spool", data: null, slot: null };
  try { c.s = await api(`api/spools/${id}`); } catch (e) { if (spoolPage === c) spoolPage = null; return toast(L("This spool doesn't exist any more.")); }
  if (spoolPage !== c) return;
  document.body.append(el); document.body.classList.add("spopen"); drawSpoolPage(); requestAnimationFrame(() => el.classList.add("in"));
  c.release = winOpen(el, el, { from, esc: () => (c.step === "spool" ? closeSpoolPage() : pageStep("spool")) });
}
function closeSpoolPage() {
  const c = spoolPage; if (!c) return;
  pageStop(); spoolPage = null; if (c.win) return c.win.close();
  document.body.classList.remove("spopen"); c.el.classList.remove("in"); setTimeout(() => c.el.remove(), 220); c.release?.();
}
function pageStop() {
  const c = spoolPage; if (!c || c.step !== "wait") return;
  clearTimeout(c.t); c.slot = null; pageAsk(c, "/ams", { method: "DELETE" }).catch(() => {});
}
function pageStep(step) { pageStop(); spoolPage.step = step; drawSpoolPage(); spoolPage.el.querySelector(".spbody").scrollTop = 0; }
// what the server knows now; a spool that came into the AMS meanwhile: done
async function pageLoad() {
  const c = spoolPage; if (!c?.s) return;
  const was = c.s.ams_slot, mine = inTurn(c), ams = c.step === "ams" || c.step === "wait"; let a;
  try { a = await pageAsk(c, ams ? "/ams" : ""); } catch (e) { return; }
  if (spoolPage !== c || !mine()) return;
  if (ams) { c.data = a; c.s = a.spool; } else c.s = a;
  if (c.step === "wait" && c.s.ams_slot && (c.s.ams_slot !== was || c.s.ams_slot === c.slot?.name)) return pageIn();
  if (c.slot) c.slot = c.data?.trays.find((t) => t.entity === c.slot.entity && t.printer === c.slot.printer) || c.slot;
  drawSpoolPage();
}
async function pageIn() {
  const c = spoolPage; clearTimeout(c.t); c.step = "in"; c.slot = null; beep("place"); const mine = inTurn(c);
  try { const a = await pageAsk(c, "/ams"); if (mine()) { c.data = a; c.s = a.spool; } } catch (e) { /* it is in, the picture stays the spool */ }
  if (spoolPage === c) { drawSpoolPage(); c.el.querySelector(".spbody").scrollTop = 0; }
}
async function pagePick(g) {
  const c = spoolPage, t = c.data?.trays.find((x) => x.entity === g.dataset.pageslot && x.printer === g.dataset.printer); if (!t || c.busy || pageMine(t)) return;
  c.busy = true;
  try {
    const no = (t.against || []).map((i) => L(FIT_TEXT[i.code]?.[i.level] || i.code));
    if (no.length && !await askConfirm(`${no.join(". ")}.`, { title: traySlot(t.name, t.printer), ok: L("Assign anyway") })) return;
    if (isExt(t) && t.spool && !await askConfirm(L("{0} still counts as there. Put it back and assign this one?", `${t.spool.line} ${cname(t.spool)}`), { title: traySlot(t.name, t.printer), ok: L("Assign") })) return;
    if (spoolPage !== c) return;
    const mine = inTurn(c), r = await pageAsk(c, "/ams", { method: "POST", body: { entity: t.entity, printer: t.printer } });
    if (spoolPage !== c) { if (!r.spool) pageAsk(c, "/ams", { method: "DELETE" }).catch(() => {}); return; }      // closed meanwhile: the server waits for nothing any more
    if (r.spool) { if (mine()) c.s = r.spool; pageIn(); refresh(); return; }
    clearTimeout(c.t); c.step = "wait"; c.slot = t;
    c.t = setTimeout(() => { if (spoolPage === c && c.step === "wait") { pageStep("ams"); toast(L("No spool noticed in the AMS.")); } }, r.seconds * 1000);
    drawSpoolPage(); c.el.querySelector(".spslot.wait")?.closest(".spunit").scrollIntoView({ block: "center", behavior: pageStill() ? "auto" : "smooth" });
  } catch (e) { toast(tr(e.message)); } finally { c.busy = false; }
}
async function pageClick(e) {
  const c = spoolPage; if (!c) return;
  if (e.target.closest("[data-pagex]")) return closeSpoolPage();
  if (e.target.closest("[data-pageback]")) return pageStep("spool");
  const g = e.target.closest("[data-pageslot]"); if (g) return pagePick(g);
  const b = e.target.closest("[data-pageact]"), a = b?.dataset.pageact; if (!a) return;
  if (a === "all" && !c.win) { const s = c.s; closeSpoolPage(); return showSpool(s); }
  if (a === "ams") { b.disabled = true; const mine = inTurn(c); try { const d = await pageAsk(c, "/ams"); if (mine() || !c.data) c.data = d; if (spoolPage === c) pageStep("ams"); } catch (err) { b.disabled = false; toast(tr(err.message)); } return; }
  if (a === "stop") return pageStep("ams");
  if (a === "done") return pageStep("spool");
  if (a === "undo") { try { await pageAsk(c, "/unassign", { method: "POST" }); toast(L("Undone")); } catch (err) { toast(tr(err.message)); } await pageLoad(); return spoolPage === c && pageStep("spool"); }
  if (c.win) return pageTry(c, a);
  await spoolAction(c.s, a); if (spoolPage === c) pageLoad();
}
// what the page asks the server about its spool; that of the example answers here
const pageAsk = (c, path, o) => c.win ? pageFake(c, path, o) : api(`api/spools/${c.id}${path}`, o);

// ------------------------------------------------------------ the same page as an example
// To look at without a sticker (the news show it): the real page with an invented spool and an invented AMS. Everything on it
// can be tried, but it stays in here: nothing is asked of the server, nothing is saved.
function openSpoolDemo() {
  closeSpoolPage();
  const roll = (id, line, name, hex, pct) => ({ id, line, material: line.split(" ")[0], name_de: name, name_en: name, hex, remain_pct: pct, net_g: 1000, status: "in_use", opened_at: isoDay(new Date()) });
  const slot = (n, spool) => ({ entity: `demo${n}`, printer: "demo", name: `AMS 1 · Slot ${n}`, kind: "pro", type: spool?.material || "", occupied: !!spool, state: spool ? "" : "Empty", spool, against: [] });
  const win = winFrame("spdemo", "", { layer: "spdemowrap", name: L("Example"), esc: () => (c.step === "spool" ? closeSpoolPage() : pageStep("spool")) });
  const c = spoolPage = { id: "demo", win, el: pageShell(L("Example, nothing is saved")), step: "spool", data: null, slot: null, s: { ...roll(42, "PLA", L("Sky blue"), "#4c9dff", 64), status: "stored", slot_id: "B-2-3" },
    trays: [slot(1, roll(43, "PLA", L("Red"), "#d8323c", 78)), slot(2, roll(44, "PETG", L("Black"), "#1d1d20", 35)), slot(3, null), slot(4, roll(45, "PLA", L("White"), "#f4f3ef", 91))] };
  c.el._gone = true;      // the window around it is the layer, it does not count as a second one
  win.then(() => { clearTimeout(c.t); if (spoolPage === c) spoolPage = null; });
  win.box.append(c.el); c.el.classList.add("in"); drawSpoolPage();
}
// taken out of the slot it was in
const pageOut = (c, more) => { c.trays = c.trays.map((t) => t.spool?.id === c.s.id ? { ...t, spool: null, type: "", occupied: false, state: "Empty" } : t); c.s = { ...c.s, ams_slot: null, ams_bound: false, ...more }; };
async function pageFake(c, path, { method = "GET", body } = {}) {
  if (method === "POST" && path === "/ams") {      // a moment later the spool is in
    setTimeout(() => {
      if (spoolPage !== c || c.step !== "wait" || c.slot?.entity !== body.entity) return;
      pageOut(c, { status: "in_use" }); const t = c.trays.find((x) => x.entity === body.entity);
      c.s = { ...c.s, ams_slot: t.name, ams_bound: true }; c.trays = c.trays.map((x) => x === t ? { ...t, spool: c.s, type: c.s.material, occupied: true, state: "" } : x); pageLoad();
    }, 2600);
    return { seconds: 60 };
  }
  if (path === "/unassign") pageOut(c, { status: "stored" });
  return path === "/ams" ? { spool: c.s, trays: c.trays, chip: false } : c.s;
}
function pageTry(c, act) {
  if (act === "empty") pageOut(c, { status: "empty", slot_id: null, dryer_until: null });
  else if (act === "return") pageOut(c, { status: "stored", slot_id: "B-2-3" });
  else if (act === "dryer") c.s = { ...c.s, dryer_until: new Date(Date.now() + 8 * 36e5).toISOString() };
  else if (act === "dryerstop") c.s = { ...c.s, dryer_until: null };
  else return toast(L("Only a preview."));
  drawSpoolPage();
}
