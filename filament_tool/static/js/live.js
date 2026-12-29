// Live updates from the server, scan sounds
// nothing can be scanned right now: what is missing, and the button to it (Options › NFC reader). null when a reader is ready
function readerGap() {
  const r = overview?.reader, w = overview?.wreaders;
  if (!r || r.status === "ready" || w?.online) return null;
  return w?.paired ? { text: L(w.asleep ? "The wireless reader is asleep. Press its button to wake it." : "The wireless reader is offline."), go: L("Show") }
    : { text: L("No NFC reader is connected."), go: L("Set up") };
}
let gapWas = null;
function setReader(r) {
  const el = $("#reader"), cls = hostKind() === "haapp" && ["missing", "starting"].includes(r.status) ? "" : { ready: "ok", disconnected: "bad", missing: "bad" }[r.status] || "";
  el.textContent = L(I18N.en.reader[r.status] || r.status); el.className = `pill ${cls}`; el.title = tr(r.detail || "");
  const wr = overview?.wreaders;
  const bat = wr?.battery != null ? L("Battery {0} %", wr.battery) + (wr.charging ? " · " + L("charging") : "") + (wr.battery_old ? " · " + L("last known value") : "") : "";
  if (wr?.online) {        // a wireless reader is awake: say so, also when a reader on a cable is ready
    if (r.status === "ready") { el.textContent = L("Readers ready"); el.title = [tr(r.detail || ""), L("Wireless reader ready"), bat].filter(Boolean).join(" · "); }
    else { el.textContent = L("Wireless reader ready"); el.title = bat; }
    el.className = "pill ok";
    const miss = wr.nfc_missing || [];   // firmware 0.5.2: awake, but its NFC module does not answer
    if (miss.length) {
      const hint = [miss.join(", ") + COLON + L("NFC module not found"), L("Check the wires to the NFC module (PN532). The reader keeps looking for it.")].join(" · ");
      if (r.status !== "ready" && miss.length >= wr.online) { el.textContent = L("Wireless reader: NFC module not found"); el.className = "pill bad"; el.title = [hint, bat].filter(Boolean).join(" · "); }
      else el.title = [el.title, hint].filter(Boolean).join(" · ");
    } else if (wr.nfc_shaky?.length) {     // firmware 0.5.4: it answers, but with dropouts
      const hint = wr.nfc_shaky.join(", ") + COLON + L("The wires to the NFC module (PN532) have a loose contact.");
      if (r.status !== "ready" && wr.nfc_shaky.length >= wr.online) { el.textContent = L("Wireless reader: loose contact"); el.className = "pill warn"; el.title = [hint, bat].filter(Boolean).join(" · "); }
      else el.title = [el.title, hint].filter(Boolean).join(" · ");
    }
  } else if (wr?.paired && r.status !== "ready") {   // #126: only wireless readers and they sleep: not an error
    el.textContent = L(wr.asleep ? "Wireless reader asleep" : "Wireless reader offline"); el.title = bat;
    el.className = `pill ${wr.asleep ? "warn" : "bad"}`;
  } else if (bat) el.title = [el.title, bat].filter(Boolean).join(" · ");
  // #104: the battery of the wireless reader right in the status (greyed out: last known value while it sleeps)
  if (wr?.battery != null) el.insertAdjacentHTML("beforeend", ` <span class="pbat ${wr.battery_old ? "old" : ""} ${wr.battery <= 20 && !wr.charging ? "low" : ""}">· ${wr.charging ? inIcon("bolt") : ""}${wr.battery} %</span>`);
  if (overview) { overview.reader = { ...overview.reader, ...r }; drawReaderTool(); drawStats(); wizSync(); }
  const gap = readerGap()?.text || "";
  if (gap !== gapWas) { gapWas = gap; if (batch.active) drawBatch(); }
  if (deliv) drawDelivery();
}

// A browser keeps six connections to a server at most over http, and each open page holds one for the live updates: the
// seventh would stay white. So a page that comes to the front tells the others, and those in the background let go of
// theirs until they are looked at again. The last one stays connected: it still beeps for a scan
const pages = window.BroadcastChannel ? new BroadcastChannel("pixxelspool-pages") : null;
let liveNow = null, liveRests = false;
if (pages) pages.onmessage = () => { if (document.hidden && liveNow) { liveNow.close(); liveNow = null; liveRests = true; } };
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  if (liveRests) connectLive(); else if (liveNow) pages?.postMessage("front");
});

