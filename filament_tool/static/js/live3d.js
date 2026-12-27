// Live 3D view: the running print grows in 3D as the printer lays it down (viewer3d live). Needs its print file in the
// archive (machines._live3d); every report of the printer moves it on.
let live3d = null;      // the open window: { pid, sh, view, key, last, sample }
// sample: the example of the news (demolive3d.js), { p: a printer as the server tells it, head, buf: its print }
function live3dOpen(pid, sample) {
  if (live3d) return;
  const p = sample?.p || (printerData?.printers || []).find((x) => x.id === pid); if (!p?.live3d) return toast(L("The 3D view could not be loaded."));
  const sh = ordSheet(L("Live in 3D"), `<span data-l3name></span>`, `${sample ? `<p class="demotag">${esc(L("Example, nothing is saved"))}</p>` : ""}<div class="l3host"></div><div data-l3tiles></div>`, "", "live3ddlg");
  const me = live3d = { pid, sh, view: viewer3d(sh.wrap.querySelector(".l3host")), key: "", sample };
  sh.then(() => { me.view.dispose(); if (live3d === me) live3d = null; });
  live3dSync(); return sh;
}
function live3dSync() {
  const v = live3d; if (!v) return;
  const p = v.sample?.p || (printerData?.printers || []).find((x) => x.id === v.pid), active = p?.connected && PACTIVE.includes(p.state);
  const f = active ? p.live3d : null, q = (s) => v.sh.wrap.querySelector(s);
  if (f) {
    const key = `${f.sha}:${f.plate}`, m = JSON.stringify(f.colors);
    if (v.m !== m) { v.m = m; v.view.colors(f.colors); }
    v.last = { layer: p.state === "prepare" ? 0 : Math.round(p.layer || 0), layers: Math.round(p.layers || 0), left: (p.remaining_min || 0) * 60, run: p.state === "running", done: false, cut: f.cut };
    v.view.live(v.last);
    v.job = p.file;
    if (v.key !== key) { v.key = key; if (v.sample) v.view.show(v.sample.head, v.sample.buf); else v.view.load(`api/archive/${f.sha}/toolpath?plate=${f.plate}`); }
    q("[data-l3name]").textContent = [p.name || L("Print job"), p.printer_name].filter(Boolean).join(" · ");
  } else if (v.last) v.view.live(v.last = { ...v.last, run: false, done: v.last.done || p?.connected && p.state === "finish" });
  const other = active && !f && v.job !== p.file;       // the next print, its file is not there (yet)
  const word = other ? L("Another print is running now. Its 3D view is not available yet.") : active ? p.state === "running" ? "" : tr(p.state_text) : !p?.connected ? L("not connected") : v.last?.done ? L("Print finished") : L("Print cancelled");
  setHtml(q("[data-l3tiles]"), `${active && !other ? jobTiles(p) : ""}${word ? `<p class="l3state" role="status">${esc(word)}</p>` : ""}`);
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-live3d]"); if (b) { e.stopPropagation(); live3dOpen(b.dataset.live3d); } }, true);
