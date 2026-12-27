// Print again: the window that starts a print from the archive (printer, plate, a spool for each color, options)
var reprintAms = null;     // RM: set while a "Print again" dialog is open, called when the AMS changed
// material cost of one print of a file, estimated: per filament the spool it would print from (its price), else the
// product of the file (own spools, then the line price). Returns {cost, all} or null when no price is known at all
function fileCost(fils, spoolFor = () => null) {
  let cost = 0, known = 0;
  const perG = (sp) => spoolPrice(sp) != null ? spoolPrice(sp) / (sp.weight_g || sp.net_g || FULL_G) : null;
  for (const fe of fils || []) {
    let pg = null;
    const sp = spoolFor(fe); if (sp) pg = perG(sp);
    if (pg == null) {
      const prod = fe.product_id ? (products || []).find((x) => x.id === fe.product_id) : qFileProduct(fe);
      if (prod) {
        const own = spoolsOf(prod.id).find((x) => spoolPrice(x) != null);
        pg = own ? perG(own) : prod.line_price != null ? prod.line_price / (prod.net_g || FULL_G) : null;
      }
    }
    if (pg == null && fe.cost_kg > 0) pg = fe.cost_kg / 1000;      // the price set in the slicer, as "Check 3MF" does
    if (pg != null) { cost += pg * (fe.grams || 0); known++; }
  }
  return known ? { cost, all: known === (fils || []).length } : null;
}
const costTile = (arc, plate, spoolFor) => {
  const was = arc?.plates?.find((x) => x.plate === plate?.plate)?.cost, fils = plate?.filaments;
  if (was != null) return detTile(L("Costs"), money(was), { foot: esc(L("Last print")), cls: "costtile" });
  const e = fileCost(fils, spoolFor);
  return detTile(L("Costs"), e ? (e.all ? "≈ " : "≥ ") + money(e.cost) : "–", { foot: e ? esc(e.all ? L("Estimate") : L("Estimate, not every price known")) : "", cls: "costtile" });
};
// true when the file was used (started, queued, downloaded), nothing when the window was cancelled
async function printAgain(sha, pre = {}) {
  let plan; try { plan = await api(`api/archive/${sha}/plan`); } catch (e) { toast(tr(e.message)); return; }
  const prsOf = (xs) => { xs.forEach((x) => { if (/^Sliced for a [\d. /]+ mm nozzle$/.test(x.why)) x.why = x.why.replace(/\./g, DEC()); }); return xs; };
  prsOf(plan.printers);
  const can = plan.printers.filter((p) => !p.why), plates = plan.plates || [];
  const st = { printer: (can.find((p) => p.id === pre.printerId) || can.find((p) => p.name === pre.printer) || can[0])?.id || "", plate: plates.some((x) => x.plate === pre.plate) ? pre.plate : plates[0]?.plate,
    slots: {}, level: "auto", flow: "auto", lapse: false, empty: false, manual: new Set(), last: {} };
  const name = fileStem(plan.name);
  let closed = false;
  // as the print card of the history: the picture (or 3D) big on the left, the info on the right
  const pr = ask(`<div class="reprint">${shot3d(name, "")}<div class="rpinfo"><div data-rpbody></div><p class="sub dnote" data-rpmsg role="status" hidden></p></div></div>`,
    { block: true, title: name, ok: L("Start print"), cls: "reprintdlg", extra: [{ label: L("Download"), value: "dl" }, ...(pre.queue ? [] : [{ label: L("Add to queue"), value: "q" }]),
      { label: L("Remove"), value: "rm", danger: true, hidden: !!pre.queue }], before: () => send(),
      failed: () => { ready(); onAms(); } });      // meanwhile the build plate may be said to be empty no more, or something else was printed
  const dlg = [...document.querySelectorAll(".reprintdlg")].pop(), body = dlg.querySelector("[data-rpbody]"), okBtn = dlg.querySelector("[data-dok]");
  // the title: a tap renames the file (in the archive, the queue and on the printer), as the name of a running print
  renameHead(dlg, sha, () => plan.name, (v) => { plan.name = v; });
  // what is rarely needed is behind "…" at the top: the buttons of the window stay, only unseen
  const rare = [...dlg.querySelectorAll("[data-dx]")].filter((b) => b.textContent !== L("Add to queue")), dots = document.createElement("button");
  rare.forEach((b) => (b.hidden = true));
  Object.assign(dots, { type: "button", className: "rpdots", innerHTML: DOTS_SVG }); dots.setAttribute("aria-label", L("More")); dots.setAttribute("aria-haspopup", "menu");
  dots.onclick = () => { if (!menuShut(dots)) rowMenu(dots, rare.map((b) => [b.textContent, () => b.click(), b.classList.contains("danger") ? "danger" : ""])); };
  dlg.prepend(dots);
  const pl = () => plates.find((x) => x.plate === st.plate), prn = () => plan.printers.find((x) => x.id === st.printer && !x.why);   // WZ: a printer without advanced control can be chosen, it then shows advancedMissingCard
  // the printer is printing: the queue is what helps now, so its button is the main one
  const toQueue = (on) => { dlg.classList.toggle("rpqueue", on); [...dlg.querySelectorAll("[data-dx]")].find((b) => b.textContent === L("Add to queue"))?.classList.toggle("primary", on); };
  const ready = () => { const had = document.activeElement === okBtn; okBtn.disabled = st.busy || st.told || !prn() || !st.empty || (pl()?.filaments || []).some((fe) => st.slots[fe.id] === "" || st.slots[fe.id] == null); if (had && okBtn.disabled) dlg.focus({ preventScroll: true });
    if (st.late && (st.slots[st.late] ?? "") !== "") { st.late = null; say(""); } };      // it has a slot now: what was said about the spool assigned for it is over. A locked button loses the focus to the page behind
  const slotOf = (p, gid) => p?.slots.find((x) => String(x.gid) === String(gid));
  // ARC-2: the same material as the server takes it (archive._same_type): PLA fits PLA Matte, PLA Matte not PLA Silk
  const sameType = (a, b) => { const x = String(a || "").toUpperCase().replace(/-/g, " ").split(/\s+/).filter(Boolean), y = String(b || "").toUpperCase().replace(/-/g, " ").split(/\s+/).filter(Boolean);
    return !!(x.length && y.length && x[0] === y[0] && (x.length === 1 || y.length === 1 || x.join(" ") === y.join(" "))); };
  // a line of another brand starts with its name: "eSun PLA+" is PLA
  const lineMat = (l) => { const w = String(l || "").replace(/\+/g, " ").split(/\s+/).filter(Boolean); return w.slice(Math.max(0, w.findIndex((x) => tidyMat(x)))).join(" "); };
  // another material altogether: its temperatures are fixed in the file, so it cannot be chosen (archive.wrong_material)
  const wrongMat = (fe, s) => { const w = (x) => String(x || "").toUpperCase().split(/[-\s]+/).filter(Boolean)[0]; return !!s && !!w(fe.type) && !!w(s.type) && w(fe.type) !== w(s.type); };
  // two nozzles: the slot lies in an AMS that feeds the other one than the filament was sliced for (archive.auto_pick)
  const offSide = (fe, s) => !!(fe.side && s?.side && fe.side !== s.side);
  const slotOpts = (p, fe) => {
    const opt = (s, off) => `<option value="${s.gid}"${off ? " disabled" : String(st.slots[fe.id]) === String(s.gid) ? " selected" : ""}>${esc(traySlot(s.name, p.id))} · ${esc(slotName(p, s))}${!off && !sameType(fe.type, s.type) ? " – " + esc(L("other material")) : ""}</option>`;
    const no = p.slots.filter((s) => wrongMat(fe, s));
    const far = p.slots.filter((s) => !no.includes(s) && offSide(fe, s));
    return p.slots.filter((s) => !no.includes(s) && !far.includes(s)).map((s) => opt(s)).join("")
      + (far.length ? `<optgroup label="${esc(L("The filament is in an AMS of the other nozzle"))}">${far.map((s) => opt(s)).join("")}</optgroup>` : "") + (no.length ? `<optgroup label="${esc(L("Other material: slice again in Bambu Studio"))}">${no.map((s) => opt(s, true)).join("")}</optgroup>` : "");
  };
  // RM: the default slot of each filament: (a) the spool of the last print of this file, when it is in this printer's
  // AMS; (b) else a loaded slot of the same material with the closest color (CIEDE2000), one with the product used last
  // time first; (c) only within RP_TOL – a clearly other color stays open (with a hint where a fitting spool lies).
  // One slot per color: a slot already given to another color only when no other close one is left
  const RP_TOL = 15, labOf = (c) => /^#?[0-9a-f]{6}/i.test(c || "") ? rgb2lab(hex2rgb(c)) : null;
  const dist = (a, b) => { const x = labOf(a), y = labOf(b); return x && y ? dE00(x, y) : 99; };
  const traySpool = (p, s) => (overview?.ams || []).find((t) => t.printer === p.id && t.name === s.name)?.spool || null;
  const lastOf = (fils) => {      // the spool each filament had in the last print: same material, closest color and amount
    const rows = (plan.last || {})[st.plate] || Object.values(plan.last || {}).flat(), out = {};      // this plate, else any plate of the file
    for (const fe of fils) {
      let best = null;
      for (const r of rows) {
        const d = sameType(fe.type, lineMat(r.line)) ? dist(fe.color, r.hex) : 99;
        const sc = d + 10 * Math.abs(fe.grams - r.grams) / Math.max(fe.grams, r.grams, 1);
        if (d <= 25 && (!best || sc < best[0])) best = [sc, r];
      }
      if (best) out[fe.id] = best[1];
    }
    return out;
  };
  const autoPick = (p, fils) => {
    const out = {}, why = {}, last = lastOf(fils), taken = new Map(), pairs = [];
    // RM-6: never printed with it: the product the file names (Bambu filament id + color, from the plan) stands in for last time
    for (const fe of fils) if (!last[fe.id] && fe.product_id) last[fe.id] = { product_id: fe.product_id, spool_id: null };
    // 1.4: a replacement color chosen in "Check 3MF" or the queue: its spool's slot, whatever the color of the file
    for (const fe of fils) if ((pre.prefer || {})[fe.id]) last[fe.id] = { product_id: +pre.prefer[fe.id], spool_id: null };
    const slots = (p?.slots || []).map((s) => ({ ...s, sp: traySpool(p, s) }));
    for (const fe of fils) {
      const pp = +(pre.prefer || {})[fe.id], s = pp && slots.find((x) => x.sp?.product_id === pp && !taken.has(x.gid) && !offSide(fe, x));
      if (s) { out[fe.id] = s.gid; why[fe.id] = "pick"; taken.set(s.gid, fe.color); }
    }
    for (const fe of fils) {
      if (fe.id in out) continue;
      const s = last[fe.id] && slots.find((x) => x.sp?.id === last[fe.id].spool_id && !offSide(fe, x));
      if (s) { out[fe.id] = s.gid; why[fe.id] = "last"; if (!taken.has(s.gid)) taken.set(s.gid, fe.color); }
    }
    for (const fe of fils) if (!(fe.id in out)) for (const s of slots) {
      const d = sameType(fe.type, s.type) && !offSide(fe, s) ? dist(fe.color, s.color) : 99;
      if (d <= RP_TOL) pairs.push([(last[fe.id] && s.sp && s.sp.product_id === last[fe.id].product_id ? -1 : d) + (s.sp ? 0 : 0.01)    // a tie: the slot with a known spool
        - (fe.fid && s.fid === fe.fid ? 0.5 : 0), fe, s]);      // and the same filament line as in the file
    }
    pairs.sort((a, b) => a[0] - b[0]);
    for (const pass of [0, 1]) for (const [, fe, s] of pairs) {
      if (fe.id in out || pass === 0 && taken.has(s.gid) && dist(taken.get(s.gid), fe.color) > 3) continue;
      out[fe.id] = s.gid; why[fe.id] = "color"; if (!taken.has(s.gid)) taken.set(s.gid, fe.color);
    }
    return { out, why, last };
  };
  // not in the AMS: a spool of it in the storage or in another printer's AMS (the one of last time first, then the same
  // product, then the closest color)
  const inStore = (fe, lt) => allSpools().filter((sp) => (sp.ams_slot ? sp.printer_id && sp.printer_id !== st.printer : sp.slot_id) && sp.status !== "empty" && sameType(fe.type, lineMat(sp.line)))
    .map((sp) => ({ sp, d: lt && sp.id === lt.spool_id ? -2 : lt && sp.product_id === lt.product_id ? -1 : dist(fe.color, sp.hex) }))
    .filter((x) => x.d <= RP_TOL).sort((a, b) => a.d - b.d)[0]?.sp;
  // is the filament in the chosen slot enough? The same rule as while printing (main._job_view); nothing when it is
  const rpLeft = (fe) => {
    const p = prn(), fils = pl()?.filaments || [], s = p && slotOf(p, st.slots[fe.id]); if (!s || s.have_g === undefined) return "";
    const on = (gid) => fils.filter((x) => String(st.slots[x.id]) === String(gid)), needs = (gid) => on(gid).reduce((n, x) => n + (x.grams || 0), 0);
    if (on(s.gid)[0] !== fe) return "";      // several filaments from one slot: said once
    if (s.have_g == null) return `<p class="sub rphint rpleft">${esc(L("Remaining amount unknown"))}</p>`;
    const need = needs(s.gid), state = (g) => g >= need * (1 + (SET().tight_pct ?? 15) / 100) + 5 ? "" : g + (s.slack || 0) >= need ? "tight" : "short";
    if (!state(s.have_g)) return "";
    const left = s.low ? L("spool almost empty") : L(s.weighed ? "{0} left on the spool (weighed)" : "approx. {0} left on the spool", fmtW(s.have_g));
    const more = (s.same || []).map((g) => slotOf(p, g)).filter((o) => o?.have_g > needs(o.gid));      // the AMS goes on with the same filament there
    const how = state(s.have_g + more.reduce((n, o) => n + o.have_g - needs(o.gid), 0)), names = more.map((o) => traySlot(o.name, p.id)).join(", "), then = names ? ` · ${L("then {0}", names)}` : "";
    if (!how) return `<p class="sub rphint rpleft">${esc(left + then)}</p>`;
    const cur = traySpool(p, s), spare = cur && allSpools().find((x) => x.product_id === cur.product_id && x.id !== cur.id && x.in_cabinet && x.status === "stored");
    return `<p class="rphint rpleft warnc"><span>${inIcon("alert")} ${esc(L(how === "tight" ? "Tight: {0}" : s.weighed ? "Not enough: {0}" : "Probably not enough: {0}", left) + then)}</span>${s.low && how === "tight"
      ? `<span class="sub rpalt">${esc(L("The AMS measures only roughly here. Weigh the spool to be sure."))}</span>` : ""}${spare
      ? `<span class="sub rpalt">${esc(L("Spare:"))} <span class="nobr">${esc(spare.slot_id)}</span></span>` : ""}</p>`;
  };
  // a spool PixxelSpool does not know lies in the slot (no Bambu tag): it is assigned right here. Of the chosen slot, or, when nothing
  // suits, of every such slot of this printer (also one the printer has no material for: it cannot be chosen yet)
  const rpUnknown = (fe) => {
    const p = prn(), s = p && slotOf(p, st.slots[fe.id]); if (!p) return "";
    const free = (overview?.ams || []).filter((t) => t.printer === p.id && t.assignable && !t.spool && !t.reading && (t.type && t.type !== "Empty" || t.occupied === true && !isExt(t)));
    const of = (t) => (pl()?.filaments || []).find((x) => slotOf(p, st.slots[x.id])?.name === t.name);      // the first filament that prints from it
    return free.filter((t) => s ? s.name === t.name && of(t) === fe : !of(t)).map((t) => `<p class="sub rphint"><span>${esc(s
      ? L("PixxelSpool does not know this spool, so nothing is subtracted from it.") : L("In {0} is a spool that is not assigned yet.", traySlot(t.name, p.id)))}</span><button type="button" class="small" data-rpassign="${esc(t.entity)}" data-fe="${fe.id}">${L("Assign spool")}</button></p>`).join("");
  };
  const rpHint = (fe) => rpUnknown(fe) + rpPlace(fe) + rpLeft(fe);
  const rpPlace = (fe) => {
    if (st.slots[fe.id] !== "") return st.why?.[fe.id] === "last" && String(st.auto?.[fe.id]) === String(st.slots[fe.id]) ? `<p class="sub rphint">${esc(L("Same spool as last time"))}</p>` : "";
    if (prn()?.slots.some((s) => offSide(fe, s) && sameType(fe.type, s.type) && dist(fe.color, s.color) <= RP_TOL)) return `<p class="rphint warnc"><span>${inIcon("alert")} ${esc(L("The filament is in an AMS of the other nozzle"))}</span></p>`;
    const lt = st.last[fe.id], sp = inStore(fe, lt);
    const listed = !sp && lt?.product_id && (insights?.shopping?.noted || []).some((x) => x.id === lt.product_id);
    return `<p class="rphint warnc"><span>${inIcon("alert")} ${esc(L("Not in the AMS"))} · ${esc(!sp ? L("Not in stock.") : sp.ams_slot ? L("{0} is in {1}. Put it into the AMS of this printer.", `${sp.line} ${cname(sp)}`, amsWhere(sp))
      : L("{0} lies in {1}. Put it into the AMS.", `${sp.line} ${cname(sp)}`, unbroken(sp.slot_id)))}</span>${prn()?.slots?.length ? `<span class="sub rpalt">${esc(prn().slots.some((s) => !wrongMat(fe, s)) ? L("Or choose another filament from the AMS.")
        : L("The AMS only holds other materials. They need slicing again in Bambu Studio."))}</span>` : ""}${listed
      ? `<span class="sub">${esc(L("It is on your shopping list."))}</span>` : !sp && lt?.product_id ? ` <button class="small" data-rpshop="${lt.product_id}">${esc(L("Put on the shopping list"))}</button>` : ""}</p>`;
  };
  const rpSpool = (fe) => { const p = prn(), s = p && slotOf(p, st.slots[fe.id]); return s ? traySpool(p, s) : rpLoaded(fe, p?.id || st.printer || pre.printerId); };   // the spool a filament prints from
  // without the advanced control no slot is chosen: a loaded spool of this color, of this printer first
  const rpLoaded = (fe, id) => { const ts = fe.product_id ? (overview?.ams || []).filter((t) => t.spool?.product_id === fe.product_id) : []; return (ts.find((t) => t.printer === id) || ts[0])?.spool || null; };
  const msg = dlg.querySelector("[data-rpmsg]"), say = (t, err) => { msg.textContent = t || ""; msg.hidden = !t; msg.className = err ? "msg err" : "sub dnote"; msg.setAttribute("role", err ? "alert" : "status"); if (t) msg.scrollIntoView({ block: "nearest" }); };
  // ARC-3: sent while the dialog stays open; a failure stays in it with everything chosen, for another try
  const send = async () => {
    const p = prn(), fils = pl()?.filaments || [], other = [], twice = new Map(), far = [];
    for (const fe of fils) {
      const s = slotOf(p, st.slots[fe.id]); if (!s) continue;
      if (!sameType(fe.type, s.type)) other.push(`${fe.type} → ${traySlot(s.name, p.id)} (${s.type})`);
      if (offSide(fe, s)) far.push(traySlot(s.name, p.id));
      twice.set(s.gid, [...(twice.get(s.gid) || []), fe]);
    }
    const shared = [...twice].filter(([, fs]) => new Set(fs.map((fe) => fe.color)).size > 1).map(([gid]) => traySlot(slotOf(p, gid).name, p.id));
    if (other.length || shared.length || far.length) {
      const sep = ", ", oth = other.join(sep), shr = shared.join(sep);
      const t = [other.length ? L("Another material than the print file asks for: {0}.", oth) : "",
        shared.length ? L("Several colors print from one slot: {0}.", shr) : "",
        far.length ? `${L("The filament is in an AMS of the other nozzle")}: ${far.join(sep)}.` : ""].filter(Boolean).join(" ");
      const was = sig;
      if (!await askConfirm(t, { title: L("Start the print anyway?"), ok: L("Start print"), warn: true })) return false;
      if (sig !== was) { say(L("The AMS changed in the meantime. Check the slots, then start again."), true); return false; }      // what was confirmed is not what would be sent
    }
    st.busy = true; say(L("Sending the file to the printer …"));
    try {
      await api(`api/archive/${sha}/print`, { method: "POST", body: { printer: st.printer, plate: st.plate, slots: st.slots, bed_leveling: st.level, flow: st.flow, timelapse: st.lapse, force: other.length > 0, queue: pre.queue ?? null, mark: st.mark } });
    } catch (e) {
      st.busy = false; say(tr(e.message), true); ready();
      if (closed) toast(tr(e.message), null, 10000);
      return false;
    }
    st.busy = false; say("");
    if (pre.queue != null) loadQueue();
    if (closed) { toast(L("Print started")); loadArchive(); }
    return true;
  };
  // the filament of the file and the one it is printed with, by name: "PLA Matte Black" (an unknown one by its color family)
  const hueName = (c) => { const h = /^#?([0-9a-f]{6})/i.exec(c || ""); return h ? famName(tidyFam(tidyHue("#" + h[1], ""))) : ""; };
  const fileName = (fe) => fe.name ? `${fe.name.line} ${cname(fe.name)}` : `${fe.type} ${hueName(fe.color)}`.trim();
  const slotName = (p, s) => { const sp = traySpool(p, s); return sp ? `${sp.line} ${cname(sp)}` : `${String(s.label || s.type).replace(/^Bambu /, "")} ${hueName(s.color)}`.trim(); };
  const rpWhat = (fe) => {
    const p = prn(), s = p && slotOf(p, st.slots[fe.id]), sp = s && traySpool(p, s), dot = sp ? sw({ ...sp, is_refill: 0 }) : sw(s ? s.color : fe.color), g = `<span class="sub rpg">${esc(gkg(fe.grams))}</span>`;
    const one = (swatch, name, label, cls) => `<span class="rpone ${cls}">${swatch}<span class="rpname">${label ? `<small>${esc(label)}</small>` : ""}<b>${esc(name)}</b></span></span>`;
    const same = !s || (fe.product_id && sp?.product_id ? fe.product_id === sp.product_id : sameType(fe.type, s.type) && dist(fe.color, s.color) <= RP_TOL);
    if (same) return one(dot, s ? slotName(p, s) : fileName(fe), "", "") + g;
    return one(sw(fe.color), fileName(fe), L("In the file"), "rpfrom") + `<span class="rparrow" aria-hidden="true">→</span>` + one(dot, slotName(p, s), L("Replaced by"), "rpto") + g;
  };
  // the picture, or the print in 3D, of the chosen plate
  const shot = dlg.querySelector(".pshot");
  shot.insertAdjacentHTML("afterbegin", `<img data-shotimg alt="${esc(name)}">`);
  { const im = shot.querySelector("[data-shotimg]"); im.onerror = () => { im.hidden = true; }; im.onload = () => { im.hidden = false; }; }      // ARC-11
  // in the colours of the chosen slots
  let shown = "";
  const drawShot = () => {
    const hex = (c) => { const m = /^#?([0-9a-f]{6})/i.exec(c || ""); return m ? "#" + m[1].toUpperCase() : ""; };      // slots report it without # or with the opacity
    const m = (pl()?.filaments || []).map((fe) => [fe.id, hex(fe.color), hex(slotOf(prn(), st.slots[fe.id])?.color) || hex(fe.color)]).filter((x) => x[1]);
    const other = m.some((x) => x[1] !== x[2]) ? m : null, key = JSON.stringify([st.plate, other]);
    if (key === shown) return;
    shown = key;
    const im = shot.querySelector("[data-shotimg]");
    if (other && recolClear(other)) im.dataset.recol = JSON.stringify(other); else im.removeAttribute("data-recol");
    im.src = plateImg(sha, st.plate, true);
    bind3d(shot, st, `api/archive/${sha}/toolpath?plate=${st.plate}`, other);
  };
  const draw = () => {
    const p = prn(), plate = pl(), auto = autoPick(p, plate?.filaments || []);
    st.auto = auto.out; st.why = auto.why; st.last = auto.last;
    for (const fe of plate?.filaments || []) {
      if (!(fe.id in st.slots)) st.slots[fe.id] = auto.out[fe.id] ?? "";
      if (p && wrongMat(fe, slotOf(p, st.slots[fe.id]))) { st.slots[fe.id] = ""; st.manual.delete(fe.id); }      // also when the spool in the chosen slot was changed
    }
    drawShot();
    // ARC-4: the reason of the chosen printer, else of the one the file was sliced for, not of the first one
    const fit = plan.printers.find((x) => x.id === (st.printer || pre.printerId) && x.why) || plan.printers.find((x) => x.why && x.why !== "Sliced for another printer model") || plan.printers[0];
    const why = !plan.printers.length ? L("No printer is set up.") : !p ? tr(fit.why) : "";
    // the archived file: cost of its last print, how often and when (from the archive list, when it is loaded)
    const arc = (arcData?.files || []).find((x) => x.sha === sha);
    // printers that decide themselves whether to calibrate again: "Auto", as in Bambu Studio
    const calMode = (k, label) => sel(label, `<select data-rp="${k}" aria-label="${esc(label)}">${[["auto", L("Auto")], ["on", L("On")], ["off", L("Off")]].map(([v, t]) =>
      `<option value="${v}"${st[k] === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`);
    const sel = (label, html) => `<div class="drow rpsel"><dt>${label}</dt><dd>${html}</dd></div>`;
    // AR-HOOK advanced control: the printer cannot print yet (e.g. advanced control / developer mode missing).
    // advancedMissingCard(printer, ctx) – from the advanced-control guide, when it exists – may return its own card
    // (HTML) for that printer; without it (or when it gives "") the reason stays a note as before. Start print stays off.
    toQueue(!p && !pre.queue && fit?.why === "Not while the printer is printing");
    const blocked = !p && plan.printers.length ? plan.printers.find((x) => x.id === st.printer) || fit : null;
    const adv = blocked && typeof advancedMissingCard === "function" ? advancedMissingCard(blocked, { sha, plan, dlg, okBtn }) || "" : "";
    body.innerHTML = `<p class="sub rpline">${esc([String(plan.model || "").replace(/^Bambu Lab /, ""), nozLabel(plan.nozzles), arc?.prints ? Lp(arc.prints, "printed once", "printed {0} times") : "", arc?.last ? dateShort(arc.last) : ""].filter(Boolean).join(" · "))}</p>
      ${detTiles(detTile(L("Usage"), plate ? gkg(plate.grams) : "–", { foot: plate?.minutes ? esc(fmtMin(plate.minutes)) : "" }),
        costTile(arc, plate, rpSpool))}
      ${detList([
        plan.printers.length > 1 ? sel(L("Printer"), `<select data-rp="printer" aria-label="${esc(L("Printer"))}">${plan.printers.map((x) => `<option value="${esc(x.id)}"${x.why && !advBlocked(x) ? " disabled" : ""}${x.id === (st.printer || fit.id) ? " selected" : ""}>${esc(x.name)}${x.why && !advBlocked(x) && x.id !== (st.printer || fit.id) ? " – " + esc(tr(x.why)) : ""}</option>`).join("")}</select>`)
          : plan.printers.length ? detRow(L("Printer"), esc(plan.printers[0].name)) : "",
        plates.length > 1 ? sel(L("Plate"), `<select data-rp="plate" aria-label="${esc(L("Plate"))}">${plates.map((x) => `<option value="${x.plate}"${x.plate === st.plate ? " selected" : ""}>${esc(L("Plate {0}", x.plate))} · ${esc(gkg(x.grams))}</option>`).join("")}</select>`) : "",
        markRow(sha, arc || markOf(sha)), designRows(plan.design),
      ])}
      ${!why && plan.model && !p.model ? `<p class="sub dnote">${esc(L("PixxelSpool does not know the model of this printer: check that the file was sliced for it."))}</p>` : ""}
      ${why ? adv || `<p class="sub dnote">${esc(why)}${fit?.why === "Not while the printer is printing" && !pre.queue ? ". " + esc(L("In the queue it is up as soon as the printer is free.")) : ""}${plan.printers.length ? "" : ` <a href="#" data-rpaddpr>${esc(L("Add printer"))}</a>`}</p>` : `<h4 class="rsec">${L("Filaments")}</h4>
      <dl class="dlist rpfils">${(plate?.filaments || []).map((fe) => `<div class="drow rpfil${st.slots[fe.id] === "" ? " rpmiss" : ""}" data-rpfil="${fe.id}"><dt data-rpwhat="${fe.id}">${rpWhat(fe)}</dt><dd>
        <select data-rpslot="${fe.id}" aria-label="${esc(L("Slot"))}"><option value="">${L("Choose slot")}</option>${slotOpts(p, fe)}</select></dd>${rpHint(fe)}</div>`).join("")}</dl>
      ${detList([
        ...(p.auto ? [calMode("level", L("Bed leveling")), calMode("flow", L("Flow dynamics"))]
          : [`<div class="drow tglrow"><label class="tgl"><input type="checkbox" role="switch" data-rp="level"${st.level !== "off" ? " checked" : ""} aria-label="${esc(L("Bed leveling"))}"><span class="tglui" aria-hidden="true"></span>${L("Bed leveling")}</label></div>`]),
        `<div class="drow tglrow"><label class="tgl"><input type="checkbox" role="switch" data-rp="lapse"${st.lapse ? " checked" : ""} aria-label="${esc(L("Timelapse"))}"><span class="tglui" aria-hidden="true"></span>${L("Timelapse")}</label></div>`,
      ])}
      <label class="check rpempty"><input type="checkbox" data-rp="empty"${st.empty ? " checked" : ""}> ${L("The build plate is empty")}</label>`}`;
    ready();
  };
  // drawn anew in one movement: what is below the filaments slides to its new place, what they showed fades out. The window keeps its height
  const rpSoft = (redraw) => {
    const box = dlg.querySelector(".reprint"), card = () => body.querySelector(".rpfils"), parts = () => [...body.children].flatMap((x) => (x === card() ? [x, ...x.children] : [x])), tops = (l) => l.map((x) => x.getBoundingClientRect().top);
    const was = tops(parts()), old = card(), r = old?.getBoundingClientRect(), copy = old && stillCopy(old), y = dlg.scrollTop;
    box.style.minHeight = box.getBoundingClientRect().height + "px"; redraw(); dlg.scrollTop = y;
    const list = parts(), now = tops(list), at = list.indexOf(card()); if (CALM.matches || !copy || at < 0) return;
    const b = body.getBoundingClientRect(), by = now.map((t, i) => (was[i] ?? t) - t);
    if (was.length === now.length) list.forEach((x, i) => { const d = by[i] - (x.parentElement === card() ? by[at] : 0); if (Math.abs(d) > 1) x.animate([{ transform: `translateY(${d}px)` }, { transform: "translateY(0px)" }], motion.C.soft); });
    copy.setAttribute("aria-hidden", "true"); copy.style.cssText += `;position:absolute;margin:0;pointer-events:none;left:${r.left - b.left}px;top:${r.top - b.top}px;width:${r.width}px;height:${r.height}px;box-sizing:border-box`;
    body.style.position = "relative"; body.append(copy);
    copy.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 130, easing: "ease-out", fill: "both" }).onfinish = () => copy.remove();
    card().animate([{ opacity: 0 }, { opacity: 1 }], { duration: 240, delay: 90, easing: "ease-out", fill: "backwards" });
  };
  // the spool was assigned: its slot is chosen for this filament as soon as the printer names its material (control.send_slot)
  const rpAssign = async (b) => {
    const fe = (pl()?.filaments || []).find((x) => String(x.id) === b.dataset.fe), pid = st.printer, t = (overview?.ams || []).find((x) => x.entity === b.dataset.rpassign && x.printer === pid); if (!t || !fe) return;
    const fits = (c) => sameType(fe.type, lineMat(c.line)), by = (a, c) => a.chip - c.chip || fits(c) - fits(a) || dist(fe.color, a.hex) - dist(fe.color, c.hex);
    await assignTray(t, { sort: (l) => l.map((c) => ({ ...c, same: fits(c) })).sort(by), done: async (sp) => {
      if (closed || st.printer !== pid) return;
      // the window stays as it is until all is known (the spool, its material and color at the printer), then it changes once
      const no = wrongMat(fe, { type: lineMat(sp.line) });      // it cannot print this: then it does not stand for the filament of the file either
      if (!no) pre.prefer = { ...pre.prefer, [fe.id]: sp.product_id }; st.manual.delete(fe.id); st.told = true; ready();
      const btn = body.querySelector(`[data-rpassign="${b.dataset.rpassign}"][data-fe="${fe.id}"]`); if (btn) { btn.disabled = true; btn.textContent = L("Taking it over …"); btn.setAttribute("role", "status"); }
      const there = (i = 99) => { const p = plan.printers.find((x) => x.id === pid), s = p?.slots?.find((x) => x.name === t.name); return !!s && s.product_id === sp.product_id && wrongMat(fe, s) === no && (i > 8 || traySpool(p, s)?.id === sp.id && dist(s.color, sp.hex) < 5); };
      for (let i = 0; i < 25 && !closed && st.printer === pid; i++) { await new Promise((r) => setTimeout(r, 400)); await onAms(); if (there(i) || !prn()) break; }      // it prints or is off: nothing to wait for, the window says so
      st.told = null; if (closed) return;
      rpSoft(amsNew);
      if (st.printer === pid && prn() && (no || !there())) { st.late = String(fe.id); say(sameType(fe.type, lineMat(sp.line)) ? L("The printer has not taken over the spool yet. Set its material at the printer.") : L("The spool is assigned, but this print needs {0}.", fe.type), true); } else say("");
    } });
  };
  body.onclick = async (e) => {      // RM: "Put on the shopping list" of a filament that is not in stock
    const as = e.target.closest("[data-rpassign]"); if (as) { e.stopPropagation(); return rpAssign(as); }
    if (e.target.closest("[data-rpaddpr]")) {      // no printer yet: the dialog closes, the printer form opens
      e.preventDefault(); closeWins(); openOpt("bambutool"); $("#bbAdd").click(); return;
    }
    const b = e.target.closest("[data-rpshop]"); if (!b) return;
    b.disabled = true;
    try { insights = await api("api/shoplist", { method: "POST", body: { product_id: +b.dataset.rpshop, on: true } }); drawInsights(); toast(L("On the shopping list"));
      b.replaceWith(Object.assign(document.createElement("span"), { className: "sub", textContent: L("It is on your shopping list.") })); }
    catch (err) { b.disabled = false; toast(tr(err.message)); }
  };
  body.onchange = (e) => {
    const t = e.target, k = t.dataset.rp;
    if (k === "printer" || k === "plate") { dlg.querySelector(".reprint").style.minHeight = ""; if (st.late) { st.late = null; say(""); } }
    if (k === "printer") { st.printer = t.value; st.empty = false; st.level = st.flow = "auto"; st.slots = {}; st.manual.clear(); return draw(); }
    if (k === "plate") { st.plate = +t.value; st.slots = {}; st.manual.clear(); return draw(); }
    if (k === "level" || k === "flow") st[k] = t.type === "checkbox" ? t.checked ? "on" : "off" : t.value; else if (k === "lapse") st.lapse = t.checked; else if (k === "empty") { st.empty = t.checked; st.mark = prn()?.mark; }
    else if (t.dataset.rpslot) {
      const id = t.dataset.rpslot;
      st.slots[id] = t.value === "" ? "" : +t.value; st.manual.add(+id); drawShot();
      for (const x of pl()?.filaments || []) {      // all of them: what is left counts for every filament from a slot
        const r = body.querySelector(`[data-rpfil="${x.id}"]`); if (!r) continue;
        r.querySelectorAll(".rphint").forEach((h) => h.remove()); r.classList.toggle("rpmiss", st.slots[x.id] === ""); r.insertAdjacentHTML("beforeend", rpHint(x));
        r.querySelector("[data-rpwhat]").innerHTML = rpWhat(x);
      }
      body.querySelector(".costtile")?.insertAdjacentHTML("afterend", costTile((arcData?.files || []).find((x) => x.sha === sha), pl(), rpSpool));      // the estimate follows the chosen spool
      body.querySelector(".costtile")?.remove();
    }
    ready();
  };
  draw();
  // RM: the AMS changed (overview refresh): the slots again, the filaments not chosen by hand mapped anew
  // of the others only whether they can print: one of them printing uses up filament all the time, that changes nothing here
  const rpSig = () => JSON.stringify([plan.printers.map((x) => x.id === st.printer ? x : { ...x, slots: 0 }), (overview?.ams || []).map((t) => [t.printer, t.name, t.spool?.id])]);
  let sig = rpSig();
  const onAms = reprintAms = async () => {
    if (closed || st.busy) return;
    let np; try { np = await api(`api/archive/${sha}/plan`); } catch (e) { return; }
    if (closed || st.busy) return;
    plan.printers = prsOf(np.printers); plan.last = np.last;
    if (st.empty && prn()?.mark !== st.mark) st.empty = false;      // something was printed since: it was said about the build plate before that
    if (!st.told && rpSig() !== sig) amsNew();
  };
  const amsNew = () => {
    sig = rpSig();
    if (!plan.printers.some((x) => x.id === st.printer)) st.printer = plan.printers.find((x) => !x.why)?.id || "";      // none was free when the window opened
    for (const k of Object.keys(st.slots)) if (!st.manual.has(+k) || !slotOf(prn(), st.slots[k])) { delete st.slots[k]; st.manual.delete(+k); }
    const at = body.contains(document.activeElement) && document.activeElement; draw();
    if (at) winAgain(at)?.focus({ preventScroll: true });
  };
  const v = await pr; closed = true;
  if (reprintAms === onAms) reprintAms = null;
  st.v3d?.dispose();
  if (v === "dl") { downloadArchived(sha); return true; }
  if (v === "q") return queueAdd({ ...plan, sha }, { plate: st.plate, prefer: { ...pre.prefer,      // the filaments chosen by hand stay chosen
    ...Object.fromEntries([...st.manual].map((id) => [id, traySpool(prn(), slotOf(prn(), st.slots[id]) || {})?.product_id]).filter((x) => x[1])) } });
  if (v === "rm") return removeArchived(sha, name);
  if (v !== true) return st.busy;      // closed while the file is on its way to the printer: it is used
  toast(L("Print started")); loadArchive();
  return true;
}
