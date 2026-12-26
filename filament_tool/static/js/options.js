// Options: categories, search, opening a section
// ------------------------------------------------------------ options: categories, search, collapsible sections
const TOOL_ICONS = {
  manualtool: "plus", spoolmantool: "download", brandtool: "tag", batchtool: "scan", audittool: "check", labeltool: "label",
  prnopts: "printer", arcopts: "archive", lanopts: "sliders", vpopts: "vprinter", remotetool: "remote", pushtool: "bell",
  layouttool: "grid", intool: "scan", ordertidy: "list", contstool: "can", airtool: "drop", drytool: "heat", msgsec: "printer", pushkinds: "phone",
  unittool: "ruler", movetool: "motion", updopts: "refresh", spacetool: "server", warntool: "spool", viewtool: "contrast", todaytool: "eye", scantool: "sound", langtool: "globe", helptool: "info",
  backuptool: "backup", offsitetool: "nas", authtool: "lock", updatetool: "download", logtool: "terminal", systool: "power", resettool: "trash",
  abouttool: "heart", softtool: "code", legaltool: "file", privtool: "shield", usedtool: "empty",
};
$("#donatebtn")?.addEventListener("click", () => showDonate(false));
document.querySelectorAll("#tools [data-ico], #shop [data-ico]").forEach((el) => { if (el.classList.contains("ico")) el.innerHTML = icon(el.dataset.ico); });
document.querySelectorAll("#tools .optcat > .tool").forEach((tool) => {
  const h = tool.querySelector(":scope > h3");
  if (!h || tool.parentElement.querySelectorAll(":scope > .tool").length === 1) return;   // alone in its category: always open
  if (tool.classList.contains("nofold")) {   // always open, but with the same icon in the title
    h.classList.add("otitlerow");
    const t = document.createElement("span"); t.className = "otitle";
    while (h.firstChild) t.append(h.firstChild);
    h.append(t); h.insertAdjacentHTML("afterbegin", `<span class="oico">${icon(TOOL_ICONS[tool.id])}</span>`);
    if (h.dataset.t) { t.dataset.t = h.dataset.t; delete h.dataset.t; }
    const help = tool.querySelector(":scope > .cornerq"); if (help) h.append(help);
    return;
  }
  const body = document.createElement("div"); body.className = "foldbody";
  while (h.nextSibling) body.append(h.nextSibling);
  tool.append(body);
  tool.classList.add("foldbox", "optfold");
  h.classList.add("fold");
  const title = document.createElement("span"); title.className = "otitle"; title.tabIndex = 0; title.setAttribute("role", "button"); title.dataset.key = "";
  while (h.firstChild) title.append(h.firstChild);
  h.insertAdjacentHTML("afterbegin", `<span class="oico">${icon(TOOL_ICONS[tool.id])}</span>`);
  h.append(title);
  h.insertAdjacentHTML("beforeend", `<span class="sub foldsum"></span><span class="chev" aria-hidden="true">›</span>`);
  // a "?" of the section sits in its header next to the chevron: there it stays put while the content folds
  const help = body.querySelector(":scope > .cornerq"); if (help) h.lastElementChild.before(help);
  // keep data-t on the title so translation still applies
  if (h.dataset.t) { title.dataset.t = h.dataset.t; delete h.dataset.t; }
  h.onclick = () => { const on = !tool.classList.contains("open"); foldTo(tool, on);
    if (on && tool.id === "logtool") loadLogs();
    if (on && tool.id === "usedtool") loadUsedUp();
    if (on && tool.id === "softtool") loadSoft();
    if (on && tool.id === "systool") loadSystem(); };
});
// a folding section right above one that is always open ends its group: round corners below, a gap after it
document.querySelectorAll("#tools .optcat > .tool.optfold + .tool.nofold").forEach((t) => t.previousElementSibling.classList.add("foldend"));
// other words people look for; the search finds the section by them, they are shown nowhere
const OPT_WORDS = () => ({ intool: L("bulk inventory, stocktaking"), labeltool: L("stickers, QR codes"), pushtool: L("notifications, messages, phone"), pushkinds: L("notifications, messages, phone"),
  hatool: L("electricity price, power"), viewtool: L("dark mode, night mode, theme"), scantool: L("volume, tone, mute"), movetool: L("animations"), authtool: L("password, sign in, login"),
  remotetool: L("on the go, internet, VPN"), spacetool: L("memory, storage space, cache"), systool: L("shut down, switch off") });
