// NFC stickers (stickers.py): on a color sample one opens the color, on a spool the spool, at a reader and with a phone
let stickSheet = null;      // the window for the samples of one color: { pid, p, sh, data, wait }
async function openStickers(pid, p) {
  let data; try { data = await api(`api/products/${pid}/stickers`); } catch (e) { return toast(tr(e.message)); }
  if (stickSheet) return;       // a double click
  const sh = ordSheet(L("Color sample with NFC"), "", `<div id="stickbox"></div>`, "", "stickdlg");
  const me = stickSheet = { pid, p, sh, data, wait: false, note: "" };
  sh.then(() => { clearTimeout(me.t); if (me.wait) api("api/linktag/cancel", { method: "POST" }).catch(() => {}); if (stickSheet === me) stickSheet = null; });
  sh.wrap.addEventListener("click", (e) => {
    if (e.target === sh.wrap || e.target.closest("[data-ox]")) return sh.close();
    const b = e.target.closest("[data-stick]"); if (b && !b.disabled) stickAct(b);
  });
  drawStickers();
}
function drawStickers() {
  const c = stickSheet; if (!c) return;
  const box = c.sh.wrap.querySelector("#stickbox"), { url, stickers } = c.data;
  box.innerHTML = `<div class="head">${sw(c.p, "lg")}<div><b>${esc(cname(c.p))}</b><div class="sub">${esc(c.p.line || "")}</div></div></div>
    <p>${L("Hold your phone to the sample and this color opens: how many spools you have and where they are. At the reader it works the same way.")}</p>
    ${stickers.length ? detList(stickers.map((s) => detRow(esc(L("Sticker {0}", s.uid.slice(-6))),
      `<span class="sub">${esc(!s.url ? L("Only at the reader") : s.url === url ? L("Reader and phone") : L("Old address, write it again"))}</span><button type="button" class="small" data-stick="del" data-uid="${esc(s.uid)}" aria-label="${esc(L("Unlink"))}" title="${esc(L("Unlink"))}">×</button>`))) : ""}
    ${c.note ? `<div class="msg${c.bad ? " err" : ""}">${esc(c.note)}</div>` : ""}
    ${c.wait ? `<div class="msg"><span class="upbusy"><span class="spin"></span> ${L("Now place the sticker on the reader …")}</span></div>` : ""}
    <div class="actions">${c.wait ? `<button data-stick="cancel">${L("Cancel")}</button>` : `<button class="primary" data-stick="add">${L(stickers.length ? "Another sticker" : "Write a sticker")}</button>`}</div>
    <p class="sub">${L("NTAG213, NTAG215 or NTAG216. The link leads to {0}. Your phone must be able to open this address.", `<b>${esc(url.replace(/\/#.*/, ""))}</b>`)}</p>`;
}
async function stickAct(b) {
  const c = stickSheet, a = b.dataset.stick; if (!c) return;
  b.disabled = true; c.note = ""; c.bad = false;
  try {
    if (a === "add") {
      const r = await api(`api/products/${c.pid}/stickers`, { method: "POST", body: {} });
      c.wait = true; clearTimeout(c.t);
      c.t = setTimeout(() => { if (c.wait) { c.wait = false; c.note = L("No sticker detected. Please try again."); c.bad = true; if (c === stickSheet) drawStickers(); } }, r.seconds * 1000);
    }
    if (a === "cancel") { c.wait = false; clearTimeout(c.t); await api("api/linktag/cancel", { method: "POST" }); }
    if (a === "del") c.data = await api(`api/products/${c.pid}/stickers/${b.dataset.uid}`, { method: "DELETE" });
  } catch (e) { c.wait = false; c.note = tr(e.message); c.bad = true; }
  drawStickers();
}
async function stickReload() {
  const c = stickSheet; if (!c) return;
  try { c.data = await api(`api/products/${c.pid}/stickers`); } catch (e) { /* the list stays as it was */ }
  drawStickers();
}
// a sticker of a color sample was placed on a reader
function sampleScanned(r) {
  if (stickSheet?.pid === r.product.id) {
    if (r.fresh) { stickSheet.wait = false; clearTimeout(stickSheet.t); stickSheet.note = L("Sticker recognized. Leave it on the reader for a moment."); stickSheet.bad = false; }
    return stickReload();
  }
  if (audit.active || batch.active) return toast(L("Color sample: {0}", `${r.product.line} ${cname(r.product)}`));
  stickSheet?.sh.close();
  openColor(r.product.id);
}
// how writing the link for phones onto a sticker went
function stickerState(m) {
  const color = m.what === "color", ok = m.state === "ok";
  const text = ok ? L(color ? "Done. Hold your phone to the sticker and this color opens." : "Link written. Hold your phone to the sticker and this spool opens.")
    : m.state === "moved" ? L("Not written yet. Leave the sticker on the reader for a moment.")
    : m.state === "old" ? L("The sticker works at the reader. To write the link for phones, the reader needs its new firmware: Options › NFC reader.")
    : m.state === "used" ? L("This tag holds data of its maker, so PixxelSpool doesn't write on it. It works at the reader, but not with a phone.")
    : L("This sticker can't be written. It works at the reader, but not with a phone.");
  if (color && stickSheet?.pid === m.id) { stickSheet.note = text; stickSheet.bad = !ok; return stickReload(); }
  toast(text, null, ok ? 5000 : 9000);
}
