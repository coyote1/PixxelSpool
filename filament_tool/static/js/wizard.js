// Setup wizard
// ------------------------------------------------------------ setup wizard
const wiz = { open: false, i: 0, dir: 1, homes: new Map(), introStop: null };
const WIZICON = {   // the icons of the step headers: names of icons.js, or a drawing of their own
  reader: "nfc", storage: "storage", printer: "printer", ha: "home", phone: "phone", adv: "sliders", home: "home", cloud: "cloud", lock: "lock", globe: "remote",
  privacy: ICONS.shield + '<path d="m9 12 2 2 4-4"/>',
  count: '<path d="M4 20h16M7 20v-6M12 20V6M17 20v-9"/>',
  hidden: '<path d="M4 4l16 16M9.9 5.6A9.6 9.6 0 0 1 12 5.4c5 0 8.3 4 9.5 6.6a13 13 0 0 1-2.7 3.6M6.4 7.4A13.4 13.4 0 0 0 2.5 12c1.2 2.6 4.5 6.6 9.5 6.6 1.6 0 3-.4 4.3-1"/>',
  hand: '<rect x="3" y="7" width="18" height="10" rx="5"/><circle cx="8" cy="12" r="2.3"/>',
};
const wizIco = (ico) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[WIZICON[ico]] || WIZICON[ico]}</svg>`;
const wizHead = (ico, title, text) => `<div class="wizintro"><div class="wizicon">${wizIco(ico)}</div>
  <h2>${title}</h2><p class="sub">${text}</p></div>`;   // title, text already translated
const wizCount = async (on) => { if (SET().count_installs !== on) await saveSettingsQuiet({ count_installs: on }); };
const WIZ = [
  { title: "Welcome", enter: () => {
      $("#wizbody").querySelectorAll("[data-wlang]").forEach((b) => (b.onclick = () => setLang(b.dataset.wlang)));
      $("#wizbody").querySelector("[data-wrestore]").onclick = () => $("#bkrestore").click();
    },
    leave: keepLang,
    next: "Let's go",
    html: () => `<div class="wizwelcome"><img class="hero" src="static/icon-512.png?v=5" alt="">
      <h1>${L("Welcome to PixxelSpool")}</h1><div class="wizby">by pixxelhoff</div>
      <div class="seg on-always wizlang">${LANG_NAMES.map(([k, n]) =>
        `<button data-wlang="${k}" class="${k === LANG ? "on" : ""}">${n}</button>`).join("")}</div>
      <p class="sub legal">${L("PixxelSpool is an independent hobby project and is not affiliated with Bambu Lab. “Bambu Lab” is a trademark of its owner. More under Options › About › Legal notice.")}</p>
      <button class="linkbtn wizrestore" data-wrestore>${L("Restore from a backup")}</button></div>` },
  // country and units: a fresh installation gets the guessed country's values at once, so "Next" is already right
  { title: "Country and units", html: () => `${wizHead("globe", L("Where are you at home?"), L("So PixxelSpool shows weights, temperatures, prices and dates the way you are used to."))}
      <div id="wizregion" class="wizregion"></div>
      <details class="wizunits"><summary><b>${L("Units and formats")}</b><span class="sub" id="wizunitsum"></span></summary><div id="wizunits" class="wizregion"></div></details>`,
    enter: async () => {
      const box = $("#wizregion");
      if (!SET().country) {
        const ha = await regionHint(), c = countryGuess(ha);
        try { overview.settings = await api("api/settings", { method: "PUT", body: { country: c, ...regionFor(c, ha) } }); } catch (e) {}
      }
      const both = () => {      // a new country sets the units too
        const u = $("#wizunits"); if (!u) return;
        drawRegion(u, both, "units");
        $("#wizunitsum").textContent = [WUNIT() === "oz" ? "oz" : "g", TUNIT() === "f" ? "°F" : "°C", HOUR12() ? "12 h" : "24 h"].join(" · ");
        wizMore();
      };
      if (box.isConnected) { drawRegion(box, both, "top"); both(); }
    } },
  // the film about the principle (static/film); stopped when the step is left or redrawn
  { title: "How it works", wide: true, html: () => `<div id="wizintro"></div>`,
    enter: () => {
      const h = $("#wizintro"), nx = $("#wiznext");
      h.addEventListener("pi-end", () => { nx.classList.remove("glow"); void nx.offsetWidth; nx.classList.add("glow"); });
      nx.onanimationend = () => nx.classList.remove("glow");
      wiz.introStop = Film.mount(h, "intro");
    }, leave: () => { stopIntro(); $("#wiznext").classList.remove("glow"); } },
  { title: "Privacy", html: () => `${wizHead("privacy", L("Your data stays with you"), L("PixxelSpool runs entirely in your home."))}
      <ul class="wizpoints wizrows">
        <li><i>${wizIco("home")}</i><b>${L("Everything stays local")}</b><span>${{ pi: L("Storage, settings and credentials stay on your Raspberry Pi only. No account, no cloud."), mac: L("Storage, settings and credentials stay on your Mac only. No account, no cloud."),
          windows: L("Storage, settings and credentials stay on your Windows PC only. No account, no cloud."), haapp: L("Storage, settings and credentials stay in your Home Assistant only. No account, no cloud."),
          docker: L("Storage, settings and credentials stay in the Docker volume on your server only. No account, no cloud.") }[hostKind()] || L("Storage, settings and credentials stay on this device only. No account, no cloud.")}</span></li>
        <li><i>${wizIco("hidden")}</i><b>${L("No tracking, no ads")}</b><span>${L("Your storage, your printers and your prints stay with you.")}</span></li>
        <li class="wizcount"><i>${wizIco("count")}</i><b>${L("Count this installation")}<label class="tgl"><input type="checkbox" role="switch" id="wizcount" aria-label="${esc(L("Count this installation"))}"${SET().count_installs === false ? "" : " checked"}><span class="tglui" aria-hidden="true"></span></label></b><span>${L("I'd like to know how many people use PixxelSpool. For that it downloads a tiny file from GitHub once per version. Nothing from your storage is sent.")}</span></li>
        <li><i>${wizIco("cloud")}</i><b>${L("Online only when needed")}</b><span>${hostKind() === "haapp" ? L("You get updates through Home Assistant. With a connected printer PixxelSpool loads the texts for printer error codes from Bambu Lab once a week.")
          : hostKind() === "docker" ? L("PixxelSpool asks GitHub whether there is a new image (you can turn this off). With a connected printer it loads the texts for printer error codes from Bambu Lab once a week.")
          : L("PixxelSpool asks GitHub for updates (you can turn this off). With a connected printer it loads the texts for printer error codes from Bambu Lab once a week.")}</span></li>
        <li><i>${wizIco("hand")}</i><b>${L("Everything else is up to you")}</b><span>${L("Push notifications and remote access stay off until you turn them on.")}</span></li>
      </ul>`,
    // only "Next" is a yes: who goes back or closes the assistant has not agreed to anything. A no is kept either way
    check: async () => { await wizCount($("#wizcount").checked); return true; },
    leave: () => { if ($("#wizcount")?.checked === false) wizCount(false); } },
  { title: "Storage", borrow: "#layouttool", wide: true, help: () => $("#cabhelp").click(),
    enter: () => {
      if (!cabDraft) blankCabDraft();      // back from a later step: what was entered stays
      cedOpen = cabDraft?.length === 1 && !cabFilled(cabDraft[0]) ? "c0" : null; drawCabEditor();      // the first one is open at once with its question; else the overview with "Add another storage"
      if (!wiz.cabHelpSeen) { wiz.cabHelpSeen = true; setTimeout(() => WIZ[wiz.i] === WIZ.find((x) => x.borrow === "#layouttool") && $("#cabhelp").click(), 450); }  // the explanation opens by itself the first time
    },
    intro: () => wizHead("storage", L("Set up your storage"), L("Tell PixxelSpool where your spools are. It then knows a slot for each one.")),
    check: async () => {
      if (!cabDraft) return true;
      if (!cabDraft.every(cabFilled)) { await cabMissingAsk(); return false; }
      return applyCabs(true);
    } },   // "Weiter" applies unsaved changes
  { title: "Printer", borrow: "#bambutool", enter: () => loadBambuCfg(),
    ready: () => overview?.bambu?.status === "connected" || !!printerData?.printers?.some((p) => p.connected),
    intro: () => wizHead("printer", L("Connect your printer"), L("PixxelSpool then sees which spool is in which AMS slot, how much is left and whether it is enough for the print.")) },
  { title: "NFC reader", borrow: "#readertool", ready: () => overview?.reader?.status === "ready" || !!overview?.wreaders?.online,
    skipAsk: () => hostKind() === "haapp"
      ? ask(L("PixxelSpool also works with the AMS alone: it recognizes Bambu Lab spools as soon as they go into the AMS. You can pair a wireless reader later under Options › Devices and connections › NFC reader."),
        { title: L("No wireless reader yet?"), ok: L("Not yet"), cancel: L("Back") })
      : ask(L("PixxelSpool also works with the AMS alone: it recognizes Bambu Lab spools as soon as they go into the AMS. An NFC reader is still recommended: place a spool on it and PixxelSpool knows it right away and suggests a place in storage."),
      { title: L("Continue without a reader?"), ok: L("Next"), cancel: L("Back") }), enter: () => { setReaderTest(true); $("#readertool").querySelectorAll("details").forEach((d) => (d.open = false)); }, leave: () => setReaderTest(false),
    intro: () => hostKind() === "haapp" ? wizHead("reader", L("NFC reader"), L("Bambu Lab spools carry an NFC chip. Hold a spool to a wireless reader and PixxelSpool shows you its place right away."))
      : wizHead("reader", L("NFC reader"), L("Bambu Lab spools carry an NFC chip. Hold a spool to the reader and PixxelSpool shows you its place right away.")) },
  // app password (recommended): advanced control and remote access need it. Not in the Home Assistant app (signed in by Home Assistant)
  { title: "Password", not: "haapp", borrow: "#authtool", enter: () => loadAuth(), get next() { return authSt?.enabled ? "Next" : "Later"; },
    intro: () => wizHead("lock", L("App password (recommended)"), L("Without one, anyone in your network can open PixxelSpool. Advanced control and remote access need it.")) },
  // advanced control (optional): what it adds, what changes with LAN-only and developer mode; "Later" goes on (advWizBody)
  { title: "Advanced control", when: () => !!printerData?.printers?.length || !["off", undefined].includes(overview?.bambu?.status), get next() { return SET().lan_control === true ? "Next" : "Later"; },
    wide: true, html: () => `${wizHead("adv", L("Your printer, all in your hands"), `${esc(L("With advanced control you operate it directly in your home network, without a cloud and without an account."))}<small class="advopt">${esc(L("Optional, on or off at any time."))}</small>`)}<div id="wizadv">${advWizBody()}</div>` },
  { title: "Home Assistant", borrow: "#hatool", enter: () => { loadHaCfg(); loadSensors(); },
    // "Next" once connected or address and token are entered; it connects and saves the sensors (no separate save)
    ready: () => overview?.ha?.status === "connected" || !!haCfg?.managed || !!($("#haUrl").value.trim() && $("#haToken").value.trim()),
    check: async () => {
      if (overview?.ha?.status !== "connected" && !haCfg?.managed && !(await connectHa())) return false;
      if (haCfg?.managed && SET().ha_on === false) { if (!await saveSettings({ ha_on: true })) return false; await refresh(); }
      return !$("#climatecfg .climrow") || saveSettings({ ha_poll_seconds: $("#setPoll").value, climate: readClimateCfg() });
    },
    intro: () => wizHead("ha", "Home Assistant", haCfg?.managed
      ? L("Already connected. If you have sensors in your storage, choose them here: PixxelSpool then warns you when it gets too damp.")
      : L("With sensors in your storage PixxelSpool shows temperature and humidity and warns you when it gets too damp.")) },
  // the phone: at home only, or on the go too (then Tailscale is set up right here). Not in the Home Assistant app,
  // there the phone uses Home Assistant's own app (openWizard)
  { title: "Phone", not: "haapp", ready: () => wiz.phone === "home" || (wiz.phone === "away" && (hostKind() === "docker" ? !!wiz.phoneLink && !wiz.phoneLink.local : !!remoteSt?.https)),
    html: () => `${wizHead("phone", L("PixxelSpool on your phone"), L("It opens there like an app. Where do you want to use it?"))}<div id="wizphone"></div>`,
    enter: () => { loadRemote().then(() => {
        if (!wiz.phone && (remoteSt?.https || (hostKind() === "pi" && remoteSt?.installed))) setWizPhone("away"); });      // already set up or chosen in the installer
      drawWizPhone(); },
    leave: () => clearTimeout(drawWizPhone.t) },
  { title: "Finished", next: "Let's go", html: () => {
      const r = overview?.reader || {}, away = !!remoteSt?.https || (wiz.phone === "away" && !!wiz.phoneLink);
      const conn = L("connected"), parts = [      // [set up, name, how]
        [true, L("Storage"), L("ready")],
        [overview?.bambu?.status === "connected", L("Printer"), conn],
        [r.status === "ready" || !!overview?.wreaders?.online, L("Reader"), r.status === "ready" ? L("ready") : L("wireless, connected")],
        [SET().lan_control === true, L("Advanced control"), L("on")],
        [overview?.ha?.status === "connected", "Home Assistant", conn],
        ...(hostKind() === "haapp" ? [] : [[away, L("Remote access"), L("on")]])], later = parts.filter((x) => !x[0]).map((x) => x[1]).join(", ");
      return `<div class="wizdone"><div class="check">${icoSvg("tick")}</div>
        <h2>${L("All set up")}</h2>
        <ul class="wizsum">${parts.filter((x) => x[0]).map(([, label, value]) => `<li><svg class="wizok" viewBox="0 0 24 24" aria-hidden="true">${ICONS.tick}</svg><b>${label}</b><span>${value}</span></li>`).join("")}</ul>
        ${later ? `<p class="sub">${esc(L("Whenever you like, in the options: {0}.", later))}</p>` : ""}</div>`; },
    finish: async () => { await api("api/setup/done", { method: "POST" }); } },
];
// ---- the phone step: "only at home" is just the QR code; "also on the go" leads through Tailscale (install, sign in,
// address), each part opens when the one before is done, then the phone
function setWizPhone(v) { wiz.phone = v; wiz.phoneLink = null; wiz.phoneErr = ""; drawWizPhone(); loadPhoneLink(); if (v === "away") loadRemote(); }
// The phone opens the address (or the app on its home screen) while the setup still stands at this step here. All that is
// left is the summary, so the setup counts as done from now on: otherwise the phone began with "Welcome", step 1
const wizPhoneReady = async () => { if (!SET().setup_done) await api("api/setup/done", { method: "POST" }).catch(() => {}); };
async function loadPhoneLink(addr = "") {
  const v = wiz.phone;
  if (v === "away" && !addr && (hostKind() === "docker" || !remoteSt?.https)) return;
  try { const r = await api("api/phone" + (v === "home" ? "?home=true" : addr ? "?addr=" + encodeURIComponent(addr) : "")); await wizPhoneReady(); if (wiz.phone === v) { wiz.phoneLink = r; wiz.phoneErr = ""; } } catch (e) { if (wiz.phone === v) wiz.phoneErr = tr(e.message); }
  drawWizPhone();
}
const linkify = (t) => esc(t).replace(/https:\/\/[^\s”“,]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener">${u}</a>`);
const TS_GET = { mac: "https://tailscale.com/download/mac", windows: "https://tailscale.com/download/windows", desktop: "https://tailscale.com/download" };
function drawWizPhone() {
  const box = $("#wizphone"); if (!box || !wiz.open) return;
  clearTimeout(drawWizPhone.t);
  const k = hostKind(), r = remoteSt || {}, away = wiz.phone === "away", docker = k === "docker", link = wiz.phoneLink, done = [r.installed, r.state === "Running", r.https];
  const tile = (v, pic, t, sub) => `<button type="button" class="phtile${wiz.phone === v ? " on" : ""}" data-ph="${v}" aria-pressed="${wiz.phone === v}"><svg viewBox="0 0 120 64" aria-hidden="true">${pic}</svg><b>${t}</b><span class="sub">${sub}</span></button>`;
  const phone = (x) => `<rect class="phdev" x="${x}" y="18" width="20" height="36" rx="4.5"/><path class="phln" d="M${x + 8} 49.5h4"/>`;
  const house = (x) => `<path class="phln" d="M${x} 32 ${x + 27} 10l27 22M${x + 6} 28v26h42V28"/>`;
  let h = `<div class="phtiles" role="group">${tile("home", house(33) + phone(50), L("Only at home"), L("In your own Wi-Fi. Nothing else needed."))}${tile("away", house(8) + `<path class="phdash" d="M60 40c8-10 17-10 25 0"/>` + phone(90), L("Also on the go"), L("Safe and free of charge with Tailscale. Takes about five minutes."))}</div>`;
  const err = wiz.phoneErr ? `<p class="uperr">${linkify(wiz.phoneErr)}</p>` : "";
  if (wiz.phone === "home") h += link ? `<div class="phpart">${phoneGuide(link)}<p class="iphnote local">${esc(L("This address only works in your home network (same Wi-Fi). You can set up access on the go later under Options › System › Remote access."))}</p></div>` : err;
  if (away) {
    const cur = docker ? -1 : [...done, false].findIndex((x) => !x);
    const btn = (a, t) => `<div class="actions"><button type="button" class="primary" data-ra="${a}">${L(t)}</button></div>`;
    const part = (i, t, body) => { const st = docker || i === cur ? "now" : i < cur ? "done" : "later";
      return `<li class="${st}"><span class="bhn">${st === "done" ? "✓" : i + 1}</span><div><b>${t}</b>${st === "now" ? body : ""}</div></li>`; };
    const onPhone = `<p class="sub">${L("Get the app Tailscale on your phone and sign in with the same account: {0}", TS_STORES)}</p>
      ${link ? phoneGuide(link) : docker ? "" : err}<p class="iphnote">${esc(L("This address works at home and on the go, as long as Tailscale is switched on on the phone."))}</p>
      ${authSt && !authSt.enabled && !wiz.homes.has("#authtool") ? `<div class="pwhint"><p class="sub">${L("Recommended: set a password. Every device in your Tailscale network (and everyone you share it with) can open PixxelSpool.")}</p><div class="actions"><button type="button" class="small" data-phpw>${L("Set password")}</button></div></div>` : ""}`;
    h += `<p class="sub phintro">${L("Tailscale connects only your own devices with each other, encrypted. Nothing has to be opened on the router. You need a free account, signing in works with Google, Apple, GitHub or Microsoft.")}</p><ol class="phsteps">` + (docker
      ? part(0, L("Set up Tailscale on the server"), dockerTs()) +
        part(1, L("Enter the address"), `<div class="inline phaddr"><input id="phaddr" type="url" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="https://….ts.net" value="${esc(wiz.phoneAddr || (/\.ts\.net$/.test(location.hostname) ? location.origin : ""))}" aria-label="${esc(L("Enter the address"))}"><button type="button" class="primary" data-phaddr>${L("Show QR code")}</button></div>${err}`) +
        (link ? part(2, L("Set up the phone"), onPhone) : "")
      : part(0, L("Install Tailscale"), (k === "pi" ? `<p class="sub">${L("Tailscale is not installed on this Pi yet. Run this once on the Pi in the PixxelSpool folder:")}</p><pre class="cmd">./install.sh --remote</pre>`
          : `<p class="sub">${L("Download it, install it and open it once.")}</p><div class="actions"><a class="btn primary" href="${TS_GET[k] || TS_GET.desktop}" target="_blank" rel="noopener">${L("Download Tailscale")}</a></div>`) + waitLine(L("PixxelSpool notices by itself when it is installed."))) +
        part(1, L("Sign in"), r.state === "Stopped" ? `<p class="sub">${L("Switched off. The sign-in is kept.")}</p>${btn("on", "Turn on")}${err}`
          : r.state === "error" ? `<p class="sub">${esc(tr(r.detail || ""))}</p>${waitLine(L("This page updates by itself."))}`
          : r.auth_url ? `<p class="sub">${L("Now sign in to Tailscale, on this device or via QR code on your phone:")}</p><div class="actions"><a class="btn primary" href="${esc(r.auth_url)}" target="_blank" rel="noopener">${L("Open sign-in link")}</a></div><div class="rqr">${r.qr || ""}</div>${waitLine(L("This page updates by itself after you sign in."))}`
          : `<p class="sub">${L("With a free account, new or existing.")}</p>${btn("login", "Sign in to Tailscale")}${err}`) +
        part(2, L("Turn on the safe address"), r.https_auth ? allowHttps(r) : `<p class="sub">${L("PixxelSpool then gets an encrypted address of its own that only your devices can open.")}</p>${btn("https_on", "Turn on HTTPS address")}${err}`) +
        part(3, L("Set up the phone"), onPhone)) + "</ol>";
  }
  const sig = h; if (box.dataset.sig !== String(sig.length) + sig) {
    const val = $("#phaddr")?.value, y = $("#wizbody").scrollTop;
    box.innerHTML = h; box.dataset.sig = String(sig.length) + sig; if (val && $("#phaddr")) $("#phaddr").value = val;
    $("#wizbody").scrollTop = y;
    box.querySelectorAll("[data-ph]").forEach((b) => (b.onclick = () => wiz.phone !== b.dataset.ph && setWizPhone(b.dataset.ph)));
    box.querySelectorAll("[data-ra]").forEach((b) => (b.onclick = () => remoteAct(b.dataset.ra, b)));
    const a = box.querySelector("[data-phaddr]"); if (a) { a.onclick = () => { wiz.phoneAddr = $("#phaddr").value.trim(); wiz.phoneLink = null; if (wiz.phoneAddr) loadPhoneLink(wiz.phoneAddr); }; $("#phaddr").onkeydown = (e) => e.key === "Enter" && a.click(); }
    const pw = box.querySelector("[data-phpw]"); if (pw) pw.onclick = () => { wizBorrow("#authtool"); $("#authtool").classList.add("open", "phauth"); drawWizPhone(); $("#authtool").scrollIntoView({ block: "center", behavior: "smooth" }); $("#auNew")?.focus({ preventScroll: true }); };
    wizMore();
    // the part that is next comes into view
    const at = wiz.phone + (away && !docker ? [...done, false].findIndex((x) => !x) : "") + !!link;
    if (wiz.phone && box.dataset.at !== at) { box.dataset.at = at; (box.querySelector(docker && link ? ".phsteps > li:last-child" : ".phsteps > li.now") || box.querySelector(".phpart"))?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
  }
  wizSync();
  if (away && !docker) {
    if (r.https && !link) { if (wiz.phoneErr) drawWizPhone.t = setTimeout(loadPhoneLink, 3500); else loadPhoneLink(); }      // no answer: again in a while, not at once
    if (!r.https) drawWizPhone.t = setTimeout(loadRemote, 3500);      // waits for the installation, the sign-in, the permission
  }
}
function wizBorrow(sel) {
  const el = $(sel);
  if (!wiz.homes.has(sel)) { const ph = document.createComment(sel); el.before(ph); wiz.homes.set(sel, ph); }
  if (el.classList.contains("wintab")) el.hidden = false;      // one part of a window: shown whatever was chosen there
  $("#wizbody").append(el);
}
function wizGiveBack() { wiz.homes.forEach((ph, sel) => ph.replaceWith($(sel))); wiz.homes.clear(); }
function stopIntro() { wiz.introStop?.(); wiz.introStop = null; }
// the steps that count here (without a printer there is nothing to control)
const wizSteps = () => WIZ.filter((x, k) => k === wiz.i || !x.when || x.when());
function drawWizard() {
  const st = WIZ[wiz.i], body = $("#wizbody"), shown = wizSteps(), at = shown.indexOf(st);
  stopIntro();
  wizGiveBack();
  $("#wizstep").textContent = L("Step {0} of {1}: {2}", at + 1, shown.length, L(st.title));
  $("#wizdots").innerHTML = shown.map((_, k) => `<span class="${k === at ? "on" : k < at ? "done" : ""}"></span>`).join("");
  $(".wizbox").classList.toggle("first", wiz.i === 0);
  body.innerHTML = st.html ? st.html() : st.intro ? st.intro() : "";
  if (st.borrow) { wizBorrow(st.borrow); $(st.borrow).classList.add("open"); }
  $("#wizback").style.visibility = wiz.i ? "visible" : "hidden";
  $("#wizhelp").hidden = !st.help; $("#wizhelp").onclick = () => st.help?.();      // "?" in the top right corner
  body.classList.toggle("wide", !!st.wide);      // the film and the storages use the whole width
  wizSync();
  st.enter?.();
  body.scrollTop = 0; wizMore(); setTimeout(wizMore, 600);
  wizSlide(body, wiz.dir);
  drawWizTheme();
  if (wiz.open && (!wiz.again || wiz.tour)) wizKeep(wiz.i);
}
// a page loaded again in the middle of the first setup goes on at the same step (refresh in news.js reads it)
// wizFirst: it is the first setup, also when it counts as done from the step for the phone on. The tour still follows then
function wizKeep(i) { try { for (const [k, v] of [["wizStep", String(i)], ["wizFirst", "1"]]) if (i == null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v); } catch (e) {} }
// the new step comes in from its side, one part after the other; the old one leaves first (wizStep)
function wizSlide(body, dir) {
  const parts = [...body.children].flatMap((x) => x.matches(".wizintro, .wizwelcome, .wizdone") ? [...x.children] : x).filter((x) => x.offsetWidth);
  parts.slice(0, 9).forEach((x, i) => {
    motion.run(x, [{ transform: `translateX(${dir < 0 ? -36 : 36}px)` }, { transform: "none" }], motion.S.soft, { delay: i * 28 });
    motion.run(x, [{ opacity: 0 }, { opacity: 1 }], motion.ease(240), { delay: i * 28 });
  });
}
async function wizLeave(dir) {
  const a = motion.run($("#wizbody"), [{ opacity: 1, transform: "none" }, { opacity: 0, transform: `translateX(${dir < 0 ? 20 : -20}px)` }], { duration: 130, easing: "ease-in" }, { fill: "both" });
  if (a) { await a.finished.catch(() => {}); return () => a.cancel(); }
}
// light/dark switch in the wizard's corner; a fresh install looks as the device does
const isDark = () => document.documentElement.dataset.theme === "dark" ||
  (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
function drawWizTheme() {
  const b = $("#wiztheme"), d = isDark();
  b.classList.toggle("dark", d); b.setAttribute("aria-pressed", d ? "true" : "false");
}
$("#wiztheme").onclick = () => switchTheme(() => { setTheme(isDark() ? "light" : "dark"); drawWizTheme(); });
function openWizard(step = 0) {
  wiz.again = !!SET().setup_done;       // once more with the own data: it can be left at any time
  wiz.tour = !wiz.again; try { wiz.tour ||= step > 0 && !!sessionStorage.getItem("wizFirst"); } catch (e) {}
  $("#wizclose").hidden = !wiz.again;
  if (hostKind() === "haapp") for (let k; (k = WIZ.findIndex((x) => x.not === "haapp")) >= 0;) WIZ.splice(k, 1);
  wiz.phone = ""; wiz.phoneLink = null; wiz.phoneErr = "";
  wiz.open = true; wiz.cabHelpSeen = false; wiz.i = Math.max(0, Math.min(WIZ.length - 1, step)); wiz.dir = 1; $("#wizard").hidden = false; document.body.classList.add("wizopen"); drawWizard();
}
function closeWizard(animate = false) {
  wiz.open = false; const w = $("#wizard"); wizKeep(null);
  stopIntro();
  document.body.classList.remove("wizopen");
  if (!animate) { wizGiveBack(); w.hidden = true; return; }
  w.classList.add("closing");                       // fade out over the now visible app, then hide
  setTimeout(() => { w.classList.remove("closing"); w.hidden = true; wizGiveBack(); }, 720);
}
// one step at a time: a second tap on "Next" while a step still checks, asks ("Continue without a reader?") or
// finishes would stack the question again or run the finish twice
let wizBusy = false;
async function wizGo(d, skip) {
  if (wizBusy) return;
  wizBusy = true;
  try { await wizStep(d, skip); } finally { wizBusy = false; }
}
async function wizStep(d, skip) {      // skip: the step is left out, nothing of it is checked or saved
  const st = WIZ[wiz.i];
  if (d > 0 && !skip && st.check && !(await st.check())) return;
  st.leave?.();
  if (d > 0 && st.finish) {
    document.body.classList.add("hintdue");   // the AMS questions wait for the tour and its hint (busyForAsk)
    try { await st.finish(); } catch (e) { document.body.classList.remove("hintdue"); toast(e.message); return; }
    await refresh(); showView("storage"); closeWizard(true); toast(L("PixxelSpool is set up"));
    if (!wiz.tour) { document.body.classList.remove("hintdue"); return; }      // knows the app already: no tour
    setTimeout(() => startTour(true), 900); return;
  }
  const to = wizSteps(), k = to.indexOf(st) + d;
  if (!to[k]) return;
  const shown = await wizLeave(d);
  wiz.dir = d; wiz.i = WIZ.indexOf(to[k]); drawWizard(); shown?.();
}
function wizMore() { const b = $("#wizbody"); b.classList.toggle("more", b.scrollHeight - b.scrollTop - b.clientHeight > 4); b.classList.toggle("less", b.scrollTop > 4); }
$("#wizbody").addEventListener("scroll", wizMore, { passive: true });
$("#wizbody").addEventListener("toggle", () => setTimeout(wizMore, 50), true);   // opened or closed <details>
addEventListener("resize", () => wiz.open && wizMore());
// steps that can be left out offer only one button: "Skip" until the part is set up, then "Next"
function wizSync() {
  if (!wiz.open) return;
  const st = WIZ[wiz.i], ready = st.ready ? st.ready() : true;
  const next = st.ready ? (ready ? "Next" : "Skip") : st.next || "Next";
  $("#wiznext").textContent = L(next);
  $("#wiznext").classList.toggle("quiet", next === "Skip" || next === "Later");      // leaving a step out is not the main thing to do here
  $("#wiznext").dataset.skip = ready ? "" : "1";
}
$("#wiznext").onclick = async () => {
  if (wizBusy) return;
  const skip = !!$("#wiznext").dataset.skip, st = WIZ[wiz.i];
  if (skip && st.skipAsk) {   // e.g. no reader: explain first that one is recommended
    wizBusy = true;
    let go; try { go = await st.skipAsk(); } finally { wizBusy = false; }
    if (!go) return;
  }
  wizGo(1, skip);
};
$("#wizclose").onclick = async () => {
  if (wizBusy) return;
  if ((cabDraft || resDraft) && !await askConfirm(L("Your changes to the storage are not applied yet."), { title: L("Discard the changes?"), ok: L("Discard"), cancel: L("Keep editing") })) return;
  WIZ[wiz.i].leave?.(); cabDraft = resDraft = null; closeWizard(); drawCabEditor(); refresh();
};
$("#wizstep").setAttribute("aria-live", "polite");
$("#wizback").onclick = () => wizGo(-1);
document.addEventListener("keydown", (e) => {      // opened once more from the options: Esc closes it, as every window
  if (e.key === "Escape" && wiz.open && wiz.again && !document.querySelector(".dlgwrap") && !e.defaultPrevented) $("#wizclose").click();
});
$("#wizopen").onclick = () => { closeNav?.(); openWizard(); };
// #192: the running print's name (readable file name, up to two lines): a tap renames it and puts it in a project.
// PixxelSpool remembers both for the file: the statistics take them over, and the same file printed again gets them too
function fitJobNames() {}
async function renameJob(n) {
  const file = n.dataset.file; if (!file) return;
  const cur = n.firstChild?.textContent?.trim() || "";
  const pr = ask(`<p class="sub">${esc(L("Give the print a name you will recognize. If you print the file again, it is already filled in."))}</p>
    <label class="jnfield"><span>${L("Name")}</span><input id="jnname" value="${esc(cur)}" maxlength="120" autocomplete="off"></label>
    <label class="jnfield"><span>${L("Project")}</span><input id="jnproj" value="${esc(n.dataset.project || "")}" maxlength="80" autocomplete="off" placeholder="${esc(L("e.g. Gift for Sam"))}"></label>
    <p class="sub jnfile">${esc(L("File: {0}", file))}</p>`, { block: true, title: L("Name this print"), ok: L("Save") });
  const v = { name: cur, project: n.dataset.project || "" }, ni = $("#jnname"), pi = $("#jnproj");
  if (ni) { ni.oninput = () => (v.name = ni.value); setTimeout(() => ni.select(), 50); }
  if (pi) { pi.oninput = () => (v.project = pi.value); projPick(pi); }
  if (!(await pr)) return;
  try { await api("api/job/name", { method: "POST", body: { file, name: v.name, project: v.project } }); toast(L("Saved")); loadPrinter(); }
  catch (err) { toast(err.message); }
}
document.addEventListener("click", (e) => { const n = e.target.closest(".jobname[data-file]"); if (n && n.dataset.file) renameJob(n); });
document.addEventListener("keydown", (e) => { const n = e.target.closest?.(".jobname[data-file]"); if (n && n.dataset.file && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); renameJob(n); } });
