// Star and tags of prints (marks.py), designer and licence of a print file
let printTags = [], markStar = false, markTags = [];      // all tags; the filter in Jobs › Prints
const MARK_STAR = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3.2 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1-5.4-3-5.4 3 1.1-6.1L3.2 9.6l6.1-.8z"/></svg>`;
const tagName = (id) => printTags.find((t) => t.id === id)?.name;
const markFiltered = () => markStar || markTags.length > 0;
const markFits = (m) => (!markStar || m.star) && markTags.every((t) => (m.tags || []).includes(t));
const markQuery = () => ({ star: markStar ? 1 : 0, tags: markTags.join(",") });
const starBtn = (key, on) => `<button type="button" class="starbtn${on ? " on" : ""}" data-star="${esc(key)}" aria-pressed="${!!on}" aria-label="${esc(L("Star"))}" title="${esc(on ? L("Remove the star") : L("Mark with a star"))}">${MARK_STAR}</button>`;
const tagMinis = (ids, max = 3) => { const n = (ids || []).map(tagName).filter(Boolean); return n.length ? `<span class="tagminis">${n.slice(0, max).map((x) => `<span>${esc(x)}</span>`).join("")}${n.length > max ? `<span>+${n.length - max}</span>` : ""}</span>` : ""; };
function setPrintTags(list) {
  printTags = list || []; markTags = markTags.filter(tagName); drawTagOpts();
}
// what is known here of a mark: the files of the archive, the loaded history, the open card
const markHolders = (key) => [...(arcData?.files || []).filter((f) => f.sha === key), ...(prnLog?.prints || []).filter((p) => p.mark === key),
  ...(printSheet ? [printSheet.p, ...(printSheet.same?.prints || [])].filter((p) => p.mark === key) : [])];
const markOf = (key) => { const h = markHolders(key)[0]; return { star: !!h?.star, tags: h?.tags || [] }; };
// the same button stays, with the focus on it
function markDraw(el, html) {
  const t = document.createElement("template"); t.innerHTML = html; const x = t.content.firstElementChild;
  for (const { name, value } of x.attributes) el.setAttribute(name, value);
  patchHtml(el, x.innerHTML);
}
async function setMark(key, patch) {
  let m; try { m = await api(`api/prints/mark/${encodeURIComponent(key)}`, { method: "PUT", body: patch }); } catch (e) { toast(tr(e.message)); return null; }
  for (const h of markHolders(key)) Object.assign(h, m);
  document.querySelectorAll("[data-markrow]").forEach((r) => { if (r.dataset.markrow === key) markDraw(r, markRow(key, m)); });
  document.querySelectorAll("[data-star]").forEach((b) => { if (b.dataset.star === key && b.classList.contains("on") !== !!m.star) markDraw(b, starBtn(key, m.star)); });
  if (listDlg?.which === "arctool") drawArchive();
  return m;
}
// one row in the card of a print and in "Print again": the star, and the tags to choose
const markRow = (key, m) => `<div class="drow markrow" data-markrow="${esc(key)}"><dt>${L("Tags")}</dt><dd>${starBtn(key, m.star)}<button type="button" class="tagedit" data-tagedit="${esc(key)}">${tagMinis(m.tags, 4) || `<span class="sub">${esc(L("Choose"))}</span>`}${CHEV}</button></dd></div>`;
document.addEventListener("click", (e) => {
  const s = e.target.closest?.("[data-star]"), t = e.target.closest?.("[data-tagedit]"); if (!s && !t) return;
  e.preventDefault(); e.stopPropagation();
  if (s) setMark(s.dataset.star, { star: !s.classList.contains("on") }); else tagPick(t.dataset.tagedit);
}, true);
// the star and the tags are buttons inside cards that react to Enter themselves
document.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches?.("[data-star], [data-tagedit]")) { e.preventDefault(); e.stopPropagation(); e.target.click(); } }, true);
const newTagForm = () => `<form class="tagnew"><input type="text" maxlength="40" placeholder="${esc(L("New tag"))}" aria-label="${esc(L("New tag"))}" autocomplete="off"><button class="small">${esc(L("Add"))}</button></form>`;
// a new tag from the little form; gives its id
async function addTag(form) {
  const inp = form.querySelector("input"), name = inp.value.trim(); if (!name) { inp.focus(); return null; }
  if (form._busy) return null; form._busy = true;      // a double tap: the second one said the tag exists already
  try { const d = await api("api/print-tags", { method: "POST", body: { name } }); inp.value = ""; setPrintTags(d.tags); return d.id; } catch (e) { toast(tr(e.message)); return null; } finally { form._busy = false; }
}
// the tags of a print file: a tap puts one on or takes it off, saved at once
async function tagPick(key) {
  // not known here (the list of files did not load): what is saved replaces its tags, so they have to be known first
  if (!markHolders(key).length) { await loadArchive(); if (!markHolders(key).length) return toast(prnFail.files || tr("Print not found")); }
  let tags = [...markOf(key).tags], wait = Promise.resolve();
  const sh = ordSheet(L("Tags"), esc(L("They count for every print of this file.")), `<div class="tagbar tagpick"></div>${newTagForm()}`, `<span class="grow"></span><button class="primary" data-ox>${esc(L("Done"))}</button>`, "ordsmall tagdlg");
  const box = sh.wrap.querySelector(".tagpick"), form = sh.wrap.querySelector("form");
  if (key.startsWith("print:")) sh.wrap.querySelector("h3 + .sub").remove();      // a print without a file: only this one
  const draw = () => { box.innerHTML = printTags.map((t) => `<button type="button" class="tagchip${tags.includes(t.id) ? " on" : ""}" aria-pressed="${tags.includes(t.id)}" data-tag="${t.id}">${esc(t.name)}</button>`).join("") || `<p class="sub">${esc(L("No tags yet."))}</p>`; };
  // one after the other: two quick taps must not overtake each other
  const save = () => { const now = [...tags]; draw(); wait = wait.then(async () => {
    if (!await setMark(key, { tags: now }) && tags.join() === now.join()) { tags = [...markOf(key).tags]; draw(); }      // not saved: as it was
  }); };
  sh.wrap.onclick = (e) => {
    const b = e.target.closest("[data-tag]"); if (!b) return;
    const id = +b.dataset.tag; tags = tags.includes(id) ? tags.filter((t) => t !== id) : [...tags, id]; save();
    box.querySelector(`[data-tag="${id}"]`)?.focus();
  };
  form.onsubmit = async (e) => { e.preventDefault(); const id = await addTag(form); if (id) { tags.push(id); save(); } };
  draw(); form.querySelector("input").focus({ preventScroll: true });
}
// the filter below the search; hidden as long as there is nothing to filter by
const markBar = (any) => !any && !printTags.length && !markFiltered() ? "" : `<div class="tagbar" role="group" aria-label="${esc(L("Filter"))}">
  <button type="button" class="tagchip star${markStar ? " on" : ""}" aria-pressed="${markStar}" data-mfstar>${MARK_STAR}${esc(L("With a star"))}</button>${printTags.map((t) =>
    `<button type="button" class="tagchip${markTags.includes(t.id) ? " on" : ""}" aria-pressed="${markTags.includes(t.id)}" data-mftag="${t.id}">${esc(t.name)}</button>`).join("")}</div>`;
