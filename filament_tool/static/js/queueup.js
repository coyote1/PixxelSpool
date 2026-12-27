// Print queue: files on their way into it
// ------------------------------------------------------------ uploads
// A print file stands in the queue from the moment it was chosen: waiting, uploading with its progress, being processed,
// then the "Add to queue" dialog opens. A large file over a slow connection takes a while, and one that breaks off can be
// sent once more. { id, file, step: "wait" | "up" | "work" | "ask" | "fail", part, why, stop }
let queueUps = [], queueUpId = 0, queueUpRuns = false;
const QUP_ARROW = '<path d="M12 18V6.5M7.500 11 12 6.500 16.500 11"/>';
function qupText(u) {
  const size = fmtSize(u.file.size);
  return u.step === "wait" ? L("Waiting") + " · " + size : u.step === "up" ? L("Uploading, {0} % of {1}", Math.floor(u.part * 100), size)
    : u.step === "work" ? L("Being processed …") : u.step === "ask" ? L("Uploaded") : u.why;
}
function qupRow(u) {
  const btn = (a, t, svg) => `<button type="button" class="small icon" data-qup="${a}" title="${esc(t)}" aria-label="${esc(t)}"><svg viewBox="0 0 24 24" aria-hidden="true">${svg}</svg></button>`;
  return `<li class="qrow qup ${u.step}" data-k="up${u.id}" data-up="${u.id}">
    <span class="qupring" aria-hidden="true"><svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20"/><circle cx="24" cy="24" r="20" pathLength="100"/></svg><svg viewBox="0 0 24 24">${u.step === "fail" ? '<path d="M12 7v6.500M12 17v.1"/>' : u.step === "ask" ? '<path d="m7 12.500 3.500 3.500L17 9"/>' : QUP_ARROW}</svg></span>
    <span class="grow qmain"><span class="qname"><b>${esc(fileStem(u.file.name))}</b></span><span class="qwhen${u.step === "fail" ? "" : " sub"}"${u.step === "fail" ? ' role="alert"' : ""}></span></span>
    <span class="qside"><span class="qbtns">${u.step === "fail" ? btn("again", L("Try again"), ICONS.reload) : ""}${u.step === "ask" ? "" : btn("stop", u.step === "fail" ? L("Remove") : L("Cancel"), ICONS.x)}</span></span></li>`;
}
// only what changed: the ring turns on instead of beginning anew with every percent
function drawUps() {
  const box = $("#pqueue"); if (!box || box.hidden) return;
  let ol = box.querySelector(".qups");
  if (!queueUps.length) { ol?.remove(); box.querySelector(".jobempty[hidden]")?.removeAttribute("hidden"); return; }
  if (!ol) { ol = document.createElement("ol"); ol.className = "qlist qups"; ol.setAttribute("aria-label", L("Uploads")); box.append(ol); }
  box.querySelector(".jobempty")?.toggleAttribute("hidden", true);
  const sig = queueUps.map((u) => u.id + u.step).join();
  if (ol.dataset.sig !== sig) { const was = flipKeep(ol, ".qrow"); ol.dataset.sig = sig; ol.innerHTML = queueUps.map(qupRow).join(""); flipPlay(ol, ".qrow", was); }
  for (const u of queueUps) {
    const li = ol.querySelector(`[data-up="${u.id}"]`), t = li.querySelector(".qwhen"), s = qupText(u);
    if (t.textContent !== s) t.textContent = s;
    li.style.setProperty("--part", u.step === "up" ? u.part * 100 : u.step === "wait" ? 0 : u.step === "work" ? 28 : 100);
  }
}
// the file as the request body; what has left this device is told, afterwards the server works on it
function qupSend(u) {
  return new Promise((ok, no) => {
    const x = new XMLHttpRequest();
    u.stop = () => {      // all of it is there already: the server goes on and would keep it, so it is taken out again when the answer comes
      if (u.step === "work") x.onload = () => { try { dropUpload(JSON.parse(x.responseText)); } catch (e) { /* not kept */ } }; else x.abort();
      no(null);
    };
    x.open("POST", `api/archive/upload?name=${encodeURIComponent(u.file.name)}`); x.setRequestHeader("Content-Type", "application/octet-stream");
    x.upload.onprogress = (e) => { if (e.lengthComputable) { u.part = e.loaded / e.total; drawUps(); } };
    x.upload.onload = () => { u.step = "work"; drawUps(); };
    x.onerror = () => no(new Error(L("Upload failed")));
    x.onload = () => {
      let d = {}; try { d = JSON.parse(x.responseText); } catch (e) { /* no answer of PixxelSpool's */ }
      if (x.status === 401 && d.login) { showLogin(); return no(new Error(L("Upload failed"))); }
      if (x.status < 300) return ok(d);
      no(new Error(tr(d.error || d.detail || (x.status === 413 ? "File too large" : "") || L("Upload failed"))));
    };
    x.send(u.file);
  });
}
// one after the other: each opens its "Add to queue" dialog when it is there
async function qupRun() {
  if (queueUpRuns) return; queueUpRuns = true;
  for (let u; (u = queueUps.find((x) => x.step === "wait"));) {
    u.step = "up"; u.part = 0; drawUps();
    try {
      const m = await qupSend(u).finally(demoOver); u.stop = null; u.step = "ask"; drawUps();
      const added = await queueAdd(m); queueUps = queueUps.filter((x) => x !== u); drawUps();
      if (!added) await dropUpload(m);
    } catch (e) {
      u.stop = null;      // nothing on its way any more: its × takes it out of the list
      if (!e) queueUps = queueUps.filter((x) => x !== u); else { u.step = "fail"; u.why = e.message; }      // (cancelled: it is gone)
      drawUps();
    }
  }
  queueUpRuns = false; loadArchive();
}
function qUpload(fs) {
  const good = fs.filter((f) => /\.3mf$/i.test(f.name)); if (good.length < fs.length) toast(L("Please choose a sliced print file (.gcode.3mf)."));
  if (!good.length) return;
  queueUps.push(...good.map((file) => ({ id: ++queueUpId, file, step: "wait", part: 0, why: "" }))); drawUps(); qupRun();
}
$("#pqueue").addEventListener("click", (e) => {
  const b = e.target.closest("[data-qup]"), u = b && queueUps.find((x) => x.id === +b.closest("[data-up]").dataset.up); if (!u) return;
  if (b.dataset.qup === "again") { u.step = "wait"; drawUps(); return void qupRun(); }
  if (u.stop) return u.stop();
  queueUps = queueUps.filter((x) => x !== u); drawUps();
});
// leaving the page would break it off
addEventListener("beforeunload", (e) => { if (queueUps.some((u) => ["wait", "up", "work"].includes(u.step))) { e.preventDefault(); e.returnValue = ""; } });
