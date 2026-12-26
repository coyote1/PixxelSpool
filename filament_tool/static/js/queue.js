// Print queue
// ------------------------------------------------------------ print queue (1.4)
// Sliced print files waiting for a printer, worked through from the top: each goes to the next free printer of the
// model it was sliced for (or to the one chosen). Nothing starts by itself – something may still be on the build
// plate: a free printer shows "Start", which opens the usual "Print again" dialog with "The build plate is empty".
// Only an entry with a time starts by itself (planned.py), after the user said that its build plate is empty.
let queueData = null, queueDrag = null, queueLead = null;      // queueDrag: the entry being dragged; queueLead: the one just moved
async function loadQueue() {
  const mine = inTurn(loadQueue), d = await api("api/queue").catch(() => null); if (!d || !mine()) return;
  queueData = d;
  if (!vpData) vpData = await api("api/vprinter").catch(() => null);     // the refresh button is for files the virtual printer received
  queueData.at = Date.now(); drawQueue();
}
setInterval(() => { if (view === "print" && !document.hidden) loadQueue(); }, 60000);     // the times move on
const qClock = (min) => {
  const d = new Date((queueData?.at || Date.now()) + (min || 0) * 60000);
  return (d.toDateString() === new Date().toDateString() ? "" : d.toLocaleDateString(LOCALE, { weekday: "short" }) + "\u00a0") + fmtTime(d);
};
// the day and time a planned print starts: "today 22:00", "Thu 06:30"
const planWhen = (sec) => {
  const d = new Date(sec * 1000), t = fmtTime(d), n = new Date(), day = Math.round((new Date(d).setHours(12, 0, 0, 0) - new Date(n).setHours(12, 0, 0, 0)) / 864e5);
  return day === 0 ? L("today {0}", t) : day === 1 ? L("tomorrow {0}", t) : `${d.toLocaleDateString(LOCALE, { weekday: "short" })}${day < 7 ? "" : " " + fmtDayShort(d)} ${t}`;
};
// its end: the time alone when that is the same day
const planEnd = (at, min) => { const a = new Date(at * 1000), b = new Date((at + min * 60) * 1000); return a.toDateString() === b.toDateString() ? fmtTime(b) : planWhen(b / 1000); };
// why no printer can take an entry
// why only a person can start it: the server says "start it in PixxelSpool" (to Home Assistant, a button at the printer), here one is already
const HELD = {
  "No loaded slot with the right material for every filament: start it in PixxelSpool": () => L("The AMS does not have the right material for every filament. Tap Start and choose the slots."),
  "Start it in PixxelSpool: the colors do not match the AMS": () => L("The colors do not match the AMS. Tap Start and choose the slots."),
  "Start it in PixxelSpool: the filament may not be enough": () => L("The filament may not be enough. Tap Start and check the spools."),
};
const qWhy = (e) => HELD[e.why] ? HELD[e.why]() : e.why_args?.length ? L(e.why, ...e.why_args.map((x) => /^[\d. /]+$/.test(x) ? x.replace(/\./g, DEC()) : x)) : tr(e.why);
const PLAN_ICO = { clock: icoSvg("clock"), spool: icoSvg("info") };
// the time a print starts by itself: printer, day, time; then once the question whether the build plate is empty
async function planAsk(en) {
  const prs = queueData.printers.filter((p) => (en.fits || []).includes(p.id));
  if (!prs.length) {
    const why = en.why ? qWhy(en) : L("No fitting printer is connected");
    // planned, and its printer is off or no longer fits: the time can still go
    if (!en.start_at) return toast(why);
    if (await askConfirm(why, { title: L("Change the time"), ok: L("Remove the time") })) qSave(api(`api/queue/${en.id}`, { method: "PATCH", body: { start_at: null } }), L("The time was removed"));
    return;
  }
  const p2 = (n) => String(n).padStart(2, "0"), dayOf = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
  const first = prs.find((p) => p.id === (en.printer || en.printer_now)) || prs[0];
  const was = en.start_at ? new Date(en.start_at * 1000) : new Date(Math.ceil((Date.now() + Math.max(60, (first.busy ? first.idle_in || 0 : 0) + 20) * 60000) / 18e5) * 18e5);
  const days = [...Array(8)].map((_, i) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + i); return d; });
  if (!days.some((d) => dayOf(d) === dayOf(was))) days.push(was);
  const label = (d, i) => i === 0 ? L("Today") : i === 1 ? L("Tomorrow") : d.toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "short" }).replace(/\.?,/g, "").replace(/\.$/, "");
  const e0 = [en.minutes ? fmtMin(en.minutes) : "", en.grams ? gkg(en.grams) : ""].filter(Boolean).join(" · ");
  const sh = ordSheet(en.start_at ? L("Change the time") : L("Start at a set time"), "",
    `<div class="planhead"><span class="qthumb"><img src="api/archive/${esc(en.sha)}/thumb?plate=${en.plate}" alt=""></span><span class="qmain"><b>${esc(fileStem(en.name) || L("Print job"))}</b><span class="sub">${esc(e0)}</span></span></div>
     <div data-pwheel></div><input type="hidden" data-pday value="${dayOf(was)}"><input type="hidden" data-ptime value="${p2(was.getHours())}:${p2(was.getMinutes())}">
     <div class="optcard plancard">${prs.length > 1 ? `<label class="optrow"><span>${esc(L("Printer"))}</span><select data-ppr>${prs.map((p) => `<option value="${esc(p.id)}"${p === first ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select></label>` : ""}
       <div class="optrow planend"><span>${esc(L("Done about"))}</span><span class="sub planinfo" role="status"></span></div>
       <label class="optrow plandry" hidden><span>${esc(L("Dry in the AMS before"))}<small class="ohint" data-pdryhint></small></span><select data-pdry></select></label></div>
     <div class="plannotes" role="status"></div>
     <p class="sub plannote">${esc(L("It only starts when the printer is free and the right filament is loaded. Otherwise you get a message."))}</p>`,
    `${en.start_at ? `<button data-pdel>${L("Remove the time")}</button><span class="grow"></span>` : `<span class="grow"></span><button data-ox>${L("Cancel")}</button>`}<button class="primary" data-pok>${en.start_at ? L("Save") : L("Plan")}</button>`, "ordsmall plandlg");
  sh.wrap.querySelector(".planhead img").onerror = (e) => e.target.remove();
  // day, hour and minute as wheels; a time planned before to the minute keeps its minute
  const mins = [...new Set([...Array(12)].map((_, i) => i * 5).concat(was.getMinutes()))].sort((a, b) => a - b);
  const wh = wheels([{ name: L("Day"), cls: "wday", value: dayOf(was), items: days.map((d, i) => [dayOf(d), label(d, i)]) },
    { name: L("Hour"), loop: true, value: was.getHours(), items: [...Array(24)].map((_, h) => [h, HOUR12() ? `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}` : p2(h)]) },
    { name: L("Minute"), loop: true, value: was.getMinutes(), items: mins.map((m) => [m, p2(m)]) }],
    ([d, h, m]) => { q("[data-pday]").value = d; q("[data-ptime]").value = `${p2(h)}:${p2(m)}`; clearTimeout(later); later = setTimeout(dryLoad, 300); show(); });
  sh.wrap.querySelector("[data-pwheel]").replaceWith(wh.el);
  const w = sh.wrap, q = (s) => w.querySelector(s), pr = () => prs.find((p) => p.id === q("[data-ppr]")?.value) || first;
  const at = () => { const d = new Date(`${q("[data-pday]").value}T${q("[data-ptime]").value}`); return isNaN(d) ? null : d.getTime() / 1000; };
  const show = () => {
    const t = at(), p = pr(), busy = p.online && p.busy, info = q(".planinfo"), free = (queueData.at || Date.now()) + (p.idle_in || 0) * 60000;
    const past = t != null && t * 1000 <= Date.now(), over = t != null && busy && t * 1000 < free;
    q(".planend").hidden = !en.minutes; info.textContent = t == null || past ? "–" : planWhen(t + (en.minutes || 0) * 60);
    note = past ? L("This time is over already") : over ? L("{0} is still printing then, until about {1}.", p.name, qClock(p.idle_in)) : busy ? L("Confirm after the running print that the build plate is empty.") : "";
    gone = past; q("[data-pok]").disabled = t == null || past;
    drySay();
  };
  // drying before: only on a printer with an AMS that can, for as long as there is time (it is over 10 minutes before)
  let dry = null, dryH = en.dry_h || 0, note = "", gone = false, noteT = null, later = 0;      // later: the time counts, too: what prints before then uses filament
  const dryMax = () => { const t = at(); return t == null ? 0 : Math.min(24, Math.floor((t - Date.now() / 1000 - 600) / 3600)); };
  // a note makes the window higher and lifts the wheels: not under the finger, only once they rest, and in one movement. A time that is over needs no other note
  const noteSay = () => {
    const ns = [note && ["clock", note], !gone && dry?.problem && ["spool", planProblem(dry.problem, true)]].filter(Boolean), el = q(".plannotes");
    const size = () => ({ height: el.offsetHeight + "px", marginTop: getComputedStyle(el).marginTop, overflow: "clip" }), from = size();
    setHtml(el, ns.map(([i, x]) => `<p class="notecard">${PLAN_ICO[i]}<span>${esc(x)}</span></p>`).join(""));
    const to = size(); if (noteT && from.height !== to.height) motion.run(el, [from, to], motion.C.soft);
  };
  const drySay = () => {
    if (noteT) { clearTimeout(noteT); noteT = setTimeout(noteSay, 350); } else { noteSay(); noteT = -1; }
    const box = q(".plandry"); box.hidden = !dry?.can || !dry.units.length && !dryH; if (box.hidden) return;
    const best = Math.max(0, ...dry.units.map((u) => u.hours)), max = dryMax(), t = at();
    const hs = [...new Set([4, 6, 8, 12, best, dryH])].filter((h) => h > 0 && h <= max).sort((a, b) => a - b), on = hs.includes(dryH) ? dryH : 0;
    setHtml(q("[data-pdry]"), `<option value="0">${esc(L("No"))}</option>${hs.map((h) => `<option value="${h}"${h === on ? " selected" : ""}>${esc(h === best ? L("{0} h (recommended)", h) : `${h} h`)}</option>`).join("")}`);
    q("[data-pdry]").value = String(on); q("[data-pdry]").hidden = !hs.length;
    q("[data-pdryhint]").textContent = !hs.length ? L("Not enough time until then.") : !dry.units.length ? tr(dry.why)
      : [...new Set(dry.units.map((u) => `${tr(u.name)}${COLON}${fmtT(u.temp)}`))].join(", ") + (on ? " · " + L("begins {0}", planWhen(t - on * 3600 - 600)) : "");
  };
  const dryLoad = async () => { const p = pr(), t = at(); try { const d = await api(`api/queue/${en.id}/drying?on=${encodeURIComponent(p.id)}&at=${t || 0}`); if (p === pr() && t === at()) dry = d; } catch (e) {} drySay(); };
  show(); dryLoad();
  w.addEventListener("input", (e) => { if (e.target.closest("[data-pdry]")) dryH = +e.target.value; if (e.target.closest("[data-ppr]")) { dry = null; dryLoad(); } show(); });
  const send = (body, ok) => qSend(sh, en, body, ok);
  w.onclick = async (e) => {
    if (e.target.closest("[data-pdel]")) return send({ start_at: null }, L("The time was removed"));
    if (!e.target.closest("[data-pok]")) return;
    const t = at(), p = pr(), can = p.online && !p.busy;
    // only the time changed: the plate stays as it was said, without the question it is not said anew
    const kept = !!en.start_at && p.id === en.printer, before = kept ? !!en.clear : true;
    // "Don't show again" holds as long as nothing was printed on it since the last yes (settings.plate_ok)
    let noMore = false;
    const quiet = SET().plan_ask === false, asked = can && (!quiet || !p.said_empty && !(kept && en.clear));
    if (asked) {
      const ok = await ask(`<p>${esc(L("The print starts by itself {0} on {1}. Nobody looks at the build plate before.", planWhen(t), p.name))}${quiet ? `<br>${esc(L("Something was printed on it since you last confirmed the build plate."))}` : ""}</p>${quiet ? "" : NOASK_PLAN()}`,
        { title: L("Is the build plate empty and clean?"), ok: L("Yes, plan it"), warn: true, html: true, block: true });
      if (!ok) return;
      if (document.querySelector("#noaskplan")?.checked) noMore = await saveSettingsQuiet({ plan_ask: false });
    }
    // nothing to choose from (the printer is off, no answer yet): the drying stays as it was planned
    const dh = dry?.can ? (q(".plandry").hidden ? 0 : +q("[data-pdry]").value) : kept ? en.dry_h || 0 : 0;
    send({ start_at: t, on: p.id, clear: can && (asked || before), asked, dry: dh || null }, noMore ? L("Planned: {0}. It won't ask about the build plate again. You can switch it back on in Options › Devices and connections › Advanced control.", planWhen(t)) : L("Planned: {0}", planWhen(t)));
  };
}
// what stands in the way of a planned print with the filament loaded now (planned_check.py); ahead: there is still time for it
const qProd = (id) => { const p = (products || []).find((x) => x.id === +id); return p ? `${p.line} ${cname(p)}` : ""; };
const qProds = (ids) => ids.map(qProd).join(", ");
const planProblem = (p, ahead) => !p ? "" : p.code === "short" ? p.low.map((x) => L("Not enough {0}: {1} needed, {2} there.", qProd(x.product) || tr(x.label), gkg(x.need), gkg(x.have))).join(" ")
  : p.code === "prefer" ? L("The replacement color {0} is not loaded, the original color is.", qProds(p.products))
  : p.code === "nozzle" ? L("Sliced for a {0} mm nozzle", p.size.replace(/\./g, DEC())) : p.code === "side" ? tr("The filament is in an AMS of the other nozzle")
  : ahead ? L("The loaded filament does not match. Load the right one before then.") : tr("The loaded filament does not match the print file");
// the replacement color is not loaded: another one of the loaded spools for it
async function planColors(en) {
  const p = en.problem, ids = p.ids.filter((id) => p.choose[id]?.length);
  if (!ids.length) return toast(L("No other filament of this material is loaded"));
  const sh = ordSheet(L("Choose the filament"), esc(L("Or put {0} into the AMS.", qProds(p.products))),
    ids.map((id) => `<div class="optcard pickcard" role="radiogroup" aria-label="${esc(L("Instead of {0}", qProd(en.prefer[id])))}">${ids.length > 1 ? `<p class="sub">${esc(L("Instead of {0}", qProd(en.prefer[id])))}</p>` : ""}${p.choose[id].map((x, i) => `<label class="optrow"><span>${sw((products || []).find((y) => y.id === +x)?.hex)} ${esc(qProd(x))}</span><input type="radio" name="pcol${id}" data-pcol="${id}" value="${x}"${i ? "" : " checked"}></label>`).join("")}</div>`).join(""),
    `<span class="grow"></span><button data-ox>${L("Cancel")}</button><button class="primary" data-pok>${L("Save")}</button>`, "ordsmall");
  sh.wrap.onclick = (e) => {
    if (!e.target.closest("[data-pok]")) return;
    const prefer = { ...en.prefer }; sh.wrap.querySelectorAll("[data-pcol]:checked").forEach((s) => { prefer[s.dataset.pcol] = +s.value; });
    qSend(sh, en, { prefer }, L("Saved"));
  };
}
// a window of the queue sends its choice: refused, it stays open with what was chosen
async function qSend(sh, en, body, ok) {
  if (sh.sending) return; sh.sending = true;
  if (await qSave(api(`api/queue/${en.id}`, { method: "PATCH", body }), ok)) sh.close(null); else sh.sending = false;
}
// what the AMS does before a planned print
const dryLine = (d) => !d ? "" : `<br><span class="${d.no || d.short != null ? "warnc" : ""}">${esc(d.no ? L("Not dried before: {0}", tr(d.no)) : d.from ? L("The AMS dries from {0} for {1} h", planWhen(d.from), d.hours)
  : d.on ? L("The AMS is drying, {0} left", fmtMin(d.min)) : d.short != null ? L("The drying ended early, after {0}", fmtMin(d.short)) : L("Dried in the AMS"))}</span>`;
const NOASK_PLAN = () => `<label class="noask"><input type="checkbox" id="noaskplan"> ${L("Don't show again")}</label>`;
// the nozzles the file was sliced for are on the printer (unknown on either side: allowed), as printqueue._noz_fits
const qNoz = (fn, pn) => { const a = (fn || []).filter(Boolean), b = (pn || []).filter(Boolean); return !a.length || !b.length || a.every((x) => b.some((y) => Math.abs(x - y) < 0.01)); };
// the nozzle(s) a file was sliced for, as "0.2 mm nozzle" (H2 files name both nozzles: each size once)
const nozLabel = (ns) => {
  const d = [...new Set((ns || []).filter(Boolean))].sort((a, b) => a - b), sizes = d.map((x) => String(x).replace(".", DEC())).join(" / ");
  return d.length ? L("{0} mm nozzle", sizes) : "";
};
const qFits = (fm, pm) => { const n = (s) => String(s || "").toLowerCase().replace("bambu lab", "").trim(); return !n(fm) || !n(pm) || n(fm) === n(pm); };
// the product a filament of a print file names (Bambu filament id and color), as "Print again" finds it
function qFileProduct(fe) {
  if (!fe.fid || !/^#?[0-9a-f]{6}/i.test(fe.color || "")) return null;
  const lab = rgb2lab(hex2rgb(fe.color));
  const best = (products || []).filter((p) => p.material_id === fe.fid && p.hex).map((p) => ({ p, d: dE00(lab, rgb2lab(hex2rgb(p.hex))) })).sort((a, b) => a.d - b.d)[0];
  return best && best.d <= 12 ? best.p : null;
}
// enough filament for the queue? Every entry draws on the spools of its colors (the chosen replacement, the product of
// the file, else a spool of the same material with a close color), entry after entry: a later one may find them used up
function queueFilament(entries) {
  const taken = new Map(), out = {};
  for (const e of entries) {
    if (e.gone) continue;
    const copies = Math.max(1, e.copies - e.done);
    out[e.id] = (e.filaments || []).map((fe) => {
      const pid = e.prefer?.[fe.id], prod = pid ? (products || []).find((p) => p.id === +pid) : qFileProduct(fe);
      let sps = (prod ? spoolsOf(prod.id) : []).filter((s) => s.status !== "empty");
      if (!sps.length && !pid && /^#?[0-9a-f]{6}/i.test(fe.color || "")) {
        const lab = rgb2lab(hex2rgb(fe.color));
        sps = allSpools().filter((s) => s.status !== "empty" && s.hex && matOf(s.line) === matOf(fe.type) && dE00(lab, rgb2lab(hex2rgb(s.hex))) <= 12);
      }
      const need = (fe.grams || 0) * copies;
      let left = 0, unknown = false;
      for (const s of sps) { const g = gramsLeft(s); if (g == null) unknown = true; else left += g; }
      const key = sps.map((s) => s.id).sort().join(","), before = taken.get(key) || 0;
      if (key) taken.set(key, before + need);
      const state = !sps.length ? "none" : unknown || left >= before + need ? "ok" : "low";
      return { fe, prod, state, need, name: prod ? `${prod.line} ${cname(prod)}` : fe.type };
    });
  }
  return out;
}
const DOTS_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></svg>';
const canPlan = (e) => SET().lan_control === true && !advPwMissing() && !!(e.start_at || !e.gone && e.fits?.length), planLabel = (e) => e.start_at ? L("Change the time") : L("Start at a set time");
// a small menu at a button, over everything: items [label, what it does, "danger"]. The button may be drawn anew while it is open
const menuShut = (b) => rowMenu.shut?.b === b && performance.now() - rowMenu.shut.at < 600;      // the tap that closed its menu
function rowMenu(btn, items) {
  const menu = document.createElement("div"); menu.className = "pickmenu rowmenu"; menu.setAttribute("role", "menu");
  menu.innerHTML = items.map(([t, , c], i) => `<button type="button" role="menuitem" data-mi="${i}"${c ? ` class="${c}"` : ""}>${esc(t)}</button>`).join("");
  const close = (back) => { menu.remove(); const at = winAgain(btn) || btn; at.setAttribute("aria-expanded", "false"); document.removeEventListener("pointerdown", away, true); removeEventListener("resize", gone); document.removeEventListener("scroll", gone, true); if (back) at.focus({ preventScroll: true }); };
  const away = (e) => { if (!menu.contains(e.target)) { close(); const b = e.target.closest?.("button"); if (b && (b === btn || !btn.isConnected && b === winAgain(btn))) rowMenu.shut = { at: performance.now(), b }; } }, gone = () => close();
  document.body.append(menu); btn.setAttribute("aria-expanded", "true");
  const r = btn.getBoundingClientRect(), h = menu.offsetHeight, w = menu.offsetWidth, dn = r.bottom + 6 + h < innerHeight - 8 || r.top < h + 14;
  Object.assign(menu.style, { left: Math.max(8, Math.min(innerWidth - w - 8, r.right - w)) + "px", top: (dn ? r.bottom + 6 : r.top - h - 6) + "px", transformOrigin: `${dn ? "top" : "bottom"} right` });
  document.addEventListener("pointerdown", away, true); addEventListener("resize", gone); document.addEventListener("scroll", gone, true);
  menu.firstElementChild?.focus({ preventScroll: true });
  menu.onclick = (e) => { const b = e.target.closest("[data-mi]"); if (b) { close(true); items[+b.dataset.mi][1](); } };
  menu.onkeydown = (e) => {
    const its = [...menu.children], i = its.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); its[(i + (e.key === "ArrowDown" ? 1 : its.length - 1)) % its.length]?.focus(); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(true); } else if (e.key === "Tab") close();
  };
}
function drawQueue() {
  const box = $("#pqueue"); if (!box || queueDrag != null) return;      // while dragging the list stays as it is, it is drawn at the end
  // starting needs the advanced control: without it a quiet note, and the queue can be hidden (it comes back with it)
  const adv = SET().lan_control === true;
  box.hidden = !adv && SET().queue_hide === true;
  if (box.hidden) return;
  const q = queueData || { entries: [], printers: [] }, es = q.entries, fil = queueFilament(es);
  const pname = (id) => q.printers.find((p) => p.id === id)?.name || "";
  const left = (e) => Math.max(0, e.copies - e.done);
  const mins = es.reduce((s, e) => s + (e.gone ? 0 : (e.minutes || 0) * left(e)), 0);
  const prs = es.length && q.printers.length ? `<div class="qprinters">${q.printers.map((p) => {
    const st = !p.online ? L("not connected") : p.sending != null ? L("sending the print file") : p.starting ? L("starting the print")
      : p.module ? L("Module on the toolhead") : p.busy ? L("printing · free at {0}", qClock(p.idle_in)) : L("free");
    return `<span class="qpr ${!p.online ? "off" : p.busy || p.module || p.sending != null || p.starting ? "busy" : "free"}"><i aria-hidden="true"></i><b>${esc(p.name)}</b> <span class="sub">${esc(st)}</span></span>`;
  }).join("")}</div>` : "";
  const row = (e, i) => {
    const fs = fil[e.id] || [], miss = fs.filter((x) => x.state === "none"), low = fs.filter((x) => x.state === "low");
    const sending = q.printers.find((p) => p.sending != null && String(p.sending) === String(e.id));
    const st = (kind, t) => `<span class="qst ${kind}">${kind === "plan" ? icon("clock") : "<i></i>"}<span>${t}</span></span>`;
    const when = sending ? st("busy", esc(L("Sending the print file to {0} …", sending.name)))
      : e.gone ? st("warn", esc(L("The print file is no longer in the archive")))
      : e.stuck && e.problem ? st("warn", esc(L("Did not start by itself")))
      : e.why ? st("warn", esc(qWhy(e)))
      : e.waits ? st("plan", `<b>${esc(L("Waits since {0}", planWhen(e.start_at)))}</b><br>${esc(pname(e.printer))}`)
      : e.start_at ? st("plan", `<b>${esc(L("Starts by itself {0}", planWhen(e.start_at)))}</b><br>${esc(pname(e.printer))}${e.minutes ? ` · ${esc(L("done about {0}", planEnd(e.start_at, e.minutes)))}` : ""}${dryLine(e.dry)}`)
      : e.ready ? st("good", `${esc(pname(e.ready))} · ${esc(L("free. Clear the build plate, then start."))}`)
      : st("", `${esc(pname(e.printer_now))} · ${esc(L("starts about {0}", qClock(e.start_in)))}${e.end_in > e.start_in ? ` · ${esc(L("done about {0}", qClock(e.end_in)))}` : ""}`);
    const dots = fs.map((x) => `<span class="qdot ${x.state}" title="${esc(`${x.name} · ${gkg(x.need)}${x.state === "none" ? " · " + L("not in storage") : x.state === "low" ? " · " + L("may not be enough") : ""}`)}">${sw(x.prod?.hex || x.fe.color)}</span>`).join("");
    const names = (xs) => xs.map((x) => x.name).join(", ");
    const warn = [miss.length ? L("Not in storage: {0}", names(miss)) : "", low.length && e.problem?.code !== "short" ? L("May not be enough: {0}", names(low)) : ""].filter(Boolean);
    const plan = !e.start_at || e.gone || sending ? "" : e.module ? esc(L(e.waits ? "Take the module off the toolhead first" : "The module is on the toolhead. The print waits until you take it off."))
      : e.waits && !e.clear && !e.occupied ? esc(L("Is the build plate empty? The print starts as soon as you confirm.")) : e.late ? esc(L("The printer is still printing then"))
      : !e.clear ? esc(e.occupied ? L("Confirm after the running print that the build plate is empty.") : L("Is the build plate empty? Without your confirmation it does not start.")) : "";
    const act = (a, t) => `<button type="button" class="small" data-qa="${a}">${esc(t)}</button>`;
    const note = (t, btns = "") => t ? `<span class="notecard qnote">${PLAN_ICO.spool}<span>${t}</span>${btns ? `<span class="qnbtns">${btns}</span>` : ""}</span>` : "";
    // the filament for it: before its time, or why it did not start by itself then
    const pb = !e.gone && !sending && (e.start_at && !e.why || e.stuck) && e.problem, pr = q.printers.find((p) => p.id === e.printer);
    const own = pb && !e.start_at && ["short", "prefer"].includes(pb.code);
    const probBtn = !pb ? "" : pb.code === "prefer" ? act("orig", L("Use the original color")) + act("color", L("Choose another one")) : own && pr?.online && !pr.busy ? act("start", L("Start anyway")) : "";
    const shop = miss.filter((x) => x.prod && !(insights?.shopping?.noted || []).some((y) => y.id === x.prod.id));
    return `<li class="qrow${e.ready ? " ready" : ""}${e.gone || e.why && !(e.stuck && e.problem) ? " qwait" : ""}${e.start_at ? " qplanned" : ""}" data-q="${e.id}" data-k="${e.id}" draggable="true">
      <span class="qgrip" aria-hidden="true">${icoSvg("grip")}</span>
      <span class="qthumb">${e.gone ? "" : `<img src="api/archive/${esc(e.sha)}/thumb?plate=${e.plate}" alt="" loading="lazy">`}</span>
      <span class="grow qmain"><span class="qname"><b>${esc(fileStem(e.name) || L("Print job"))}</b>${left(e) > 1 ? ` <span class="qcount">${left(e)}×</span>` : ""}</span>
        <span class="sub qmeta">${[e.plates > 1 ? L("Plate {0}", e.plate) : "", nozLabel(e.nozzles), e.grams ? gkg(e.grams) : "", e.minutes ? fmtMin(e.minutes) : "", e.done ? L("{0} printed", e.done) : ""].filter(Boolean).map((x) => esc(x).replace(/ /g, "\u00a0")).join(" · ")}</span>
        <span class="qwhen">${when}</span>
        ${dots ? `<span class="qdots">${dots}</span>` : ""}
      </span>
      <span class="qside">
        ${(e.ready || e.held) && !sending && !own ? `<button type="button" class="${e.ready ? "primary " : ""}small" data-qa="start">${L("Start")}</button>` : ""}
        <span class="qbtns">${canPlan(e) && !sending ? `<button type="button" class="small icon${e.start_at ? " on" : ""}" data-qa="plan" data-qm="${esc(e.id)}" title="${esc(planLabel(e))}" aria-label="${esc(planLabel(e))}">${icon("clock")}</button>` : ""}<button type="button" class="small icon" data-qa="more" data-qm="${esc(e.id)}" aria-haspopup="menu" title="${esc(L("More"))}" aria-label="${esc(L("More"))}">${DOTS_SVG}</button></span>
      </span>
      ${note(plan, plan && (!e.late || e.waits) && !e.occupied && !e.module ? act("clear", L("It is empty")) : "")}${note(pb ? esc(planProblem(pb, !!e.start_at)) : "", probBtn)}${note(warn.map(esc).join(" · "), shop.length ? act("shop", L("Put on the shopping list")) : "")}</li>`;
  };
  const addBtn = (c) => `<label class="btn ${c} filebtn" for="qfile" title="${esc(L("Add print file"))}"><svg class="phoneplus" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span>${esc(L("Add print file"))}</span></label>`;
  // the rows glide to their new places; their pictures are kept (loading them again flickered), and so is the focus of an arrow
  const was = box.offsetHeight ? flipKeep(box, ".qrow[data-q]") : new Map(), pics = new Map([...box.querySelectorAll(".qthumb img")].filter((i) => i.complete && i.naturalWidth).map((i) => [i.closest("[data-q]").dataset.q + i.getAttribute("src"), i]));
  const foc = document.activeElement?.closest?.("#pqueue [data-qa]"), at = foc && [foc.closest("[data-q]").dataset.q, foc.dataset.qa];
  setHtml(box, `<div class="qhead"><h3>${L("Print queue")}</h3>${es.length ? `<span class="sub">${esc([Lp(es.reduce((s, e) => s + left(e), 0), "{0} print", "{0} prints"), mins ? fmtMin(mins) : ""].filter(Boolean).join(" · "))}</span>` : ""}
      ${vpData?.on ? `<button type="button" class="small icon qrefresh" data-qrefresh title="${esc(L("Refresh"))}" aria-label="${esc(L("Refresh"))}">${RELOAD_SVG}</button>` : ""}
      ${es.length ? addBtn("small") : ""}</div>
    ${adv ? advPwMissing() ? `<p class="sub qadv">${esc(L("Prints start from the queue only with an app password."))} <a href="#" data-pwset>${esc(L("Set password"))}</a></p>` : ""
      : `<p class="sub qadv">${esc(L("Prints start from the queue only with the advanced control."))} <a href="#" data-advguide>${esc(L("How to turn it on"))}</a> · <a href="#" data-qhide>${esc(L("Hide"))}</a></p>`}
    ${SET().archive === false ? `<p class="sub qadv">${esc(L("The queue keeps its print files in the print archive, which is off."))} <a href="#" data-arcopt>${esc(L("Turn it on"))}</a></p>` : ""}
    ${es.length ? `${prs}<ol class="qlist">${es.map(row).join("")}</ol>` : jobEmpty("list", L("The queue is empty"), L("Sliced print files (.gcode.3mf) wait here for a free printer. PixxelSpool lets you know, and you confirm the start."), addBtn("primary"))}`);
  box.querySelectorAll(".qthumb img").forEach((i) => { const p = pics.get(i.closest("[data-q]").dataset.q + i.getAttribute("src")); if (p && p !== i) i.replaceWith(p); else i.onerror = () => i.remove(); });
  if (at && !foc.isConnected) box.querySelector(`[data-q="${at[0]}"] [data-qa="${at[1]}"]`)?.focus({ preventScroll: true });
  flipPlay(box, ".qrow[data-q]", was, queueLead);
  drawUps();
}
// a scanned spool went into an AMS slot: the print in the queue that waits for it (api/queue/for), for the note about it (live.js).
// Nothing starts by itself: its button opens the window as in the queue, with this slot chosen, and the build plate is asked about there
const queueFor = (spool) => SET().lan_control === true && SET().archive !== false && !advPwMissing()
  ? api(`api/queue/for/${spool.id}`).then((d) => d.entry, () => null) : Promise.resolve(null);
const queueForStart = (en) => printAgain(en.sha, { printerId: en.printer, plate: en.plate, prefer: en.prefer, queue: en.id });
let queueLeadT = 0;
function queueMoved(id) { queueLead = id; clearTimeout(queueLeadT); queueLeadT = setTimeout(() => (queueLead = null), 700); }      // the list is drawn twice: with the answer and with the news to all devices
// one handler for the whole card (it is drawn anew often)
{
  const box = $("#pqueue");
  // the field stands beside the card: the card may be drawn anew while the file chooser is open
  $("#qfile").onchange = (e) => { const fs = [...e.target.files]; e.target.value = ""; qUpload(fs); };
  box.onclick = async (e) => {
    if (e.target.closest("[data-qhide]")) {
      e.preventDefault();
      if (!await ask(L("The print queue shows up again by itself when you turn on the advanced control."), { title: L("Hide the print queue?"), ok: L("Hide") })) return;
      await saveSettings({ queue_hide: true }); return drawQueue();
    }
    const rb = e.target.closest("[data-qrefresh]");
    if (rb) {      // the queue may keep this button when it draws anew: take the spinning off it (and off a new one)
      if (rb.classList.contains("spin")) return;
      rb.classList.add("spin"); await Promise.all([loadQueue(), new Promise((r) => setTimeout(r, 500))]);
      rb.classList.remove("spin"); $("#pqueue [data-qrefresh]")?.classList.remove("spin"); return;
    }
    const b = e.target.closest("[data-qa]"), li = e.target.closest("[data-q]");
    if (!b || !li) return;
    const id = +li.dataset.q, en = queueData.entries.find((x) => x.id === id); if (!en) return;
    const ids = queueData.entries.map((x) => x.id), i = ids.indexOf(id);
    if (b.dataset.qa === "start") return printAgain(en.sha, { printerId: en.ready || en.held || en.printer, plate: en.plate, prefer: en.prefer, queue: id });
    if (b.dataset.qa === "plan") return planAsk(en);
    if (b.dataset.qa === "color") return planColors(en);
    if (b.dataset.qa === "orig") return qSave(api(`api/queue/${id}`, { method: "PATCH", body: { prefer: Object.fromEntries(Object.entries(en.prefer).filter(([k]) => !en.problem.ids.includes(+k))) } }), L("Saved"));
    if (b.dataset.qa === "clear") return qSave(api(`api/queue/${id}`, { method: "PATCH", body: { clear: true } }), L("Confirmed"));
    if (b.dataset.qa === "shop") {
      b.disabled = true;
      const miss = (queueFilament(queueData.entries)[id] || []).filter((x) => x.state === "none" && x.prod);
      try { for (const x of miss) insights = await api("api/shoplist", { method: "POST", body: { product_id: x.prod.id, on: true } }); drawInsights(); toast(L("On the shopping list")); drawQueue(); }
      catch (err) { b.disabled = false; toast(tr(err.message)); }
      return;
    }
    if (b.dataset.qa === "more") {
      if (menuShut(b)) return;
      const move = (d) => { const o = queueData.entries.map((x) => x.id), k = o.indexOf(id), j = k + d; if (k < 0 || j < 0 || j >= o.length) return; [o[k], o[j]] = [o[j], o[k]]; queueMoved(id); qSave(api("api/queue/order", { method: "PUT", body: { ids: o } })); };
      const drop = () => qSave(api(`api/queue/${id}`, { method: "DELETE" }), L("Removed from the queue"));
      // the print file card: picture, cost, printer and copies right there
      const edit = async () => { let m; try { m = await api(`api/archive/${en.sha}/plan`); } catch (err) { return toast(tr(err.message)); } queueAdd({ ...m, sha: en.sha }, { entry: en, plate: en.plate, printer: en.printer || "", copies: en.copies, prefer: en.prefer }); };
      rowMenu(b, [!en.gone && [L("Printer and copies"), edit], canPlan(en) && [planLabel(en), () => planAsk(en)], i > 0 && [L("Move up"), () => move(-1)], i < ids.length - 1 && [L("Move down"), () => move(1)],
        [L("Remove from the queue"), async () => { if (en.gone || await askConfirm(L("Remove “{0}” from the queue? The print file stays in the archive.", fileStem(en.name) || L("Print job")), { title: L("Remove from the queue"), ok: L("Remove"), danger: true })) drop(); }, "danger"]].filter(Boolean));
    }
  };
  // move by dragging (computer); on a phone with the arrows. The others make room while it is dragged
  const qIds = () => [...box.querySelectorAll(".qrow[data-q]")].map((x) => +x.dataset.q);
  box.addEventListener("dragstart", (e) => {
    const li = e.target.closest?.("[data-q]"); if (!li) return;
    queueDrag = +li.dataset.q; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("application/x-pixxelspool", li.dataset.q);      // no text: Safari on a phone would search the web for it when it is let go outside the list
    setTimeout(() => { if (queueDrag != null) li.classList.add("qdragging"); });      // after the picture at the pointer was taken
  });
  box.addEventListener("dragend", () => {      // after a drop it is over already; let go elsewhere or Escape: back to where it was
    if (queueDrag == null) return;
    queueDrag = null; box.querySelector(".qdragging")?.classList.remove("qdragging"); box._html = null; drawQueue();
  });
  // print files dragged onto the card (e.g. from the slicer's export)
  const files = (e) => queueDrag == null && [...(e.dataTransfer?.types || [])].includes("Files");
  box.addEventListener("dragenter", (e) => { if (files(e)) { e.preventDefault(); box.classList.add("qdropfile"); } });
  box.addEventListener("dragleave", (e) => { if (files(e) && !box.contains(e.relatedTarget)) box.classList.remove("qdropfile"); });
  box.addEventListener("dragover", (e) => { if (files(e)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; } });
  box.addEventListener("drop", (e) => {
    if (!files(e)) return;
    e.preventDefault(); box.classList.remove("qdropfile");
    qUpload([...e.dataTransfer.files]);
  });
  box.addEventListener("dragover", (e) => {
    const li = queueDrag != null && box.querySelector(`.qrow[data-q="${queueDrag}"]`); if (!li) return;
    e.preventDefault(); e.dataTransfer.dropEffect = "move";
    // by the places in the layout: a row that still glides does not count where it is seen
    const ul = li.parentElement, y = e.clientY - ul.getBoundingClientRect().top + ul.offsetTop, rest = [...ul.children].filter((x) => x !== li);
    const to = rest.filter((x) => y > x.offsetTop + x.offsetHeight / 2).length;
    if ([...ul.children].indexOf(li) === to) return;
    const was = flipKeep(ul, ".qrow"); ul.insertBefore(li, rest[to] || null); flipPlay(ul, ".qrow", was, "");
  });
  box.addEventListener("drop", (e) => {
    if (queueDrag == null) return;
    e.preventDefault();
    const ids = qIds(), old = queueData.entries; queueDrag = null; box.querySelector(".qdragging")?.classList.remove("qdragging");
    if (ids.length !== old.length || ids.every((x, i) => x === old[i].id)) { box._html = null; return drawQueue(); }
    queueData.entries = ids.map((x) => old.find((y) => y.id === x)).filter(Boolean);
    qSave(api("api/queue/order", { method: "PUT", body: { ids } }));
  });
}
async function qSave(req, ok = "") {      // → whether it was saved
  const mine = inTurn(loadQueue);
  try { const d = await req; if (mine()) { queueData = d; queueData.at = Date.now(); drawQueue(); } else loadQueue(); if (ok) toast(ok); return true; } catch (e) { toast(tr(e.message)); loadQueue(); return false; }
}
// how many copies: the number big in the middle (tap it to type), "+" on the right, "−" on the left from 2 on;
// max: at most this many (an entry of the queue: 99 in all, the printed ones included)
const qtyStep = (n, max = 99) => `<div class="qstep"><span class="qslabel">${esc(L("Copies"))}</span><span class="qsctl"><button type="button" class="qsbtn" data-qstep="-1" aria-label="${esc(L("One less"))}"${n > 1 ? "" : " hidden"}>−</button>
  <input type="text" data-qn="copies" data-max="${max}" inputmode="numeric" pattern="[0-9]*" maxlength="2" value="${n}" aria-label="${esc(L("Copies"))}">
  <button type="button" class="qsbtn" data-qstep="1" aria-label="${esc(L("One more"))}"${n < max ? "" : " disabled"}>+</button></span></div>`;
const qtyMax = (box) => +box.querySelector('[data-qn="copies"]')?.dataset.max || 99;
const qtyOf = (box) => Math.max(1, Math.min(qtyMax(box), Math.round(+box.querySelector('[data-qn="copies"]')?.value || 1)));
function qtySync(box) {
  const i = box.querySelector('[data-qn="copies"]'), n = qtyOf(box);
  box.querySelector('[data-qstep="-1"]').hidden = n < 2;
  box.querySelector('[data-qstep="1"]').disabled = n >= qtyMax(box);
  return i;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-qstep]"); if (!b) return;
  const box = b.closest(".qstep"), i = box.querySelector("input");
  i.value = String(Math.max(1, Math.min(qtyMax(box), qtyOf(box) + +b.dataset.qstep))); qtySync(box);
});
document.addEventListener("input", (e) => {
  const i = e.target.closest?.('.qstep [data-qn="copies"]'); if (!i) return;
  i.value = i.value.replace(/\D/g, "").slice(0, 2); if (i.value) qtySync(i.closest(".qstep"));
});
document.addEventListener("focusin", (e) => { if (e.target.closest?.('.qstep [data-qn="copies"]')) e.target.select(); });
document.addEventListener("focusout", (e) => {
  const i = e.target.closest?.('.qstep [data-qn="copies"]'); if (!i) return;
  const box = i.closest(".qstep"); i.value = String(qtyOf(box)); qtySync(box);
});