function markFilterClick(e) {
  const s = e.target.closest("[data-mfstar]"), t = e.target.closest("[data-mftag]"); if (!s && !t) return false;
  if (s) markStar = !markStar; else { const id = +t.dataset.mftag; markTags = markTags.includes(id) ? markTags.filter((x) => x !== id) : [...markTags, id]; }
  drawArchive(); if (prnMode === "log") loadPrnLog(false, true);
  $(s ? "#arclist [data-mfstar]" : `#arclist [data-mftag="${t.dataset.mftag}"]`)?.focus();
  return true;
}
// Options › Print archive: all tags, to add, rename and delete
function drawTagOpts() {
  const box = $("#tagopts"); if (!box) return;
  box.innerHTML = printTags.map((t) => `<span class="tagchip own"><button type="button" data-tren="${t.id}" title="${esc(L("Rename"))}">${esc(t.name)}</button><button type="button" class="tagx" data-tdel="${t.id}" aria-label="${esc(L("Delete “{0}”", t.name))}">×</button></span>`).join("");
}
{
  const box = $("#tagopts"), form = document.createElement("div"); form.innerHTML = newTagForm();
  box.after(form.firstChild);
  box.nextElementSibling.onsubmit = async (e) => { e.preventDefault(); await addTag(e.currentTarget || box.nextElementSibling); };
  box.onclick = async (e) => {
    const r = e.target.closest("[data-tren]"), d = e.target.closest("[data-tdel]"), t = printTags.find((x) => x.id === +(r?.dataset.tren || d?.dataset.tdel)); if (!t) return;
    let out;
    try {
      if (r) {
        const v = await ask(L("New name for this tag:"), { title: L("Rename"), ok: L("Save"), input: { value: t.name } });
        if (v == null || !v.trim() || v.trim() === t.name) return;
        out = await api(`api/print-tags/${t.id}`, { method: "PATCH", body: { name: v } });
      } else {
        if (t.used && !await askConfirm(Lp(t.used, "The tag “{1}” is on {0} print file. It is taken off there, the file stays.", "The tag “{1}” is on {0} print files. It is taken off there, the files stay.", t.name), { title: L("Delete the tag?"), ok: L("Delete"), danger: true })) return;
        out = await api(`api/print-tags/${t.id}`, { method: "DELETE" });
      }
    } catch (err) { toast(tr(err.message)); return; }
    setPrintTags(out.tags); if (arcData) loadArchive();
  };
}
// ------------------------------------------------------------ designer and licence, as written into the file
// licences that rule out selling the print: NC of Creative Commons, and the "Standard Digital File License"
const noSale = (lic) => /(^|[^a-z])NC([^a-z]|$)|non[- ]?commercial|standard digital file|personal use/i.test(lic || "");
const designRows = (d) => !d ? "" : [d.by ? detRow(L("Designer"), esc(d.by)) : "",
  d.license ? detRow(L("License"), `<span>${esc(d.license)}${noSale(d.license) ? `<span class="sub warnc liconly">${esc(L("Not for sale, only for non-commercial use"))}</span>` : ""}</span>`) : ""].filter(Boolean).join("").replaceAll('<div class="drow', '<div data-design class="drow');
