// Devices and connections, Bambu Lab printers
// ------------------------------------------------------------ direct printer connection (Bambu Lab MQTT)
// Printers: list with on/off, edit and remove; the form adds a new one or edits one (bbEdit = "new" or id).
let bbCfg = { printers: [] }, bbEdit = null;
async function loadBambuCfg() {
  try { bbCfg = await api("api/bambu/config"); } catch (e) { return; }
  drawBambuCfg();
}
// how a printer stands, in a few words of its own instead of the error of the network (that one is in the log):
// {k: ok | off (not there, nothing is broken) | bad (it answers, but does not let PixxelSpool in) | wait | none (switched off here), t, help}
function bbState(p) {
  const st = p.state || {}, d = String(st.detail || "");
  if (!p.on) return { k: "none", t: L("Not in use") };
  if (st.status === "connected") return { k: "ok", t: L("Printer connected") };
  if (st.status !== "error" && !st.offline) return { k: "wait", t: L("Connecting …") };
  if (st.offline) return { k: "off", t: L("Not reachable"), again: true, help: [st.seen ? L("last seen {0}", seenAt(st.seen)) : "",
    L("Is it switched on? Then PixxelSpool connects by itself."),
    L("If not: is it in the same network, and does it still have this address? You find it in the printer's network settings.")] };
  if (/^Printer at .+ not reachable/.test(d)) return { k: "bad", t: L("Connection refused"), again: true,
    help: [L("There is a device at this address, but it does not accept the connection."), L("Perhaps the printer has a new address. You find it in the printer's network settings.")] };
  if (d === "Wrong access code" || d === "Access code rejected") return { k: "bad", t: L("Wrong access code"),
    help: [L("The code on the printer may have changed. You find it in the printer's network settings."), L("Enter it here under “Edit”.")] };
  if (d === "No response from the printer") return { k: "bad", t: L("No answer"), again: true,
    help: [L("The printer is there, but it does not answer. Switching it off and on again often helps.")] };
  if (d === "PixxelSpool does not understand what the printer reports") return { k: "bad", t: L("State unknown"), help: [L("PixxelSpool does not understand what the printer reports")] };
  return { k: "bad", t: L("Not connected"), again: true, help: [tr(d)] };
}
// its sign: a shape for each state, not only a color
const BBSIGN = { ok: '<circle class="f" cx="8" cy="8" r="7"/><path d="m5 8.2 2.1 2.1 4-4.3"/>', off: '<circle cx="8" cy="8" r="6"/><path d="M3.8 3.8l8.4 8.4"/>',
  bad: '<path class="f" d="M8 1.5 15.2 14.2H.8z"/><path d="M8 6v3.6M8 11.9h.01"/>', wait: '<circle cx="8" cy="8" r="6" stroke-dasharray="2.5 2.2"/>', none: '<circle cx="8" cy="8" r="6"/>' };
const bbSign = (k) => `<svg class="bbsign ${k}" viewBox="0 0 16 16" aria-hidden="true">${BBSIGN[k]}</svg>`;
const bbTry = new Set();        // printers just asked to connect again
const bbHelp = (p, s) => !s.help ? "" : `<div class="bbhelp">${s.help.filter(Boolean).map((t) => `<p>${esc(t)}</p>`).join("")}
  ${s.again ? `<button type="button" class="small" data-bbagain${bbTry.has(p.id) ? " disabled" : ""}>${L(bbTry.has(p.id) ? "Connecting …" : "Connect again")}</button>` : ""}</div>`;
