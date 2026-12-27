// Guide for the advanced control
// ------------------------------------------------------------ advanced control: wizard step, guide, card (WZ)
// what the printer settings are called and where they are: Bambu Lab wiki, "How to enable Developer Mode" and
// "How to enable LAN Mode" (wiki.bambulab.com/en/knowledge-sharing/…); what LAN-only mode and developer mode cost:
// the same pages and "Third-party Integration with Bambu Lab Products" (wiki.bambulab.com/en/software/third-party-integration)
const ADV_WHY = ["Turn on advanced control in the options first", "The printer allows this only in LAN-only mode with developer mode"];
const advBlocked = (x) => ADV_WHY.includes(x?.why) || advPwWhy(x?.why);      // only advanced control (or its password) is missing: the printer can be chosen
const ADV_WIKI = "https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode";
// the wiki's groups: A series, P series (P1P/P1S), and "H2 series/P2S" with the X series (same screens); others: the wiki
const advGroup = (m) => {
  m = String(m || "").replace(/^Bambu Lab\s*/i, "").trim();
  return !m ? "" : /^A1( mini)?$/i.test(m) ? "a" : /^P1[PS]$/i.test(m) ? "p1" : /^(X1( Carbon|C|E)?|H2[DSC]( Pro)?|P2S)$/i.test(m) ? "hx" : "other";
};
// a printer as PixxelSpool knows it (id, or a printer / plan entry of the print archive)
function advPrinter(x) {
  const ps = printerData?.printers || [], id = typeof x === "string" ? x : x?.id, p = id ? ps.find((q) => q.id === id) : null;
  if (p) return { id: p.id, name: p.printer_name || p.model || p.id, model: p.model || "", locked: !!p.locked, connected: !!p.connected };
  return x && typeof x === "object" ? { id: x.id, name: x.name || x.model || "", model: x.model || "", locked: x.why === ADV_WHY[1] } : null;
}
// The one text about advanced control, for the setup assistant, the options, the guide and the question when switching it on:
// what it adds and what changes for it. Only what it really unlocks (ctl_printer, printfiles, planned, CTL_HA); watching,
// the camera, the AMS slots and the light work without it.
const ADV_PIC = {
  cloud: '<path d="M8 6.6A6 6 0 0 1 18.6 10a4 4 0 0 1 1.7 7M16.5 18H7A5 5 0 0 1 6 8.2M4 4l16.5 16.5"/>',
  again: '<path d="M20 12a8 8 0 1 1-2.5-5.8"/><path d="M20.5 3.5v4.3h-4.3M10.5 9.2v5.6l4.6-2.8z"/>',
  queue: '<path d="M4 6h9M4 11h5.5M4 16h4"/><circle cx="16" cy="15" r="5"/><path d="M16 12.5V15l1.8 1.2"/>',
  sofa: ICONS.sliders,
  ams: ICONS.ams,
  ha: '<path d="M4 11.3a2 2 0 0 1 .7-1.5l6-5.2a2 2 0 0 1 2.6 0l6 5.2a2 2 0 0 1 .7 1.5V18a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 18z"/><path d="M12.8 9.5 9.8 13.5h4.4l-3 4"/>',
  phone: ICONS.phone,
  globe: ICONS.remote,
  studio: '<rect x="3" y="4" width="18" height="12.5" rx="2.5"/><path d="M8.5 20.5h7M12 16.5v4"/>',
  shield: ICONS.shield + '<path d="M12 8v4.5M12 15.6h.01"/>',
};
const advPic = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ADV_PIC[k]}</svg>`;
const advGains = () => [
  ["cloud", L("Without the cloud"), L("No account needed. Works without internet, too.")],
  ["again", L("Print again"), L("Straight from the archive, without Bambu Studio.")],
  ["queue", L("Queue"), L("Prints start at the time you want, freshly dried if you like.")],
  ["sofa", L("All from the sofa"), L("Pause, speed, temperatures, axes, calibration, skipping parts.")],
  ["ams", L("AMS under control"), L("Load, unload, dry and read slots again.")],
  ["ha", L("With Home Assistant"), L("Pause from your dashboard, start the next print with a button.")]];
const advChanges = () => [
  ["phone", L("Bambu Handy no longer works with this printer. You have PixxelSpool on your phone instead.")],
  ["globe", hostKind() === "haapp" ? L("On the go you reach your printer through Home Assistant.") : L("On the go you reach your printer through PixxelSpool's remote access or Home Assistant.")],
  ["studio", L("In Bambu Studio you connect the printer once more, with its IP address and access code.")],
  ["shield", L("In developer mode any program in your home network can control it with the access code.")]];
const advGainsHtml = () => `<ul class="advtiles">${advGains().map(([k, b, t]) => `<li>${advPic(k)}<b>${esc(b)}</b><span>${esc(t)}</span></li>`).join("")}</ul>`;
const advChangesHtml = () => `<h4 class="advh">${esc(L("What changes"))}</h4>
    <ul class="advchg">${advChanges().map(([k, t]) => `<li>${advPic(k)}<span>${esc(t)}</span></li>`).join("")}</ul>
    <details class="advmore"><summary>${esc(L("The details"))}</summary>
      <p><b>${esc(L("LAN-only mode"))}</b> ${esc(L("The printer no longer connects to Bambu Cloud. Bambu Lab's print history and starting prints through the cloud are not available."))}</p>
      <p><b>${esc(L("Developer mode"))}</b> ${esc(L("Bambu Lab's authorization check is off. The printer shows a risk notice you have to accept: Bambu Lab means this mode for advanced users who take care of the printer's security themselves. You use it at your own risk."))}</p>
      <p><b>${esc(L("And back"))}</b> ${esc(L("Turn off both modes on the printer, and Bambu Handy and the cloud work as before."))}</p>
      <p><b>${esc(L("Without advanced control"))}</b> ${esc(L("You still see everything: prints, camera, AMS and usage. The light can be switched, too."))}</p>
      ${advWiki()}</details>`;
const advWiki = () => `<p class="sub advsrc">${esc(L("Source:"))} <a href="${ADV_WIKI}" target="_blank" rel="noopener">Bambu Lab Wiki</a></p>`;
const advOnLine = () => `<p class="advon">${icoSvg("tick")}${esc(L("Advanced control is on."))}</p>`;
function advWizBody() {
  return `${advGainsHtml()}
    ${advChangesHtml()}
    ${SET().lan_control === true ? advOnLine() : `<div class="actions advact"><button type="button" class="primary" data-advguide>${esc(L("Show me how"))}</button></div>`}`;
}
// After an update, once, for whoever has not turned it on (news.py, "adv"): the same gains, what stays as it is, and in one line
// what it costs. The guide behind the button names all of it
const advKeeps = () => [L("Camera"), L("Live in 3D"), L("Notifications"), L("Timelapses"), L("Print archive"), L("Remote access")];
async function advPitch(n, seen) {
  const ring = '<circle class="advr0" r="46"/><circle class="advr1" r="46" pathLength="100"/>', spots = [["again", -122, -34], ["queue", -74, 46], ["ams", -186, 30], ["sofa", 122, -34], ["ha", 74, 46], ["phone", 186, 30]];
  const pic = `<div class="advhero" aria-hidden="true"><svg viewBox="-230 -92 460 184">${ring}<g class="advprn" transform="translate(-27 -27) scale(2.25)">${ICONS.printer}</g>
    ${spots.map(([k, x, y], i) => `<g transform="translate(${x} ${y})"><g class="advbub" style="--i:${i}"><circle r="24"/><g transform="translate(-12 -12)">${ADV_PIC[k]}</g></g></g>`).join("")}</svg></div>`;
  const v = await ask(`${pic}<div class="advpitch"><h3>${esc(L(n.title))}</h3><p class="advlead">${esc(L(n.text))}</p>${advGainsHtml()}
    <h4 class="advh">${esc(L("And all this stays"))}</h4><ul class="advkeeps">${advKeeps().map((t) => `<li>${icoSvg("tick")}${esc(t)}</li>`).join("")}</ul>
    <p class="sub">${esc(L("The printer then runs without Bambu Cloud and Bambu Handy. You can switch back at any time."))}</p></div>`,
    { block: true, noCancel: true, keep: true, cls: "advpitchdlg", ok: L("Show me how"), extra: [{ label: L("Not now"), value: "no" }] });
  await seen?.();
  if (v === true) showAdvancedGuide();
}
// Options › Advanced control: the same text below the switch; once it is on, folded away
function drawAdvInfo() {
  const box = $("#advinfo"); if (!box) return;
  const on = SET().lan_control === true, was = box.querySelector(".advall"), h = advGainsHtml() + advChangesHtml();
  if (box.dataset.sig === on + LANG + h.length) return;
  box.dataset.sig = on + LANG + h.length;
  box.innerHTML = on ? `<details class="advall"${was?.open ? " open" : ""}><summary>${esc(L("What it can do and what changes"))}</summary>${h}</details>` : h;
}
// where LAN-only mode is on the printer (wiki, see above), for the risk question behind the option and its printer list
const advPath = (m) => ({ a: "Settings › LAN Only Mode", p1: "Settings › WLAN › LAN Only Mode", hx: "Settings › LAN Only" })[advGroup(m)] || L("Settings › LAN Only (on some models under WLAN)");
function advPathLines() {
  const ps = printerData?.printers || [], by = new Map();
  ps.forEach((p) => { const k = advPath(p.model); by.set(k, [...(by.get(k) || []), p.model || p.printer_name || p.id]); });
  if (by.size < 2) return esc(L("On the printer: {0}, then developer mode.", [...by.keys()][0] || advPath("")));
  const sep = ", ";
  return [...by].map(([k, ms]) => esc(L("{0}: {1}, then developer mode.", [...new Set(ms)].join(sep), k))).join("<br>");
}
// the guide: per printer model where LAN-only mode and developer mode are on the printer, then the option here
const ADV_STEPS = {
  a: () => [L("On the printer screen tap Settings and scroll to “LAN Only Mode” (page 3)."), L("Turn on “LAN Only Mode”. The switch turns green."),
    L("Turn on “Developer Mode”, read the notice, tick the confirmation and tap “Enable”.")],
  p1: () => [L("On the printer open Settings › WLAN."), L("Select “LAN Only Mode” and confirm with “Yes”. It then shows ON."),
    L("Scroll down to “Developer Mode”, select it and read the notice to the end, then select “Enable”. It then shows ON.")],
  hx: () => [L("On the printer screen open Settings on the left, then Settings › “LAN Only”."), L("Turn on LAN Only mode. Whether you also turn on LAN mode liveview is up to you."),
    L("Turn on “Developer Mode”, read the notice and risk warning, tick the confirmation and tap “Enable Developer Mode”. The switch turns green.")],
  other: () => [L("On the printer open the settings and look for “LAN Only” (on some models under WLAN)."), L("Turn on LAN Only mode, then “Developer Mode”, and accept the notice.")],
};
const ADV_MODELS = [["a", "A1 / A1 mini"], ["p1", "P1P / P1S"], ["hx", "X1 / H2 / P2S"], ["other", ""]];
async function showAdvancedGuide(printer) {
  const ps = printerData?.printers || [];
  const p = advPrinter(printer) || (ps.length === 1 ? advPrinter(ps[0].id) : null);
  const st = { g: advGroup(p?.model) || (!p && ps.length ? advGroup(ps[0].model) : "") || "", go: false };
  const inWiz = () => { try { return wiz.open; } catch (e) { return false; } };
  const steps = () => {
    const on = SET().lan_control === true, n = (i, t) => `<li><span class="bhn">${i}</span><div><p>${t}</p></div></li>`;
    const prn = st.g ? (ADV_STEPS[st.g] || ADV_STEPS.other)() : [];
    const studio = L("Bambu Studio: connect the printer again with its access code (Device › printer list). The printer shows the code where you turned on LAN Only mode.");
    const opt = on ? `${advOnLine()}${p?.locked ? `<p class="sub">${esc(L("{0} still refuses commands: check developer mode on the printer.", p.name))}</p>` : ""}`
      : `<p>${esc(L("Options › Devices and connections › Advanced control: turn it on and confirm."))}</p><div class="actions"><button type="button" class="primary" data-advopt>${esc(inWiz() ? L("Turn on advanced control") : L("Open this option"))}</button></div>`;
    return !st.g ? `<p class="sub">${esc(L("Choose your printer model first."))}</p>` : `<h4>${esc(L("On the printer"))}</h4>
      <ol class="phsteps">${prn.map((t, i) => n(i + 1, esc(t))).join("")}${st.g === "other" ? `<li class="advwiki"><span class="bhn">i</span><div><p>${esc(L("The exact steps for each model are in Bambu Lab's guide:"))} <a href="${ADV_WIKI}" target="_blank" rel="noopener">Bambu Lab Wiki</a></p></div></li>` : ""}${n(prn.length + 1, esc(studio))}</ol>
      <h4>${esc(L("In PixxelSpool"))}</h4><ol class="phsteps"><li><span class="bhn">${prn.length + 2}</span><div>${opt}</div></li></ol>`;
  };
  const pick = `<label class="optrow advmodel"><span>${esc(p ? p.name : L("Printer model"))}</span><select data-advm aria-label="${esc(L("Printer model"))}">
    ${st.g ? "" : `<option value="">${esc(L("Choose"))}</option>`}${ADV_MODELS.map(([k, t]) => `<option value="${k}"${k === st.g ? " selected" : ""}>${esc(t || L("Other model"))}</option>`).join("")}</select></label>`;
  const pr = ask(`<div class="advguide"><p class="sub">${esc(L("Advanced control needs LAN-only mode and developer mode on the printer."))}</p>
    <div class="advcols"><div class="advcolcost">${advChangesHtml()}</div><div class="advcolsteps">${pick}<div data-advsteps>${steps()}</div></div></div></div>`,
    { block: true, title: L("Turn on advanced control"), cls: "advguidedlg", ok: L("Close"), noCancel: true });
  const dlg = [...document.querySelectorAll(".advguidedlg")].pop();
  dlg.querySelector("[data-advm]").onchange = (e) => { st.g = e.target.value; dlg.querySelector("[data-advsteps]").innerHTML = steps(); };
  dlg.addEventListener("click", (e) => { if (e.target.closest("[data-advopt]")) { st.go = true; dlg.querySelector("[data-dok]").click(); } });
  await pr;
  if (!st.go) return;
  if (inWiz()) {      // the switch itself, with its question about the risks (#lanctl)
    $("#lanctl").checked = true; await $("#lanctl").onchange();
    if ($("#wizadv")) $("#wizadv").innerHTML = advWizBody();
    wizSync(); return;
  }
  // from a dialog (print archive): close it, then the option, highlighted
  closeWins();
  openOpt("lanctl");
  const row = $("#lanctl").closest(".optrow");
  row.scrollIntoView({ block: "center" }); row.classList.remove("advflash"); void row.offsetWidth; row.classList.add("advflash");
}
// the print archive's file dialog when the chosen printer has no advanced control: a calm card instead of "Start print"
// (called by the dialog for the chosen printer that cannot print; ctx: {sha, plan, dlg, okBtn}, not needed here)
function advancedMissingCard(printer, ctx = {}) {
  const why = printer && typeof printer === "object" && "why" in printer ? printer.why : null;
  if (advPwWhy(why)) return `<div class="advcard" role="note"><span class="advico" aria-hidden="true"><svg viewBox="0 0 24 24">${ICONS.lock}</svg></span><div>
    <b>${esc(L("Printing needs an app password"))}</b>
    <p class="sub">${esc(tr(why))}</p>
    <button type="button" class="small" data-pwset>${esc(L("Set password"))}</button></div></div>`;
  const p = advPrinter(printer), off = !!p && (why != null ? ADV_WHY.includes(why) : !lanCtl(p.id));
  if (!off) return "";      // "Start print" is hidden while the card shows (style.css: :has(.advcard))
  const locked = SET().lan_control === true || why === ADV_WHY[1];
  return `<div class="advcard" role="note"><span class="advico" aria-hidden="true"><svg viewBox="0 0 24 24">${ICONS.sliders}</svg></span><div>
    <b>${esc(L("Printing again needs the advanced control"))}</b>
    <p class="sub">${esc(locked ? L("{0} is not in LAN-only mode with developer mode yet.", p.name) : L("With it PixxelSpool sends the file to {0} and starts the print. It is off for now.", p.name))}</p>
    <button type="button" class="small" data-advguide="${esc(p.id || "")}">${esc(L("How to turn it on"))}</button></div></div>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-advguide]"); if (!b) return;
  e.preventDefault(); showAdvancedGuide(b.dataset.advguide || undefined);
});
// the advanced control is on, but the server refuses it without an app password (main._adv_pw_error)
function advPwWhy(why) {
  return why === "Advanced control needs an app password: set one in Options › System first."
    || why === "Advanced control needs an app password, or direct access switched off in the app's configuration in Home Assistant.";
}
function advPwMissing() { return SET().lan_control === true && !!authSt?.needed && !authSt.enabled; }
// "Set password": out of a dialog (print archive) or a card, to Options › System › Password
document.addEventListener("click", (e) => {
  if (!e.target.closest("[data-pwset]")) return;
  e.preventDefault();
  closeWins();
  openOpt("authtool");
});
// the print archive is off (queue, Check 3MF): to its switch in Options › Print archive
document.addEventListener("click", (e) => {
  if (!e.target.closest("[data-arcopt]")) return;
  e.preventDefault();
  closeWins();
  openOpt("arcon");
  const row = $("#arcon").closest(".optrow");
  row.scrollIntoView({ block: "center" }); row.classList.remove("advflash"); void row.offsetWidth; row.classList.add("advflash");
});
