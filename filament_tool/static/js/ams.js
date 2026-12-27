// Running print, AMS, its slots, assigning spools
function setHa(h) {
  const el = $("#ha"); if (!h) return;
  el.hidden = notSetUp(h);      // no Home Assistant set up: nothing to show in the header
  el.textContent = L(I18N.en.ha[h.status] || "HA");
  el.className = `pill ${{ connected: "ok", error: "bad" }[h.status] || ""}`; el.title = tr(h.detail || "");
  $("#haclim")?.classList.toggle("off", h.status !== "connected");   // the wizard shows the sensors only once HA is connected
  if (overview) drawStats();
}
let lastJobAlert = [];
// warnings that are already there when the app opens (or comes back to the front) show their note, but without a sound
let quietUntil = Date.now() + 10000;
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") quietUntil = Date.now() + 10000; });
const alertBeep = () => { if (Date.now() > quietUntil) beep("note"); };
// remaining filament vs. what a print needs: icon + word
const enoughMarks = () => ({ ok: ["✓", L("enough")], tight: [inIcon("alert"), L("tight")], short: ["✕", L("not enough")], unknown: ["?", L("remaining unknown")] });

// Filament check per printer job. In the storage view it is only shown when no printer card shows it
// (the card has a compact version); the print view always shows it.
function drawJob() {
  const jobs = (overview?.jobs || []).filter((j) => j.rows?.length), el = $("#jobnote"), jp = $("#jobprint");
  if (!jobs.length && !hasPrinter()) {      // no printer set up: the filament check has nothing to show
    jp.hidden = el.hidden = true; jp.innerHTML = ""; lastJobAlert = []; return;
  }
  jp.hidden = false; jp.classList.remove("idle");
  // nothing to check: a small status tile instead of a card
  const idle = (t, sub) => { jp.classList.add("idle"); jp.innerHTML = `${icon("printer")}<span class="grow"><b>${t}</b><span class="sub">${sub}</span></span>`; };
  // the print state is in the printer cards (/api/printer); overview.printers only knows the connection
  // printers that print without amounts (print file not readable), also next to another printer's check (#193)
  const withAmounts = new Set(jobs.filter((j) => j.active).map((j) => j.printer));
  const all = (printerData?.printers || []).filter((p) => PACTIVE.includes(p.state) && !withAmounts.has(p.id));
  const running = all.filter((p) => !p.two_d && !p.calibration), twoD = all.filter((p) => p.two_d || p.calibration);    // laser and cutting jobs and calibrations use no filament that counts
  if (twoD.length && !running.length && !withAmounts.size) {
    jp.innerHTML = `${twoD.map((p) => `<h3>${esc(p.calibration ? `${p.printer_name ? p.printer_name + ": " : ""}${L("Calibrating")}${p.remaining_min ? " · " + fmtLeft(p) : ""}` : L("Job running: {0}", p.name || L("Job")))}</h3>`).join("")}`;
    jp.classList.remove("warn"); el.hidden = true; lastJobAlert = []; return;
  }
  if (running.length && !withAmounts.size) {     // prints run, but the amounts from their print files are missing (file not readable on the printer)
    jp.innerHTML = running.length === 1
      ? `<h3>${esc(L("Print running: {0}", running[0].name || L("Print job")))}</h3><p class="sub">${L("PixxelSpool could not read the filament amounts of this print from the printer, so it can't check whether the filament in the AMS is enough.")}</p>`
      : `<h3>${esc(L("{0} prints running", running.length))}</h3><ul class="jobrun">${running.map((p) => `<li><b>${esc(p.printer_name || "")}</b> ${esc(p.name || L("Print job"))}</li>`).join("")}</ul>
        <p class="sub">${L("PixxelSpool could not read the filament amounts of these prints from the printers, so it can't check whether the filament in the AMS is enough.")}</p>`;
    jp.classList.remove("warn"); el.hidden = true; lastJobAlert = []; return;
  }
  if (!jobs.length) {
    idle(L("No print job"), L("As soon as a print is running, you'll see here whether the filament in the AMS is enough."));
    jp.classList.remove("warn"); el.hidden = true; lastJobAlert = []; return;
  }
  const ST = enoughMarks();
  const isBad = (r) => r.state === "tight" || r.state === "short";
  // only show while printing, or afterwards if something was short
  const shown = jobs.filter((j) => j.active || j.rows.some(isBad));
  if (!shown.length) { el.hidden = true; jp.classList.remove("warn"); idle(L("No print right now"), L("There was enough filament for the last print.")); lastJobAlert = []; return; }
  const block = (j) => {
    const rest = j.remaining_min && j.active ? " · " + L("{0} left", fmtMin(j.remaining_min)) : "";
    const layer = j.active && j.layers ? " · " + L("Layer {0}/{1}", Math.round(j.layer || 0), Math.round(j.layers)) : "";
    const who = j.printer_name ? `${esc(j.printer_name)}: ` : "";
    const nm = j.name ? `<span class="jobname" role="button" tabindex="0" data-file="${esc(j.file || "")}" data-project="${esc(j.project || "")}" title="${esc(L("Tap to rename"))}">${esc(j.name)}</span>` : L("Print running");
    const head = who + (j.active ? `${nm}${j.progress != null ? ` · ${Math.round(j.progress)} %` : ""}${rest}${layer}` : L("Last print"));
    return `<div class="jobblock"><b>${head}</b><div class="sub">${L("Filament-Check")}</div><ul class="shop">${j.rows.map((r) => {
      const sp = r.spool;
      const what = sp ? title(sp) : esc(r.label === "Empty" ? L("Empty") : r.label || "?");
      const spare = r.spare ? `<br><span class="sub">${L("Spare:")} <b>${esc(r.spare.slot_id ?? "–")}</b>${r.spare.in_cabinet ? "" : " (" + L("reserve") + ")"}</span>`
        : isBad(r) && sp ? `<br><span class="sub">${L("No spare spool in storage")}</span>` : "";
      return `<li class="job-${r.state}" ${r.spare ? `data-spool="${r.spare.id}"` : ""}><span class="jobst">${ST[r.state][0]}</span>
        <span class="grow"><b>${esc(traySlot(r.slot, j.printer))}</b> · ${what}<br><span class="sub">${L("needs {0} g", Math.round(r.need_g))}${r.low ? " · " + L("spool almost empty") : r.have_g != null ? " · " + L(r.weighed ? "{0} g left (weighed)" : "approx. {0} g left", r.have_g) : ""} · ${ST[r.state][1]}${r.backup?.length ? " · " + L("then {0}", backupNames(r)) : ""}</span>${spare}</span></li>`;
    }).join("")}</ul></div>`;
  };
  const warn = shown.some((j) => j.rows.some(isBad));
  // with a direct printer connection the check is shown compactly in the printer card
  el.hidden = !!printersShown().length;
  el.classList.toggle("warn", warn);
  const unknown = (p) => `<div class="jobblock"><b>${esc(p.printer_name ? `${p.printer_name}: ` : "")}${esc(p.name || L("Print running"))}${p.progress != null ? ` · ${Math.round(p.progress)} %` : ""}</b>
    <div class="sub">${L("Amounts unknown: the print file could not be read from the printer.")}</div></div>`;
  el.innerHTML = jp.innerHTML = shown.map(block).join("") + running.map(unknown).join("");
  jp.classList.toggle("warn", warn);
  [el, jp].forEach((c) => c.querySelectorAll("li[data-spool]").forEach((li) => (li.onclick = () => openSpool(li.dataset.spool))));
  const sig = shown.filter((j) => j.active).flatMap((j) => j.rows.filter(isBad).map((r) => j.printer + r.slot + r.state));
  if (sig.some((k) => !lastJobAlert.includes(k))) { alertBeep(); toast(L("Filament is running low, see Storage")); }
  lastJobAlert = sig;
}
// "in AMS: AMS 1 · Slot 2", but just "External spool" for the external holder
const amsBadge = (sp) => /^AMS /.test(sp.ams_slot || "") ? T("inAms", amsWhere(sp)) : amsWhere(sp);
// DRU-5: an AMS slot with the printer's name in front when there are several printers (printer_name is empty with one)
// printers with two nozzles have two external holders: 254 ("External spool") feeds the left nozzle, 255 the right one
const traySlot = (name, pid) => /^External spool( 2)?$/.test(name || "") && (overview?.ams || []).filter((t) => t.printer === pid && isExt(t)).length > 1
  ? (name.length > 14 ? L("External spool right") : L("External spool left")) : tr(name);
