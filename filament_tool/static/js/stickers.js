// NFC stickers (stickers.py): on a color sample one opens the color, on a spool the spool, at a reader and with a phone
let stickSheet = null;      // the window for the stickers of one color or spool: { what, id, p, sh, data, wait }
const stickApi = (c) => `api/${c.what === "color" ? "products" : "spools"}/${c.id}/stickers`;
async function openStickers(what, id, p) {
  const me = { what, id, p, wait: false, note: "" };
  try { me.data = await api(stickApi(me)); } catch (e) { return toast(tr(e.message)); }
  if (stickSheet) return;       // a double click
  stickSheet = me;
  const sh = me.sh = ordSheet(L(what === "color" ? "Color sample with NFC" : "NFC sticker"), "", `<div id="stickbox"></div>`, "", "stickdlg");
  const off = () => me.wait && navigator.sendBeacon("api/linktag/cancel", new Blob(["{}"], { type: "application/json" }));      // left or loaded again while it waits: the next sticker is not for it any more
  addEventListener("pagehide", off);
  sh.then(() => { removeEventListener("pagehide", off); clearTimeout(me.t); if (me.wait) api("api/linktag/cancel", { method: "POST" }).catch(() => {}); if (stickSheet === me) stickSheet = null; });
  sh.wrap.addEventListener("click", (e) => {
    const b = e.target.closest("[data-stick]"); if (b && !b.disabled) stickAct(b);
  });
  drawStickers();
}
function drawStickers() {
  const c = stickSheet; if (!c) return;
  const box = c.sh.wrap.querySelector("#stickbox"), { url, stickers, bambu } = c.data, color = c.what === "color", some = stickers.length > 0;
  const intro = color ? L("Hold your phone to the sample and this color opens: how many spools you have and where they are. At the reader it works the same way.")
    : bambu ? L("The spool's Bambu tag is write-protected. With a sticker beside it, the spool opens on your phone too. Place the sticker on the reader first, then stick it on, close to the outer edge.")
    : some ? L("Hold your phone to the sticker and this spool opens. At the reader it works the same way.")
    : L("With an NFC sticker, the reader, the PixxelScale and your phone recognize this spool.");
  const btn = (act, text, uid) => `<button type="button" class="small" data-stick="${act}" data-uid="${esc(uid)}">${esc(L(text))}</button>`;
  box.innerHTML = `<div class="head">${sw(c.p, "lg")}<div><b>${esc(cname(c.p))}</b><div class="sub">${esc(c.p.line || "")}</div></div></div>
    <p>${esc(intro)}</p>
    ${stickers.map((s) => `<div class="stickrow"><div><b>${esc(L("Sticker {0}", s.uid.slice(-6)))}</b><span class="sub">${esc(s.missing ? L("Link for your phone still missing") : !s.url ? L("Only at the reader") : s.url === url ? L("Reader and phone") : L("Old address, write it again"))}</span></div>${c.wait || c.busy ? "" : btn("again", "Write again", s.uid) + btn("del", "Unlink", s.uid)}</div>`).join("")}
    ${c.note ? `<div class="msg${c.bad ? " err" : ""}">${esc(c.note)}</div>` : ""}
    ${c.wait ? `<div class="msg"><span class="upbusy"><span class="spin"></span> ${L(c.again ? "Place the sticker on the reader and leave it there until it beeps." : "Now place the sticker on the reader …")}</span></div>` : ""}
    ${c.busy ? linkBusy(c.away, esc(L("Sticker recognized. Leave it on the reader until it beeps."))) : ""}
    <div class="actions">${c.busy ? "" : c.wait ? `<button data-stick="cancel">${L("Cancel")}</button>` : some && !color && !bambu ? "" : `<button class="primary" data-stick="add">${L(some ? "Another sticker" : color ? "Write a sticker" : "Attach a sticker")}</button>`}</div>
    <p class="sub">${L("NTAG213, NTAG215 or NTAG216. The link leads to {0}. Your phone must be able to open this address.", `<b>${esc(url.replace(/\/#.*/, ""))}</b>`)}</p>`;
}
async function stickAct(b) {
  const c = stickSheet, a = b.dataset.stick, uid = b.dataset.uid; if (!c) return;
  if (a === "del" && c.what === "spool" && !await askConfirm(L("Remove the sticker tag from this spool? The sticker can then be used for another spool."), { ok: L("Unlink") })) return;
  b.disabled = true; c.note = ""; c.bad = false;
  try {
    if (a === "add" || a === "again") {
      const r = await api(stickApi(c), { method: "POST", body: a === "again" ? { uid } : {} });
      if (stickSheet !== c) return void api("api/linktag/cancel", { method: "POST" }).catch(() => {});      // closed meanwhile
      stickWait(c, r.seconds, a === "again");
    }
    if (a === "cancel") { c.wait = false; clearTimeout(c.t); await api("api/linktag/cancel", { method: "POST" }); }
    if (a === "del") {
      c.data = await api(`${stickApi(c)}/${uid}`, { method: "DELETE" });
      await stickPanel(c);
    }
  } catch (e) { c.wait = false; c.note = tr(e.message); c.bad = true; }
  drawStickers();
}
// A sticker was linked, and its link for phones is not on it yet: the card of the spool says so until it is written. For as
// long as the reader tries (stickers.py, WAIT_S) with the sign that something is going on
let stickLink = null;        // { id, away, said }: away = it was taken off the reader too early, or did not lie still; said = how it went
function linkAwait(id, away = false, said = "") {
  const me = stickLink = { id, away, said };
  setTimeout(() => { if (stickLink !== me) return; stickLink = null; if (panel?.kind === "spool" && panel.spool.id === id) render(); }, said ? 30000 : 90000);
}
// what goes on right now, with the turning sign: it goes on by itself, nothing has to be pressed
const linkBusy = (away, text) => `<div class="msg${away ? " err" : ""}" role="${away ? "alert" : "status"}"><span class="upbusy"><span class="spin"></span><span>${away
  ? `<b>${esc(L("Not written yet"))}</b><br>${esc(L("Hold the sticker still on the reader again until it beeps."))}` : text}</span></span></div>`;
function linkMissing(s) {
  if (stickLink?.id === s.id && stickLink.said) return `<div class="msg" role="status">${esc(stickLink.said)}</div>`;      // also when its card opens only now
  if (!s.link_missing) return "";
  return stickLink?.id === s.id
    ? linkBusy(stickLink.away, `<b>${esc(L("Almost done"))}</b><br>${esc(L("Leave the sticker on the reader until it beeps. Then it opens this spool on your phone too."))}`)
    : `<div class="msg">${esc(L("The link for your phone is not on the sticker yet. Place it on the reader until it beeps."))}</div>`;
}
// the sticker lies there, its link is being written; away: it was taken off too early, and the reader goes on waiting for it
function stickWriting(c, away = false) {
  c.wait = false; c.note = ""; c.bad = false; c.busy = true; c.away = away; clearTimeout(c.t); if (c.what === "spool") linkAwait(c.id, away);
  c.t = setTimeout(() => { if (c.busy) stickNote(c, L("The link for your phone is not on the sticker yet. Place it on the reader until it beeps."), true); }, 90000);
  drawStickers();
}
// waiting is over: what to say, and the list as it is now
async function stickNote(c, note, bad = false) {
  c.wait = c.busy = false; clearTimeout(c.t); c.note = note; c.bad = bad;
  try { c.data = await api(stickApi(c)); } catch (e) { /* the list stays as it was */ }
  if (c === stickSheet) drawStickers();
}
// something was placed on a reader while the window is open: true = that is all there is to do
function stickScanned(r) {
  const c = stickSheet; if (!c) return false;
  if (c.asks) return true;      // still the sticker the question is about
  const own = r.kind === "sample" ? c.what === "color" && r.product.id === c.id : c.what === "spool" && r.spool?.id === c.id;
  // a new sticker, also before the button was pressed: the intro says to place it on the reader
  if (r.uid && !own && (c.wait && ["known", "sample"].includes(r.kind) || r.kind === "plain" && !r.msg)) { stickTake(c, r); return true; }
  if (c.wait && r.msg && ["known", "plain", "sample"].includes(r.kind)) { stickNote(c, tr(r.msg), true); return true; }
  if (c.wait && !own && !r.uid) { stickNotIt(r); return true; }
  if (!own) { c.sh.close(); return false; }
  if (r.tag) return true;       // the spool's Bambu tag, the sticker is still to come
  if (c.wait || c.busy) stickWriting(c);
  if (r.spool) showSpool(r.spool);
  return true;
}
// a spool with a Bambu tag lies there instead of the sticker: which one it was, the window goes on waiting
function stickNotIt(r) {
  const x = r.spool;
  toast(x ? `${x.line} ${cname(x)} #${x.no ?? x.id}${r.kind === "linked" ? COLON + T("linked") : ""}` : r.msg ? tr(r.msg)
    : L("{0} was not stored. Scan the spool again.", r.product ? cname(r.product) : r.tag.detailed_type));
}
// the window waits for a sticker, and one that is on something else lies there (or, for "Write again", another one than the one it has)
async function stickTake(c, r) {
  const first = !c.wait && !c.data.stickers.length;
  c.wait = false; c.asks = true; clearTimeout(c.t); drawStickers();
  const x = r.product || r.spool, one = c.what === "spool" && !c.data.bambu && c.data.stickers.length > 0;
  const text = r.kind === "plain" ? L("This is another sticker. Use it here from now on?")
    : L("This sticker already belongs to {0}. Use it here from now on?", r.product ? L("Color sample: {0}", `${x.line} ${cname(x)}`) : `${x.line} ${cname(x)} #${x.no ?? x.id}`);
  const here = c.what === "color" ? L("Color sample: {0}", `${c.p.line} ${cname(c.p)}`) : `${c.p.line} ${cname(c.p)} #${c.p.no ?? c.p.id}`;      // the window behind the question is blurred: it says itself what "here" is
  const yes = first ? await askConfirm(here, { title: L("New sticker tag"), ok: L("Attach a sticker") })
    : await askConfirm(text + (one ? " " + L("The one used so far is unlinked.") : ""), { title: here, ok: L("Use it here") });
  c.asks = false; if (!yes || stickSheet !== c) return;
  try {
    const w = await api(stickApi(c), { method: "POST", body: { take: r.uid } });
    if (stickSheet !== c) return;
    stickWait(c, w.seconds, true);      // before the list is asked for: the sticker still lies there and may be written by then
    const d = await api(stickApi(c)); if (c.wait) c.data = d;
    await stickPanel(c);
  } catch (e) { c.note = tr(e.message); c.bad = true; }
  drawStickers();
}
function stickWait(c, seconds, again = false) {
  c.wait = true; c.busy = false; c.again = again; clearTimeout(c.t); c.note = ""; c.bad = false;
  c.t = setTimeout(() => { if (c.wait) stickNote(c, L("No sticker detected. Please try again."), true); }, seconds * 1000);
}
// the spool behind the window shows whether it has a sticker
async function stickPanel(c) {
  if (c.what !== "spool") return;
  await refresh(); const s = allSpools().find((x) => x.id === c.id); if (s && panel?.kind === "spool" && panel.spool.id === c.id) showSpool(s);
}
// The sticker of an empty spool was read: there may be a refill on that spool by now, or the sticker is on another one. Yes: the window "Add spool manually", filled in with the
// same color; only when that one is added, the old one is done and the sticker moves over (api/spools.py, add_manual)
let restick = null;      // the question on the screen: { id: the old spool, win }
const emptySpool = (s) => s.status === "empty" || usedUp(s);
const askRefilled = (s) => ask(L("This NFC sticker belongs to an empty spool: {0}. Finish the old spool and add a new one?", `${s.line} ${cname(s)} #${s.no ?? s.id}`),
  { title: L("Is there new filament on it?"), ok: L("Add new spool"), cancel: L("No") });
async function askRestick(s, uid) {
  if (!uid || !emptySpool(s) || restick?.id === s.id) return;
  restick?.win.close();
  const answer = askRefilled(s), me = restick = { id: s.id, win: winTop()?._win }, yes = await answer;
  if (restick === me) restick = null;
  if (!yes) return;
  closeSpoolPage(); manOpen(s, { uid, from: s.id });
}
// what the link on a sticker or a label opens: { id }, for an empty spool with a sticker also { ask: [spool, uid] }. The link of a
// sticker that is on a new spool by now, but was not written again yet, opens the new one
async function linkedSpool(id, was = []) {
  try {
    const s = await api(`api/spools/${id}`); if (s.status !== "empty") return { id };
    const d = await api(`api/spools/${id}/stickers`);
    return d.went_to && !was.includes(d.went_to) ? linkedSpool(d.went_to, [...was, id]) : { id, ask: d.stickers.length === 1 ? [s, d.stickers[0].uid] : null };
  } catch (e) { return { id }; }
}
// a sticker of a color sample was placed on a reader
function sampleScanned(r) {
  if (audit.active || batch.active) return toast(L("Color sample: {0}", `${r.product.line} ${cname(r.product)}`));
  openColor(r.product.id);
}
// how writing the link for phones onto a sticker went
function stickerState(m) {
  const color = m.what === "color", ok = m.state === "ok", over = ["ok", "old", "used", "refused"].includes(m.state), win = stickSheet?.what === m.what && stickSheet.id === m.id;
  const text = ok ? L(color ? "Done. Hold your phone to the sticker and this color opens." : "Link written. Hold your phone to the sticker and this spool opens.")
    : !over ? `${L("Not written yet")}. ${L("Hold the sticker still on the reader again until it beeps.")}`
    : m.state === "old" ? L("The sticker works at the reader. To write the link for phones, the reader needs its new firmware: Options › Devices and connections › NFC reader.")
    : m.state === "used" ? L("This tag holds data of its maker, so PixxelSpool doesn't write on it. It works at the reader, but not with a phone.")
    : L("This sticker can't be written. It works at the reader, but not with a phone.");
  const card = !color && panel?.kind === "spool" && panel.spool.id === m.id && $("#panel")?.getClientRects().length > 0;
  if (!color) { linkAwait(m.id, !over, over ? text : ""); if (card) render(); if (over) refresh().catch(() => {}); }
  if (win) return over ? stickNote(stickSheet, text, !ok) : stickWriting(stickSheet, true);
  if (card) return;      // it stands there
  toast(text, null, ok ? 5000 : 9000);
}