// a page left open over midnight (a tablet on the wall): "2 prints today" were yesterday's, also when nothing happens at night
let dayShown = new Date().toDateString();
setInterval(() => { const d = new Date().toDateString(); if (d === dayShown || document.hidden || !overview) return; liveRefresh().then(() => { dayShown = d; dayPages(); }).catch(() => {}); }, 30000);
// "this month", "Today" in the lists: the open page is asked for again, the others are when they are opened
function dayPages() { if (view === "statsview") loadStatsView(); if (view === "shop") loadOrders(); if (view === "print" && prnLog) loadPrnLog(false, true); }

function connectLive() {
  const es = liveNow = new EventSource("api/events"); liveRests = false;
  pages?.postMessage("front");
  es.onmessage = async (m) => {
    const msg = JSON.parse(m.data);
    if (msg.type === "reader") setReader(msg);
    if (msg.type === "halinks") drawHaLinks(true);
    if (msg.type === "newdevices") pairCard.take(msg.devices);
    if (["scan", "readerror", "weighed", "sticker", "autoassign"].includes(msg.type)) pairCard.rest();
    if (msg.type === "wreaders") {
      const had = new Set(scales().map((c) => c.id)), clocks = () => overview?.wreaders?.clocks || [], hadClock = new Set(clocks().map((c) => c.id));
      if (overview) overview.wreaders = msg;
      setReader(overview?.reader || {}); drawWreaders(); drawToday(); pairCard.heard();
      if (had.size || scales().length) { if (scaleSig() !== scaleWas) { scaleWas = scaleSig(); drawAms(); drawPrinter(); } else scaleNums(); weighing.live(); }
      const fresh = scales().find((c) => !had.has(c.id));      // just paired: set it up right away
      if (fresh && view === "tools" && !document.querySelector(".dlgwrap > .dlg:not(.listdlg)")) setupScale(fresh.id);
      const clock = clocks().find((c) => !hadClock.has(c.id));
      if (clock && view === "tools") drawWreaders().then(() => { if (!document.querySelector(".dlgwrap > .dlg:not(.listdlg)")) setupClock(clock.id); });
    }
    if (msg.type === "scan") { beep(true); if (msg.result?.spool?.link_missing) linkAwait(msg.result.spool.id); await orSay(refresh()); handleScan({ ...msg.result, scale: msg.scale }); }
    if (msg.type === "readerror") { beep(false); if (readerTest.on) showTestScan(null, msg.detail); }
    if (msg.type === "testscan") { beep(true); showTestScan(msg.tag); }
    if (msg.type === "sticker") { beep(msg.state === "ok"); stickerState(msg); }
    if (msg.type === "restuck" && restick?.id === msg.id) restick.win.close();      // answered on another screen
    if (msg.type === "toast") { beep(false); toast(tr(msg.text)); }
    // PixxelScale: a known spool was weighed on a scale with a reader
    if (msg.type === "weighed") cydWeighed(msg), audit.active && audit.weigh && msg.state === "taken" || scaleWeighed(msg);      // the stock check says it itself
    // a spool taken off the scale a while ago counts as put back
    if (msg.type === "autoback") beep("place"), toast(L("{0} is back on {1}.", `${msg.spool.line} ${cname(msg.spool)}`, msg.spool.slot_id), { label: L("Undo"), run: async () => {
      try { await api(`api/spools/${msg.spool.id}/return/undo`, { method: "POST" }); } catch (e) { toast(tr(e.message)); }
      await refresh(); } }, 15000);
    // a spool scanned just before went into an AMS slot without a Bambu tag: assigned there by itself
    if (msg.type === "autoassign" && spoolPage?.id !== msg.spool.id) {      // that page shows it itself
      beep("place");
      const note = (more) => toast(L("{0} assigned to {1}.", `${msg.spool.line} ${cname(msg.spool)}`, (msg.printer_name ? `${msg.printer_name} · ` : "") + traySlot(msg.slot, msg.printer)),   // DRU-5
        [...more, { label: L("Undo"), run: async () => {
          try { await api(`api/spools/${msg.spool.id}/unassign`, { method: "POST" }); } catch (e) { toast(tr(e.message)); }   // DRU-3: say why
          await refresh(); } }], 30000);
      note([]); const said = toast.t;
      queueFor(msg.spool).then((en) => { if (en && toast.t === said && !$("#toast").hidden) note([{ label: L("Start print"), run: () => queueForStart(en) }]); });      // a print waits for it: offered in the same note
    }
    if (msg.type === "changed") { await liveRefresh().catch(() => {}); if (prnLogOpen()) loadPrnLog(); }      // also a print that ended
    if (msg.type === "notices") { setBell(msg); if (view === "tools") loadMsgs(); }
    if (msg.type === "queue" && (view === "print" || queueData)) loadQueue();
    if (msg.type === "timelapse" && lapData) loadLapse(0);      // a picture or a video came from a printer
    if (msg.type === "archive") { if (arcData) loadArchive(); if (prnLogOpen()) loadPrnLog(); }      // a file came in, or a print of one started or ended
    if (msg.type === "audit") {
      if (msg.last && JSON.stringify(msg.last) !== JSON.stringify(audit.last)) beep(msg.last.kind === "ok" || msg.last.kind === "weighed" && !msg.weights?.[msg.last.spool.id]?.odd);
      // a new scan: a "next slot" still waiting is dropped (the scan decides, the server goes on by itself if it belongs there)
      if (msg.last && JSON.stringify(msg.last) !== JSON.stringify(audit.last)) { auditAuto = true; clearTimeout(auditNext); }
      audit = msg; drawAudit();
    }
    if (msg.type === "batch") {
      const before = batch?.items?.length ?? 0, after = msg.items?.length ?? 0;
      if (msg.active && msg.dup) beep(false); else if (msg.active && after > before) beep(true);
      const fresh = msg.active && !batch?.active;
      batch = msg;
      // started on another device: a preview open here ends (the storage shows the real slots again, the new spools
      // of a bulk inventory wait in the reserve)
      if (fresh && SORT.on && (SORT.target || !sortMoved().length)) await sortEnd(false);
      drawBatch(); if (msg.dup) toast(T("batchDup"));
    }
  };
  es.onerror = () => {
    connectLive.lost ||= new Date();      // since then nothing arrives: the status menu says so instead of "Printer connected"
    setReader({ status: "disconnected", detail: T("offline") });
    // a proxy answered instead of the server (502 while it restarts): the browser gives up, so try again here
    if (es.readyState === 2 && !es.gone) { es.gone = true; setTimeout(() => document.body.classList.contains("locked") || liveNow !== es || connectLive(), 5000); }     // not at the sign-in, nor when it rests or is connected again
  };
  // connected again (server restart, update): the stock check may have changed while this page heard nothing
  es.onopen = async () => {
    connectLive.lost = null;
    if (connectLive.was) {      // what happened meanwhile did not arrive here
      refresh().catch(() => {}); dayPages();
      if (queueData) loadQueue(); if (arcData) loadArchive(); if (lapData) loadLapse(0); if (view === "tools") loadMsgs();
    }
    connectLive.was = true;
    const was = audit.active;
    try { audit = await api("api/audit"); } catch (e) { return; }
    if (was && !audit.active && auditReport) auditReport = false;
    if (was && !audit.active) toast(L("The stock check was ended."));
    drawAudit();
  };
}

