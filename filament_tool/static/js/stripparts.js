// Strip: what it shows of a printer (ring, colors, card)
const SR_ICO = {
  printer: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3" width="17" height="18" rx="4"/><path d="M3.5 7.8h17M12 7.8v3.4M8 16.6h8"/></svg>',
  done: '<svg class="srck" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 12.6l3.8 3.7 7.3-8"/></svg>',
  bad: '<svg class="srbang" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6v7.6M12 17.9v.01"/></svg>',
  pause: '<svg class="srbang" viewBox="0 0 24 24" aria-hidden="true"><path d="M9.2 7.5v9M14.8 7.5v9"/></svg>',
  fold: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4.5" width="18" height="15" rx="4.2"/><path d="M9.4 4.5v15"/></svg>',
  reader: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.8"/></svg>',
  close: '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M1.5 1.5l9 9M10.5 1.5l-9 9"/></svg>',
  plus: '<svg class="scplus" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
};
const srName = (p) => p.printer_name || p.model || L("Printer");
const srBusy = (p) => p.connected && PACTIVE.includes(p.state);
const srRuns = (p) => srBusy(p) && p.progress != null;
const srOver = (p) => p.connected && !p.job_done_old;      // a finished or failed print that is still shown
const srDone = (p) => srOver(p) && p.state === "finish";
const srFailed = (p) => srOver(p) && p.state === "failed";
// everyone keeps its place, whoever prints: the order of the options, not the one of the cards
const srPrinters = () => { const at = (p) => printerData.printers.findIndex((x) => x.id === p.id); return printersShown().sort((a, b) => at(a) - at(b)); };

// digits that roll to their new value
const SR_DIGITS = Array.from({ length: 10 }, (_, i) => `<b>${i}</b>`).join("");
const srNum = (n) => `<span class="srnum" aria-hidden="true">${String(n).split("").map((d) => `<span><i style="--d:${d}">${SR_DIGITS}</i></span>`).join("")}</span><span class="vh">${n} %</span>`;
// the ring of a printer: how far it is, else its picture; the color says when it needs somebody
function srRing(p) {
  const done = srDone(p), failed = srFailed(p), runs = srRuns(p), n = done || failed ? 100 : runs ? Math.max(0, Math.min(99, Math.floor(p.progress))) : 0;
  const level = p.connected ? pcls(p) : "", loud = p.connected && loudMsgs(p).length ? msgCls(p) : "";
  const pic = done ? SR_ICO.done : failed ? SR_ICO.bad : runs && p.state === "pause" ? SR_ICO.pause : runs ? srNum(n)
    : p.image ? `<img src="api/printer/${encodeURIComponent(p.id)}/image?v=${p.image}" alt="">` : SR_ICO.printer;
  return `<span class="srring${done ? " done" : ""}${level === "bad" || level === "warn" ? " " + level : ""}${p.connected ? "" : " off"}"><svg class="srarc" viewBox="0 0 40 40" aria-hidden="true"><circle class="srtr" cx="20" cy="20" r="18"/>
    <circle class="srar" cx="20" cy="20" r="18" pathLength="100" style="stroke-dashoffset:${100 - n};opacity:${n ? 1 : 0}"/></svg><span class="srin">${pic}</span>${loud === "bad" || loud === "warn" ? `<i class="srbadge ${loud}"></i>` : ""}</span>`;
}
// what stands below its name and is read out
const srState = (p) => srBusy(p) && p.state !== "pause" && p.remaining_min ? `${L("Ends")} ${fmtTime(new Date(Date.now() + p.remaining_min * 60000))}` : printerState(p);
const srLabel = (p) => [`${srName(p)}: ${srRuns(p) ? `${Math.floor(p.progress)} %, ` : ""}${srState(p)}`, p.connected && loudMsgs(p).length ? Lp(loudMsgs(p).length, "{0} message", "{0} messages") : ""].filter(Boolean).join(" · ");