const trayWhere = (t) => (t?.printer_name ? `${t.printer_name} · ` : "") + traySlot(t?.name, t?.printer);
function amsWhere(sp) {
  if (!sp?.ams_slot) return "";
  const ps = overview?.printers || [], p = ps.length > 1 && ps.find((x) => x.id === sp.printer_id);
  return p ? `${p.name} · ${traySlot(sp.ams_slot, sp.printer_id)}` : traySlot(sp.ams_slot, sp.printer_id);
}
// external holder without a tag: the printer only reports the selected profile, not a real spool
const isExt = (t) => !/^AMS /.test(t.name);
// a spool assigned by hand is there; an AMS slot the AMS reports as occupied (no material set) is not empty
const isEmptyTray = (t) => !t.tray_uuid && !t.spool && (isExt(t) || (t.occupied !== true && (t.state === "Empty" || t.type === "Empty" || !t.type)));
// external spools belong to the printer: shown in its card when that printer has one
const extInCard = (t) => isExt(t) && printersShown().some((p) => p.id === t.printer && p.connected);
// one AMS or external-holder row (AMS card and printer card)
function amsItem(t, short = false) {
  const empty = isEmptyTray(t);
  const col = t.color && !/^#?0{6}00$/i.test(t.color) ? t.color.slice(0, 7) : null;
  // a known spool shows its stored amount (smoothed, and counted along where the AMS can't measure), others what the AMS says
  const sp = t.spool, pct = empty ? null : sp && sp.status !== "empty" && sp.remain_pct != null ? shownPct(sp)
    : !sp?.ams_bound && typeof t.remain === "number" && t.remain >= 0 ? t.remain : null;
  const setOnPrinter = isExt(t) && t.type && t.type !== "Empty" ? `<div class="sub">${esc(L("Set on the printer: {0}", t.type))}</div>` : "";
  const sc = t.scale && scaleOf(t.scale), live = sc?.online && sc.calibrated && sc.cell === "ok";      // a PixxelScale is this holder
  const left = live && sc.on && sp && sc.spool === sp.id && sc.why !== "too heavy" ? scaleRest(sc) : null;
  const what = empty ? (sc ? `${esc(L(live && sc.on ? sc.spool_new ? "New spool: add it to storage" : "Which spool is this?" : "no spool on it"))}<div class="sub">${esc(!live ? `${sc.name}: ${scaleState(sc).textContent}`
        : sc.on ? L("Turn it slowly on the scale until it beeps, or assign it here.") : L("Hang a spool on {0} and turn it until it beeps.", sc.name))}</div>`
      : isExt(t) ? `<span title="${esc(L("The printer can't tell whether a spool hangs here."))}">${esc(L("no spool assigned"))}</span>${setOnPrinter}` : T("amsEmpty"))
    : sp ? `<span ${KEYS}>${title(sp)}</span><div class="sub">${sc ? `<span class="nw">${esc(sc.name)}</span> · <span class="nw">${live && !sc.on ? esc(L("taken off")) : left != null ? `<b data-scalerest="${esc(sc.id)}">${scaleKg(sc, left)}</b>` : esc(scaleState(sc).textContent)}</span>` : sp.ams_bound ? esc(sp.ams_auto ? L("assigned by PixxelSpool") : L("assigned by hand")) : esc(sp.bambu_no ?? "")} · <span class="nw">${T("amsHome")} ${esc(sp.slot_id ?? "–")}</span></div>`
    : t.match ? `${esc(t.match.line)} ${esc(cname(t.match))}<div class="sub">${esc(t.match.has_seed ? L("Unscanned spool on {0}", t.match.seed_slot ?? "–") : L("New spool, not in storage yet"))}</div>`
    : `${esc(t.state || t.type || L("Unknown spool"))}<div class="sub">${t.tray_uuid ? T("amsUnknown") : T("amsNoTag")}</div>`;
  // #111: the printer keeps reporting the last used slot after a print: only mark it while a print runs
  const busy = PACTIVE.includes((printerData?.printers || []).find((p) => p.id === t.printer)?.state);
  return `<li class="${isExt(t) ? "extli " : ""}${empty ? "empty" : ""} ${t.active && busy ? "active" : ""}" ${sp ? `data-spool="${sp.id}"` : ""}>
    <span class="slotname">${esc(short ? tr(t.name).split(" · ").pop() : traySlot(t.name, t.printer))}${!empty && t.fit?.length ? ` <button class="fitwarn${t.fit.some((i) => i.level === "no") ? " no" : ""}" data-fitinfo="${esc(t.entity)}" data-printer="${esc(t.printer || "")}" title="${esc(L("Does not suit the nozzle or the printer"))}" aria-label="${esc(L("Does not suit the nozzle or the printer"))}">${icoSvg("alert")}</button>` : ""}${!short && t.own_power && / · Slot 1$/.test(t.name) ? ` <span class="pwr" title="${esc(L("This AMS has its own power supply"))}" aria-label="${esc(L("This AMS has its own power supply"))}">${inIcon("bolt")}</span>` : ""}</span>${empty ? "" : sp ? sw(sp) : sw(col)}
    <span class="what">${what}${pct != null ? `<div class="bar ${remainCls(pct)}"><i style="width:${pct}%"></i></div>` : ""}${!sp && t.assignable && (!live || sc.on && !sc.spool_new)
      ? `<button class="small assignbtn" data-assign="${esc(t.entity)}" data-printer="${esc(t.printer || "")}" title="${esc(L("Tell PixxelSpool which of your spools this is"))}">${L("Assign spool")}</button>` : ""}</span>
    ${pct != null ? `<span class="pct">${pct} %</span>` : ""}
    ${lanCtl(t.printer) && !busy && (!empty || t.loaded || isExt(t) && t.type && t.type !== "Empty") ? `<button class="slotctl" data-slotctl="${esc(t.entity)}" data-printer="${esc(t.printer || "")}" title="${esc(L("Printer"))}" aria-label="${esc(L("Printer"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg></button>` : ""}
    ${sp && pct === 0 ? `<i class="lbreak"></i><button class="danger small" data-emptyspool="${sp.id}">${L("Empty, remove?")}</button>` : ""}
    ${!sp && t.tray_uuid ? `<i class="lbreak"></i><button class="primary small" data-adopt="${esc(t.entity)}" data-printer="${esc(t.printer || "")}">${t.match?.has_seed ? L("Link") : L("Add to storage")}</button>` : ""}
    </li>`;
}
// humidity limit for an AMS by the loaded material: nylon/PC/TPU/PVA 20 %, PETG/ABS/ASA 30 %, PLA and others 50 %;
// an own limit from the options wins
function amsHumLimit(ams) {
  const need = (t) => { const m = `${t.type || ""} ${t.spool?.line || ""}`.toUpperCase();
    return /\b(PA|PAHT|PC|TPU|PVA|PPA)(?![A-Z])/.test(m) ? 20 : /\b(PETG|PCTG|PET|ABS|ASA|HIPS)(?![A-Z])/.test(m) ? 30 : 50; };
  return SET().ams_hum_max > 0 ? SET().ams_hum_max : Math.min(50, ...ams.filter((t) => !isEmptyTray(t)).map(need));
}
// "AMS 2 · Slot 1" -> "AMS 2"
const unitOf = (t) => String(t.name || "").split(" · ")[0];
// humidity colored by what the loaded material needs: nylon/PC/TPU/PVA 20 %, PETG/ABS/ASA 30 %, PLA and others 40 %
// (an AMS lite has no humidity sensor: nothing shown)
function amsHum(ts) {
  const hu = ts.find((t) => t.humidity != null); if (!hu) return "";
  const limit = amsHumLimit(ts), cls = hu.humidity <= limit ? "hum-ok" : hu.humidity <= limit + 10 ? "hum-warn" : "hum-bad";
  return `<span class="amshum ${cls}" title="${esc(L("{0} % humidity", Math.round(hu.humidity)) + " · " + L("Target for the loaded material: at most {0} %", limit))}">${icoSvg("drop")}${Math.round(hu.humidity)}&nbsp;%</span>${hu.ams_temp != null ? `<span class="amstemp sub">${fmtT(Math.round(hu.ams_temp))}</span>` : ""}`;
}
// #112: Filament Track Switch: which slot sits in each of its two inputs and which nozzle it feeds
// the AMS dries: rising heat waves, what and how long on hover or tap; else the button that starts it
function amsDry(pid, u, us) {
  const key = `${pid}|${u}`;
  const dr = us.find((t) => t.drying)?.drying, canDry = lanCtl(us[0].printer) && us.some((t) => t.can_dry);
  return !dr && canDry ? `<button type="button" class="amsdry off" data-amsdry="${esc(key)}" title="${esc(L("Dry"))}" aria-label="${esc(L("Dry"))}">${icoSvg("heat")}</button>`
    : dr ? `<span class="amsdry" tabindex="0" ${canDry ? `data-amsdry="${esc(key)}" role="button"` : 'role="img"'} aria-label="${esc(L("Drying"))}" data-tip="${esc([L("Drying"), dr.temp ? Math.round(tconv(dr.temp)) + "°" : "", dr.filament, L("{0} left", fmtMin(dr.min))].filter(Boolean).join(" · "))}">${icoSvg("heat")}</span>` : "";
}
// the settings of the AMS (bambu.ams_settings): one window for all units of a printer, opened from the head of an open unit
const amsSet = (pid) => lanCtl(pid) && (printerData?.printers || []).find((p) => p.id === pid)?.ctl?.ams?.length
  ? `<button type="button" class="amsset" data-amsset="${esc(pid)}" title="${esc(L("AMS settings"))}" aria-label="${esc(L("AMS settings"))}">${icoSvg("sliders")}</button>` : "";
const AMS_OPT = {
  insert: ["Read when put in", "Reads the chip of a Bambu Lab spool as soon as it is in"], power_on: ["Read when switched on", "Reads all slots each time the printer starts"],
  remain: ["Estimate what is left", "For Bambu Lab spools. PixxelSpool uses it for your storage"],
  refill: ["Automatic spool change", "When a spool runs out, the same filament from another slot takes over"], air: ["Detect air printing", "Pauses when no filament comes out of the nozzle"],
};
function amsSettings(pid) {
  const p = (printerData?.printers || []).find((x) => x.id === pid), list = (p?.ctl?.ams || []).filter((o) => AMS_OPT[o.key]); if (!list.length) return;
  const many = new Set((overview?.ams || []).filter((t) => t.printer === pid && !isExt(t)).map(unitOf)).size > 1;
  ask(`<div class="ctlopts" data-printer="${esc(pid)}"><div class="optcard">${list.map((o) => `<label class="optrow"><span>${esc(L(AMS_OPT[o.key][0]))}<small class="ohint">${esc(L(AMS_OPT[o.key][1]))}</small></span><span class="tgl"><input type="checkbox" role="switch" data-amsopt="${o.key}"${o.on ? " checked" : ""}><span class="tglui" aria-hidden="true"></span></span></label>`).join("")}</div>
    ${many ? `<p class="sub">${esc(L("Applies to every AMS on this printer."))}</p>` : ""}</div>`, { block: true, noCancel: true, title: L("AMS settings"), ok: L("Done"), cls: "amssetdlg" });
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-amsset]"); if (b) amsSettings(b.dataset.amsset); });
document.addEventListener("change", async (e) => {
  const sw = e.target.closest("[data-amsopt]"); if (!sw) return;
  const pid = sw.closest("[data-printer]").dataset.printer, key = sw.dataset.amsopt; sw.disabled = true;
  try { await ctl(pid, "ams_option", { key, on: sw.checked }); const o = printerData.printers.find((x) => x.id === pid)?.ctl?.ams?.find((x) => x.key === key); if (o) o.on = sw.checked; }
  catch (err) { toast(tr(err.message)); sw.checked = !sw.checked; }
  sw.disabled = false;
});
// each AMS unit (AMS 1, AMS HT …) in its own frame: a head with its humidity, folded a row of color dots;
// folds on its own, remembered per printer and unit (unset: open in an open card and the AMS card, folded in a folded card)
let amsUnitOpen = {};
const trayDot = (t) => isEmptyTray(t) ? '<span class="swatch none"></span>' : t.spool ? sw(t.spool)
  : t.color && !/^#?0{6}00$/i.test(t.color) ? sw(t.color.slice(0, 7)) : '<span class="swatch unknown"></span>';
try { amsUnitOpen = JSON.parse(pref("amsUnits", "{}")) || {}; } catch (e) {}
function amsUnits(ts, dflt) {
  return [...new Set(ts.map(unitOf))].map((u) => {
    const us = ts.filter((t) => unitOf(t) === u), key = `${us[0].printer}|${u}`, open = amsUnitOpen[key] ?? dflt;
    return `<div class="amsunit ${open ? "open" : ""}" data-unit="${esc(key)}">
      <div class="amsuh" role="button" tabindex="0" aria-expanded="${open}"><b>${esc(tr(u))}</b>${amsHum(us)}${amsDry(us[0].printer, u, us)}${amsSet(us[0].printer)}<span class="amsgap"></span><span class="amsdots" aria-hidden="true">${us.map(trayDot).join("")}</span><span class="chev">›</span></div>
      <ul>${us.map((t) => amsItem(t, true)).join("")}</ul></div>`;
  }).join("");
}
// Options › Devices and connections › "Show the AMS": in the printer card (standard) or in its own card as before
const amsInPrinter = () => SET().ams_view !== "card" || strip.phone();      // phones have no room for a card of its own
// external holders can be hidden (option): most with an AMS never use them; one with a spool assigned shows anyway
// advanced control (option, printers in LAN-only mode with developer mode): not for a printer that refused it
const lanCtl = (pid) => SET().lan_control === true && !(printerData?.printers || []).find((p) => p.id === pid)?.locked;
const extShown = (t) => !isExt(t) || SET().show_ext !== false || !!t.spool || !!t.scale;
const amsInCard = (t) => !isExt(t) && amsInPrinter() && printersShown().some((p) => p.id === t.printer && p.connected);
function pams(p, cardOpen) {
  const ts = (overview?.ams || []).filter((t) => !isExt(t) && t.printer === p.id);
  if (!p.connected || !amsInPrinter() || !ts.length) return "";
  return `<div class="ams open pext pextnew pams">${amsUnits(ts, cardOpen)}</div>`;
}
// four printers and more: the folded card shows all spools in one line, a gap between the units
function pdots(p) {
  const ts = (overview?.ams || []).filter((t) => t.printer === p.id && (isExt(t) ? extShown(t) && t.spool : amsInPrinter()));
  return p.connected && ts.length ? `<div class="pdots" aria-hidden="true">${[...new Set(ts.map(unitOf))].map((u) => `<span class="amsdots">${ts.filter((t) => unitOf(t) === u).map(trayDot).join("")}</span>`).join("")}</div>` : "";
}
document.addEventListener("click", (e) => {
  const h = e.target.closest(".amsuh"); if (!h || e.target.closest(".amsdry, .amsset")) return;   // a tap on the drying icon shows its note, the other opens the settings
  const u = h.parentElement, open = !u.classList.contains("open");
  amsUnitOpen[u.dataset.unit] = open; setPref("amsUnits", JSON.stringify(amsUnitOpen));
  h.setAttribute("aria-expanded", open);
  foldTo(u, open);
});
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.classList?.contains("amsuh")) { e.preventDefault(); e.target.click(); }
});
let amsSig = "";
function drawAms() {
  // the AMS in the printer cards: redraw them when the AMS changed (the cards themselves refresh with the printer)
  const sig = JSON.stringify(overview.ams || []) + SET().ams_view + SET().show_ext + SET().lan_control + (printerData?.printers || []).map((p) => (p.locked ? 1 : 0)).join("");
  if (sig !== amsSig) { amsSig = sig; if (printerData) drawPrinter(); reprintAms?.(); }
  const list = (overview.ams || []).filter((t) => !extInCard(t) && !amsInCard(t) && extShown(t)), el = $("#ams");
  el.hidden = !list.length;
  if (!list.length) { el.innerHTML = ""; return; }
  const isEmpty = isEmptyTray, item = amsItem;
  const loaded = list.filter((t) => !isEmpty(t)).length;
  // several printers: a heading per printer
  const groups = [...new Set(list.map((t) => t.printer))];
  const byPrinter = (fn) => groups.length > 1
    ? groups.map((g) => { const ts = list.filter((t) => t.printer === g); const r = fn(ts); return r ? `<li class="amsprinter">${esc(ts[0].printer_name || "")}</li>${r}` : ""; }).join("")
    : fn(list);
  const ams = list.filter((t) => !isExt(t)), ext = list.filter(isExt);
  const extUsed = ext.some((t) => !isEmpty(t));
  el.classList.toggle("open", amsOpen);
  // several printers: each in its own tinted block with its picture and name, so they don't run into each other
  const units = groups.map((g) => { const ts = ams.filter((t) => t.printer === g); if (!ts.length) return "";
    const body = amsUnits(ts, true);
    if (groups.length < 2) return body;
    const p = (printerData?.printers || []).find((x) => x.id === g);
    return `<div class="amspgrp"><div class="amsprinter">${printerPic(p)}<b>${esc(ts[0].printer_name || "")}</b><span class="sub">${T("amsSummary", ts.filter((t) => !isEmpty(t)).length)}</span></div>${body}</div>`; }).join("");
  el.innerHTML = `<h3 class="fold" id="amsfold"><span ${KEYS}>${T("amsTitle")}</span> <span class="sub foldsum">${T("amsSummary", loaded)}</span><span class="chev" aria-hidden="true">›</span></h3><div class="foldbody">` + units +
    (ext.length ? `<ul class="amsext"><li class="extrow"><details class="extfold" ${extUsed ? "open" : ""}><summary>${T("extTitle", ext.length)}</summary><ul>${byPrinter((ts) => ts.filter(isExt).map((t) => item(t)).join(""))}</ul></details></li></ul>` : "") +
    `</div>`;
  $("#amsfold").onclick = () => {
    const open = !el.classList.contains("open");
    amsOpen = open; setPref("amsOpen", open ? "1" : "0");
    foldTo(el, open);
  };
}
// advanced control of a slot (as in Bambu Studio): load, unload, read the tag again, tell the printer which spool
// was assigned by hand; the slot refreshes by itself once the printer reports it
const ctl = (pid, action, body = {}) => api("api/printer/ctl", { method: "POST", body: { printer: pid, action, ...body } });
async function amsSlotMenu(b) {
  const t = (overview?.ams || []).find((x) => x.entity === b.dataset.slotctl && x.printer === b.dataset.printer); if (!t) return;
  const pr = (printerData?.printers || []).find((p) => p.id === t.printer), busy = PACTIVE.includes(pr?.state), ext = isExt(t), ams = !ext && !busy;
  // with a Filament Track Switch the printer asks which nozzle to feed
  const load = busy || t.loaded ? [] : pr?.switch ? [["Nozzle L", 1], ["Nozzle R", 0]].map(([n, x]) => ({ label: L("Load into {0}", tr(n)), value: `load:${x}` }))
    : [{ label: L("Load"), value: "load" }];
  // flow dynamics: with one nozzle, for a slot whose filament the printer knows
  const kv = pr?.ctl?.kvals && t.filament_id && t.k != null && { label: L("Flow dynamics"), sub: `K ${(+t.k).toFixed(3).replace(".", DEC())}`, value: "kvals" };
  const choices = [...load, !busy && t.loaded && { label: L("Unload"), value: "unload" },
    ams && { label: L("Read again"), value: "reread" }, t.spool?.ams_bound && { label: L("Send to the printer"), value: "slot_info" }, kv].filter(Boolean);
  const v = await ask(t.spool ? `${t.spool.line} ${cname(t.spool)}` : t.type || traySlot(t.name, t.printer), { title: traySlot(t.name, t.printer), cls: "stack mid", choices });
  if (!v) return;
  if (v === "kvals") return kvalDialog(t, busy);
  try {
    if (v === "reread") await api("api/printer/reread", { method: "POST", body: { printer: t.printer, entity: t.entity } });
    const [act, noz] = v.split(":");     // "load:1": into nozzle 1
    if (act !== "reread") await ctl(t.printer, act, { entity: t.entity, ...(noz != null ? { extruder: +noz } : {}) });
    // the external spool is fed by hand: the printer heats up, then it asks
    if (ext && /load$/.test(act)) toast(L(act === "load" ? "The printer heats up. Push the filament in when it asks for it." : "The printer heats up. Pull the filament out when it asks for it."), null, 7000);
    else toast(L({ reread: "The AMS reads the slot again.", load: "The printer loads the filament.", unload: "The printer unloads the filament.", slot_info: "Sent to the printer." }[act]));
  } catch (err) { toast(tr(err.message)); await loadPrinter(); }   // refused for good: the buttons go away
}
// a plate seen from above, painted from the picture of the print file that has each object in the colour of its number (red +
// green * 256 + blue * 65536). look(number): [name of the CSS colour, opacity 0-255], nothing: left out. No picture: its box goes.
// close: only the part of the plate with objects on it
function platePic(cv, url, look, close = false) {
  const im = new Image(); let ids = null;
  const rgb = (name) => { const c = document.createElement("canvas").getContext("2d"); c.fillStyle = getComputedStyle(cv).getPropertyValue("--" + name).trim() || "#888"; return c.fillStyle.match(/\w\w/g).map((h) => parseInt(h, 16)); };
  const paint = () => {
    if (!ids) return;
    const x = cv.getContext("2d"), img = x.createImageData(cv.width, cv.height), of = new Map();
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i]; if (!id) continue;
      if (!of.has(id)) { const l = look(id); of.set(id, l && [...rgb(l[0]).slice(0, 3), l[1]]); }
      if (of.get(id)) img.data.set(of.get(id), i * 4);
    }
    x.putImageData(img, 0, 0);
  };
  im.onload = () => {
    const c = document.createElement("canvas"), W = c.width = im.width, H = c.height = im.height;
    const x = c.getContext("2d"); x.drawImage(im, 0, 0); const { data } = x.getImageData(0, 0, W, H);
    const all = new Int32Array(W * H); let [x0, y0, x1, y1] = [W, H, -1, -1];
    for (let i = 0; i < all.length; i++) {
      const k = i * 4; if (!(all[i] = data[k + 3] > 200 ? data[k] + data[k + 1] * 256 + data[k + 2] * 65536 : 0)) continue;
      const px = i % W, py = (i - px) / W; x0 = Math.min(x0, px); x1 = Math.max(x1, px); y0 = Math.min(y0, py); y1 = Math.max(y1, py);
    }
    if (!close || x1 < 0) [x0, y0, x1, y1] = [0, 0, W - 1, H - 1];
    cv.width = x1 - x0 + 1; cv.height = y1 - y0 + 1; ids = new Int32Array(cv.width * cv.height);
    for (let y = 0; y < cv.height; y++) ids.set(all.subarray((y + y0) * W + x0, (y + y0) * W + x1 + 1), y * cv.width);
    paint();
  };
  im.onerror = () => cv.parentElement?.remove();
  im.src = url;
  return { paint, ids: () => ids };
}
// skipping objects of the running print (skipparts.py): tapped on the plate seen from above (each object in the
// colour of its id: red + green * 256 + blue * 65536) or in the list; what is skipped cannot be printed again
async function skipDialog(pid) {
  let d; try { d = await api(`api/printer/objects?printer=${encodeURIComponent(pid)}`); } catch (err) { return toast(tr(err.message)); }
  const sel = new Set(), nm = (o) => o.name || L("Object {0}", o.id), byId = new Map(d.objects.map((o) => [o.id, o]));
  const html = `<p>${esc(L("Choose what should not be printed any further. The rest goes on; what is skipped cannot be printed again."))}</p>
    ${d.pick ? `<div class="skippic"><canvas role="img" aria-label="${esc(L("Build plate from above"))}"></canvas></div>` : ""}
    <div class="optcard skiplist">${d.objects.map((o) => `<label class="optrow${o.skipped ? " off" : ""}"><span>${esc(nm(o))}${o.skipped ? `<small class="ohint">${esc(L("Skipped"))}</small>` : ""}</span><span class="tgl"><input type="checkbox" role="switch" data-skipobj="${o.id}"${o.skipped ? " checked disabled" : ""}><span class="tglui" aria-hidden="true"></span></span></label>`).join("")}</div>
    <p class="sub skipall" hidden>${esc(L("At least one object has to stay. To stop everything, cancel the print."))}</p>`;
  const okText = (n) => n ? Lp(n, "Skip {0} object", "Skip {0} objects") : L("Skip objects");
  const p = ask(html, { block: true, html: true, title: L("Skip objects"), ok: okText(0), danger: true, cls: "skipdlg",
    before: async () => {
      try { await api("api/printer/skip", { method: "POST", body: { printer: pid, print: d.print, ids: [...sel] } }); return true; }
      catch (err) { toast(tr(err.message)); return false; } } });
  const w = [...document.querySelectorAll(".skipdlg")].pop(), ok = w.querySelector("[data-dok]"), cv = w.querySelector(".skippic canvas");
  // the plate's picture: objects grey, chosen ones in the accent colour, skipped ones faint
  const pic = cv && platePic(cv, `api/printer/objects/pick?printer=${encodeURIComponent(pid)}`, (id) => { const o = byId.get(id); return o && [sel.has(id) ? "accent" : "ink", o.skipped ? 40 : sel.has(id) ? 255 : 120]; });
  const left = d.objects.filter((o) => !o.skipped).length, all = w.querySelector(".skipall");
  const sync = () => { ok.disabled = !sel.size || sel.size >= left; all.hidden = sel.size < left; ok.textContent = okText(sel.size); w.querySelectorAll("[data-skipobj]").forEach((c) => { if (!c.disabled) c.checked = sel.has(+c.dataset.skipobj); }); pic?.paint(); };
  const toggle = (id) => { const o = byId.get(id); if (!o || o.skipped) return; sel.has(id) ? sel.delete(id) : sel.add(id); sync(); };
  w.querySelectorAll("[data-skipobj]").forEach((c) => (c.onchange = () => toggle(+c.dataset.skipobj)));
  if (cv) {
    cv.onclick = (e) => {
      const ids = pic.ids(); if (!ids) return;
      const r = cv.getBoundingClientRect(), px = Math.floor((e.clientX - r.left) / r.width * cv.width), py = Math.floor((e.clientY - r.top) / r.height * cv.height);
      // the object at the tap, or the nearest one within a few pixels (small parts are hard to hit)
      for (let rad = 0; rad <= 12; rad += 3) for (let dy = -rad; dy <= rad; dy += 3 || 1) for (let dx = -rad; dx <= rad; dx += 3 || 1) {
        const X = px + dx, Y = py + dy; if (X < 0 || Y < 0 || X >= cv.width || Y >= cv.height) continue;
        const id = ids[Y * cv.width + X]; if (byId.has(id) && !byId.get(id).skipped) return toggle(id);
      }
    };
  }
  sync();
  if (await p) { toast(L("The printer skips the objects.")); loadPrinter(); }
}
// flow dynamics of a slot: the printer's profiles for its filament (as Bambu Studio's calibration tab lists them); the
// spool keeps the one chosen and gets it back when it comes into a slot again (kvalues.py)
async function kvalDialog(t, busy) {
  let d; try { d = await api(`api/printer/kvalues?printer=${encodeURIComponent(t.printer)}&entity=${encodeURIComponent(t.entity)}`); }
  catch (err) { return toast(tr(err.message)); }
  const k3 = (k) => `K ${(+k).toFixed(3).replace(".", DEC())}`, noz = String(d.nozzle).replace(".", DEC());
  const choices = [{ label: L("Default of the filament"), sub: d.cali_idx === -1 && d.k != null ? k3(d.k) : "", value: "-1", on: d.cali_idx === -1 },
    ...d.profiles.map((r) => ({ label: r.name || k3(r.k), sub: k3(r.k), value: String(r.cali_idx), on: r.cali_idx === d.cali_idx }))];
  const mem = d.remembered && t.spool ? ` ${L("This spool printed with “{0}” before: it gets it back each time it goes into the AMS.", d.remembered.name)}` : "";
  const text = (d.profiles.length ? L("Profiles on the printer for this filament, nozzle {0} mm.", noz) : L("No profiles on the printer for this filament yet. Calibrate it in Bambu Studio, or enter a K value yourself."))
    + (busy ? ` ${L("It can be changed when the printer is not printing.")}` : "") + mem;
  const v = await ask(text, { title: `${L("Flow dynamics")} · ${traySlot(t.name, t.printer)}`, cls: "stack mid", choices: busy ? undefined : choices, ok: busy ? L("OK") : undefined, noCancel: busy,
    extra: busy ? [] : [{ label: L("New profile"), value: "new" }, ...(d.profiles.length ? [{ label: L("Edit"), value: "edit" }] : [])] });
  if (busy || !v || v === true) return;
  if (v === "new" || v === "edit") {
    const i = v === "new" ? "" : await ask(L("Which profile do you want to change?"), { title: L("Edit profiles"), cls: "stack mid", choices: d.profiles.map((r) => ({ label: r.name || k3(r.k), sub: k3(r.k), value: String(r.cali_idx) })) });
    if (typeof i === "string") await kvalEdit(t, d, d.profiles.find((r) => String(r.cali_idx) === i));
    return kvalDialog(t, busy);
  }
  if (+v === d.cali_idx) return;
  try { await ctl(t.printer, "ksel", { entity: t.entity, cali_idx: +v }); toast(t.spool ? L("The spool keeps this profile.") : L("The printer uses this profile now.")); }
  catch (err) { toast(tr(err.message)); }
}
// one profile: a name and its K value, new (no r) or changed, or deleted
async function kvalEdit(t, d, r) {
  const send = async (action, body) => { try { await ctl(t.printer, action, { entity: t.entity, ...body }); return true; } catch (err) { toast(tr(err.message)); return false; } };
  let w; const dec = (v) => String(v).replace(".", DEC()), k0 = r ? dec((+r.k).toFixed(3)) : "", dia = dec(d.nozzle), often = dec(.02);
  const done = ask(`<div class="ctldlg drydlg kvaldlg"><div class="optcard formcard"><label class="optrow"><span>${esc(L("Name"))}</span><input type="text" data-kname maxlength="40" autocomplete="off" value="${esc(r?.name || "")}"></label>
    <label class="optrow"><span>${esc(L("K value"))}</span><input type="text" inputmode="decimal" data-kval autocomplete="off" value="${k0}" placeholder="${often}"></label></div>
    <p class="sub">${esc(L("For {0} and the {1} mm nozzle. K often lies around {2}.", t.spool?.line || t.type, dia, often))}</p></div>`,
    { block: true, title: L(r ? "Edit profile" : "New profile"), ok: L("Save"), cls: r ? "stack" : "", extra: r ? [{ label: L("Delete"), value: "del", danger: true }] : [],
      before: () => {
        const name = w.querySelector("[data-kname]").value.trim(), k = parseFloat(w.querySelector("[data-kval]").value.replace(",", "."));
        if (!name) { toast(L("Give the profile a name")); return false; }
        if (!(k >= .001 && k < 2)) { toast(L("K has to be between 0.001 and 1.999")); return false; }
        return send("kset", { ...(r ? { cali_idx: r.cali_idx } : {}), name, k });
      } });
  w = [...document.querySelectorAll(".kvaldlg")].pop(); w.querySelector("[data-kname]").focus();
  const v = await done;
  if (v === "del") {
    if (await ask(L("“{0}” is deleted from the printer and cannot be brought back.", r.name), { title: L("Delete profile?"), ok: L("Delete"), danger: true }) && await send("kdel", { cali_idx: r.cali_idx })) toast(L("Profile deleted."));
  } else if (v) toast(L("Profile saved on the printer."));
}
// drying in an AMS 2 Pro or AMS HT: start with the values for the loaded material (Bambu Lab's), or stop. Gentle: less hot, but
// longer, and for the most delicate material in it, as before a planned print (bambu.dry_plan)
async function dryDialog(key) {
  const [pid, u] = key.split("|");
  const us = (overview?.ams || []).filter((t) => t.printer === pid && unitOf(t) === u && !isExt(t));
  const gid = +String(us[0]?.entity || "").split(":")[1], ams = gid >= 128 ? gid : Math.floor(gid / 4), ht = gid >= 128;
  const dr = us.find((t) => t.drying)?.drying;
  if (dr) {
    if (await ask([dr.temp ? fmtT(Math.round(dr.temp)) : "", dr.filament, L("{0} left", fmtMin(dr.min))].filter(Boolean).join(" · "), { title: L("Drying"), ok: L("Stop drying"), danger: true, cancel: L("Close") })) {
      try { await ctl(pid, "dry_stop", { ams }); toast(L("The AMS stops drying.")); } catch (err) { toast(tr(err.message)); }
    }
    return;
  }
  const ctl0 = (printerData?.printers || []).find((p) => p.id === pid)?.ctl || {}, pre = ctl0.dry || {}, mats = Object.keys(pre), k = ht ? 1 : 0;
  const words = (t) => `${t.spool?.line || ""} ${t.type || ""}`.toUpperCase().split(/[\s-]+/), known = (t) => words(t).find((w) => mats.includes(w));
  const mat = us.map(known).filter(Boolean).sort((a, b) => pre[b][k] - pre[a][k])[0] || "PLA";     // the most heat-hungry loaded material wins
  // everything in it: a material without values of its own counts as PLA
  const inside = us.filter((t) => t.spool || t.occupied || t.type && t.type !== "Empty").map((t) => known(t) || (words(t).some((w) => /^PA/.test(w)) ? "PA" : "PLA"));
  let gentle = false, own = "";      // own: the material chosen by hand
  const soft = (m) => ctl0.gentle?.[m] || pre[m] || [45, 45, 8, 8];
  const low = inside.length ? inside.reduce((a, b) => (soft(b)[k] < soft(a)[k] || soft(b)[k] === soft(a)[k] && pre[b][k] < pre[a][k] ? b : a)) : mat;
  const val = (m) => { const v = pre[m] || [45, 45, 8, 8]; return gentle ? { temp: Math.min(soft(m)[k], soft(low)[k]), hours: Math.max(...[m, ...inside].map((x) => soft(x)[k + 2])) } : { temp: v[k], hours: v[k + 2] }; };
  const why = () => { const m = own || (gentle ? low : mat); return !gentle ? L("As Bambu Lab recommends for {0}.", m)
    : [m, ...inside].some((x) => soft(x)[k] > soft(low)[k]) ? L("Less hot, but longer: so that {0} doesn't get soft.", low)
    : soft(m)[k] < (pre[m]?.[k] ?? 45) ? L("Less hot, but longer.") : L("{0} already dries at the lowest temperature.", m); };
  const done = ask(`<div class="ctldlg drydlg"><div class="seg on-always ctlseg" data-drymode role="group" aria-label="${esc(L("How to dry"))}"><button type="button" class="on" data-gentle="" aria-pressed="true">${esc(L("Normal"))}</button><button type="button" data-gentle="1" aria-pressed="false">${esc(L("Gentle"))}</button></div>
    <div class="optcard formcard"><label class="optrow"><span>${esc(L("Material"))}</span><select data-drymat>${mats.map((m) => `<option${m === mat ? " selected" : ""}>${esc(m)}</option>`).join("")}</select></label>
    <div class="optrow"><span>${esc(L("Temperature"))}</span>${ceStep(`data-drytemp aria-label="${esc(L("Temperature"))}"`, inT(val(mat).temp), inT(45), inT(ht ? 85 : 65), "", TSYM())}</div>
    <div class="optrow"><span>${esc(L("Duration"))}</span>${ceStep(`data-dryhours aria-label="${esc(L("Duration"))}"`, val(mat).hours, 1, 24, "", "h")}</div></div>
    <p class="sub dryhint" role="status">${esc(why())}</p></div>`,
    { block: true, title: L("Dry {0}", tr(u)), ok: L("Start drying"), before: () => start() });
  const w = [...document.querySelectorAll(".drydlg")].pop(); ceSteppers(w);
  const fill = () => {
    const m = w.querySelector("[data-drymat]").value = own || (gentle ? low : mat), v = val(m);
    w.querySelector("[data-drytemp]").value = inT(v.temp); w.querySelector("[data-dryhours]").value = v.hours; w.querySelector(".dryhint").textContent = why();
    w.querySelectorAll("[data-gentle]").forEach((b) => { const on = !!b.dataset.gentle === gentle; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
  };
  w.querySelector("[data-drymat]").onchange = (e) => { own = e.target.value; fill(); };
  w.querySelector("[data-drymode]").onclick = (e) => { const b = e.target.closest("[data-gentle]"); if (b && !!b.dataset.gentle !== gentle) { gentle = !gentle; fill(); } };
  // what cannot be started keeps the window open, with what was entered
  const start = async () => {
    const h = w.querySelector("[data-dryhours]"), hrs = +h.value;
    if (!(hrs >= 1 && hrs <= 24)) { toast(L("Please enter 1 to 24 hours")); h.focus(); return false; }     // DRU-6: the field allows more
    try {
      await ctl(pid, "dry", { ams, filament: w.querySelector("[data-drymat]").value, temp: outT(w.querySelector("[data-drytemp]").value), hours: hrs });
      toast(L("The AMS starts drying.")); return true;
    } catch (err) { toast(tr(err.message)); return false; }
  };
  await done;
}
// the printer's control (temperatures, fans, air duct; when it doesn't print also the X/Y axes and the extruder)
const SPEED_ICO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 18a9 9 0 1 1 15 0"/><path d="M12 14l4-5"/></svg>';
const SKIP_ICO = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/><path d="M14 4l6 6M20 4l-6 6"/></svg>';
const calSent = {};      // printer -> until when a calibration just started counts as running, although it does not report it yet
// the window's content; it is made again with every change while the window is open (openCtl)
function ctlView(p, camOn) {
  const c = p.ctl, active = PACTIVE.includes(p.state) || calSent[p.id] > Date.now(), calNow = active && (p.calibration || !PACTIVE.includes(p.state));
  // tiles like the printer card: the temperature big, the target below with − and + (or typed in)
  const heat = c.heat.filter((h) => h.cur != null).map((h) => `<div class="dtile ctltile${h.tar > 0 ? " heating" : ""}"><span class="dlab">${esc(tr(h.label))}</span><b>${Math.round(tconv(h.cur))}°</b>
    <span class="ctlstep"><button type="button" data-tstep="-5" aria-label="−5">−</button><input type="number" inputmode="numeric" min="0" max="${inT(h.max)}" step="5" value="${h.tar > 0 ? inT(h.tar) : ""}" placeholder="${esc(L("Off").length > 5 ? "0°" : L("Off"))}" data-ctltemp="${h.part}" data-nozzle="${h.nozzle ?? 0}" aria-label="${esc(tr(h.label))}"><button type="button" data-tstep="5" aria-label="+5">+</button></span></div>`).join("");
  const air = c.air_modes.length ? `<div class="seg on-always ctlseg" role="group">${c.air_modes.map((m) => `<button type="button" data-ctlair="${m.id}" class="${m.id === c.air_mode ? "on" : ""}">${esc(tr(m.name))}</button>`).join("")}</div>` : "";
  const fanName = (f) => esc({ 1: L("Part cooling fan"), 2: L("Auxiliary fan"), 3: L("Chamber fan") }[f.id] || f.name);
  const fans = c.fans.map((f) => `<label class="dtile ctltile"><span class="dlab">${fanName(f)}</span><b><output>${f.pct}</output> %</b>
    <input type="range" min="0" max="100" step="10" value="${f.pct}" style="--v:${f.pct}%" aria-label="${fanName(f)}" data-ctlfan="${f.id}"></label>`).join("");
  // X and Y on a round pad as in Bambu Studio: inner ring 1 mm, outer ring 10 mm, Home in the middle
  const jb = (ax, s, rot, pos) => `<button type="button" class="j${pos}" data-pmove="${s}" data-axis="${ax}" data-printer="${esc(p.id)}" ${p.home_z ? "" : "disabled"} title="${ax} ${s > 0 ? "+" : "−"}${Math.abs(s)} mm" aria-label="${ax} ${s > 0 ? "+" : "−"}${Math.abs(s)} mm"><svg viewBox="0 0 24 24" aria-hidden="true" style="transform:rotate(${rot}deg)"><path d="${MOVE_ICO[Math.abs(s) === 10 ? "up2" : "up"]}"/></svg></button>`;
  const zb = (s, ico) => `<button type="button" data-pmove="${s}" data-axis="Z" data-printer="${esc(p.id)}" ${p.home_z ? "" : "disabled"} title="${esc(L(s < 0 ? "Up {0} mm" : "Down {0} mm", Math.abs(s)))}" aria-label="${esc(L(s < 0 ? "Up {0} mm" : "Down {0} mm", Math.abs(s)))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${MOVE_ICO[ico]}"/></svg><small>${Math.abs(s)}</small></button>`;
  const bed = p.slinger === null ? "" : `<div class="zcol"><span class="dlab">${esc(L(p.slinger ? "Z axis" : "Bed"))}</span>${zb(-10, "up2")}${zb(-1, "up")}${zb(1, "dn")}${zb(10, "dn2")}</div>`;
  const axes = active ? "" : `<div class="ctlmove"><div class="jog">${jb("Y", 10, 0, "t2")}${jb("Y", 1, 0, "t1")}${jb("Y", -1, 180, "b1")}${jb("Y", -10, 180, "b2")}${jb("X", -10, -90, "l2")}${jb("X", -1, -90, "l1")}${jb("X", 1, 90, "r1")}${jb("X", 10, 90, "r2")}
    <button type="button" class="jhome${p.home_z ? "" : " need"}" data-phome="${esc(p.id)}" title="${esc(L(p.home_z ? "Home all axes" : "Please press Home first."))}" aria-label="${esc(L("Home all axes"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 11l8-7 8 7M6 9.5V20h12V9.5"/></svg><span>${esc(L("Home"))}</span></button></div>${bed}</div>`;
  const ext = active ? "" : c.heat.filter((h) => h.part === "nozzle").map((h) => {
    const cold = (h.cur ?? 0) < 170, b = (v, ico, t) => `<button type="button" data-ctlext="${v}" data-nozzle="${h.nozzle}" ${cold ? "disabled" : ""} title="${esc(t)}" aria-label="${esc(t)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${MOVE_ICO[ico]}"/></svg>10 mm</button>`;
    return `<div class="dtile ctltile"><span class="dlab">${esc(tr(h.label))}</span>${cold ? `<small class="sub">${esc(L("at least {0}", fmtT(170)))}</small>` : ""}<span class="ctlpair">${b(-10, "up", L("Retract 10 mm"))}${b(10, "dn", L("Extrude 10 mm"))}</span></div>`;
  }).join("");
  // the print options the printer reports, as in Bambu Studio and Bambu Handy: AI detections with their sensitivity, the
  // build plate, the rest; calibration only while it does not print
  const opt = (o) => `<div class="optrow"><span>${esc(L(PRINT_OPT[o.key][0]))}<small class="ohint">${esc(L(PRINT_OPT[o.key][1]))}</small></span>${o.levels
    ? `<select data-ctloptlv="${o.key}" aria-label="${esc(o.group === "general" ? L(PRINT_OPT[o.key][0]) : L("Pause sensitivity"))}"${o.on ? "" : " disabled"}>${o.levels.map((v) => `<option value="${v}"${v === o.level ? " selected" : ""}>${esc(L(OPT_LEVEL[v]))}</option>`).join("")}</select>` : ""}<label class="tgl"><input type="checkbox" role="switch" data-ctlopt="${o.key}"${o.on ? " checked" : ""} aria-label="${esc(L(PRINT_OPT[o.key][0]))}"><span class="tglui" aria-hidden="true"></span></label></div>`;
  const opts = [["ai"], ["plate", "general"]].map((g) => (c.options || []).filter((o) => g.includes(o.group) && PRINT_OPT[o.key])).filter((l) => l.length)
    .map((l) => `<div class="optcard">${l.map(opt).join("")}</div>`).join("");
  // the calibration is one run: its steps are chosen with check marks (the switches above apply at once), the button right
  // below them in the same card starts it
  const run = calNow ? `<div class="optcard calrun" role="status"><b>${esc(L("Calibrating"))}</b>${p.calibration && p.remaining_min ? `<span>${esc(fmtLeft(p))}</span>` : ""}</div>` : "";
  const cal = active || !(c.calib || []).length ? "" : `<div class="optcard calcard"><p class="calask">${esc(L("What should the printer calibrate?"))}</p>${c.calib.map((s) => `<label class="calrow"><input type="checkbox" data-calstep="${s}"${s === "bed_hot" ? "" : " checked"}><span>${esc(L(CALIB[s][0]))}<small class="ohint">${esc(L(CALIB[s][1]))}</small></span></label>`).join("")}
    <button type="button" class="primary ctlcalgo" data-ctlcal="${esc(p.id)}">${esc(L("Start calibration"))}</button></div>`;
  const sec = (t, h, cls = "") => h ? `<section class="ctlsec"><h4 class="ctlh">${esc(t)}</h4>${cls ? `<div class="${cls}">${h}</div>` : h}</section>` : "";
  // the live picture on top, the moves right below it: what the printer does is in sight. While it calibrates, that stands there
  // on a computer two columns: picture and moves on the left, temperatures, fans and extruder on the right
  const two = !!(camOn || axes || run), name = `${L("Control")} · ${p.printer_name || p.model || ""}`;
  // on a computer the calibration and the options stand side by side below both columns, their headings on one line; while
  // it prints there are no moves, then the options take their place. In one column (as wide as in control.css) both come last
  const one = !two || matchMedia("(max-width: 899px)").matches, optsec = sec(L("Print options"), opts, "ctlopts"), calsec = sec(L("Calibration"), cal, "ctlopts");
  const below = active && !one ? "" : (one ? [optsec, calsec] : [calsec, optsec]).map((h) => h && `<div class="ctlcol ctlbelow">${h}</div>`).join("");
  return { two, html: `<div class="ctldlg${two ? " two" : ""}" data-printer="${esc(p.id)}"><div class="ctlhead"><h3>${esc(name)}</h3><button type="button" class="sheetx" data-dc aria-label="${esc(L("Close"))}">×</button></div><div class="ctlcol">${camOn ? `<div class="ctlcam"><img alt="">${p.light ? `<button type="button" class="ctllight${p.light === "on" ? " on" : ""}" title="${esc(L(p.light === "on" ? "Turn light off" : "Turn light on"))}" aria-pressed="${p.light === "on"}">${LIGHT_SVG}</button>` : ""}</div>` : ""}${sec(L("Axes"), axes)}${sec(L("Calibration"), run)}${active && !one ? optsec : ""}</div><div class="ctlcol">${sec(L("Temperatures"), heat, "ctltiles temps")}${sec(L("Fans"), air + (fans ? `<div class="ctltiles">${fans}</div>` : ""))}${sec(L("Extruder"), ext, "ctltiles temps")}</div>${below}</div>` };
}
// a control just used keeps what was set by hand: the printer's next report may still carry the old value
const ctlHold = (el, ms = 3000) => { const x = el?.closest(".ctltile, .optrow, .ctlseg"); if (x) x._hold = Date.now() + ms; };
// a value set by hand wins over the attribute: where the printer reports another one, it is put in (not while it is typed)
function ctlSync(box) {
  box.querySelectorAll("input, select").forEach((i) => {
    const now = i.type === "checkbox" ? String(i.hasAttribute("checked")) : i.tagName === "SELECT" ? i.querySelector("option[selected]")?.value ?? "" : i.getAttribute("value") ?? "";
    if (i._told != null && i._told !== now) { if (i === document.activeElement && i.type === "number") return; if (i.type === "checkbox") i.checked = now === "true"; else i.value = now; }
    i._told = now;
  });
  const go = box.querySelector("[data-ctlcal]"); if (go) go.disabled = !!go._busy || !box.querySelector("[data-calstep]:checked");
}
function openCtl(pid) {
  const now = () => (printerData?.printers || []).find((x) => x.id === pid), p = now(); if (!p?.ctl) return;
  const camOn = (SET().camera || "off") !== "off" && p.connected, first = ctlView(p, camOn);
  const done = ask(first.html, { block: true, noCancel: true, cls: `ctlwide${first.two ? " two" : ""}` });
  const box = [...document.querySelectorAll(".ctlwide .ctldlg")].pop(), win = box.closest(".ctlwide");
  const toClose = () => box.querySelector(".sheetx")?.focus({ preventScroll: true });
  toClose(); ctlSync(box);
  // temperatures, axes and calibration follow the printer; the live picture and what is being set right now stay as they are
  let last = first.html;
  const look = setInterval(() => {
    const q = now(); if (!q?.ctl) return;
    if (PACTIVE.includes(q.state)) delete calSent[pid];
    const v = ctlView(q, camOn); if (v.html === last) return;
    const t = document.createElement("template"), had = box.contains(document.activeElement); t.innerHTML = v.html;
    let held = false;
    patchHtml(box, t.content.firstElementChild.innerHTML, (el) => el.matches(".ctlcam") || el._hold > Date.now() && (held = true));
    box.classList.toggle("two", v.two); win.classList.toggle("two", v.two);
    ctlSync(box); last = held ? "" : v.html;
    if (had && !box.contains(document.activeElement)) toClose();
  }, 1000);
  done.then(() => clearInterval(look));
  const img = box.querySelector(".ctlcam img"); if (!img) return;
  cam.dlg = p.id; syncCam();   // the card's picture pauses: one stream is enough
  let ac = null, open = true;
  const play = () => {   // as the card's picture: Home Assistant's sidebar reads the stream itself; new every 9 minutes (the server ends it after 10)
    if (!open) return;
    ac?.abort(); const my = ac = new AbortController();      // the one of this picture: when it is replaced, the old one must not start it again
    const src = `api/camera/stream?printer=${encodeURIComponent(p.id)}&t=${Date.now()}`;
    if (CAMREAD) camRead(img, src, my.signal).catch(() => {}).then(() => { if (!my.signal.aborted) img.onerror(); }); else img.src = src;
  };
  img.onload = () => img.parentElement.classList.add("live");
  const lb = img.parentElement.querySelector(".ctllight");   // a dark chamber shows nothing: the light right on the picture
  if (lb) lb.onclick = async () => {
    const on = !lb.classList.contains("on"); lb.disabled = true;
    try { await api("api/printer/light", { method: "POST", body: { on, printer: p.id } }); lb.classList.toggle("on", on); lb.setAttribute("aria-pressed", on); lb.title = L(on ? "Turn light off" : "Turn light on"); p.light = on ? "on" : "off"; drawPrinter(); }
    catch (err) { toast(tr(err.message)); }
    lb.disabled = false;
  };
  img.onerror = () => setTimeout(play, 3000);
  const again = setInterval(play, 540000); play();
  done.then(() => { open = false; clearInterval(again); ac?.abort(); img.src = "data:,"; cam.dlg = false; syncCam(); });
}
// the print options by key (bambu.print_options): name and one line about it; the sensitivity levels
const PRINT_OPT = {
  ai: ["AI monitoring", "The camera watches for spaghetti"], spaghetti: ["Spaghetti detection", "Loose, tangled filament"],
  pileup: ["Purge chute pile-up", "Waste piling up in the purge chute"], clump: ["Nozzle clumping", "Filament or dirt clumping on the nozzle"],
  airprint: ["Air printing", "No filament comes out of the nozzle"], fod: ["Foreign objects", "Something on the build plate at the start"],
  displacement: ["Print loosening", "The part shifts or falls over"], first_layer: ["First layer inspection", "Checks the first layer with the lidar"],
  plate: ["Build plate detection", "Right type and position of the plate"], plate_align: ["Build plate alignment", "Pauses when the plate sits askew"],
  auto_recovery: ["Recovery from step loss", "The printer finds its position again"], sound: ["Notification sounds", "The printer beeps for messages"],
  recording: ["Print recording", "The camera records every print to the SD card"],
  tangle: ["Filament tangle detection", "Pauses when the filament is tangled"], blob: ["Nozzle blob detection", "Pauses when filament sticks to the nozzle"],
  blob_smart: ["Nozzle blob detection", "Pauses when filament sticks to the nozzle"], airflow: ["Air printing", "No filament comes out of the nozzle"],
  door: ["Door opened", "What the printer does when its door is opened during a print"], idle_heat: ["Idle heating protection", "Heaters go off after 5 minutes without a print"],
  purify: ["Clean the air after printing", "The air in the chamber goes through the filter at the end"], keep_files: ["Keep files on the printer", "Print files sent to it stay on its storage"],
};
const OPT_LEVEL = { never_halt: "Only notify", low: "Low sensitivity", medium: "Medium sensitivity", high: "High sensitivity", auto: "By filament", always: "Always",
  tell: "Only notify", pause: "Pause the print", slow: "Print slowly", inside: "Inside the chamber", out: "Out of the chamber" };
// the steps of a calibration (bambu.calib_steps): name and what the printer does
const CALIB = {
  lidar: ["Micro lidar calibration", "Aligns the lidar at the toolhead"], bed: ["Auto bed leveling", "Measures how even the build plate is"],
  vibration: ["Vibration compensation", "Measures the vibrations of the axes"], motor_noise: ["Motor noise cancellation", "Tunes the motors so that they run quieter"],
  nozzle: ["Nozzle offset calibration", "Measures the offset between the nozzles"], bed_hot: ["High-temperature bed leveling", "Measures the plate again while it is hot"],
  clump: ["Nozzle clumping detection calibration", "Sets up the detection of clumps"],
};
document.addEventListener("change", (e) => {      // nothing chosen, nothing to start
  const card = e.target.matches("[data-calstep]") && e.target.closest(".calcard");
  if (card) card.querySelector("[data-ctlcal]").disabled = !card.querySelector("[data-calstep]:checked");
});
// what the printer is known to have set. A change goes in there at once: the window opened again showed the old state until the next look
const ctlOf = (pid) => (printerData?.printers || []).find((x) => x.id === pid)?.ctl;
document.addEventListener("change", async (e) => {
  const sw = e.target.closest("[data-ctlopt], [data-ctloptlv]"); if (!sw) return;
  const row = sw.closest(".optrow"), on = row.querySelector("[data-ctlopt]"), lv = row.querySelector("[data-ctloptlv]");
  const pid = sw.closest("[data-printer]")?.dataset.printer;
  const opt = () => ctlOf(pid)?.options?.find((x) => x.key === on.dataset.ctlopt);
  on.disabled = true; if (lv) lv.disabled = true; ctlHold(row, 15000);
  try { await ctl(pid, "option", { key: on.dataset.ctlopt, on: on.checked, ...(lv ? { level: lv.value } : {}) }); const o = opt(); if (o) { o.on = on.checked; if (lv) o.level = lv.value; } }
  catch (err) { toast(tr(err.message)); if (sw === on) on.checked = !on.checked; else if (opt()) lv.value = opt().level; }
  on.disabled = false; if (lv) lv.disabled = !on.checked; ctlHold(row);
});
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-ctlcal]"); if (!b) return;
  const steps = [...b.closest(".ctlsec").querySelectorAll("[data-calstep]:checked")].map((x) => x.dataset.calstep);
  if (!steps.length) return;
  const msg = L("Take everything off the build plate first. The printer moves, heats up and makes noise; it takes a few minutes up to half an hour.")
    + (steps.includes("bed_hot") ? " " + L("For the high-temperature bed leveling, unload the filament first.") : "");
  if (!await ask(msg, { title: L("Start calibration?"), ok: L("Start calibration") })) return;
  b.disabled = b._busy = true;
  try { await ctl(b.dataset.ctlcal, "calibrate", { steps }); calSent[b.dataset.ctlcal] = Date.now() + 45000; toast(L("The printer calibrates.")); }
  catch (err) {      // 0502-C025, 0502-4023: it wants its hotends read again first
    const again = ["0502C025", "05024023"].includes(err.code) && (printerData?.printers || []).find((x) => x.id === b.dataset.ctlcal)?.ctl?.hotends;
    const v = await ask(tr(err.message), { title: L("The calibration did not start"), warn: true, noCancel: true, extra: again ? [{ label: L("Read again"), value: "read" }] : [] });
    if (v === "read") readHotends(b.dataset.ctlcal);
  }
  b.disabled = b._busy = false;
});
// the H2C reads all hotends of its rack again, as "Read All" in Bambu Studio
async function readHotends(pid) {
  if (!await ask(L("The toolhead and the hotend rack move. Keep your hands out of the printer."), { title: L("Read hotends again?"), ok: L("Read again") })) return;
  try { await ctl(pid, "hotends"); toast(L("The printer reads the hotends again.")); } catch (err) { toast(tr(err.message)); }
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-hotends]"); if (b && !b.disabled) readHotends(b.dataset.hotends); });
// while printing: pause or resume, cancel, the speed level
const pspeed = (p) => `<select class="pspeed" data-pspeed data-printer="${esc(p.id)}" aria-label="${esc(L("Speed"))}">${[[1, "Silent"], [2, "Standard"], [3, "Sport"], [4, "Turbo"]].map(([n, s]) => `<option value="${n}"${p.ctl.speed === n ? " selected" : ""}>${esc(tr(s))}</option>`).join("")}</select>`;
function pprint(p) {
  if (!lanCtl(p.id) || !p.ctl) return "";
  const go = p.state === "pause" ? "resume" : "pause", b = (a, t) => `<button type="button" data-pctl="${a}" data-printer="${esc(p.id)}" title="${esc(t)}" aria-label="${esc(t)}"><svg class="solid" viewBox="0 0 24 24" aria-hidden="true">${ICONS[a === "resume" ? "play" : a]}</svg></button>`;
  return `<span class="pctl pjobbtns"><span class="pctlbtns">${b(go, L(go === "pause" ? "Pause" : "Resume"))}${b("stop", p.calibration ? L("Cancel the calibration") : L("Cancel print"))}</span></span>`;
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-slotctl], [data-amsdry], [data-pctlmore], [data-pskip], [data-pctl], [data-ctlair], [data-ctlext]"); if (!b || b.disabled) return;
  e.stopPropagation(); e.preventDefault();
  if (b.dataset.pskip) { b.disabled = true; try { await skipDialog(b.dataset.pskip); } finally { b.disabled = false; } return; }
  if (b.dataset.slotctl) return amsSlotMenu(b);
  if (b.dataset.amsdry) return dryDialog(b.dataset.amsdry);
  if (b.dataset.pctlmore) return openCtl(b.dataset.pctlmore);
  const pid = b.dataset.printer || b.closest("[data-printer]")?.dataset.printer;
  try {
    const body = {};
    if (b.dataset.pctl === "stop") {
      const pr = (printerData?.printers || []).find((x) => x.id === pid), cal = pr?.calibration; body.task = pr?.task || "";
      if (cal ? !await ask(L("It has to start from the beginning then."), { title: L("Cancel the calibration?"), ok: L("Cancel the calibration"), danger: true, cancel: L("Keep calibrating") })
        : !await ask(L("The print stops and cannot be continued."), { title: L("Cancel print?"), ok: L("Cancel print"), danger: true, cancel: L("Keep printing") })) return;
    }
    b.disabled = true;
    if (b.dataset.pctl) await ctl(pid, b.dataset.pctl, body);
    else if (b.dataset.ctlair) { await ctl(pid, "airduct", { mode: +b.dataset.ctlair }); const c = ctlOf(pid); if (c) c.air_mode = +b.dataset.ctlair; b.parentElement.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); ctlHold(b); }
    else await ctl(pid, "extrude", { nozzle: +b.dataset.nozzle, value: +b.dataset.ctlext });
  } catch (err) { toast(tr(err.message)); }
  b.disabled = false;
}, true);
document.addEventListener("change", ctlChange);
async function ctlChange(e) {
  const el = e.target.closest("[data-ctltemp], [data-ctlfan], [data-pspeed]"); if (!el) return;
  const pid = el.dataset.printer || el.closest("[data-printer]")?.dataset.printer, { ctltemp: part, ctlfan: fan } = el.dataset;
  ctlHold(el, 15000);
  const heat = () => ctlOf(pid)?.heat.find((h) => h.part === part && (h.nozzle ?? 0) === +el.dataset.nozzle), blow = () => ctlOf(pid)?.fans.find((f) => f.id === +fan);
  try {
    if (part) { const value = Math.max(0, outT(el.value) ?? 0); await ctl(pid, "temp", { part, nozzle: +el.dataset.nozzle, value }); if (heat()) heat().tar = value; }      // 0 typed in °F: off, too
    else if (fan) { const value = +el.value; await ctl(pid, "fan", { fan: +fan, value }); if (blow()) blow().pct = value; }
    else { const level = +el.value; await ctl(pid, "speed", { level }); if (ctlOf(pid)) ctlOf(pid).speed = level; }      // no message when it worked: the new value is right there
  } catch (err) {      // not taken: what is set on the printer stands there again
    toast(tr(err.message));
    if (part && heat()) { el.value = heat().tar > 0 ? inT(heat().tar) : ""; el.closest(".ctltile").classList.toggle("heating", heat().tar > 0); }
    else if (fan && blow()) { el.value = blow().pct; el.style.setProperty("--v", el.value + "%"); el.closest(".ctltile").querySelector("output").textContent = el.value; }
    else if (!part && !fan && ctlOf(pid)) el.value = ctlOf(pid).speed;
  }
  ctlHold(el);
}
document.addEventListener("input", (e) => {
  const r = e.target.closest("[data-ctlfan]"); if (!r) return;
  ctlHold(r); r.style.setProperty("--v", r.value + "%"); r.closest(".ctltile").querySelector("output").textContent = r.value;
});
// − and + next to a target temperature: sent once the taps stop for a moment
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-tstep]"); if (!b) return;
  const i = b.parentElement.querySelector("input");
  const v = Math.max(0, Math.min(+i.max, (Math.round((+i.value || 0) / 5) * 5) + +b.dataset.tstep));
  i.value = v || "";   // 0 shows "Off"
  b.closest(".ctltile").classList.toggle("heating", v > 0); ctlHold(b);
  clearTimeout(i._t); i._t = setTimeout(() => ctlChange({ target: i }), 700);      // also when the window was closed meanwhile
});
// buttons in AMS rows, also inside the printer card (capture: before the row's own click opens the spool)
document.addEventListener("click", async (e) => {
  const em = e.target.closest("[data-emptyspool]"), ad = e.target.closest("[data-adopt]"), as = e.target.closest("[data-assign]");
  const fi = e.target.closest("[data-fitinfo]");
  if (fi) {
    e.stopPropagation();
    const t = (overview?.ams || []).find((x) => x.entity === fi.dataset.fitinfo && (!fi.dataset.printer || x.printer === fi.dataset.printer));
    if (t?.fit?.length) ask(`<p>${esc(L("{0} does not suit the nozzle or the printer:", [t.spool?.line || t.match?.line, t.spool ? cname(t.spool) : t.match ? cname(t.match) : ""].filter(Boolean).join(" ") || traySlot(t.name, t.printer)))}</p>
      <ul class="fitlist">${t.fit.map((i) => `<li><span class="${i.level === "no" ? "fitno" : "fitrec"}">${esc(L(FIT_TEXT[i.code]?.[i.level] || i.code))}</span></li>`).join("")}</ul>`,
      { block: true, warn: true, noCancel: true, title: traySlot(t.name, t.printer) });
  } else if (as) {
    e.stopPropagation(); as.disabled = true;
    const t = (overview?.ams || []).find((x) => x.entity === as.dataset.assign && (!as.dataset.printer || x.printer === as.dataset.printer));
    if (!(await assignTray(t || { entity: as.dataset.assign, printer: as.dataset.printer }))) as.disabled = false;
  } else if (em) {
    e.stopPropagation();
    const sp = (overview?.ams || []).find((t) => t.spool && String(t.spool.id) === em.dataset.emptyspool)?.spool;
    if (sp) spoolAction(sp, "empty", true);      // no question: the message offers "Undo"
  } else if (ad) {
    e.stopPropagation(); ad.disabled = true;
    const t = (overview?.ams || []).find((x) => x.entity === ad.dataset.adopt && (!ad.dataset.printer || x.printer === ad.dataset.printer));
    if (!(await adoptTray(t || { entity: ad.dataset.adopt, printer: ad.dataset.printer }))) ad.disabled = false;
  }
}, true);
// take over a Bambu spool the AMS has read: links an unscanned spool of that color or adds a new one;
// a color the catalog doesn't know is chosen from a list. Resolves true when done.
async function adoptTray(t, productId = null, fromOrder = undefined) {
  if (!productId && t.tray_uuid && t.match === null) return pickAmsColor(t);   // color not in the catalog: choose it
  const pid = productId || t.match?.product_id;
  if (fromOrder === undefined && pid && await openOrder(pid)) {
    fromOrder = await askFromOrder(t, pid); if (fromOrder === null) return false;
  }
  const from = fromOrder || null;       // the order it came with
  try {
    const sp = await api("api/ams/adopt", { method: "POST", body: { entity: t.entity, printer: t.printer || "", tray_uuid: t.tray_uuid, product_id: productId, from_order: from ? true : fromOrder, order: from?.order } });
    if (from && deliv && (from.order || "") === deliv.order) delivWhere(pid, sp.slot_id);
    amsAsked.add(t.tray_uuid);
    await orSay(refresh());      // it is stored: a lost answer now is no failure
    showSpool(sp, null, sp.linked
      ? L("Linked with your spool on slot <b>{0}</b>. From now on PixxelSpool recognizes it in the AMS.", esc(sp.slot_id ?? "–"))
      : L("Added to storage. Its slot: <b>{0}</b>. It stays free while the spool is in the AMS; when you take the spool out, put it there.", esc(sp.slot_id ?? "–")));
    beep("place"); return true;
  } catch (err) {
    toast(tr(err.message)); beep(false); return false;
  }
}
// the open orders a spool of this color is missing from, oldest first (a delivery being scanned before all others)
const ordersOf = (pid) => (insights?.shopping?.noted || []).filter((x) => x.id === pid && x.state === "ordered")
  .sort((a, b) => (deliv ? (b.order === deliv.order) - (a.order === deliv.order) : 0) || (a.order || "").localeCompare(b.order || ""));
async function openOrder(pid) {
  if (!insights) await loadInsights();
  return ordersOf(pid)[0] || null;
}
const orderDay = (o) => { const d = o.order_date || (/^m(\d{4})(\d\d)(\d\d)/.exec(o.order) || []).slice(1).join("-"); return d ? dateShort(d) : ""; };
// a spool of a color that is on its way: did it come with that order? Resolves the order (its entry on the shopping
// list), false (had it before) or null (not now). With several open orders there is a button for each.
async function askWhichOrder(pid, o = {}) {
  const list = ordersOf(pid);
  if (!list.length) return false;       // BES-1: no open order of this color (any more)
  const day = orderDay(list[0]), many = list.length > 1;
  // orders of the same day: told apart by their total like in the list, else by the time
  const twice = (f) => new Set(list.map(f)).size < list.length;
  const sum = (x) => orderDay(x) + (x.order_total != null ? ` · ${money(x.order_total)}` : ""), time = (x) => (/^m?\d{8}(\d\d)(\d\d)/.exec(x.order) || []).slice(1).join(":");
  const when = (x) => (!twice(orderDay) ? orderDay(x) : !twice(sum) ? sum(x) : [orderDay(x), time(x)].filter(Boolean).join(", ")) || "–";
  const name = (x) => L("Order of {0}", when(x));
  const r = await ask(`${o.intro || ""}<p>${many ? L("You ordered this color more than once. Which order did the spool come with?")
      : day ? L("You ordered this color on {0}. Did the spool come with that order?", esc(day)) : L("You have ordered this color. Did the spool come with that order?")}</p>
    <p class="sub">${esc(many ? L("PixxelSpool ticks it off there and takes over the price.") : L("If so, PixxelSpool ticks it off in the order and takes over the price."))}${o.no ? " " + o.no : ""}</p>`,
    { block: true, cls: "stack", title: o.title || L("From your order?"), ok: many ? name(list[0]) : L("Yes, from the order"), cancel: L("Not now"),
      extra: [...list.slice(1).map((x, i) => ({ label: name(x), value: i + 1 })), { label: L("No, I had it before"), value: "had" }] });
  return r === true ? list[0] : r === "had" ? false : r ? list[r] : null;
}
// unpacked early: the AMS found a spool of a color that is on its way
async function askFromOrder(t, pid) {
  const o = await openOrder(pid), m = t.match;
  return askWhichOrder(pid, { title: L("New spool detected"),
    intro: `<p>${L("The AMS has read a Bambu Lab spool in <b>{0}</b>: {1}.", esc(trayWhere(t)), `<b>${esc(o.line)} ${esc(cname(o))}</b>`)}</p>`,
    no: m?.has_seed ? esc(L("If not, it is linked with your unscanned spool on slot {0}.", m.seed_slot ?? "–")) : "" });
}
// a spool without a Bambu tag sits in the AMS. The user picks which stored spool it is; from then on
// it counts as in the AMS (until the slot is empty) and finished prints use it up. Resolves true when done.
// o, from the window that starts a print: sort(list) puts first what suits the print, done(spool) goes on there
async function assignTray(t, o = {}) {
  let r;
  try { r = await api(`api/ams/assign?entity=${encodeURIComponent(t.entity)}&printer=${encodeURIComponent(t.printer || "")}`); }
  catch (err) { toast(tr(err.message)); return false; }
  const list = o.sort && !r.printing ? o.sort(r.spools || []) : r.spools || [], col = (t.color || "").slice(0, 7);
  if (!list.length) { toast(L("No spool in storage to choose from. Add the spool first.")); return false; }
  const pct = (c) => c.remain_pct != null ? ` · ${Math.round(c.remain_pct)} %` : "";
  const grp = (label, xs) => ({ label, items: xs.map((c) => ({ id: c.id, c, t: `${c.line} ${cname(c)}`, s: `${c.slot_id ?? "–"}${pct(c)}`, r: c.status === "in_use" ? L("taken out") : "" })) });
  // refilled during a print: the AMS reads the chip only after the print; the reserve (oldest first) is the likely one
  const res = r.printing ? list.filter((c) => c.reserve) : [], rest = list.filter((c) => !res.includes(c));
  const same = rest.filter((c) => c.same && !c.chip), other = rest.filter((c) => !c.same && !c.chip), chip = rest.filter((c) => c.chip);
  const blank = isExt(t) && t.type === "Empty" && !r.printing;      // the external holder says what hangs there only if somebody entered it at the printer
  const html = `<p>${blank ? `<b>${esc(trayWhere(t))}</b>: ${esc(L("Which spool is this?"))}` : `<span class="amscol" style="background:${esc(col)}"></span>`}${blank ? "" : r.printing
      ? L("<b>{0}</b> was filled during the print. The AMS reads the chip only afterwards: which spool did you put in?", esc(trayWhere(t)))
      : L("In <b>{0}</b> is a spool without a Bambu tag ({1}). Which one is it?", esc(trayWhere(t)), esc(t.type || "?"))}</p>
    ${choiceList("assignpick", [grp(L("From the reserve (oldest first)"), res), grp(L("Same material"), same), grp(T("allOthers"), other), grp(L("With Bambu tag"), chip)], (res[0] || same[0] || other[0] || chip[0]).id)}
    <details class="winfold"><summary>${esc(L("Good to know"))}</summary>
    ${r.printing ? `<p class="sub">${esc(L("Once the AMS has read the chip, PixxelSpool corrects a wrong choice by itself."))}</p>` : ""}
    <p class="sub">${esc(L("PixxelSpool then counts it as in the AMS until the slot is empty, and subtracts what finished prints use. Its storage slot stays free for it."))}</p>
    ${t.scale ? `<p class="sub">${esc(L("{0} weighs it and notices when you take it off.", scaleOf(t.scale)?.name || "PixxelScale"))}</p>`
    : `${isExt(t) ? `<p class="sub">${esc(L("The printer can't tell when a spool is taken off the external holder. When you change it, put it back in PixxelSpool."))}</p>` : ""}
    <p class="sub">${esc(L("The AMS can't measure spools without a tag, so the remaining amount is an estimate from the print files. Weigh the spool now and then."))}</p>`}</details>`;
  const ok = await ask(html, { block: true, html: true, title: L("Assign spool"), ok: L("Assign") });
  const sel = document.getElementById("assignpick");
  if (!ok || !sel) return false;
  try {
    const sp = await api("api/ams/assign", { method: "POST", body: { entity: t.entity, printer: t.printer || "", spool_id: Number(sel.value) } });
    if (o.done) { beep("place"); o.done(sp); refresh().catch(() => {}); return true; }
    await refresh();
    // nobody notices when a spool leaves the external holder, only a PixxelScale there does
    showSpool(sp, null, isExt(t) && !t.scale ? esc(L("The printer can't tell when a spool is taken off the external holder. When you change it, put it back in PixxelSpool."))
      : L("Assigned to <b>{0}</b>. When the slot is empty again, PixxelSpool reminds you to put it back on <b>{1}</b>.", esc(traySlot(t.name, t.printer)), esc(sp.slot_id ?? "–")));
    beep("place"); return true;
  } catch (err) { toast(tr(err.message)); beep(false); return false; }
}
async function pickAmsColor(t) {
  let r;
  try { r = await api(`api/ams/candidates?entity=${encodeURIComponent(t.entity)}&printer=${encodeURIComponent(t.printer || "")}`); }
  catch (err) { toast(tr(err.message)); return false; }
  const col = (t.color || "").slice(0, 7), list = r.candidates || [];
  if (!list.length) { toast(L("No colors in the catalog yet")); return false; }
  const items = (xs) => xs.map((c) => ({ id: c.id, c, t: `${c.line} ${cname(c)}`, r: c.bambu_no || "" }));
  const same = list.filter((c) => c.same), other = list.filter((c) => !c.same);
  const html = `<p><span class="amscol" style="background:${esc(col)}"></span>${esc(L("PixxelSpool doesn't know this color ({0}, {1}) yet. Which one is it?", t.label || t.type || "?", col))}</p>
    ${choiceList("amspick", [{ label: L("Similar colors"), items: items(same) }, { label: T("allOthers"), items: items(other) }], (same[0] || other[0]).id)}`;
  const pickP = ask(html, { block: true, title: L("Choose color"), ok: L("Add to storage") });
  const ok = await pickP, sel = document.getElementById("amspick");
  if (!ok || !sel) return false;
  return adoptTray(t, Number(sel.value));
}
// dialog "new spool detected" once per Bambu tag the AMS reports and storage doesn't know yet
const amsAsked = new Set();
let amsAsking = false;
// a question waits while another window is open, during the tour after the wizard and until the hint that follows it
// (a new install sees its screen first, then the questions about the spools the AMS found)
const busyForAsk = () => !!document.querySelector(".dlgwrap, .wnwrap, .spage, #tour") || document.body.classList.contains("hintdue");
// asked again a little later, by one timer only: with a window open for hours every refresh added one of its own
const askSoon = (f, ms) => { f.t ||= setTimeout(() => { f.t = 0; f(); }, ms); };
async function askNewAmsSpools() {
  if (amsAsking || document.body.classList.contains("wizopen") || document.body.classList.contains("locked")) return;
  if (busyForAsk()) { askSoon(askNewAmsSpools, 3000); return; }   // another dialog first
  let wizOpen = false; try { wizOpen = wiz.open; } catch (e) {}
  if (wizOpen || overview?.settings?.setup_done === false) return;
  let skipped = [];
  try { skipped = JSON.parse(sessionStorage.getItem("amsSkipped") || "[]"); } catch (e) {}
  const t = (overview?.ams || []).find((x) => x.tray_uuid && !x.spool && !x.skipped && !amsAsked.has(x.tray_uuid) && !skipped.includes(x.tray_uuid));
  if (!t) return;
  amsAsking = true; amsAsked.add(t.tray_uuid);
  try {
    const m = t.match;
    const skip = () => {   // DRU-9: the server remembers "Not now" for this tag (all devices, also after a restart)
      skipped.push(t.tray_uuid); try { sessionStorage.setItem("amsSkipped", JSON.stringify(skipped)); } catch (e) {}
      api("api/ams/skip", { method: "POST", body: { tray_uuid: t.tray_uuid } }).catch(() => {});
    };
    if (m && await openOrder(m.product_id)) {
      const from = await askFromOrder(t, m.product_id);
      if (from === null) skip(); else await adoptTray(t, null, from);
      return;
    }
    const slot = esc(trayWhere(t)), col = (t.color || "").slice(0, 7);
    const what = m ? `<b>${esc(m.line)} ${esc(cname(m))}</b>` : `<b>${esc(t.label || t.type || "?")}</b> (${esc(col)})`;
    const text = `<p>${L("The AMS has read a Bambu Lab spool in <b>{0}</b>: {1}.", slot, what)}</p>
      <p class="sub">${m?.has_seed ? L("You already have an unscanned spool of this color on slot <b>{0}</b>. PixxelSpool links the two, nothing is added twice.", esc(m.seed_slot ?? "–"))
        : L("PixxelSpool adds it to storage and gives it a slot. When you take it out of the AMS, PixxelSpool tells you where it goes.")}</p>`;
    const ok = await ask(text, { block: true, title: L("New spool detected"), ok: m?.has_seed ? L("Link") : L("Add to storage"), cancel: L("Not now") });
    if (ok) await adoptTray(t);
    else skip();
  } finally { amsAsking = false; askSoon(askNewAmsSpools, 400); }   // several new spools: one after the other
}
// a refill turned up in the AMS: it sits on a spool now. Ask once whether that spool came from the stock of empty spools.
let refillAsking = false;
async function askRefillAms() {
  if (refillAsking || amsAsking || document.body.classList.contains("wizopen") || document.body.classList.contains("locked")) return;
  if (busyForAsk()) { askSoon(askRefillAms, 3000); return; }
  // any refill in the AMS (also one marked as refill while it was already there) is asked about once
  const sp = allSpools().find((x) => (x.refill_ask || x.is_refill) && x.ams_slot);
  if (!sp) return;
  refillAsking = true;
  try {
    const c = +(SET().empty_spools ?? 0);
    const used = await ask(`<p>${L("The refill {0} is now in <b>{1}</b>.", `<b>${esc(sp.line)} ${esc(cname(sp))}</b>`, esc(amsWhere(sp)))}</p>
      <p>${L("Did you put it onto an empty spool from your stock?")}</p>` +
      (c ? `<span class="dlgnote">${esc(L("Empty spools for refills: {0} → {1}", c, c - 1))}</span>` : ""),
      { html: true, block: true, title: L("Refill detected in the AMS"), ok: L("Yes, an empty spool"), cancel: L("No") });
    await api(`api/spools/${sp.id}/refill-on-spool`, { method: "POST", body: { used_empty_spool: !!used && c > 0 } });
    await refresh();
  } catch (e) { toast(e.message); } finally { refillAsking = false; }
}