const optWord = (id, q) => (OPT_WORDS()[id] || "").toLowerCase().includes(q);
let optCat = "stock";
function drawOptNav() {
  // .osh: a short name for the row of chips on small screens, so that all six fit without swiping
  const short = { alerts: L("Alerts"), devices: L("Devices") };
  $("#optnav").innerHTML = [...document.querySelectorAll("#tools .optcat")].map((c) => { const t = c.querySelector("h2").textContent, s = short[c.dataset.cat] || t;
    return `<button data-cat="${c.dataset.cat}" class="${c.dataset.cat === optCat ? "on" : ""}">${icon(c.dataset.ico)}<span class="ofu">${esc(t)}</span><span class="osh">${esc(s)}</span></button>`; }).join("");
  $("#optnav").querySelectorAll("button").forEach((b) => (b.onclick = () => { optCat = b.dataset.cat; $("#optq").value = ""; filterOpts(); window.scrollTo(0, 0); }));
}
// Search: matches section titles, descriptions, labels and button texts across all categories.
function filterOpts() {
  const q = $("#optq").value.trim().toLowerCase();
  document.body.classList.toggle("optsearching", !!q);
  let hits = 0;
  document.querySelectorAll("#tools .optcat").forEach((c) => {
    let any = false;
    c.querySelectorAll(":scope > .tool").forEach((t) => {
      const hit = !t.classList.contains("hostoff") && (!q || (t.id === "softtool" ? t.querySelector("h3") : t).textContent.replaceAll("\u00ad", "").toLowerCase().includes(q) || optWord(t.id, q) || [...t.querySelectorAll("[placeholder]")].some((i) => i.placeholder.toLowerCase().includes(q)));
      t.hidden = !hit; any = any || hit; if (hit && q) hits++;
    });
    c.hidden = q ? !any : c.dataset.cat !== optCat;
  });
  const more = optElse(q);
  $("#optnone").hidden = !q || hits + more > 0;
  // a single hit opens right away
  if (q && hits === 1 && !more) document.querySelector("#tools .optcat:not([hidden]) > .tool:not([hidden])")?.classList.add("open");
  $("#optnav").querySelectorAll("button").forEach((b) => b.classList.toggle("on", !q && b.dataset.cat === optCat));
  // phones: keep the active chip visible in the scrolling row
  chipInView($("#optnav")); chipFade($("#optnav"));
  if (optCat === "system" && !q) loadSysCards();
}
$("#optq").oninput = filterOpts;
$("#optq").onkeydown = (e) => { if (e.key === "Escape") { $("#optq").value = ""; filterOpts(); } };
// entering Options: every section starts collapsed, search cleared
function resetOpts() {
  document.querySelectorAll("#tools .tool.optfold").forEach((t) => t.classList.remove("open"));
  $("#optq").value = ""; drawOptNav(); filterOpts();
}
// a window of the options or of the page "Shopping" (.optwin), with a row of chips when it has several parts (.wintab)
function winTab(w, tab) {
  const ts = [...w.querySelectorAll(".wintab")]; if (!ts.length) return;
  tab = tab && ts.includes(tab) ? tab : ts[0];
  let bar = w.querySelector(".wintabs");
  if (!bar) { bar = Object.assign(document.createElement("div"), { className: "seg-chips wintabs" }); bar.setAttribute("role", "radiogroup"); bar.setAttribute("aria-label", L("Show")); ts[0].before(bar); }
  bar.innerHTML = ts.map((t) => `<button type="button" role="radio" aria-checked="${t === tab}" class="${t === tab ? "on" : ""}" data-wt="${t.id}">${esc(L(t.dataset.tab))}</button>`).join("");
  bar.querySelectorAll("[data-wt]").forEach((b) => (b.onclick = () => { if (b.classList.contains("on")) return; winTab(w, document.getElementById(b.dataset.wt)); fadeView(document.getElementById(b.dataset.wt)); }));
  ts.forEach((t) => (t.hidden = t !== tab));
  // a narrow phone: the chosen tab comes into view, and what does not fit fades out at that side
  const edge = () => { bar.classList.toggle("cutl", bar.scrollLeft > 4); bar.classList.toggle("cutr", bar.scrollLeft + bar.clientWidth < bar.scrollWidth - 4); };
  bar.onscroll = edge; setTimeout(() => { chipInView(bar); edge(); }, 60);
}
function openWin(w, t = w, title = "") {
  const shop = ["shopset", "credwin"].includes(w.id), home = shop ? "shop" : "tools";
  if (view !== home) showView(home);
  if (!shop) { optCat = w.closest(".optcat")?.dataset.cat || optCat; $("#optq").value = ""; drawOptNav(); filterOpts(); }
  if (w.id === "spacetool") loadCache();
  if (w.id === "manualtool") { manFor(); drawMan(); }
  if (w.id === "readertool") findWreaders($("#wrAuto"), { quiet: true });
  winTab(w, t.closest(".wintab"));
  const fold = t !== w && t.querySelector(":scope > .readerhelp"); if (fold) fold.open = true;
  openListDlg(w.id, title);
  if (t !== w && !t.matches(".wintab")) requestAnimationFrame(() => t.scrollIntoView({ block: "center" }));
}
// what the search of the options finds in those windows and on the page "Shopping": a row each, it opens there
const OPT_ELSE = [["bambutool", "printer"], ["readertool", "nfc"], ["hatool", "home"], ["haouttool", "home"], ["ordertool", "truck"], ["shopping", "list"], ["suptool", "store"], ["parttool", "wrench"], ["manualtool", "plus"], ["backuptool", "backup"], ["authtool", "lock"], ["remotetool", "remote"], ["spacetool", "server"], ["ordset", "gear"], ["mintool", "alert"], ["pricetool", "cash"], ["bulktool", "cash"], ["credwin", "tag"]];
function optElse(q) {
  const box = $("#optelse"), name = (t) => t.dataset.tab ? L(t.dataset.tab) : t.dataset.shpage || t.id === "shopping" ? document.querySelector(`#shoptabs [data-shp="${t.dataset.shpage || "list"}"]`)?.firstChild.textContent : t.querySelector("h3")?.textContent || "";
  const hits = !q ? [] : OPT_ELSE.filter(([id]) => { const t = document.getElementById(id); return !t.classList.contains("hostoff") && (name(t) + " " + t.textContent + " " + (t.closest(".optwin")?.querySelector("h3").textContent || "")).toLowerCase().includes(q) || optWord(id, q) || [...t.querySelectorAll("[placeholder]")].some((i) => i.placeholder.toLowerCase().includes(q)); });
  box.hidden = !hits.length;
  setHtml(box, hits.map(([id, ico]) => { const t = document.getElementById(id), shop = !!t.closest("#shop") || ["shopset", "credwin"].includes(t.closest(".optwin")?.id), w = t.closest(".optwin");
    return `<button type="button" class="optgo" data-optgo="${id}"><span class="oico">${icon(ico)}</span><span class="grow"><b>${esc(name(t))}</b><small class="sub">${esc(shop ? L("Shopping") : t.classList.contains("wintab") ? w.querySelector("h3").textContent : t.closest(".optcat")?.querySelector("h2").textContent || "")}</small></span>${CHEV}</button>`; }).join(""));
  return hits.length;
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-optgo]"); if (b) openOpt(b.dataset.optgo); });
// lists above and in the section may still be on their way when it is jumped to: it stays at the top until they are there, or until somebody moves the page
function optHold(t) {
  optHold.end?.();
  const cat = t.closest(".optcat"); if (!cat || !window.ResizeObserver) return;
  const stop = new AbortController(), seen = new ResizeObserver(() => view === "tools" && t.isConnected ? t.scrollIntoView({ block: "start" }) : optHold.end?.());
  optHold.end = () => { stop.abort(); seen.disconnect(); clearTimeout(timer); optHold.end = null; };
  const timer = setTimeout(() => optHold.end?.(), 2500);
  for (const ev of ["wheel", "touchstart", "pointerdown", "keydown"]) addEventListener(ev, () => optHold.end?.(), { signal: stop.signal, passive: true, capture: true });
  seen.observe(cat);
}
// jump to one section (e.g. from a notification): its category, opened and scrolled into view
function openOpt(id) {
  const t = document.getElementById(id);
  if (!t) return;
  const pg = t.closest("[data-shpage]"); if (pg) return shopGo(pg.dataset.shpage);
  const w = t.closest(".optwin"); if (w) return openWin(w, t);
  showView("tools");
  optCat = t.closest(".optcat")?.dataset.cat || optCat; drawOptNav(); filterOpts();
  (t.closest(".tool") || t).classList.add("open"); t.scrollIntoView({ block: "start" }); optHold(t);      // also a part of a section, e.g. the network backup
  if (id === "logtool") loadLogs();
  if (id === "systool") loadSystem();
  if (id === "vpopt") openVp();       // the notice "add the certificate again": the steps
}
resetOpts();

