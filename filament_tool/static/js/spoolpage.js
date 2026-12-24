// The page of one spool on the phone: opened by its NFC sticker or its label. The spool large, a few big buttons, and
// "Assign to the AMS" with every AMS drawn as it looks (AMS, AMS 2 Pro, AMS lite, AMS HT, external holder).
let spoolPage = null;      // { id, s, el, step: "spool" | "ams" | "wait" | "in", data, slot, t }
const PAGE_KIND = { ams: "AMS", pro: "AMS 2 Pro", lite: "AMS lite", ht: "AMS HT" };
let pageGrad = 0;
const PAGE_AMS = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13V9a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v4"/><rect x="2.5" y="13" width="19" height="7" rx="2"/><path d="M7 13V8.5M10.3 13V8.5M13.7 13V8.5M17 13V8.5"/></svg>';
// the paint of a spool in a drawing: one color, or a gradient with an id of its own
function pagePaint(o) {
  const cs = colsOf(o), one = cssCol(o?.hex || String(o?.color || "").slice(0, 7));
  if (!cs.length) return { defs: "", fill: one === "transparent" ? "#9a9a95" : one };
  const id = `spg${++pageGrad}`;
  return { defs: `<linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1">${cs.map((c, i) => `<stop offset="${i / (cs.length - 1)}" stop-color="${cssCol(c)}"/>`).join("")}</linearGradient>`, fill: `url(#${id})` };
}
// a spool seen from the side: the filament as thick as what is left
function pageDisc(o, pct, x, y, r) {
  const p = pagePaint(o), core = r * .42, f = core + (r * .93 - core) * Math.sqrt(Math.max(.04, Math.min(1, (pct ?? 100) / 100)));
  const rings = [.35, .68].map((k) => `<circle cx="${x}" cy="${y}" r="${(core + (f - core) * k).toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".1"/>`).join("");
  const holes = [0, 60, 120, 180, 240, 300].map((a) => { const q = a * Math.PI / 180; return `<circle cx="${(x + Math.cos(q) * r * .3).toFixed(1)}" cy="${(y + Math.sin(q) * r * .3).toFixed(1)}" r="${(r * .055).toFixed(1)}" fill="#000" fill-opacity=".28"/>`; }).join("");
  return `<g class="sprol">${p.defs}<circle cx="${x}" cy="${y}" r="${r}" fill="#8f9094" fill-opacity=".34"/><circle cx="${x}" cy="${y}" r="${r - .75}" fill="none" stroke="#8f9094" stroke-width="1.5"/>
    <circle cx="${x}" cy="${y}" r="${f.toFixed(1)}" fill="${p.fill}"/><circle cx="${x}" cy="${y}" r="${(f - .5).toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".16"/>${rings}
    <circle cx="${x}" cy="${y}" r="${core.toFixed(1)}" fill="#6d6f74"/>${holes}<circle cx="${x}" cy="${y}" r="${(r * .17).toFixed(1)}" fill="#26272a"/></g>`;
}
// a spool standing in an AMS, seen from the front: two flanges with the filament between them
function pageRoll(o, pct, x, y, h) {
  const p = pagePaint(o), w = 40, f = h * .46 + h * .44 * Math.sqrt(Math.max(.04, Math.min(1, (pct ?? 100) / 100)));
  const lines = [...Array(6)].map((_, i) => `<path d="M${x - w / 2 + 3 + i * 6.8} ${y - f / 2 + 1}v${(f - 2).toFixed(1)}" stroke="#000" stroke-opacity=".1"/>`).join("");
  return `<g class="sprol">${p.defs}<rect x="${x - w / 2}" y="${y - h * .23}" width="${w}" height="${h * .46}" fill="#6d6f74"/>
    <rect x="${x - w / 2}" y="${(y - f / 2).toFixed(1)}" width="${w}" height="${f.toFixed(1)}" rx="2" fill="${p.fill}"/>${lines}
    <rect x="${x - w / 2}" y="${(y - f / 2).toFixed(1)}" width="${w}" height="${(f * .3).toFixed(1)}" rx="2" fill="#fff" fill-opacity=".14"/>
    <rect x="${x - w / 2 - 7}" y="${y - h / 2}" width="7" height="${h}" rx="3.5" fill="#a3a5aa"/><rect x="${x + w / 2}" y="${y - h / 2}" width="7" height="${h}" rx="3.5" fill="#a3a5aa"/></g>`;
}
const pageNo = (t) => (String(t.name).match(/Slot (\d)$/) || [])[1] || "";
const pageMine = (t) => t.spool?.id === spoolPage?.id;
// one place to put the spool. at: { x, y, r } a disc, or { x, y, h } a standing spool; label: where number and material go
function pageSlot(t, at, num, mat) {
  const c = spoolPage, mine = pageMine(t), here = c.slot && c.slot.entity === t.entity && c.slot.printer === t.printer, wait = here && c.step === "wait";
  const empty = isEmptyTray(t), o = mine || wait ? c.s : t.spool || t, pct = o === t ? 100 : restOf(o).pct;
  const against = !mine && !empty ? false : (t.against || []).some((i) => i.level === "no");
  const box = at.r ? { x: at.x - at.r - 5, y: at.y - at.r - 5, w: 2 * at.r + 10, h: 2 * at.r + 10, r: at.r + 5 } : { x: at.x - 33, y: at.y - at.h / 2 - 6, w: 66, h: at.h + 12, r: 12 };
  const roll = at.r ? pageDisc(o, pct, at.x, at.y, at.r) : pageRoll(o, pct, at.x, at.y, at.h);
  const free = at.r ? `<circle cx="${at.x}" cy="${at.y}" r="${at.r - 2}" class="spfree"/>` : `<rect x="${at.x - 26}" y="${at.y - at.h / 2}" width="52" height="${at.h}" rx="9" class="spfree"/>`;
  const py = at.r ? at.y : at.y - at.h * .14, plus = `<path d="M${at.x - 8} ${py}h16M${at.x} ${py - 8}v16" class="spplus"/>`;
  const what = mine ? L("this spool") : empty ? L("free") : t.spool ? `${t.spool.line} ${cname(t.spool)}` : t.type || L("unknown");
  return `<g class="spslot${mine ? " mine" : ""}${wait ? " wait" : ""}${empty ? " empty" : ""}" role="button" tabindex="0" data-pageslot="${esc(t.entity)}" data-printer="${esc(t.printer)}" aria-label="${esc(`${traySlot(t.name, t.printer)}: ${what}`)}">
    <rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" rx="${box.r}" class="sphit"/>${empty && !wait ? free + plus : wait ? free + roll : roll}
    ${num ? `<circle cx="${num.x}" cy="${num.y}" r="11" class="spnum"/><text x="${num.x}" y="${num.y + 4.5}" class="spnumt">${esc(pageNo(t) || "1")}</text>` : ""}
    ${mat ? `<text x="${mat.x}" y="${mat.y}" class="spmat">${esc(empty && !wait ? "" : String((o === t ? t.type : o.material || o.line) || "?").slice(0, 9))}</text>` : ""}
    ${mine ? `<g transform="translate(${at.x + (at.r ? at.r * .7 : 24)} ${at.y - (at.r ? at.r * .7 : at.h / 2 - 4)})"><circle r="10" class="spok"/><path d="M-4.5 0l3 3.2 6-6.4" class="spokt"/></g>` : against ? `<g transform="translate(${at.x + (at.r ? at.r * .7 : 22)} ${at.y - (at.r ? at.r * .7 : at.h / 2 - 6)})"><path d="M0-10 10 8H-10z" class="spbad"/><path d="M0-4v6M0 5v.6" class="spbadt"/></g>` : ""}</g>`;
}
const PAGE_FLAT = {      // without WebGL2
 
  // four spools side by side under a clear lid
  ams(ts, pro) {
    const body = pro ? "#1f2023" : "#393b40", edge = pro ? "#c9cbd0" : "#55585e", X = (i) => 51.5 + i * 79;
    return `<svg viewBox="0 0 340 196" class="spams">
      <path d="M16 110V54Q16 12 58 12H282Q324 12 324 54V110Z" class="splid" style="stroke:${edge}"/>
      <rect x="6" y="104" width="328" height="84" rx="18" fill="${body}"/>
      ${ts.slice(0, 4).map((t, i) => `<rect x="${X(i) - 35}" y="96" width="70" height="28" rx="9" fill="#0d0e0f" fill-opacity=".55"/>`).join("")}
      ${ts.slice(0, 4).map((t, i) => pageSlot(t, { x: X(i), y: 76, h: 98 }, { x: X(i), y: 142 }, { x: X(i), y: 171 })).join("")}
      ${pro ? `<rect x="6" y="125.5" width="328" height="1.6" fill="${edge}" fill-opacity=".5"/>${[0, 1, 2].map((i) => `<path d="M${130 + i * 79 - 39.5} 136v36" stroke="${edge}" stroke-opacity=".28"/>`).join("")}` : ""}
      <path d="M30 52Q30 25 60 24" class="spshine"/></svg>`;
  },
  pro: (ts) => PAGE_FLAT.ams(ts, true),
  // one spool in a narrow box of its own
  ht: (ts) => `<svg viewBox="0 0 120 196" class="spone">
      <path d="M18 112V46Q18 12 50 12H70Q102 12 102 46V112Z" class="splid" style="stroke:#c9cbd0"/>
      <rect x="10" y="104" width="100" height="84" rx="18" fill="#1f2023"/><rect x="25" y="96" width="70" height="28" rx="9" fill="#0d0e0f" fill-opacity=".55"/>
      ${pageSlot(ts[0], { x: 60, y: 76, h: 98 }, null, { x: 60, y: 150 })}<rect x="42" y="166" width="36" height="5" rx="2.5" fill="#c9cbd0" fill-opacity=".45"/></svg>`,
  // four open spools on a stand: 1 and 2 on the left, 3 and 4 on the right, the heavy ones (2 and 3) at the bottom
  lite(ts) {
    const at = [[84, 66], [84, 184], [256, 184], [256, 66]];
    return `<svg viewBox="0 0 340 272" class="spams">
      <rect x="152" y="22" width="36" height="226" rx="14" fill="#c9cbd0"/><rect x="160" y="34" width="20" height="190" rx="9" fill="#a3a5aa"/>
      <rect x="86" y="242" width="168" height="18" rx="9" fill="#a3a5aa"/>${[66, 184].map((y) => `<rect x="84" y="${y - 7}" width="172" height="14" rx="7" fill="#c9cbd0"/>`).join("")}
      ${ts.slice(0, 4).map((t, i) => pageSlot(t, { x: at[i][0], y: at[i][1], r: 53 }, { x: i < 2 ? 18 : 322, y: at[i][1] - 44 }, null)).join("")}</svg>`;
  },
  ext: (ts) => `<svg viewBox="0 0 120 196" class="spone"><rect x="54" y="88" width="12" height="94" rx="6" fill="#a3a5aa"/><rect x="28" y="176" width="64" height="10" rx="5" fill="#a3a5aa"/>
      ${pageSlot(ts[0], { x: 60, y: 80, r: 49 }, null, null)}</svg>`,
};
// what a slot shows: the spool of this page where it is or is about to go, else what lies there
const pageHere = (t) => { const c = spoolPage; return !!c.slot && c.slot.entity === t.entity && c.slot.printer === t.printer; };
const pageRollOf = (t) => pageMine(t) || spoolPage.step === "wait" && pageHere(t) ? spoolPage.s : isEmptyTray(t) ? null : t.spool || t;
const pageSpec = (kind, ts) => ({ kind, rolls: ts.slice(0, 4).map((t) => { const o = pageRollOf(t); return o ? { hex: o.hex || String(o.color || "").slice(0, 7), colors: o.colors, pct: o === t ? 85 : restOf(o).pct ?? 100 } : null; }) });
// a unit as a photo of the studio, over it what can be tapped, the numbers and the material
function pageShot(kind, ts) {
  const c = spoolPage, W = 340, H = W * studioCam(kind).ar, boxed = kind === "ams" || kind === "pro" || kind === "ht", P = (p) => { const q = studioSee(kind, p); return { x: +(q.x * W).toFixed(1), y: +(q.y * W).toFixed(1), k: q.k * W }; };
  const big = kind === "ht" || kind === "ext" ? 2.4 : 1;      // drawn half as wide on the page: marks and writing as large as elsewhere
  const slot = (t, i) => {
    const [x, y, z] = studioAt(kind, i), mine = pageMine(t), wait = c.step === "wait" && pageHere(t), empty = isEmptyTray(t) && !wait, m = P([x, y, z]), o = pageRollOf(t);
    const bad = !mine && (t.against || []).some((e) => e.level === "no");
    const what = mine ? L("this spool") : empty ? L("free") : t.spool ? `${t.spool.line} ${cname(t.spool)}` : t.type || L("unknown");
    const a = P([x - .47, 2.32, 0]), e = P([x + .47, .06, 1.28]), hit = boxed ? { x: kind === "ht" ? 40 : Math.min(a.x, P([x - .47, .06, 1.28]).x), y: a.y - 4, w: 0, h: e.y - a.y + 2 } : null;
    if (hit) hit.w = (kind === "ht" ? 300 : Math.max(e.x, P([x + .47, 2.3, 0]).x)) - hit.x;
    const area = hit ? `<rect x="${hit.x}" y="${hit.y}" width="${hit.w}" height="${hit.h}" rx="${14 * (big > 1 ? 1.8 : 1)}" class="sphit"/>` : `<circle cx="${m.x}" cy="${m.y}" r="${(m.k * 1.13).toFixed(1)}" class="sphit"/>`;
    const q = boxed ? P([x, 1.42, .3]) : m, plus = `<g class="spfree2" transform="translate(${q.x} ${q.y}) scale(${big})"><circle r="16"/><path d="M-6.5 0h13M0-6.5v13"/></g>`;
    const n = kind === "ht" ? null : boxed ? P([x, .74, 1.29]) : kind === "lite" ? { x: m.x + (i < 2 ? -1 : 1) * m.k * .98, y: m.y - m.k * .86 } : null, tx = boxed ? P([x, kind === "ht" ? .56 : .34, 1.29]) : null;
    const at = boxed ? P([x + (kind === "ht" ? .3 : .3), 2.1, .3]) : { x: m.x + m.k * .72, y: m.y - m.k * .72 };
    return `<g class="spslot${mine ? " mine" : ""}${wait ? " wait" : ""}${empty ? " empty" : ""}" role="button" tabindex="0" data-pageslot="${esc(t.entity)}" data-printer="${esc(t.printer)}" aria-label="${esc(`${traySlot(t.name, t.printer)}: ${what}`)}">${area}
      ${!o ? plus : ""}${n ? `<text x="${n.x}" y="${n.y + 5}" class="spnumt ${boxed ? "on" : "off"}">${esc(pageNo(t) || String(i + 1))}</text>` : ""}
      ${tx && o ? `<text x="${tx.x}" y="${tx.y + 4 * big}" class="spmat" style="font-size:${11.5 * big}px">${esc(String((o === t ? t.type : o.material || o.line) || "?").slice(0, 9))}</text>` : ""}
      ${mine ? `<g transform="translate(${at.x} ${at.y}) scale(${big})"><circle r="11" class="spok"/><path d="M-5 0l3.4 3.6 6.6-7" class="spokt"/></g>` : bad ? `<g transform="translate(${at.x} ${at.y}) scale(${big})"><path d="M0-10 10 8H-10z" class="spbad"/><path d="M0-4v6M0 5v.6" class="spbadt"/></g>` : ""}</g>`;
  };
  return `<div class="spshot" style="aspect-ratio:1/${studioCam(kind).ar}"><canvas data-shot="${esc(JSON.stringify(pageSpec(kind, ts)))}" aria-hidden="true"></canvas><svg viewBox="0 0 ${W} ${H.toFixed(1)}">${ts.slice(0, 4).map(slot).join("")}</svg></div>`;
}
const pageArt = (kind, ts) => studioCan() ? pageShot(kind, ts) : PAGE_FLAT[kind](ts);
const pageBig = (s, pct) => studioCan() ? `<canvas data-shot="${esc(JSON.stringify({ kind: "roll", rolls: [{ hex: s.hex, colors: s.colors, pct: pct ?? 100 }] }))}" aria-hidden="true"></canvas>` : `<svg viewBox="0 0 220 220" aria-hidden="true">${pageDisc(s, pct, 110, 110, 104)}</svg>`;
// the photos of the page as it is now; the spool turns in once, and while the page waits it drops into its slot
const pageStill = () => calmOn() || SYS_CALM.matches;
function pageShoot() {
  const c = spoolPage; cancelAnimationFrame(c.raf);
  const all = [...c.el.querySelectorAll("canvas[data-shot]")], w = (x) => x.clientWidth || 330, spec = (x) => JSON.parse(x.dataset.shot);
  if (studio === undefined && all.length) return void setTimeout(() => { if (spoolPage === c) { studioOpen(); studio ? pageShoot() : drawSpoolPage(); } }, 40);      // the page first, setting up the studio takes a moment
  for (const x of all) studioShot(x, spec(x), w(x));
  if (pageStill()) return;
  const play = (x, frame) => {      // frame(ms) gives what differs, null = over; a slow device gets a coarser picture, then none
    const s = spec(x), t0 = performance.now(); let sharp = 1.6, last = t0, n = 0, slow = 0;
    const go = (now) => {
      if (spoolPage !== c || !x.isConnected) return;
      const f = frame(now - t0); if (!f) return void studioShot(x, s, w(x));
      if (++n > 2 && now - last > 60 && ++slow > 3) { if (sharp < 1) return void studioShot(x, s, w(x)); sharp *= .6; slow = 0; }
      last = now; studioShot(x, { ...s, ...f }, w(x), sharp); c.raf = requestAnimationFrame(go);
    };
    c.raf = requestAnimationFrame(go);
  };
  const out = (k) => 1 - Math.pow(1 - Math.min(1, Math.max(0, k)), 3);
  if (c.step === "spool" && !c.turned && all[0]) { c.turned = true; return play(all[0], (ms) => ms < 1100 ? { spin: .26 + 2.6 * (1 - out(ms / 1100)) } : null); }
  if (c.step === "wait" || c.step === "in" && c.shut) {
    const g = c.el.querySelector(c.step === "wait" ? ".spslot.wait" : ".spslot.mine"), x = g?.closest(".spshot").querySelector("canvas"); if (!x) return;
    const i = [...g.parentNode.children].indexOf(g);
    if (c.step === "in") { c.shut = false; return play(x, (ms) => ms < 700 ? { lid: out((ms - 150) / 550) } : null); }      // the lid closes
    const from = c.waitAt ||= performance.now();
    play(x, () => { const ms = performance.now() - from, k = (ms % 2600) / 2600, y = k < .3 ? 1.9 * Math.pow(1 - k / .3, 2) : k < .4 ? .07 * Math.sin((k - .3) / .1 * Math.PI) : k > .86 ? 1.9 * Math.pow((k - .86) / .14, 2) : 0;
      return { lid: Math.max(0, 1 - ms / 350), drop: [0, 1, 2, 3].map((j) => (j === i ? y : 0)) }; });
  }
}
// every printer with its units, the narrow ones beside each other
function pageUnits(trays, heads = true) {
  const ps = [...new Set(trays.map((t) => t.printer))];
  return ps.map((pid) => {
    const mine = trays.filter((t) => t.printer === pid), units = [...new Set(mine.map((t) => isExt(t) ? t.name : unitOf(t)))];
    // the AMS first, the external holders last
    const card = (u) => {
      const ts = mine.filter((t) => (isExt(t) ? t.name : unitOf(t)) === u), kind = isExt(ts[0]) ? "ext" : PAGE_FLAT[ts[0].kind] ? ts[0].kind : "ams", one = kind === "ht" || kind === "ext";
      const name = isExt(ts[0]) ? traySlot(u, pid) : tr(u), type = PAGE_KIND[kind];
      return `<div class="spunit${one ? " one" : ""}"><div class="spunith"><b>${esc(name)}</b>${type && !u.startsWith(type) ? `<span class="sub">${esc(type)}</span>` : ""}</div>${pageArt(kind, ts)}</div>`;
    };
    const order = [...units.filter((u) => u.startsWith("AMS ") && !u.startsWith("AMS HT")), ...units.filter((u) => u.startsWith("AMS HT")), ...units.filter((u) => !u.startsWith("AMS "))];
    return `<section class="spprn">${heads && ps.length > 1 ? `<h3>${esc(mine[0].printer_name || "")}</h3>` : ""}<div class="spunits${order.filter((u) => !/^AMS \d/.test(u)).length % 3 ? "" : " three"}">${order.map(card).join("")}</div></section>`;
  }).join("");
}
const pageTrays = () => (spoolPage?.data?.trays || []).filter(extShown);
const pageWhere = (s) => s.ams_slot ? amsWhere(s) : s.slot_id || "–";
function drawSpoolPage() {
  const c = spoolPage; if (!c) return;
  const s = c.s, r = restOf(s), empty = s.status === "empty", gone = usedUp(s), body = c.el.querySelector(".spbody"), top = body.scrollTop;
  c.el.style.setProperty("--spcol", cssCol(s.hex || colsOf(s)[0] || "#888"));
  c.el.querySelector("[data-pageback]").hidden = c.step === "spool";
  const big = (act, ico, text, cls = "") => `<button type="button" class="${cls}" data-pageact="${act}">${icon(ico)}<span>${esc(text)}</span></button>`;
  const small = `<div class="spsmall">${sw(s, "lg")}<div><b>${esc(cname(s))}</b><span class="sub">${esc(s.line)}</span></div></div>`;
  if (c.step === "spool") {
    const anyAms = (overview?.ams || []).some(extShown), acts = [];
    if (s.status === "in_use" || empty) acts.push(big("return", "shelf", empty ? T("restore") : T("ret")));
    if (!empty && !s.is_refill) acts.push(big("weigh", "scale", L("Weigh")));
    if (!empty && s.opened_at && SET().dry_on !== false) acts.push(big(s.dryer_until ? "dryerstop" : "dryer", "heat", L(s.dryer_until ? "Take out now" : "Dry now")));
    if (!empty && !(s.is_refill && !s.ams_slot && !s.opened_at)) acts.push(big("empty", "trash", T("markEmpty")));
    const rest = empty || s.ran_out ? fmtW(0) : r.g != null ? gkg(r.g) : L("unknown");
    body.innerHTML = `<div class="sphero">${pageBig(s, empty || gone ? 0 : r.pct)}</div>
      <h2>${esc(cname(s))}</h2><p class="sub spline">${esc([s.brand, s.line].filter(Boolean).join(" · "))} · #${s.id}</p>
      <div class="spfacts"><div><span class="sub">${L("Remaining")}</span><b>${rest}</b>${r.pct != null && !empty ? `<span class="dbar"><i class="${remainCls(r.pct)}" style="width:${r.pct}%"></i></span>` : ""}</div>
        <div><span class="sub">${L(s.ams_slot ? "Is in" : "Place")}</span><b>${esc(empty ? T("empty") : pageWhere(s))}</b></div></div>
      ${s.dryer_until ? `<div class="msg">${esc(L("In the dryer until {0}.", dateTimeShort(s.dryer_until)))}</div>` : ""}
      ${!empty && anyAms ? `<button type="button" class="primary spmain" data-pageact="ams">${PAGE_AMS}<span>${L(s.ams_slot ? "Another AMS slot" : "Assign to the AMS")}</span></button>` : ""}
      <div class="spacts">${acts.join("")}</div>
      <button type="button" class="plain spall" data-pageact="all">${L("All details")}</button>`;
  } else {
    const chip = c.data?.chip, where = c.slot ? traySlot(c.slot.name, c.slot.printer) : "", ht = c.slot?.kind === "ht";
    const full = c.step === "wait" && c.slot && !isEmptyTray(c.slot);
    body.innerHTML = c.step === "in" ? `<div class="spdone">${pageUnits(pageTrays().filter((t) => { const m = pageTrays().find(pageMine); return m && t.printer === m.printer && (isExt(m) ? t.name === m.name : unitOf(t) === unitOf(m)); }), false) || `<div class="sphero">${pageBig(s, r.pct)}</div>`}</div>
        <h2>${esc(amsWhere(s))}</h2><p class="spline">${esc(L("{0} is assigned.", `${s.line} ${cname(s)}`))}</p>
        <button type="button" class="primary spmain" data-pageact="done"><span>${L("Done")}</span></button>
        ${s.ams_bound ? `<button type="button" class="plain spall" data-pageact="undo">${L("Undo")}</button>` : ""}`
      : `${small}<h2 class="spq">${L("Which slot?")}</h2>${chip && c.step === "ams" ? `<p class="sub spline">${esc(L("This spool has a Bambu tag. Just put it into the AMS: it recognizes the slot by itself."))}</p>` : ""}
        ${pageUnits(pageTrays())}
        ${c.step === "wait" ? `<div class="spwait" role="status"><b>${esc(L("Now put the spool into {0}.", where))}</b><span class="sub">${esc(full ? L("Take out the spool that is in there first.") : ht && !chip ? L("The AMS HT reports a spool without a Bambu tag once its material is set on the printer.") : L("PixxelSpool notices when it is in, in another slot too."))}</span>
          <button type="button" data-pageact="stop">${L("Cancel")}</button></div>` : ""}`;
  }
  body.scrollTop = top; pageShoot();
}
async function openSpoolPage(id) {
  const me = spoolPage && spoolPage.id === id ? spoolPage : null;
  if (me) return pageLoad();
  closeSpoolPage();
  const el = document.createElement("div"); el.className = "spage"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", L("Spool")); el.tabIndex = -1;
  el.innerHTML = `<div class="sptop"><button type="button" class="spback" data-pageback hidden aria-label="${esc(L("Back"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg></button><button type="button" class="sheetx" data-pagex aria-label="${esc(L("Close"))}">×</button></div><div class="spbody"></div>`;
  const c = spoolPage = { id, s: null, el, step: "spool", data: null, slot: null };
  try { c.s = await api(`api/spools/${id}`); } catch (e) { if (spoolPage === c) spoolPage = null; return toast(L("This spool doesn't exist any more.")); }
  if (spoolPage !== c) return;
  document.body.append(el); document.body.classList.add("spopen"); drawSpoolPage(); requestAnimationFrame(() => el.classList.add("in")); el.focus({ preventScroll: true });
  el.addEventListener("click", pageClick);
  el.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); c.step === "spool" ? closeSpoolPage() : pageStep("spool"); }
    const g = (e.key === "Enter" || e.key === " ") && e.target.closest("[data-pageslot]"); if (g) { e.preventDefault(); pagePick(g); }
  });
}
function closeSpoolPage() {
  const c = spoolPage; if (!c) return;
  pageStop(); cancelAnimationFrame(c.raf); spoolPage = null; document.body.classList.remove("spopen"); c.el.classList.remove("in"); setTimeout(() => c.el.remove(), 220);
}
function pageStop() {
  const c = spoolPage; if (!c || c.step !== "wait") return;
  clearTimeout(c.t); c.slot = null; c.waitAt = 0; api(`api/spools/${c.id}/ams`, { method: "DELETE" }).catch(() => {});
}
function pageStep(step) { pageStop(); spoolPage.step = step; drawSpoolPage(); spoolPage.el.querySelector(".spbody").scrollTop = 0; }
// what the server knows now; a spool that came into the AMS meanwhile: done
async function pageLoad() {
  const c = spoolPage; if (!c?.s) return;
  const was = c.s.ams_slot;
  try {
    if (c.step === "ams" || c.step === "wait") { c.data = await api(`api/spools/${c.id}/ams`); c.s = c.data.spool; } else c.s = await api(`api/spools/${c.id}`);
  } catch (e) { return; }
  if (spoolPage !== c) return;
  if (c.step === "wait" && c.s.ams_slot && (c.s.ams_slot !== was || c.s.ams_slot === c.slot?.name)) return pageIn();
  if (c.slot) c.slot = c.data?.trays.find((t) => t.entity === c.slot.entity && t.printer === c.slot.printer) || c.slot;
  drawSpoolPage();
}
async function pageIn() {
  const c = spoolPage; clearTimeout(c.t); c.step = "in"; c.slot = null; c.waitAt = 0; c.shut = true; beep(true);
  try { c.data = await api(`api/spools/${c.id}/ams`); c.s = c.data.spool; } catch (e) { /* it is in, the picture stays the spool */ }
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
    const r = await api(`api/spools/${c.id}/ams`, { method: "POST", body: { entity: t.entity, printer: t.printer } });
    if (spoolPage !== c) return;
    if (r.spool) { c.s = r.spool; pageIn(); refresh(); return; }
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
  if (a === "all") { const s = c.s; closeSpoolPage(); return showSpool(s); }
  if (a === "ams") { b.disabled = true; try { c.data = await api(`api/spools/${c.id}/ams`); if (spoolPage === c) pageStep("ams"); } catch (err) { b.disabled = false; toast(tr(err.message)); } return; }
  if (a === "stop") return pageStep("ams");
  if (a === "done") return pageStep("spool");
  if (a === "undo") { try { await api(`api/spools/${c.id}/unassign`, { method: "POST" }); toast(L("Undone")); } catch (err) { toast(tr(err.message)); } await pageLoad(); return pageStep("spool"); }
  await spoolAction(c.s, a); if (spoolPage === c) pageLoad();
}
