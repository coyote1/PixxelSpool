// "Tell me at a layer": one message when the running print reaches a critical spot (layernote.py). A row on the printer's
// card, the layer waited for stands in it; only while the printer says which layer it is at.
function layerNoteRow(p) {
  if (!["running", "pause"].includes(p.state) || p.calibration || p.two_d || !p.layers || p.layer == null || p.layer >= p.layers && !p.layer_note) return "";
  return `<button type="button" class="pctlmore" data-laynote="${esc(p.id)}">${icon("bell")}<span class="pgl">${esc(p.layer_note ? L("Message at layer {0}", p.layer_note) : L("Tell me at a layer"))}</span><span class="chev">›</span></button>`;
}
async function layerNoteDialog(pid) {
  const p = (printerData?.printers || []).find((x) => x.id === pid); if (!p || !layerNoteRow(p)) return;
  const push = await api("api/push").catch(() => null), last = Math.round(p.layers), next = Math.min(last, Math.round(p.layer) + 1), url = `api/printer/${encodeURIComponent(pid)}/layer_note`;
  const quiet = push && !push.devices.length && !push.ha_phones ? `<p class="sub">${esc(L("Push is not set up yet, so the message only appears in the bell. You can switch it on in Options › Alerts and notifications."))}</p>` : "";
  const wait = ask(`<p>${esc(L("The print is at layer {0} of {1}. You get one message as soon as it reaches the layer you pick, only in this print.", Math.round(p.layer), last))}</p>${quiet}`, {
    block: true, title: L("Tell me at a layer"), ok: L("Save"), cls: "laynotedlg", input: { inputmode: "numeric", value: String(p.layer_note || next), step: [next, last] },
    extra: p.layer_note ? [{ label: L("Remove"), value: "remove", danger: true }] : [],
    before: async () => {
      const v = field.value.trim();
      try {
        if (!/^\d{1,6}$/.test(v)) throw new Error("Choose a layer that is still to come");
        await api(url, { method: "PUT", body: { layer: +v, task: p.task } }); return true;
      } catch (err) { toast(tr(err.message)); loadPrinter(); return false; }
    } });
  const field = [...document.querySelectorAll(".laynotedlg #dlginput")].pop();
  field.setAttribute("aria-label", L("Layer")); field.onfocus = () => field.select(); if (last > 999) field.style.width = `${String(last).length + .5}ch`;
  if (matchMedia("(hover: hover)").matches) field.focus();       // a phone would open its keyboard over the window
  const v = await wait; if (!v) return;
  if (v === "remove") { try { await api(url, { method: "DELETE" }); } catch (err) { toast(tr(err.message)); } }
  loadPrinter();
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-laynote]"); if (b) { e.stopPropagation(); layerNoteDialog(b.dataset.laynote); } }, true);
