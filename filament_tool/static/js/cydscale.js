// The scale with a display of this fork (scale.py, firmware/esphome-scale): "Weigh" at a spool sends it to the display. The
// scale saves the weight by itself once the spool lies still on it, the window shows it live and closes then.
let cydWin = null;      // {id, close}: the window open now
async function cydWeigh(dlg, pr, s) {
  let list = [];
  try { list = (await api("api/wreader/cyd")).scales; } catch (e) {}
  if (!list.length || !dlg.isConnected) return;
  let open = true;
  const box = document.createElement("span");
  box.className = "cydbox";
  box.innerHTML = list.map((c) => `<span class="scaletake" data-cyd="${esc(c.id)}">${icon("weigh")}<span>${esc(c.name)}</span><b>…</b></span>`).join("")
    + `<span class="dlgnote" role="status">${esc(L("The spool is on the display of the scale now. Put it on, its weight is saved by itself."))}</span>`;
  const gross = dlg.querySelector(".wm-gross");
  if (gross.firstChild?.nodeType === Node.TEXT_NODE) gross.firstChild.remove();      // "put it on and enter the weight": not needed here
  gross.prepend(box);
  cydWin = { id: s.id, close: (msg) => { open = false; dlg._win.close({ cyd: msg }); } };
  const mine = cydWin, note = box.querySelector(".dlgnote");
  pr.then(() => {
    if (cydWin === mine) cydWin = null;
    if (open) for (const c of list) api(`api/wreader/${c.id}/pick`, { method: "POST", body: { spool: null } }).catch(() => {});      // closed without a weight, or typed in
    open = false;
  });
  for (const c of list) (async () => {
    const num = box.querySelector(`[data-cyd="${CSS.escape(c.id)}"] b`);
    try { await api(`api/wreader/${c.id}/pick`, { method: "POST", body: { spool: s.id } }); } catch (e) { num.textContent = "–"; note.textContent = tr(e.message); return; }
    while (open) {
      let d = null;
      try { d = await api(`api/wreader/${c.id}/pick`); } catch (e) {}
      num.textContent = d?.ready ? fmtW(Math.max(0, d.grams)) : "–";
      num.classList.toggle("sub", !d?.steady);
      await new Promise((r) => setTimeout(r, 1000));
    }
  })();
}
// a scale saved a weight (live.js): the window that waits for this spool is done
function cydWeighed(msg) { if (cydWin && msg.spool?.id === cydWin.id && (msg.state === "taken" || msg.state === "used")) cydWin.close(msg); }

// a stock check that weighs (audit.js): the live weight under its hint. While this asks, the scale reports every second and the
// server sends it the spool of the slot (scale.py, _follow). It rests while the check is not in sight.
async function cydAuditLive() {
  if (cydAuditLive.on) return;
  cydAuditLive.on = true;
  let list = [], n = 0;
  try {
    while (audit.active && audit.weigh) {
      if (!document.hidden && !auditReport && view === "tools" && $("#auditlive")) {
        if (!list.length || n++ % 10 === 0) try { list = (await api("api/wreader/cyd")).scales; } catch (e) { list = []; }
        const now = [];
        for (const c of list) try { const d = await api(`api/wreader/${c.id}/pick`); if (d.ready) now.push([c.name, d]); } catch (e) {}
        cydAuditLive.html = now.length ? now.map(([name, d]) => `<span class="scaletake">${icon("weigh")}<span>${esc(name)}</span><b${d.steady ? "" : ' class="sub"'}>${fmtW(Math.max(0, d.grams))}</b></span>`).join("")
          : `<span class="sub">${esc(L("No scale with a display is on. You can go on without weighing."))}</span>`;
        const box = $("#auditlive");
        if (box && box.innerHTML !== cydAuditLive.html) box.innerHTML = cydAuditLive.html;
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  } finally { cydAuditLive.on = false; cydAuditLive.html = ""; }
}