$("#logfold").onclick = () => { logOpen = !logOpen; setPref("logOpen", logOpen ? "1" : "0"); foldTo($("#logwrap"), logOpen); };
$("#logwrap").classList.toggle("open", logOpen);
document.addEventListener("click", (e) => { const b = e.target.closest(".cabmode [data-mode]"); if (b) {
  const was = cabMode;
  // "Grid" next to a small cabinet keeps the compact/detail choice of the wide cabinets
  cabMode = b.dataset.mode === "compact" && b.closest(".nodetail") ? (cabMode === "list" ? pref("cabGrid", "compact") : cabMode) : b.dataset.mode; setPref("cabMode", cabMode); if (cabMode !== "list") setPref("cabGrid", cabMode); switchView(was);
  if (panel?.kind === "spool") highlight(panel.spool.slot_id, true, panel.spool.id); } });   // the chosen spool stays chosen, scrolled into view
// ------------------------------------------------------------ sound switch (the sounds: sound.js)
$("#soundtry").onclick = (e) => {
  const b = e.target.closest("[data-try]"); if (!b) return;
  b.animate?.([{ scale: 1 }, { scale: 1.07 }, { scale: 1 }], CALM.matches ? 0 : motion.S.snap);
  beep(b.dataset.try, true).then(() => { $("#soundinfo").textContent = L("Heard nothing? Check your device's volume and whether it is muted."); })
    .catch((e) => { $("#soundinfo").textContent = L("The browser blocks the sound:") + " " + (e && (e.name + " " + e.message)); });
};
$("#soundon").onchange = (e) => {
  setPref("sound", e.target.checked ? "on" : "off"); unlockAudio(); if (e.target.checked) setTimeout(() => beep(true), 50);
};
function markSound() { $("#soundon").checked = pref("sound", "on") === "on"; }
markSound();

