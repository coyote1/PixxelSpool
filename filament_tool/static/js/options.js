// Options: categories, search, opening a section
// ------------------------------------------------------------ options: categories, search, collapsible sections
// Simple 24px stroke icons (drawn for PixxelSpool), used in the options navigation and section titles.
const ICONS = {
  sound: '<path d="M4 9.5v5h3.4L12 18.5v-13L7.4 9.5z"/><path d="M15.2 9.2a4 4 0 0 1 0 5.6M17.8 6.6a7.6 7.6 0 0 1 0 10.8"/>',
  phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="3"/><path d="M10.5 18.5h3"/>',
  box: '<path d="M11 3.6a2 2 0 0 1 2 0l6.5 3.7a2 2 0 0 1 1 1.7v6a2 2 0 0 1-1 1.7L13 20.4a2 2 0 0 1-2 0l-6.5-3.7a2 2 0 0 1-1-1.7V9a2 2 0 0 1 1-1.7z"/><path d="m4 8.2 8 4.5 8-4.5M12 12.7v7.8"/>',
  printer: '<rect x="3.5" y="3" width="17" height="18" rx="3.5"/><path d="M3.5 7.5h17M12 7.5v3.5M8 16.5h8"/><path d="M10.5 11h3"/>',
  grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
  sliders: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2.5"/><rect x="3" y="13" width="18" height="7" rx="2.5"/><path d="M7 7.5h.01M7 16.5h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
  plus: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
  tag: '<path d="M3.5 11.2V5.5a2 2 0 0 1 2-2h5.7a2 2 0 0 1 1.4.6l7.3 7.3a2 2 0 0 1 0 2.8l-5.7 5.7a2 2 0 0 1-2.8 0l-7.3-7.3a2 2 0 0 1-.6-1.4z"/><path d="M8 8h.01"/>',
  label: '<rect x="3" y="5.5" width="18" height="13" rx="3"/><path d="M6.8 10h4.7M6.8 14h7M16.5 10h.01"/>',
  layers: '<path d="M11.1 3.5a2 2 0 0 1 1.8 0l7.3 3.7a.9.9 0 0 1 0 1.6l-7.3 3.7a2 2 0 0 1-1.8 0L3.8 8.8a.9.9 0 0 1 0-1.6z"/><path d="m3.5 12.5 7.6 3.8a2 2 0 0 0 1.8 0l7.6-3.8M3.5 16.5l7.6 3.8a2 2 0 0 0 1.8 0l7.6-3.8"/>',
  check: '<path d="M9 4.5H7.5a2.5 2.5 0 0 0-2.5 2.5v11.5A2.5 2.5 0 0 0 7.5 21h9a2.5 2.5 0 0 0 2.5-2.5V7a2.5 2.5 0 0 0-2.5-2.5H15"/><rect x="9" y="3" width="6" height="3.5" rx="1.5"/><path d="m9 13.5 2.2 2.2 4-4.4"/>',
  spool: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/>',
  nfc: '<path d="M8.5 9.5a4 4 0 0 1 0 5M12 7.2a8 8 0 0 1 0 9.6M15.5 5a12 12 0 0 1 0 14"/><path d="M5.2 12h.01"/>',
  home: '<path d="M4 11.3a2 2 0 0 1 .7-1.5l6-5.2a2 2 0 0 1 2.6 0l6 5.2a2 2 0 0 1 .7 1.5V18a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 18z"/><path d="M9.5 20.5V16a2.5 2.5 0 0 1 5 0v4.5"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  bell: '<path d="M6 9.5a6 6 0 0 1 12 0c0 3.2.9 4.9 1.7 5.9a1 1 0 0 1-.8 1.6H5.1a1 1 0 0 1-.8-1.6C5.1 14.4 6 12.7 6 9.5z"/><path d="M10 20a2.2 2.2 0 0 0 4 0"/>',
  layout: '<rect x="3.5" y="3.5" width="17" height="17" rx="3.5"/><path d="M3.5 9h17M12 9v11.5"/>',
  alert: '<path d="M10.3 4.3a2 2 0 0 1 3.4 0l7.4 12.7a2 2 0 0 1-1.7 3H4.6a2 2 0 0 1-1.7-3z"/><path d="M12 9.5v4M12 16.6h.01"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  drop: '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
  video: '<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="M15.5 10.6l4.3-2.6c.7-.4 1.5 0 1.5.8v6.4c0 .8-.8 1.2-1.5.8l-4.3-2.6"/>',
  film: '<rect x="3" y="4.5" width="18" height="15" rx="3.5"/><path d="M10 8.800v6.400l5.200-3.200z"/>',
  okay: '<circle cx="12" cy="12" r="9"/><path d="M8 12.4l2.8 2.8L16.2 9.6"/>',
  spark: '<path d="M11 3.5l1.9 5.6 5.6 1.9-5.6 1.9L11 18.5l-1.9-5.6L3.5 11l5.6-1.9z"/><path d="M18.5 16v4.5M16.2 18.2h4.6"/>',
  eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  save: '<path d="M6.5 3.5h8.7a2 2 0 0 1 1.4.6l3.3 3.3a2 2 0 0 1 .6 1.4v8.7a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3v-11a3 3 0 0 1 3-3z"/><path d="M8 3.5v3.5a1 1 0 0 0 1 1h5a1 1 0 0 0 1-1V3.5M7.5 20.5V15A1.5 1.5 0 0 1 9 13.5h6a1.5 1.5 0 0 1 1.5 1.5v5.5"/>',
  cloud: '<path d="M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 19 10a4 4 0 0 1-1 8z"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14-5L4 8M4 4v4h4M4 13a8 8 0 0 0 14 5l2-2M20 20v-4h-4"/>',
  file: '<path d="M8 3h5.2a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V18.5A2.5 2.5 0 0 1 16.5 21h-9A2.5 2.5 0 0 1 5 18.5V6a3 3 0 0 1 3-3z"/><path d="M13.5 3.2V7a1.5 1.5 0 0 0 1.5 1.5h3.8M9 13h6M9 16.5h4"/>',
  power: '<path d="M12 3v9"/><path d="M6.5 7a8 8 0 1 0 11 0"/>',
  pixxelscale: '<circle cx="12" cy="9.2" r="7.2"/><circle cx="12" cy="9.2" r="2.3"/><path d="M10.3 16.3v2.5m3.4-2.5v2.5m-3.4-.2c-2.7.2-4.8.8-4.8 1.5 0 .9 2.9 1.6 6.5 1.6s6.5-.7 6.5-1.6c0-.7-2.1-1.3-4.8-1.5"/>',
  pixelclock: '<rect x="2.5" y="6" width="19" height="10.5" rx="2.6"/><path d="M6.5 20h11M6.6 9.5v3.6M10 9.5v3.6M14 9.5v3.6M17.4 9.5v3.6M12 10.3h.01M12 12.5h.01"/>',
  scale: '<path d="M12 4v16M8 20h8M5 7.5h14"/><path d="M5 7.5 2.5 14a2.7 2.7 0 0 0 5 0zM19 7.5 16.5 14a2.7 2.7 0 0 0 5 0z"/>',
  trash: '<path d="M4 6.5h16M9 6.5V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v1.5M6 6.5l.8 11.7a2.5 2.5 0 0 0 2.5 2.3h5.4a2.5 2.5 0 0 0 2.5-2.3L18 6.5M10 10.5v6M14 10.5v6"/>',
  code: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>',
  wrench: '<path d="M14.6 6.6a1 1 0 0 0 0 1.4l1.4 1.4a1 1 0 0 0 1.4 0l3.4-3.4a5.6 5.6 0 0 1-7.4 7.4l-6.5 6.5a2 2 0 0 1-2.8-2.8l6.5-6.5a5.6 5.6 0 0 1 7.4-7.4z"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m3.8 7.5 7 5a2 2 0 0 0 2.4 0l7-5"/>',
  bug: '<rect x="7" y="7" width="10" height="13" rx="5"/><path d="M12 7V4M9 4l1 3M15 4l-1 3M3 12h4M17 12h4M4 18l3-2M20 18l-3-2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.2 2"/>',
  bulb: '<path d="M9 18h6M10 21h4"/><path d="M8.5 15c-1.6-1.2-2.5-3-2.5-5a6 6 0 0 1 12 0c0 2-.9 3.8-2.5 5z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  upload: '<path d="M12 15.5V4M7.5 8.5 12 4l4.5 4.5"/><path d="M4 15.5v2a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-2"/>',
  cash: '<rect x="2.5" y="6" width="19" height="12" rx="3"/><circle cx="12" cy="12" r="2.6"/><path d="M6 12h.01M18 12h.01"/>',
  truck: '<path d="M4 16.5h-.5A1.5 1.5 0 0 1 2 15V7.5A2 2 0 0 1 4 5.5h8a2 2 0 0 1 2 2v9H8.2M14 9h3.2a2 2 0 0 1 1.6.8l2.3 3a2 2 0 0 1 .4 1.2v1a1.5 1.5 0 0 1-1.5 1.5h-.8M14 16.5h1"/><circle cx="6.1" cy="17" r="2"/><circle cx="17.1" cy="17" r="2"/>',
  scan: '<path d="M4 8.5V7a3 3 0 0 1 3-3h1.5M15.5 4H17a3 3 0 0 1 3 3v1.5M20 15.5V17a3 3 0 0 1-3 3h-1.5M8.5 20H7a3 3 0 0 1-3-3v-1.5"/><path d="M7.5 12h9"/>',
  shelf: '<path d="M4.5 3v18M19.5 3v18M4.5 11.5h15M4.5 19.5h15"/><circle cx="9.5" cy="8.3" r="1.9"/><circle cx="14.5" cy="16.3" r="1.9"/>',
  contrast: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none"/>',
  heat: '<path d="M7 20c-2-3 2-5 0-8s2-5 0-8M12 20c-2-3 2-5 0-8s2-5 0-8M17 20c-2-3 2-5 0-8s2-5 0-8"/>',
  nas: '<rect x="4" y="3.5" width="16" height="11.5" rx="3"/><path d="M8 7.5h8M8 11h.01M12 15v5.5M6 20.5h12"/>',
  terminal: '<rect x="3" y="4" width="18" height="16" rx="3.5"/><path d="m7.5 9 3 3-3 3M12.5 15h4"/>',
  download: '<path d="M12 4v11.5M7.5 11l4.5 4.5 4.5-4.5"/><path d="M4 15.5v2a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-2"/>',
  lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="3"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14.5v2"/>',
  heart: '<path d="M12 20s-7.5-4.6-9.2-9.4A4.9 4.9 0 0 1 12 6.3a4.9 4.9 0 0 1 9.2 4.3C19.5 15.4 12 20 12 20z"/>',
  cup: '<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M17 10.5h1.5a2.5 2.5 0 0 1 0 5H17M8 3.5v2.5M12 3.5v2.5"/>',
  store: '<path d="M5 11.5V18a2.5 2.5 0 0 0 2.5 2.5h9A2.5 2.5 0 0 0 19 18v-6.5"/><path d="M5.2 4.8A2 2 0 0 1 7 3.5h10a2 2 0 0 1 1.8 1.3L20.5 9a2.8 2.8 0 0 1-5.6.2 2.9 2.9 0 0 1-5.8 0A2.8 2.8 0 0 1 3.5 9zM10 20.5V17a2 2 0 0 1 4 0v3.5"/>',
};
const icon = (k) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.info}</svg>`;
const TOOL_ICONS = {
  manualtool: "plus", spoolmantool: "download", brandtool: "tag", batchtool: "scan", audittool: "check", labeltool: "label",
  prnopts: "printer", arcopts: "film", lanopts: "sliders", vpopts: "upload", remotetool: "globe", pushtool: "bell",
  layouttool: "grid", intool: "scan", ordertidy: "list", contstool: "box", airtool: "drop", drytool: "heat", msgsec: "printer", pushkinds: "phone",
  unittool: "scale", movetool: "layers", updopts: "refresh", spacetool: "box", warntool: "spool", viewtool: "contrast", todaytool: "eye", scantool: "sound", langtool: "globe", helptool: "info",
  backuptool: "save", offsitetool: "nas", authtool: "lock", updatetool: "download", logtool: "terminal", systool: "power", resettool: "trash",
  abouttool: "heart", softtool: "layers", legaltool: "file", usedtool: "spool",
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
const OPT_ELSE = [["bambutool", "printer"], ["readertool", "nfc"], ["hatool", "home"], ["haouttool", "home"], ["ordertool", "truck"], ["shopping", "list"], ["suptool", "store"], ["parttool", "box"], ["manualtool", "plus"], ["backuptool", "save"], ["authtool", "lock"], ["remotetool", "globe"], ["spacetool", "box"], ["ordset", "sliders"], ["mintool", "alert"], ["pricetool", "cash"], ["bulktool", "cash"], ["credwin", "tag"]];
function optElse(q) {
  const box = $("#optelse"), name = (t) => t.dataset.tab ? L(t.dataset.tab) : t.dataset.shpage || t.id === "shopping" ? document.querySelector(`#shoptabs [data-shp="${t.dataset.shpage || "list"}"]`)?.firstChild.textContent : t.querySelector("h3")?.textContent || "";
  const hits = !q ? [] : OPT_ELSE.filter(([id]) => { const t = document.getElementById(id); return !t.classList.contains("hostoff") && (name(t) + " " + t.textContent + " " + (t.closest(".optwin")?.querySelector("h3").textContent || "")).toLowerCase().includes(q) || optWord(id, q) || [...t.querySelectorAll("[placeholder]")].some((i) => i.placeholder.toLowerCase().includes(q)); });
  box.hidden = !hits.length;
  setHtml(box, hits.map(([id, ico]) => { const t = document.getElementById(id), shop = !!t.closest("#shop") || ["shopset", "credwin"].includes(t.closest(".optwin")?.id), w = t.closest(".optwin");
    return `<button type="button" class="optgo" data-optgo="${id}"><span class="oico">${icon(ico)}</span><span class="grow"><b>${esc(name(t))}</b><small class="sub">${esc(shop ? L("Shopping") : t.classList.contains("wintab") ? w.querySelector("h3").textContent : t.closest(".optcat")?.querySelector("h2").textContent || "")}</small></span>${CHEV}</button>`; }).join(""));
  return hits.length;
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-optgo]"); if (b) openOpt(b.dataset.optgo); });
// jump to one section (e.g. from a notification): its category, opened and scrolled into view
function openOpt(id) {
  const t = document.getElementById(id);
  if (!t) return;
  const pg = t.closest("[data-shpage]"); if (pg) return shopGo(pg.dataset.shpage);
  const w = t.closest(".optwin"); if (w) return openWin(w, t);
  showView("tools");
  optCat = t.closest(".optcat")?.dataset.cat || optCat; drawOptNav(); filterOpts();
  (t.closest(".tool") || t).classList.add("open"); t.scrollIntoView({ block: "start" });      // also a part of a section, e.g. the network backup
  if (id === "logtool") loadLogs();
  if (id === "systool") loadSystem();
  if (id === "vpopt") openVp();       // the notice "add the certificate again": the steps
}
resetOpts();