async function bbAgain(pid) {
  if (bbTry.has(pid)) return;
  bbTry.add(pid); drawBambuCfg();
  const now = () => (bbCfg.printers || []).find((p) => p.id === pid);
  try {
    await api(`api/bambu/printers/${encodeURIComponent(pid)}/on`, { method: "POST", body: { on: true } });      // switched on again: its connection starts anew at once
    for (let i = 0; i < 5 && now()?.state?.status !== "connected"; i++) {
      await new Promise((ok) => setTimeout(ok, 2000));
      bbCfg = await api("api/bambu/config");
    }
    if (now()) toast(now().state?.status === "connected" ? L("Printer connected") : `${now().name}${COLON}${bbState(now()).t}`);
  } catch (e) { toast(tr(e.message)); }
  bbTry.delete(pid); drawBambuCfg(); refresh();
  if (document.activeElement === document.body) [...document.querySelectorAll("#bbList li")].find((li) => li.dataset.pid === pid)?.querySelector("[data-bbagain]")?.focus({ preventScroll: true });
}
const bbOpen = new Set();       // printers unfolded in the options
// ------------------------------------------------------------ Options › Devices and connections: a card per device with its
// picture and how it stands; a tap opens the window with everything about this one device
var devOne = "", wrData = null, haPaired = null;      // devOne: the device the open window shows ("prn:…", "wr:…"), "" all
function devOnly(k) {
  if (devOne === k) return; const was = devOne; devOne = k;
  if (was.startsWith("prn:") || k.startsWith("prn:")) { if (!wiz.open && (bbCfg.printers || []).length) bbEdit = null; $("#bbOut").innerHTML = ""; drawBambuCfg(); }
  $("#readertool").classList.toggle("one", k.startsWith("wr:")); wrOnly();
}
const wrOnly = () => document.querySelectorAll("#wrList [data-wr]").forEach((li) => (li.hidden = devOne.startsWith("wr:") && "wr:" + li.dataset.wr !== devOne));
// in the window of one printer: its plug and whether it can be controlled, each with the way to change it
function devLines(p) {
  const st = SET(), plug = (st.plugs || {})[p.id], pr = (printerData?.printers || []).find((x) => x.id === p.id), on = st.lan_control === true;
  const line = (t, sub, go, label) => `<div class="ordline nowiz"><span>${esc(t)}<small class="ohint">${esc(sub)}</small></span><button type="button" class="small" data-devgo="${go}">${esc(label)}</button></div>`;
  return line(L("Advanced control"), !on ? L("off") : pr?.locked ? L("Developer mode off") : pr?.connected ? L("Can be controlled") : L("Not connected"), "lanopts", L(on ? "Show" : "Set up"))
    + line(L("Printer plug"), plug ? L("assigned") : L("not chosen yet"), "plugsec", L(plug ? "Change" : "Choose"));
}
function drawDevs() {
  const g = $("#devgrid"); if (!g || !overview) return;
  const ps = bbCfg.printers || [], wr = wrData?.readers || [], r = overview.reader || {}, ha = overview.ha || {}, ctl = SET().lan_control === true;
  const card = (k, pic, name, sub, st, cls) => `<button type="button" class="devcard" data-dev="${esc(k)}"><span class="devpic">${pic}</span><span class="devtx"><b>${esc(name)}</b><small>${esc(sub)}</small></span>${st ? `<span class="rtag ${cls}">${esc(st)}</span>` : ""}</button>`;
  const prn = ps.map((p) => { const s = bbState(p), live = (printerData?.printers || []).find((x) => x.id === p.id);
    return card("prn:" + p.id, printerPic(p), p.name, [p.model && p.model !== p.name ? p.model : "", ctl && live?.connected && !live.locked ? L("Can be controlled") : "", (SET().plugs || {})[p.id] ? L("Plug") : ""].filter(Boolean).join(" · ") || L("Printer"),
      s.t, { ok: "ok", bad: "bad" }[s.k] || ""); });
  const wl = wr.map((x) => { if (x.kind === "scale") { const s = scaleState(x); return card("wr:" + x.id, icon("pixxelscale"), x.name, L("Scale and reader"), s.textContent, s.className); }
    if (x.kind === "clock") { const s = clockState(x); return card("wr:" + x.id, icon("pixelclock"), x.name, L("Display"), s.textContent, s.className); }
    return card("wr:" + x.id, icon("nfc"), x.name, [L("Wireless reader"), x.battery != null ? L("Battery {0} %", x.battery) : ""].filter(Boolean).join(" · "),
      x.online ? (x.nfc_missing ? L("NFC module not found") : x.nfc_shaky ? L("Loose contact") : L("online")) : x.asleep ? L("asleep") : L("disconnected"), x.online ? (x.nfc_missing ? "bad" : x.nfc_shaky ? "warn" : "ok") : x.asleep ? "" : "bad"); });
  // a reader on a cable: also without one as long as there is no other, "Options › NFC reader" is where the first one starts
  const ready = r.status === "ready", cable = ready || !wr.some((x) => x.kind !== "clock") ? [card("reader", icon("nfc"), L("NFC reader"), ready ? (r.kind === "pn532" ? "PN532" : L("USB reader")) : L("On a cable or wireless"), ready ? L("ready") : L("not set up"), ready ? "ok" : "")] : [];
  const on = ha.status === "connected", err = ha.status === "error", used = on || err || haPaired;
  const hac = card("ha", icon("home"), "Home Assistant", [on ? L("Sensors and plugs") : "", haPaired ? L("Integration") : ""].filter(Boolean).join(" · ") || L("Climate, plugs, dashboards"), err ? L("Error") : used ? L("connected") : L("not set up"), err ? "bad" : used ? "ok" : "");
  // new in the network (paircard.js): first, with the same card to pair it
  const fresh = pairCard.found().map((d) => card("found:" + d.name, icon(d.ico), d.what, d.sign, L("Newly found"), "new"));
  setHtml(g, fresh.join("") + prn.join("") + cable.join("") + wl.join("") + hac + `<button type="button" class="devcard devnew" data-dev="new"><span class="devpic">${icon("plus")}</span><span class="devtx"><b>${esc(L("Add a device"))}</b><small>${esc(L("Printer, reader, scale or clock"))}</small></span></button>`);
  $("#vpopts").classList.toggle("hostoff", !ps.length);      // no printer yet: nothing to stand in for
}
$("#devgrid").addEventListener("click", (e) => { const k = e.target.closest("[data-dev]")?.dataset.dev; if (k) openDev(k); });
document.addEventListener("click", (e) => { const b = e.target.closest("[data-devgo]"); if (b) { closeListDlg(true); openOpt(b.dataset.devgo); } });
function openDev(k) {
  if (k === "new") return addDev();
  if (k.startsWith("found:")) return pairCard.open(k.slice(6));
  if (k === "reader") return openOpt("readertool");
  if (k === "ha") return openOpt(overview?.ha?.status !== "connected" && haPaired ? "haouttool" : "hawin");
  const p = (bbCfg.printers || []).find((x) => "prn:" + x.id === k), r = (wrData?.readers || []).find((x) => "wr:" + x.id === k);
  if (!p && !r) return;
  openWin($(p ? "#bambutool" : "#readertool"), undefined, (p || r).name); devOnly(k);
}
async function addDev() {
  const opts = [["printer", "printer", L("Printer"), L("Bambu Lab, in your home network")], ["wreaders", "pixxelscale", L("Wireless reader or PixxelScale"), L("Pair a device or build one")],
    ["ngclock", "pixelclock", L("Pixel clock with AWTRIX NG"), L("TC001 or TC002: scans, scale and prints between its own apps")],
    ["readertool", "nfc", hostKind() === "haapp" ? L("USB reader on the server") : L("Reader on a cable"), L("Found by itself once it is plugged in")]];
  const sh = ordSheet(L("Add a device"), "", `<div class="scaleat devadd">${opts.map(([k, i, t, s]) => `<button type="button" data-add="${k}"><span class="sapic">${icon(i)}</span><span><b>${esc(t)}</b><small>${esc(s)}</small></span></button>`).join("")}</div>`, "", "devadddlg");
  sh.wrap.onclick = (e) => {
    const b = e.target.closest("[data-add]"); if (!b) return;
    sh.close(null); const k = b.dataset.add;
    if (k === "ngclock") return addNgClock();
    if (k !== "printer") return openOpt(k === "readertool" && hostKind() === "haapp" ? "srvreader" : k);
    openWin($("#bambutool"), undefined, L("Add printer")); devOnly("prn:"); $("#bbAdd").click();
  };
}
function drawBambuCfg() {
  const all = bbCfg.printers || [], ps = devOne.startsWith("prn:") && !wiz.open ? all.filter((p) => "prn:" + p.id === devOne) : all;
  drawDevs();
  if (!all.length && !bbEdit) bbEdit = "new";
  $("#bbList").innerHTML = ps.map((p) => { const s = bbState(p); return `<li data-pid="${esc(p.id)}"><details class="ordrow"${bbOpen.has(p.id) || ps.length < all.length || devOne ? " open" : ""}><summary><span class="bbpic">${printerPic(p)}</span><span><b>${esc(p.name)}</b>${p.model && p.model !== p.name ? ` <span class="sub">${esc(p.model)}</span>` : ""}
      <small class="ohint bbst">${bbSign(s.k)}<span>${esc(s.t)}</span><span class="bbip">${esc(p.ip)}</span></small></span>${CHEV}</summary>
      <div class="ordbody">${bbHelp(p, s)}<label class="ordline tgl"><span>${L("Use this printer")}</span><input type="checkbox" role="switch" data-bbon ${p.on ? "checked" : ""}><span class="tglui" aria-hidden="true"></span></label>
      <div class="actions"><button class="small" data-bbedit>${L("Edit")}</button><button class="small" data-bbpic>${L("Change picture")}</button>${p.image ? `<button class="small" data-bbstd>${L("Standard picture")}</button>` : ""}<button class="small danger" data-bbdel>${L("Remove")}</button></div>
      ${p.firmware ? `<div class="ordline nowiz"><span>${L("Firmware")}</span><span class="fwver">${esc(p.firmware.now)}${p.firmware.new ? `<small class="ohint">${esc(L("Newer: {0}", p.firmware.new))}${p.firmware.asof ? " · " + esc(L("as of {0}", dateShort(p.firmware.asof))) : ""}</small>` : ""}</span></div>` : ""}
      ${devLines(p)}<div class="ordline habline nowiz" data-habfor="${esc(p.id)}" hidden></div></div></details></li>`; }).join("");
  $("#bbList").hidden = !ps.length;
  drawHab();
  $("#bbList").querySelectorAll("li").forEach((li) => {
    const p = ps.find((x) => x.id === li.dataset.pid);
    li.querySelector("details").addEventListener("toggle", (e) => e.target.open ? bbOpen.add(p.id) : bbOpen.delete(p.id));
    li.querySelector("[data-bbon]").onchange = async (e) => {
      try { bbCfg = await api(`api/bambu/printers/${encodeURIComponent(p.id)}/on`, { method: "POST", body: { on: e.target.checked } }); } catch (err) { toast(tr(err.message)); }
      setTimeout(loadBambuCfg, 1500); drawBambuCfg(); setTimeout(refresh, 1500);
    };
    const again = li.querySelector("[data-bbagain]"); if (again) again.onclick = () => bbAgain(p.id);
    li.querySelector("[data-bbpic]").onclick = () => pickPrinterPic(p);
    const std = li.querySelector("[data-bbstd]");
    if (std) std.onclick = () => orSay(api(`api/printer/${encodeURIComponent(p.id)}/image`, { method: "DELETE" }).then(async () => { await loadBambuCfg(); loadPrinter(); }));
    li.querySelector("[data-bbedit]").onclick = () => { bbEdit = p.id; $("#bbOut").innerHTML = ""; drawBambuCfg(); fillBbForm(p); };
    li.querySelector("[data-bbdel]").onclick = async () => {
      if (!await askConfirm(L("Remove printer “{0}”? Spools in its AMS are marked to be put back.", p.name), { ok: L("Remove"), danger: true })) return;
      try { bbCfg = await api(`api/bambu/config?printer=${encodeURIComponent(p.id)}`, { method: "DELETE" }); } catch (err) { return toast(tr(err.message)); }
      if (bbEdit === p.id) bbEdit = null;
      if (devOne) closeListDlg();
      drawBambuCfg(); refresh(); loadPrinter(); toast(L("Removed"));
    };
  });
  $("#bbForm").hidden = !bbEdit;
  $("#bbAddRow").hidden = !!bbEdit || !!devOne;
  $("#bbCancel").hidden = !all.length;
  $("#bbFormTitle").textContent = bbEdit === "new" ? (all.length ? L("Add another printer") : L("Set up printer")) : L("Edit printer");
}
// where the printer shows the three values. The menus differ: touch display (H2, X1, X2D, P2S …), the small display of
// the P1 and the one of the A1 (wiki.bambulab.com: find-sn, enable-lan-mode). The serial number tells the model.
const BB_FAM = { touch: "H2 · X1 · P2S", p1: "P1P · P1S", a1: "A1 · A1 mini" };
const bbFamOf = (sn) => { const s = String(sn || "").trim().slice(0, 3).toUpperCase(); return /^01[PS]$/.test(s) ? "p1" : /^(030|039|26A)$/.test(s) ? "a1" : /^(00M|00W|03W|094|31B|093|239|32X|331|20P|22E)$/.test(s) ? "touch" : ""; };
let bbFam = "";
// the ⓘ at the IP address, access code and serial number: first the model, then the way through its menu (data-bb: net or sn)
IHELP_FILL.bb = (b) => {
  const way = (...p) => p.map((x) => `<b>${x}</b>`).join(`<i aria-hidden="true">›</i>`), set = L("Settings"), k = b.dataset.bb;
  const hex = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8 20 7.4v9.2l-8 4.6-8-4.6V7.4z"/><circle cx="12" cy="12" r="3.2"/></svg>`;
  const W = {
    touch: { net: way(hex, set, L("LAN Only")), sn: way(hex, set, L("Device and Serial Number")), note: L("Also for X2D, H3C and P3C. On an X1 with older firmware: {0} › “Network” and “General”.", hex) },
    p1: { net: way(hex, "WLAN"), sn: way(hex, L("Device")), note: k === "sn" ? L("With older firmware the serial number is at the very bottom of the settings.") : "" },
    a1: { net: way(set, L("LAN Only Mode")), sn: way(set, L("Device")), note: L("Scroll down in the settings. Also for the A2L.") } }[bbFam];
  return `<div class="bbwhere"><span class="bbwq">${L("Which printer do you have?")}</span>
    <div class="seg on-always" role="group">${Object.entries(BB_FAM).map(([f, v]) => `<button type="button" data-bbfam="${f}" class="${f === bbFam ? "on" : ""}" aria-pressed="${f === bbFam}">${v}</button>`).join("")}</div>
    ${W ? `<span class="bbwq bbon">${L("On the printer’s display:")}</span><div class="bbway">${W[k]}</div>${W.note ? `<p class="sub">${W.note}</p>` : ""}
      ${k === "net" ? `<p class="sub">${L("Only read the values there. The “LAN Only” switch can normally stay off: switched on, it disconnects the printer from Bambu Handy and the cloud.")}</p>` : ""}`
    : `<p class="sub">${L("Then you see here where its display shows the value.")}</p>`}</div>`;
};
document.addEventListener("click", (e) => {
  const b = e.target.closest("#ihelpPop [data-bbfam]"); if (!b || !ihelpAt) return;
  bbFam = b.dataset.bbfam; $("#ihelpPop .ihfill").innerHTML = IHELP_FILL.bb(ihelpAt); ihelpPlace();
});
$("#bbSerial").addEventListener("input", (e) => { bbFam = bbFamOf(e.target.value) || bbFam; });
function fillBbForm(p) {
  bbFam = bbFamOf(p?.serial);
  $("#bbName").value = p?.name || ""; $("#bbIp").value = p?.ip || ""; $("#bbSerial").value = p?.serial || ""; $("#bbCode").value = "";
  $("#bbCode").placeholder = p?.has_code ? L("unchanged") : L("8 characters");
}
// refresh the list when a printer's connection state changed (overview updates come often)
let bbSig = "";
function drawBambuInfo() {
  const sig = JSON.stringify((overview?.printers || []).map((p) => [p.id, p.status, p.detail]));
  if (sig === bbSig) return;
  bbSig = sig;
  if (view === "tools" || document.body.classList.contains("wizopen")) loadBambuCfg();
}
$("#bbAdd").onclick = () => { bbEdit = "new"; $("#bbOut").innerHTML = ""; fillBbForm(null); drawBambuCfg(); $("#bbName").focus(); };
$("#bbCancel").onclick = () => { bbEdit = null; drawBambuCfg(); };
$("#bbSave").onclick = async () => {
  const b = $("#bbSave"); b.disabled = true; b.textContent = L("Connecting …"); $("#bbOut").innerHTML = "";
  try {
    const r = await api("api/bambu/config", { method: "PUT", body: { id: bbEdit === "new" ? null : bbEdit, name: $("#bbName").value,
      ip: $("#bbIp").value, serial: $("#bbSerial").value, code: $("#bbCode").value } });
    $("#bbCode").value = ""; toast(L("Printer connected"));
    const s = r.summary || {}, j = s.job || {};
    const noz = String(s.nozzle || "").replace("stainless_steel", L("stainless steel")).replace("hardened_steel", L("hardened steel"));
    $("#bbOut").innerHTML = `<p class="sub">✓ ${s.ams_units ? L("Connected. {0} AMS with {1} slots", s.ams_units, s.trays || 0) : L("Printer connected")}${noz ? ` · ${L("Nozzle")} ${esc(noz)}` : ""}${j.name ? ` · ${esc(j.name)}` : ""}</p>`;
    bbEdit = null; bbCfg = { printers: r.printers }; drawBambuCfg(); setTimeout(loadBambuCfg, 2000); setTimeout(loadPrinter, 2500);
  } catch (e) {      // "… not reachable (No route to host)": the words of the system in brackets help nobody here, the log has them
    const ip = $("#bbIp").value.trim(), why = ip && e.message.includes(ip) ? e.message.replace(/\s*\([^()]*\)$/, "") : e.message;
    $("#bbOut").innerHTML = `<p class="sub"><b>${L("Not connected:")}</b> ${esc(why)}</p>`;
  }
  b.disabled = false; b.textContent = L("Test connection and save");
  // what came out stands under the button: on an iPhone that is below the edge of the setup, and it looked as if nothing had happened
  $("#bbOut").scrollIntoView({ block: "nearest", behavior: CALM.matches ? "auto" : "smooth" });
};
fillBbForm(null);
loadBambuCfg();

