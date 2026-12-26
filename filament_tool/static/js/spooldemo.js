// The page of a spool as an example: "Preview" in the news of 1.5, to look at it without a sticker. It is the real page
// (spoolpage.js) with the real windows (spoolAction); only what the server says about its spool comes from here. So everything
// works, nothing is saved, and the server is not asked for anything.
// To take it out again: this file, css/spooldemo.css and their lines in bundles.json, tests/test_spool_example.py, `demo` in
// news.py, tools/news.py and news.js, and in spoolpage.js the fields win, act, more and ahead.
const SPOOL_DEMO = "demo";      // the id of its spool: no real one is called that
function openSpoolDemo() {
  closeSpoolPage();
  const today = isoDay(new Date()), PLACE = "B-2-3", FULL = 1000, TARE = 250, HOUR = 36e5, wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const roll = (id, line, name, hex, pct) => ({ id, line, material: line.split(" ")[0], name_de: name, name_en: name, hex, remain_pct: pct, net_g: FULL, spool_g: TARE, dry_hours: 8, status: "in_use", opened_at: today });
  const slot = (n, spool) => ({ entity: `demo${n}`, printer: "demo", name: `AMS 1 · Slot ${n}`, kind: "pro", type: spool?.material || "", occupied: !!spool, state: spool ? "" : "Empty", spool, against: [] });
  let s = { ...roll(SPOOL_DEMO, "PLA", L("Sky blue"), "#4c9dff", 64), no: 42, status: "stored", slot_id: PLACE, tray_uid: "NFC-DEMO" }, goes = null, hung = 0, missed = false;
  let trays = [slot(1, roll("demo-a", "PLA", L("Red"), "#d8323c", 78)), slot(2, roll("demo-b", "PETG", L("Black"), "#1d1d20", 35)), slot(3, null), slot(4, roll("demo-c", "PLA", L("White"), "#f4f3ef", 91))];

  // ---- what the server would say
  const put = (more) => s = { ...s, ...more };
  const out = (more) => { trays = trays.map((t, i) => t.spool?.id === s.id ? slot(i + 1, null) : t); return put({ ams_slot: null, ams_bound: false, ...more }); };
  const does = {
    "": () => s, ams: () => ({ spool: s, trays, chip: false }), unassign: () => ({ spool: out({ status: "stored" }) }),
    return: () => out({ status: "stored", slot_id: PLACE }), move: () => out({ status: "stored", slot_id: PLACE }), take: () => out({ status: "in_use" }), "return/undo": () => out({ status: "in_use" }),
    empty: () => ({ spool: out({ status: "empty", dryer_until: null }) }),
    dryer: ({ hours }) => { const h = Math.max(0, Math.min(48, parseFloat(`${hours}`.replace(",", ".")) || 0)); if (h) dry(h); return put({ dryer_until: h ? stamp(Date.now() + h * HOUR) : null }); },
    weigh: ({ gross_g, net_g }) => {
      const g = Math.max(0, Math.min(FULL, Math.round(+(net_g ?? gross_g - TARE) || 0)));
      return { spool: put({ measured_g: g + TARE, weighed: 1, remain_pct: g * 100 / FULL }), rest_g: g, pct: Math.round(g * 100 / FULL) };
    },
  };
  const stamp = (t) => { const d = new Date(t); return `${isoDay(d)} ${d.toTimeString().slice(0, 8)}`; };
  async function answer(path, { method = "GET", body = {} } = {}) {
    await wait(120); if (path.startsWith("api/wreader/")) return scale();
    const what = path.slice(`api/spools/${SPOOL_DEMO}/`.length);
    if (what === "ams" && method !== "GET") {      // the slot was chosen, a moment later the spool is in
      clearTimeout(goes); if (method === "DELETE") return {};
      goes = setTimeout(() => {
        out({ status: "in_use", dryer_until: null }); const i = trays.findIndex((t) => t.entity === body.entity);
        put({ ams_slot: trays[i].name, ams_bound: true, opened_at: s.opened_at || today }); trays = trays.with ? trays.with(i, slot(i + 1, s)) : trays.map((t, k) => k === i ? slot(i + 1, s) : t); pageLoad();
      }, 2600);
      return { seconds: 60 };
    }
    return does[what](body);
  }
  // the dryer: hours pass in seconds
  function dry(h) {
    const t0 = Date.now(), end = t0 + h * HOUR; clearInterval(c.dries); c.ahead = 0;
    c.dries = setInterval(() => {
      const gone = Math.min(1, (Date.now() - t0 - 1200) / 9000); if (gone < 0) return;
      if (!s.dryer_until || gone === 1) { clearInterval(c.dries); c.ahead = 0; if (s.dryer_until) { put({ dryer_until: null, dried_at: today }); beep("ok"); toast(L("Drying finished: {0}", `${s.line} ${cname(s)}`)); } }
      else c.ahead = (end - t0) * gone - (Date.now() - t0);
      c.s = s; if (c.step === "spool") drawSpoolPage();
    }, 100);
  }

  // ---- the scale: the spool is hung on it, swings a little and comes to rest. Every time a print has used some of it
  const SCALE = { id: SPOOL_DEMO, name: "PixxelScale", online: true, calibrated: true, cell: "ok", on: true, step: 1 };
  const scale = () => { const i = Math.round((performance.now() - hung) / 1000), g = TARE + c.next; return { ...SCALE, steady: i > 2, grams: [0, g * .58, g * 1.05][i] ?? g }; };
  function weigh() {      // the window is open: what the scale shows is taken over by itself, unless somebody wants to do it
    const dlg = winTop(), $d = (q) => dlg.querySelector(q), mode = pref("weighMode", "gross"); let own = false;
    if (mode !== "gross") { $d('[data-wm="gross"]').click(); setPref("weighMode", mode); }
    dlg.firstElementChild.tabIndex = -1; dlg.firstElementChild.focus({ preventScroll: true });      // no keyboard, and Safari does not move the page for it
    for (const e of ["pointerdown", "keydown"]) dlg.addEventListener(e, () => { own = true; delete $d("#dlginput")?.focus; });
    const look = setInterval(() => {
      if (own || !dlg.isConnected || dlg._gone) return clearInterval(look);
      const take = $d("[data-scaletake]"); if (take.disabled) return; clearInterval(look);
      setTimeout(() => { if (own || dlg._gone) return; $d("#dlginput").focus = () => {}; take.click(); setTimeout(() => own || dlg._gone || $d("[data-dok]").click(), 1000); }, 1100);
    }, 100);
  }

  // ---- the page
  async function act(sp, a) {
    if (a === "refill") {      // its sticker is read again: the question every empty spool with a sticker gets
      if (!await askRefilled(sp) || spoolPage !== c) return;
      c.s = put({ no: s.no + 1, status: "stored", slot_id: PLACE, remain_pct: 100, weighed: 0, measured_g: null, opened_at: null, dried_at: null }); c.drawn = null; drawSpoolPage(); pageRise(c); beep("place");
      c.el.querySelector("h2").focus({ preventScroll: true }); return toast(L("New spool added, the sticker is on it now. Slot: <b>{0}</b>.", s.slot_id).replace(/<[^>]*>/g, ""));
    }
    const had = overview?.wreaders;
    if (a === "weigh") { const g = restOf(sp).g ?? FULL; c.next = g > 150 ? Math.round(g * .72) : Math.round(FULL * .64); hung = performance.now(); overview.wreaders = { ...had, scales: [SCALE] }; }
    const done = spoolAction(sp, a);
    if (a === "weigh") { overview.wreaders = had; weigh(); }
    document.querySelector(".noask")?.remove();      // "Don't ask again" would be saved
    await done;
  }
  const more = (sp) => sp.status === "empty" ? `<button type="button" class="primary spmain" data-pageact="refill">${icon("nfc")}<span>${esc(L("Refill is on: scan the sticker"))}</span></button>` : "";
  const win = winFrame("spdemo", "", { layer: "spdemowrap", name: L("Example"), esc: () => (c.step === "spool" ? closeSpoolPage() : pageStep("spool")) });
  const c = spoolPage = { id: SPOOL_DEMO, win, act, more, ahead: 0, el: pageShell(L("Example, nothing is saved")), step: "spool", data: null, slot: null, s };
  c.el._gone = true;      // the window around it is the layer, it does not count as a second one

  // while it is open its spool is answered from here, and the pages behind it wait with what is new
  const real = { api, refresh, showSpool }, mode = pref("weighMode", null);
  api = (path, o) => path.startsWith(`api/spools/${SPOOL_DEMO}`) || path.startsWith(`api/wreader/${SPOOL_DEMO}/`) ? answer(path, o) : real.api(path, o);
  refresh = Object.assign(async () => { missed = true; }, real.refresh);
  showSpool = (sp, ...rest) => { if (sp?.id !== SPOOL_DEMO) return real.showSpool(sp, ...rest); if (spoolPage === c) { c.s = sp; drawSpoolPage(); } };
  win.then(() => {
    ({ api, refresh, showSpool } = real); clearTimeout(goes); clearTimeout(c.t); clearInterval(c.dries); if (spoolPage === c) spoolPage = null;
    if (mode === null) try { localStorage.removeItem("weighMode"); } catch (e) {} else setPref("weighMode", mode);
    $("#toast").hidden = true;      // its "Undo" belongs to the example
    if (missed) refresh().catch(() => {});
  });
  win.box.append(c.el); drawSpoolPage(); pageRise(c);
}
(window.NEWS_DEMOS ||= {}).tap = openSpoolDemo;