// ---- colors of the slots
const srTrays = (p) => (overview?.ams || []).filter((t) => t.printer === p.id && extShown(t));
const srRoll = (t) => (isEmptyTray(t) ? null : t.spool || t);
function srBg(o) {      // null: something is in it, the printer does not know its color
  const cs = colsOf(o).map(cssCol), one = o.hex || (o.color && !/^#?0{6}00$/i.test(o.color) ? String(o.color).slice(0, 7) : "");
  return cs.length ? `linear-gradient(90deg, ${cs.join(", ")})` : one ? cssCol(one) : null;
}
// [name, slots] of every AMS, the external holders last and only when a spool hangs there
function srUnits(p) {
  const units = new Map();
  for (const t of srTrays(p)) { const u = isExt(t) ? "~" : unitOf(t); units.set(u, [...(units.get(u) || []), t]); }
  return [...units].sort(([a], [b]) => (a < b ? -1 : 1)).filter(([u, ts]) => u !== "~" || ts.some(srRoll));
}
// one row of dots per AMS; single slots (AMS HT, external spools) share a row. The slot being printed from is long
function srDots(p) {
  const units = srUnits(p).map(([, ts]) => ts), single = units.filter((ts) => ts.length < 4).flat().filter(srRoll);
  const rows = [...units.filter((ts) => ts.length >= 4), single].filter((r) => r.length), lone = rows.length === 1 && rows[0].length === 1;
  return `<span class="srdots" aria-hidden="true">${rows.map((r) => `<span>${r.map((t) => {
    const o = srRoll(t), bg = o && srBg(o);
    return `<i class="srdot${o ? bg ? " c" : " c unknown" : ""}${lone ? " one" : t.active && srBusy(p) && o ? " now" : ""}" data-tray="${esc(t.entity)}"${bg ? ` style="background:${bg}"` : ""}></i>`;
  }).join("")}</span>`).join("")}</span>`;
}

// ---- the card
const scX = (own = "") => `<button type="button" class="scx${own}" data-scclose aria-label="${esc(L("Close"))}">${SR_ICO.close}</button>`;
// a slot: a bar in the color of its spool, filled as far as what is left. Tapped: the spool, or whose spool it is
function scSlot(p, t, solo) {
  const o = srRoll(t), sp = t.spool, rest = sp ? restOf(sp) : null, bg = o && srBg(o);
  const pct = !o ? null : sp ? rest.pct ?? null : t.remain >= 0 ? t.remain : null, fill = Math.max(5, Math.round(pct ?? 100));
  const what = sp ? `data-scspool="${sp.id}"` : t.tray_uuid ? `data-adopt="${esc(t.entity)}" data-printer="${esc(t.printer || "")}"`
    : t.assignable ? `data-assign="${esc(t.entity)}" data-printer="${esc(t.printer || "")}"` : "disabled";
  const name = !o ? L("free") : sp ? cname(sp) : t.match ? cname(t.match) : t.type || "?", tint = o?.hex ? o : { hex: String(o?.color || "#888888").slice(0, 7) };
  const bar = !o ? SR_ICO.plus : `<i style="height:${fill}%${bg ? `;background:${bg}` : ""}"${bg ? "" : ' class="unknown"'}></i>${pct == null ? ""
    : `<em style="${fill > 26 ? textOnSp(tint) : `bottom:calc(${fill}% + 5px)`}">${Math.round(pct)} %</em>`}`;
  const text = solo ? `<span class="sctext"><b>${esc(name)}</b><span>${esc([sp?.line || t.type, rest?.g != null ? `${Math.round(rest.g)} g` : ""].filter(Boolean).join(" · "))}</span></span>` : `<small>${esc(name)}</small>`;
  return `<button type="button" class="scslot${t.active && srBusy(p) && o ? " now" : ""}" ${what} title="${esc(traySlot(t.name, t.printer))}"><span class="scbar"><span class="scv" data-tray="${esc(t.entity)}">${bar}</span></span>${text}</button>`;
}
function scUnit(p, [u, ts], units) {
  const own = ts.filter((t) => u !== "~" || srRoll(t)), solo = own.length === 1, ams = units.filter(([x]) => x !== "~");
  const name = u === "~" ? L(own.length > 1 ? "External spools" : "External spool") : ams.length === 1 && PAGE_KIND[ts[0].kind] || tr(u);
  return `<div class="scunit${solo ? " solo" : ""}"><h5 aria-level="3">${esc(name)}${u === "~" ? "" : amsHum(ts) + amsDry(p.id, u, ts)}</h5><div class="scbars">${own.map((t) => scSlot(p, t, solo)).join("")}</div></div>`;
}
function scJob(p) {
  const low = (overview?.jobs || []).some((j) => j.printer === p.id && j.active && j.rows.some((r) => r.state === "tight" || r.state === "short"));
  const name = p.calibration ? L("Calibrating") : p.name || L("Print job");
  return srRuns(p) ? `<div class="scjob"><div class="scname">${esc(name)}</div><div class="scline${p.state === "pause" ? " warn" : ""}"><i style="width:${Math.max(0, Math.min(100, p.progress)).toFixed(1)}%"></i></div>
      <div class="scend"><span>${esc(srState(p))}</span><span>${esc(p.remaining_min ? L("{0} left", fmtMin(p.remaining_min)) : "")}</span></div>${low ? `<p class="scwarn">⚠︎ ${esc(L("Filament running low"))}</p>` : ""}</div>` : "";
}
// messages of the printer: the first two, all of them with their links are in the details
const scMsgs = (p) => (p.connected ? loudMsgs(p) : []).slice(0, 2).map((m) => `<button type="button" class="scmsg ${esc(m.level)}" data-scfull>${m.level === "info" ? PM_INFO : PM_ALERT}<span>${esc(m.text || L("Bambu Lab has no description for this code. Check the printer or the wiki."))}</span></button>${pmAnswers(p, m)}`).join("");
// full: all details, the printer card itself stands between the head and the buttons
function scPrinter(p, full) {
  const units = srUnits(p), heat = (p.ctl?.heat?.length ? p.ctl.heat : p.temps || []).filter((h) => h.cur != null);
  const seen = !p.connected && p.offline && p.seen ? ` · ${L("last seen {0}", seenAt(p.seen))}` : "", can = lanCtl(p.id) && p.ctl;
  const body = `<div class="scmid">${scMsgs(p)}${scJob(p)}${units.length ? `<div class="scunits">${units.map((u) => scUnit(p, u, units)).join("")}</div>` : ""}
    ${heat.length ? `<div class="sctemps">${heat.map((h) => `<span>${esc(tr(h.label))}<b>${Math.round(tconv(h.cur))}°</b></span>`).join("")}</div>` : ""}</div>`;
  const acts = [can && `<button type="button" data-pctlmore="${esc(p.id)}">${esc(L("Control"))}</button>`, p.connected && `<button type="button" data-scfull>${esc(L(full ? "Less" : "All details"))}</button>`].filter(Boolean);
  return `<div class="schead">${srRing(p)}<div class="grow"><b>${esc(srName(p))}</b><span class="sub">${esc(printerState(p) + seen)}</span></div>${printerSwitches(p)}${scX()}</div>
    ${full ? "" : body}${acts.length ? `<div class="scacts">${acts.join("")}</div>` : ""}`;
}
// loose: a scale with a spool on it whose tag it has not read yet (stripscale.js)
const scReader = (x, loose = weighing.loose()) => `${x ? scX(" own") : ""}<div class="scmid"><div class="screader${loose ? " loose" : ""}">${loose ? `<span class="scscale"><i></i><img src="static/neo.webp" width="499" height="640" alt=""></span>`
    : `<svg class="scbig" viewBox="0 0 24 24" aria-hidden="true"><circle class="scwave" cx="12" cy="12" r="9"/><circle class="scwave b" cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.8"/></svg>`}
    <b>${esc(loose ? L("Turn the spool until it beeps") : T("idleTitle"))}</b><span class="sub">${loose ? `${esc(L("{0} has not read its tag yet.", loose.name || "PixxelScale"))}${loose.grams > 0 ? `<br>${esc(L("On the scale: {0} with spool", scaleKg(loose, scaleAll(loose))))}` : ""}` : esc(T("tagUnderLogo"))}</span></div></div>${noReader() ? `<div class="scacts"><button type="button" data-scbyhand>${esc(L("Add manually"))}</button></div>` : ""}`;
