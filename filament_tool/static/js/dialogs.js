// Dialogs, the side panel as a sheet
// ------------------------------------------------------------ side panel
// refill (spool without its own reel) as a switch
const refillSwitch = (on) => `<label class="tgl" title="${esc(L("Refill: filament without its own spool"))}"><input type="checkbox" role="switch" id="refill" ${on ? "checked" : ""}><span class="tglui" aria-hidden="true"></span>${T("refill")}</label>`;
// release notes (CHANGELOG excerpt) as simple formatted text: version and section headings, bullets, bold, code
function mdNotes(md) {
  const inl = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\n/g, "<br>");
  const out = []; let li = null, inList = false, para = [];
  // a long list (a big release) shows the titles, a tap opens the text
  const long = String(md || "").length > 3000;
  const item = (t) => { const m = long && t.match(/^\*\*(.+?):?\*\*:?\s*(\S[\s\S]*)$/); return m ? `<li class="fold"><details><summary>${inl(m[1])}</summary>${inl(m[2])}</details></li>` : `<li>${inl(t)}</li>`; };
  const flush = () => { if (li != null) { out.push(item(li)); li = null; } };
  // lines wrapped in the file belong to one paragraph, only an empty line ends it
  const endPara = () => { if (para.length) { out.push(`<p>${inl(para.join(" "))}</p>`); para = []; } };
  const close = () => { endPara(); flush(); if (inList) { out.push("</ul>"); inList = false; } };
  for (const raw of String(md || "").split("\n")) {
    const line = raw.trimEnd();
    if (li != null && /^\s+-\s+/.test(line)) { li += "\n" + line.replace(/^\s+-\s+/, "• "); continue; }     // a point below a point stays with it
    if (/^\s*-\s+/.test(line)) { endPara(); flush(); if (!inList) { out.push("<ul>"); inList = true; } li = line.replace(/^\s*-\s+/, ""); continue; }
    if (li != null && /^\s+\S/.test(line)) { li += " " + line.trim(); continue; }
    if (para.length && /^[^#\s]/.test(line)) { para.push(line.trim()); continue; }
    close();
    if (/^##\s/.test(line)) out.push(`<h4>${inl(line.replace(/^##\s+/, "").replace(/[[\]]/g, ""))}</h4>`);
    else if (/^###\s/.test(line)) out.push(`<h5>${inl(line.replace(/^###\s+/, ""))}</h5>`);
    else if (line.trim()) para = [line.trim()];
  }
  close();
  return out.join("");
}
// ------------------------------------------------------------ own dialogs instead of the browser's confirm()/prompt()
// ask(text, {ok, cancel, danger, title, input: {value, placeholder, suffix, inputmode}, extra: [{label, value}]})
// resolves with true/false, or with the typed text / null when there is an input, or with an extra button's value
// choices: [{label, value, on}] instead of OK: one of several, what applies now (on) is highlighted, "Cancel" apart below
// line under an "empty" question: the empty reel goes to the counter of empty spools (for refills)
// an empty spool that counts for refills: a spool (not a loose refill), Bambu or an other brand whose spools take refills
const countsEmpty = (s) => (!s.is_refill || !!s.ams_slot) && (!s.brand || !!s.count_empty);
// "Mark as empty" for one spool asks first, unless switched off there ("Don't ask again") or in Options › Used-up spools
const NOASK = `<label class="noask"><input type="checkbox" id="noask"> ${L("Don't ask again")}</label>`;
async function askEmpty(text, o) {
  const ok = await askConfirm(text, o);
  if (ok && document.querySelector("#noask")?.checked) { if (await saveSettings({ ask_empty: false })) toast(L("Won't ask again. You can switch it back on in Options › Storage › Used-up spools.")); }
  return ok;
}
const emptyHint = (n = 1) => { if (!n) return ""; const c = +(SET().empty_spools ?? 0); return `<span class="dlgnote">${esc(L("Empty spools for refills: {0} → {1}", c, c + n))}</span>`; };
// Filament check at print start: a filament that does not suit the nozzle or the printer (data per Bambu Lab line).
// Shown once per print; "Don't show again" switches it off (Options › Printer).
// the same wording as the line notes in the catalog (i)
const FIT_TEXT = {
  n02: { no: "Not for the 0.2 mm nozzle", norec: "0.2 mm nozzle not recommended" },
  steel: { no: "Needs a hardened steel nozzle, not for stainless steel", norec: "Stainless steel nozzle not recommended, use a hardened one" },
  encl: { no: "Needs an enclosed printer" },
  ams: { no: "External spool only, not for any AMS" },
  ht: { no: "Only for the AMS HT, not for AMS 2 Pro, AMS or AMS lite" },
  lite: { no: "Not for the AMS lite" },
};
let fitAsking = false, fitTold = [];      // fitTold: also when the browser keeps nothing (storage full or locked)
async function checkFit() {
  if (fitAsking || SET().fit_warn === false) return;
  let seen = fitTold; try { seen = [...JSON.parse(pref("fitSeen", "[]")), ...fitTold]; } catch (e) {}
  const j = (overview?.jobs || []).find((x) => x.active && x.fit?.length && !seen.includes(`${x.printer}|${x.task || x.name}`));
  if (!j) return;
  fitTold = [...new Set([...seen, `${j.printer}|${j.task || j.name}`])].slice(-30); setPref("fitSeen", JSON.stringify(fitTold));
  const rows = j.fit.map((f) => `<li><span class="sw" style="background:${esc(f.hex || "#ccc")}"></span><div><b>${esc([f.line, f.color].filter(Boolean).join(" "))}</b>
    <span class="sub">${esc(traySlot(f.slot, j.printer))}</span><br>${f.issues.map((i) => `<span class="${i.level === "no" ? "fitno" : "fitrec"}">${esc(L(FIT_TEXT[i.code]?.[i.level] || i.code))}</span>`).join(" · ")}</div></li>`).join("");
  fitAsking = true;
  const off = await noteOnce(`<p>${esc(L("The print {0} uses filament that does not suit the nozzle or the printer:", j.name || L("Print job")))}</p><ul class="fitlist">${rows}</ul>`,
    { title: L("Check the filament"), warn: true });
  fitAsking = false;
  if (off) { if (await saveSettings({ fit_warn: false })) toast(L("Switched off. You can switch it on again in Options › Alerts and notifications › Filament.")); }
}
// one-time notes: the text, "Don't show again" and OK, the same everywhere; resolves true when "Don't show again" was ticked
async function noteOnce(html, { title, warn } = {}) {
  const t = ask(`${html}<label class="chk noagain"><input type="checkbox"><span>${esc(L("Don't show again"))}</span></label>`,
    { block: true, noCancel: true, title, warn, ok: L("OK") });
  const box = [...document.querySelectorAll(".dlgwrap .noagain input")].pop();
  await t;
  return !!box?.checked;
}
// beta.18: after an order: is there a slot in the storage for every new color on the way? (more spools of a color
// that already has a slot go to the reserve and need none)
// ordered colors that have no spool in a storage slot yet: each will need a slot of its own
function orderedNeed() {
  if (!overview?.slots) return 0;
  const placed = new Set(overview.slots.flatMap((sl) => sl.spools).filter((sp) => sp.in_cabinet).map((sp) => sp.product_id));
  for (const sl of overview.slots) if (sl.lock?.product && !sl.spools.length) placed.add(sl.lock.product.id);     // its slot waits for it
  return new Set((insights?.shopping?.noted || []).filter((p) => p.state === "ordered" && !placed.has(p.id)).map((p) => p.id)).size;
}

async function spaceInfo() {
  const s = overview?.stats;
  if (SET().space_warn === false || !s?.cabinet_slots) return;
  const need = orderedNeed();
  const free = Math.max(0, s.cabinet_slots - s.cabinet_used - (s.cabinet_locked || 0));
  if (need <= free) return;
  const off = await noteOnce(`<p>${esc(Lp(need, "{0} new color is on the way, it needs its own slot in the storage.", "{0} new colors are on the way, each needs its own slot in the storage."))}
    ${esc(free ? Lp(free, "Only {0} slot is free.", "Only {0} slots are free.") : L("No slot is free."))}</p>
    <p class="sub">${esc(L("Colors without a slot go to the reserve until you make room."))}</p>`, { title: L("Not enough room in the storage"), warn: true });
  if (off) { if (await saveSettings({ space_warn: false })) toast(L("Switched off. You can switch it on again in the settings of the page Shopping.")); }
}

// What every window has in common (winFrame, the page of a spool, the large profile card): it says its title, the focus goes in without
// scrolling or opening the keyboard of a phone, Tab stays inside, Escape closes the top window only, and closing gives
// the focus back to where it came from, also when that part was drawn anew in the meantime.
// o.esc: what Escape does; o.key: the other keys while it is on top; o.focus: false = the window chooses itself
// signed out: the password screen lies over every window, only the new recovery code stands in front of it (signin.css)
const winBehind = (w) => { const l = document.querySelector("#login"); return !!l && !(l.dataset.mode === "recover" && l.compareDocumentPosition(w) & Node.DOCUMENT_POSITION_FOLLOWING); };
const winTop = () => { const all = [...document.querySelectorAll(".dlgwrap, .spage, .swzoom")].filter((w) => !w._gone && !winBehind(w)); return all.filter((w) => w.matches(".dlgwrap")).pop() || all.pop(); };
const winField = (el) => !!el?.matches?.("input:not([type=checkbox], [type=radio], [type=range], [type=button]), textarea, select");
const winAside = (el) => !!el?.closest?.("body > .pickmenu, #ihelpPop, #toast, #upreturn");      // lies over a window and belongs to it
function winStops(box) {
  const radios = new Set();
  return [...box.querySelectorAll("a[href], button, input, select, textarea, summary, video[controls], [tabindex], [contenteditable=true]")].filter((x) => {
    if (x.tabIndex < 0 || x.disabled || x.closest("[inert]") || !x.getClientRects().length || getComputedStyle(x).visibility === "hidden" || x.checkVisibility?.() === false) return false;      // the last: in a closed <details>
    if (x.type !== "radio" || !x.name) return true;
    const on = [...box.querySelectorAll(`input[type=radio][name="${CSS.escape(x.name)}"]:checked`)][0];      // a group is one stop
    if (on ? on !== x : radios.has(x.name)) return false;
    return radios.add(x.name);
  });
}
// the same button again after its part of the page was drawn anew: by its id or its data attributes
function winAgain(el) {
  if (!el || el === document.body) return null;
  if (el.isConnected && el.getClientRects().length) return el;
  const marks = [...el.attributes].filter((a) => a.name.startsWith("data-") && !/^data-(tip|b)$/.test(a.name)).map((a) => `[${a.name}="${CSS.escape(a.value)}"]`).join("");
  if (!el.id && !marks) return null;
  return [...document.querySelectorAll(el.id ? `#${CSS.escape(el.id)}` : el.localName + marks)].find((x) => x.getClientRects().length) || null;
}
let winN = 0;
function winOpen(wrap, box, o = {}) {
  const from = o.from || document.activeElement, since = performance.now(); let tabbed = null, own = false, typed = false;
  const title = box.querySelector("h2, h3") || !box.hasAttribute("aria-label") && box.querySelector("p");
  if (title) { title.id ||= `win${++winN}`; box.setAttribute("aria-labelledby", title.id); }
  box.tabIndex = -1;
  if (o.focus !== false) box.focus({ preventScroll: true });
  const off = () => { document.removeEventListener("keydown", key, true); document.removeEventListener("focusin", strayed, true); };
  const key = (e) => {
    if (!wrap.isConnected) return off();
    if (winTop() !== wrap) return;      // a window on top of this one has the keys
    // the key that opened the window, still held or pressed twice, does not answer it as well: nobody has read it yet.
    // Where something was typed first, by a quick hand or by a scanner that types, Enter belongs to that
    if (e.key?.length === 1 && winField(e.target)) typed = true;
    if (e.key === "Enter" || e.key === " " && !winField(e.target)) {
      if (!e.repeat) own = typed || performance.now() - since >= 350;
      if (!own) { e.preventDefault(); e.stopPropagation(); return; }
    }
    if (e.key === "Escape" && e.target._undo?.()) { e.preventDefault(); e.stopPropagation(); return; }      // first back to what the field held
    if (e.key === "Escape") { if (!document.querySelector("body > .pickmenu")) { e.preventDefault(); e.stopPropagation(); o.esc?.(); } return; }
    if (e.key !== "Tab") return o.key?.(e);
    const at = document.activeElement; if (e.altKey || e.ctrlKey || e.metaKey || winAside(at)) return;
    const stops = winStops(box), way = e.shiftKey ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING;
    tabbed = e.shiftKey ? stops.at(-1) : stops[0]; setTimeout(() => { tabbed = null; });
    if (box.contains(at) && stops.some((x) => at.compareDocumentPosition(x) & way)) return;
    e.preventDefault(); (tabbed || box).focus();
  };
  // Safari leaves buttons out when Tab moves on: from there it would go to the page behind
  const strayed = (e) => { if (tabbed && !box.contains(e.target) && !winAside(e.target) && winTop() === wrap) tabbed.focus(); };
  document.addEventListener("keydown", key, true); document.addEventListener("focusin", strayed, true);
  return () => {
    off(); wrap._gone = true;
    const at = document.activeElement; if (at && at !== document.body && !wrap.contains(at) && !o.back) return;      // it already went on elsewhere
    let to = winAgain(from); const top = winTop();
    if (top && !top.contains(to)) { to = top.querySelector("[role=dialog]") || top; to.tabIndex = -1; }
    if (to && !(winField(to) && !o.back && matchMedia("(pointer: coarse)").matches)) to.focus({ preventScroll: true });
    else if (wrap.contains(at)) at.blur();
  };
}
// Every window: the layer over the page and the box in it, which come and go the same way. Escape, a tap beside it and
// every button with data-ox (WINX: the ×; in ask data-dc) close it.
// o as for winOpen, and: layer: another class for the layer, x: with the ×, name: what it is called when no heading says
// it, none: what it resolves when closed without an answer. keep() true: a tap beside it does not close it.
// then(f): f(value) when it closes; gone: once it has faded out; close(value, true): without fading
const WINX = () => `<button type="button" class="sheetx" data-ox aria-label="${esc(L("Close"))}">×</button>`;
// On the phone a window is a sheet from the bottom (css/sheets.css). In the middle stays what only asks: a warning, two or three
// answers, or a few lines with nothing to set
const winLow = (cls, box) => /\b(detsheet|orderdlg|catsheet|monthdlg|sharedlg|reprintdlg|climdlg|ctlwide|haentwide|tidydlg|skipdlg|amssetdlg)\b/.test(cls)
  || /\baskdlg\b/.test(cls) && !/\b(simple|warn|spedit|hellodlg|newsdlg|filmdlg|donatedlg)\b/.test(cls)
    && (!!box.querySelector(".formcard") || !/\bstack\b/.test(cls) && (!!box.querySelector("input:not([type=checkbox]), select, .optrow, .optcard, .dlist, .bkitem, .ctldlg") || box.offsetHeight > innerHeight * .6));
function winFrame(cls, html, o = {}) {
  // a double tap on a button that asks the server first: the same window again right after the first takes its place
  const sig = cls + html, was = winTop()?._win; if (was?.sig === sig && performance.now() - was.at < 1500) was.close(undefined, true);
  const wrap = document.createElement("div"); wrap.className = "dlgwrap" + (o.layer ? " " + o.layer : "");
  wrap.innerHTML = `<div class="dlg ${cls}" role="dialog" aria-modal="true"${o.name ? ` aria-label="${esc(o.name)}"` : ""}>${o.x ? WINX() : ""}${html}</div>`;
  document.body.append(wrap);
  if (winLow(cls, wrap.firstElementChild)) { wrap.classList.add("lowwrap"); wrap.firstElementChild.classList.add("lowwin"); }
  requestAnimationFrame(() => wrap._gone || wrap.classList.add("in"));
  let after, t;
  const end = () => { clearTimeout(t); if (wrap.isConnected) { w.gone?.(); wrap.remove(); } };
  const w = wrap._win = { wrap, sig, at: performance.now(), box: wrap.firstElementChild, then: (f) => { after = f; }, close: (v = o.none ?? null, now = false) => {
    if (!wrap._gone) { release(); wrap.classList.remove("in"); t = setTimeout(end, wrap.matches(".lowwrap") && innerWidth <= 700 && !CALM.matches ? 300 : 180); after?.(v); }
    if (now) end();
  } };
  const release = winOpen(wrap, w.box, { ...o, esc: o.esc || (() => w.close()) });
  // while it fades out it takes no more taps: the second one of a double tap would save or print once more. Nor right after
  // it opened: that one answered a question nobody had read yet, or closed it (detail 0: from the keyboard or a script)
  wrap.addEventListener("click", (e) => { if (wrap._gone || e.detail && performance.now() - w.at < 350) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  // a press that began in the window (text marked with the mouse) and ends beside it is no tap beside it
  let press = null; wrap.addEventListener("pointerdown", (e) => { press = e.target; }, true);
  wrap.addEventListener("click", (e) => { if (e.target === wrap ? press === wrap && !w.keep?.() : e.target.closest("[data-ox], [data-dc]")) w.close(); });
  return w;
}
// all of them, before going on to another page (the top one first)
const closeWins = () => [...document.querySelectorAll(".dlgwrap")].reverse().forEach((x) => x._win.close());
function ask(text, o = {}) {
  return new Promise((resolve) => {
    const byKey = !!document.activeElement?.matches(":focus-visible");      // else the button has the focus without a ring: Safari drew half of one over it
    const stp = o.input?.step;      // [min, max]: a whole number between − and +
    const inp = o.input ? `<div class="dlgin${stp ? " dlgstep" : ""}">${stp ? `<button type="button" data-dstep="-1" aria-label="${esc(L("Decrease"))}">−</button>` : ""}<input id="dlginput" type="${o.input.type || "text"}" ${o.input.inputmode ? `inputmode="${o.input.inputmode}"` : ""}${o.input.money ? " data-money" : ""} value="${esc(o.input.value ?? "")}" placeholder="${esc(o.input.placeholder ?? "")}" autocomplete="${o.input.type === "password" ? "current-password" : "off"}">${o.input.suffix ? `<span>${esc(o.input.suffix)}</span>` : ""}${stp ? `<button type="button" data-dstep="1" aria-label="${esc(L("Increase"))}">+</button>` : ""}</div>` : "";
    const warnIco = o.warn ? `<span class="dlgwarn" aria-hidden="true">${icon("alert")}</span>` : "";
    const w = winFrame(`askdlg${o.block ? "" : " simple"}${o.cls ? " " + o.cls : ""}${o.warn ? " warn" : ""}${o.red ? " red" : ""}`, `${warnIco}${o.title ? `<h3>${esc(o.title)}</h3>` : ""}${o.block ? text : `<p>${o.html ? text : esc(text)}</p>`}${inp}${o.choices ? `<div class="dlgpick">${o.choices.map((x, i) => `<button data-dp="${i}" aria-pressed="${!!x.on}"${x.on || x.danger ? ` class="${x.on ? "on" : "danger"}"` : ""}>${x.ico || ""}${x.sub || x.rec ? `<span class="dpt">${x.rec ? `<span class="dprec">${esc(L("recommended"))}</span>` : ""}<b>${esc(x.label)}</b>${x.code ? `<code>${esc(x.code)}</code>` : ""}${x.sub ? `<small>${esc(x.sub)}</small>` : ""}</span>` : esc(x.label)}</button>`).join("")}</div>` : ""}
      <div class="actions">${(o.extra || []).map((x, i) => x.hidden ? "" : `<button data-dx="${i}"${x.danger ? ' class="danger"' : ""}>${esc(x.label)}</button>`).join("")}<span class="grow"></span>
      ${o.noCancel ? "" : `<button data-dc>${esc(o.cancel || L("Cancel"))}</button>`}${o.choices ? "" : `<button data-dok class="${o.danger || o.red ? "danger solid" : o.warn ? "warnbtn" : "primary"}">${esc(o.ok || L("OK"))}</button>`}</div>`,
      { none: o.input ? null : false, focus: false, back: true, esc: () => { if (!o.esc?.()) w.close(); },
        // Enter in the field confirms; on Cancel, another button or a link it does what that one does
        key: (e) => { const at = document.activeElement; if (e.key === "Enter" && (at === okBtn || field && !at?.matches("button, a"))) { e.preventDefault(); submit(); } } }), wrap = w.wrap;
    w.keep = () => o.keep;      // o.keep: a tap beside it does not close it
    w.then((v) => { clearTimeout(waitT); resolve(v); });
    const field = wrap.querySelector("#dlginput"), okBtn = wrap.querySelector("[data-dok]");
    let wait = o.wait | 0, waitT = null;     // o.wait: the OK button can only be pressed after this many seconds
    if (wait > 0) {
      const tick = () => { okBtn.disabled = wait > 0; okBtn.textContent = (o.ok || L("OK")) + (wait > 0 ? ` (${wait})` : ""); if (wait-- > 0) waitT = setTimeout(tick, 1000); };
      tick();
    }
    // a long dialog opens at its top: the button at the bottom gets the focus without scrolling there
    if (stp) wrap.querySelectorAll("[data-dstep]").forEach((b) => (b.onclick = () => { field.value = String(Math.min(stp[1], Math.max(stp[0], Math.round(+field.value.replace(",", ".") || 0) + +b.dataset.dstep))); }));
    (!stp && field || (wait > 0 ? wrap.querySelector("[data-dc]") : okBtn) || okBtn || wrap.querySelector(".dlgpick .on, .dlgpick button")).focus({ preventScroll: !field, ...(field || byKey ? {} : { focusVisible: false }) }); if (!stp) field?.select();
    const okv = () => (o.input ? field.value : true);
    // o.before: run on OK while the dialog stays open (the button waits); the dialog closes only when it gives true, else o.failed says whether the button may be pressed again
    const submit = async () => {
      if (okBtn.disabled) return;
      if (!o.before) return w.close(okv());
      okBtn.disabled = true; okBtn.classList.add("busy"); let ok = false;
      try { ok = await o.before(); } catch (e) {}
      okBtn.classList.remove("busy"); okBtn.disabled = false;
      if (ok) w.close(okv()); else o.failed?.();
    };
    wrap.onclick = (e) => {
      if (e.target.closest("[data-dok]")) return submit();
      const p = e.target.closest("[data-dp]"); if (p) return w.close(o.choices[+p.dataset.dp].value);
      const x = e.target.closest("[data-dx]"); if (x) w.close(o.extra[+x.dataset.dx].value);
    };
  });
}
const askConfirm = (text, o) => ask(text, o);
// phones: the keyboard lies over the page and over what stands at its bottom, so a window ends above it (css/sheets.css).
// Measured at the window itself: --kb is what the keyboard covers of it, --seeh the height that is left. From iOS 26 on the bar
// with the arrows and the check mark floats over the page, above the keyboard, and Safari does not count it: --typebar
const KEYBAR = window.CSS?.supports?.("-webkit-touch-callout", "none") && CSS.supports("animation-timeline", "scroll()") ? 64 : 0;
// In a frame (Home Assistant) a page hears nothing of the keyboard: what is left of it, the page around it knows
const seenPart = (() => {
  const own = window.visualViewport; let out = null;
  try { if (window.parent !== window && window.frameElement && window.parent.visualViewport) out = window.parent; } catch (e) {}
  const see = () => {
    if (!out) return { height: own.height, top: own.pageTop - scrollY, scale: own.scale };
    const v = out.visualViewport, r = window.frameElement.getBoundingClientRect(), a = v.pageTop - out.scrollY, top = Math.max(0, a - r.top);
    return { height: Math.max(0, Math.min(r.height, a + v.height - r.top) - top), top, scale: v.scale };
  };
  see.of = out?.visualViewport || own; see.framed = !!out; return see;
})();
(function winKeys() {
  const of = seenPart.of, root = document.documentElement; let raf = 0;
  if (!of || !matchMedia("(pointer: coarse)").matches) return;
  // the setup stands still under the page Safari moves: it goes into what is left (.typing in css/wizard.css), its field in sight
  const setup = (v) => {
    const el = $("#wizard"), box = $("#wizbody"), at = document.activeElement, on = !el.hidden && !winTop() && v.height > 0 && Math.abs(v.scale - 1) < .01 && el.offsetHeight - v.height >= 120;
    if (!on && !el.classList.contains("typing")) return;
    el.classList.toggle("typing", on);
    for (const [k, n] of [["--wt", Math.max(0, v.top - el.getBoundingClientRect().top)], ["--wh", v.height], ["--wk", KEYBAR]]) if (on) el.style.setProperty(k, `${Math.round(n)}px`); else el.style.removeProperty(k);
    if (on && winField(at) && box.contains(at)) {
      const f = at.getBoundingClientRect(), b = box.getBoundingClientRect(), low = f.bottom + 80 + KEYBAR - b.bottom, high = b.top + 16 - f.top;      // the next field in sight too: the arrow of the keyboard leaves out what is not
      if (low > 0) box.scrollTop += Math.min(low, Math.max(0, -high)); else if (high > 0) box.scrollTop -= high;
    }
    wizMore();
  };
  const set = () => {
    raf = 0; const v = seenPart(); setup(v);
    const wrap = winTop(), at = document.activeElement, box = wrap?.querySelector?.(":scope > .dlg");
    // Safari may have moved the page up for the field already: then nothing of the window is covered, but it is still too tall
    const full = box && v.height > 0 && Math.abs(v.scale - 1) < .01 ? wrap.offsetHeight : 0;
    document.body.classList.toggle("keysup", !box && winField(at) && at.tagName !== "SELECT" && Math.max(innerHeight, root.clientHeight) - v.height >= 120 && Math.abs(v.scale - 1) < .01);
    root.classList.toggle("kbtight", full - v.height >= 120 && v.height < 240);
    if (full - v.height < 120) { for (const x of ["--kb", "--kt", "--seeh", "--typebar"]) root.style.removeProperty(x); return; }
    // where the window really is: on a short page Safari moves the page and leaves the window behind, offsetTop says nothing about that
    root.style.setProperty("--kb", `${Math.max(0, Math.round(wrap.getBoundingClientRect().bottom - v.top - v.height))}px`); root.style.setProperty("--seeh", `${Math.round(v.height)}px`);
    root.style.setProperty("--typebar", `${KEYBAR}px`);
    if (seenPart.framed) root.style.setProperty("--kt", `${Math.max(0, Math.round(v.top - wrap.getBoundingClientRect().top))}px`);      // the frame itself was moved up: what is out of sight at the top
    if (!winField(at) || !box.contains(at)) return;
    // the field: not under the title and not under the buttons that stay in sight
    const r = at.getBoundingClientRect(), b = box.getBoundingClientRect(), stuck = (q) => { const x = box.querySelector(q); return x && getComputedStyle(x).position === "sticky" ? x.offsetHeight : 0; },
      foot = Math.max(innerWidth > 700 ? 0 : KEYBAR, stuck(":scope > .actions, #manualtool > .actions, #bbForm > .actions, #haConn > .optfoot")),
      head = stuck(":scope > :is(h3, .dhead, .cshead), :scope > .tool > h3:first-child");
    const low = r.bottom + 12 - (b.bottom - foot), high = b.top + head + 4 - r.top;
    if (at.type === "search") box.scrollTop -= high - 8;      // right under the title, its own heading out of sight: what it finds stands below it
    else if (low > 0) box.scrollTop += Math.min(low, Math.max(0, -high)); else if (high > 0) box.scrollTop -= high;
  };
  const soon = () => { if (!raf) raf = requestAnimationFrame(set); };
  const gone = new AbortController(); addEventListener("pagehide", (e) => e.persisted || gone.abort());      // the page around it stays when this one goes
  for (const ev of ["resize", "scroll"]) of.addEventListener(ev, soon, { signal: gone.signal }); addEventListener("scroll", () => { if (root.style.getPropertyValue("--seeh") || $("#wizard").classList.contains("typing")) soon(); }, { passive: true }); addEventListener("focusin", () => setTimeout(soon, 60));
  // once more when the keyboard stands: iOS scrolls the window itself after the last event, half of the field lay under the button
  let late = 0; const again = () => { clearTimeout(late); late = setTimeout(soon, 400); };
  of.addEventListener("resize", again, { signal: gone.signal }); addEventListener("focusin", again);
})();
// iOS hands a swipe on a sheet or dialog that has nothing to scroll on to the page behind it. Vertical swipes
// there stay where they are: a part that can scroll still scrolls (overscroll-behavior keeps it from passing on),
// everything else does nothing. The page above a spool sheet still scrolls. The same goes for the open menu (☰ / More).
{
  let x0 = 0, y0 = 0;
  const canScroll = (n, stop) => {
    for (; n && n !== stop; n = n.parentElement) {
      if (n.scrollHeight > n.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(n).overflowY)) return true;
    }
    return false;
  };
  document.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; }, { passive: true });
  document.addEventListener("touchmove", (e) => {
    if (e.touches.length > 1 || (window.visualViewport?.scale || 1) > 1.01) return;      // zoomed in with two fingers: every way is free
    const t = e.target, b = document.body.classList;
    if (t.closest?.("#tabbar")) return e.preventDefault();   // a swipe on the tab bar scrolled the page behind it
    const box = t.closest?.(".dlgwrap, .swzoom, #wizard") || t.closest?.("#stripcard") || (b.contains("navopen") && t.closest?.("#nav, #navdim"));
    if (!box || getComputedStyle(box).position !== "fixed") return;
    const dx = e.touches[0].clientX - x0, dy = e.touches[0].clientY - y0;
    if (Math.abs(dy) <= Math.abs(dx)) return;   // sideways: rows of chips and the like scroll as before
    if (!canScroll(t, box.parentElement)) e.preventDefault();
  }, { passive: false });
  // mouse wheel / trackpad in a dialog (also the colour zoom and the setup wizard): a box that can still scroll that way scrolls, the page behind never does
  // (it took over once the box reached its end, e.g. at the end of the changelog)
  document.addEventListener("wheel", (e) => {
    const box = e.target.closest?.(".dlgwrap, .swzoom, #wizard");
    if (!box || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;
    for (let n = e.target; n && n !== box.parentElement; n = n.parentElement) {
      if (n.scrollHeight > n.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(n).overflowY)
          && (e.deltaY > 0 ? n.scrollTop + n.clientHeight < n.scrollHeight - 1 : n.scrollTop > 0)) return;
    }
    e.preventDefault();
  }, { passive: false });
}
// 1.1: the spool card comes and goes with a movement. Phones: it is the card above the bar (stripcard.js), wide the column
// opens (stripfold.js). Redraws of an open card (refresh, edits) stay still, another spool fades over.
function render() {
  const el = $("#panel");
  if (el._leave) { if (!panel) return; el._leave(); }   // a card is leaving: let it, unless a new one opens
  const had = !!el._card, calm = CALM.matches || strip.sliding || !el.getClientRects().length;
  if (had && !panel && !calm) return leaveCard(el);
  const cs0 = getComputedStyle(el);
  // another spool (scanned, or tapped) while a card is open: its content fades in instead of jumping
  const key = panel ? [panel.kind, panel.spool?.id, panel.product?.id, panel.tag?.tray_uid].join("|") : "", swap = had && panel && el._key !== key && !calm;
  // the old card stays as a copy on top and fades out, the new one fades in: only opacity, which the graphics chip does
  // on its own (growing the glass card with the page measured anew in every frame was too slow)
  const ghost = swap ? Object.assign(document.createElement("div"), { className: "panelghost", inert: true }) : null;
  if (ghost) ghost.append(...[...el.children].filter((x) => !x.matches(".sheetclose")).map((x) => x.cloneNode(true)));
  const top0 = el.scrollTop;
  paint(); el._card = !!panel; el._key = key;
  if (!had && panel && !calm) enterCard(el);
  else if (swap) {
    if (strip.phone()) strip.el.host.scrollTop = 0;
    ghost.style.cssText = `position:absolute;inset:0;overflow:hidden;padding:${cs0.padding};pointer-events:none;z-index:2`;
    if (getComputedStyle(el).position === "static") ghost.style.cssText = "display:none";
    el.append(ghost); ghost.scrollTop = top0;
    ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, easing: "ease-out", fill: "forwards" }).finished.then(() => ghost.remove(), () => ghost.remove());
    setTimeout(() => ghost.remove(), 500);      // also when the page runs no animations (in the background)
    [...el.children].filter((x) => x !== ghost && !x.matches(".sheetclose")).forEach((x) =>
      x.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, delay: 40, easing: "ease-out", fill: "backwards" }));
  }
}
// phones: the card covers the lower half of the page
const sheetMode = () => tabbarOn() && !!panel;
const panelParts = (el) => [...el.children].filter((x) => !x.matches(".sheetclose"));
function enterCard(el) {
  panelParts(el).forEach((x) => x.animate([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 220, easing: "cubic-bezier(.2,.8,.3,1)" }));
}
function leaveCard(el) {
  if (strip.phone()) return strip.leave(el);
  el._card = false; paint();      // the column closes at once, a copy of the card fades out in it (stripfold.js)
}
const noReader = () => ["missing", "disconnected"].includes(overview?.reader?.status) && !overview?.wreaders?.paired && !scales().length;
const paint = () => strip.paint();      // calls paintPanel, with the movement around it
function paintPanel() {
  const p = panel, el = $("#panel");
  document.body.classList.toggle("sheet", !!p);
  if (deliv) drawDelivery();      // a scanned spool of the delivery shows up there before it is stored
  if (!p) {
    el.innerHTML = `<div class="idle"><span class="big">${SR_ICO.reader}</span><h3>${weighing.loose() ? esc(L("Turn the spool until it beeps")) : T("idleTitle")}</h3></div>${noReader() ? `<button type="button" class="small byhand" id="byhand">${esc(L("Add manually"))}</button>` : ""}`;
    if ($("#byhand")) $("#byhand").onclick = () => openOpt("manualtool");
    return;
  }
  if (p.kind === "spool") { renderSpool(el, p); fitRows(el); }
  else if (p.kind === "new") renderNew(el, p);
  else if (p.kind === "unmapped") renderUnmapped(el, p);
  else if (p.kind === "plain") renderPlain(el, p);
  el.insertAdjacentHTML("afterbegin", `<button class="sheetclose" aria-label="${T("close")}">×</button>`);
  el.querySelector(".sheetclose").onclick = () => { panel = null; render(); highlight(null); };
}
addEventListener("keydown", (e) => {   // Esc closes the spool card like the ×
  if (e.key !== "Escape" || !panel || tour || document.body.classList.contains("wizopen") || e.target.closest?.("input, textarea, select")) return;
  panel = null; render(); highlight(null);
});
