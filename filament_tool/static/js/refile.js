// "Edit filament" at a spool: correct a typo or the material without the way through Options › Storage › Other brands
// (refile.py). The chip of a Bambu spool says what it is, there is nothing to correct
const canRefile = (s) => !amsTag(s);
async function refileSpool(s) {
  await Promise.all([loadBrands(), loadProducts()]);
  const ln = s.brand && brandData?.lines.find((x) => x.id === s.line_id), c = ln?.colors.find((x) => x.id === s.product_id);
  return c ? refileOwn(s, ln, c) : refilePick(s);
}
async function refileSave(s, body, close) {
  try {
    const sp = await api(`api/spools/${s.id}/filament`, { method: "POST", body });
    close(); await orSay(refresh()); loadBrands(); loadProducts();
    if (panel?.kind === "spool" && panel.spool.id === s.id) showSpool(sp);
    toast(L("Saved"));
  } catch (e) { toast(tr(e.message)); }
}
const refileRow = (t, field, cls = "") => `<label class="optrow${cls}"><span>${esc(t)}</span>${field}</label>`;
const refileSel = (id, opts, cur) => `<select id="${id}">${opts.map(([v, t]) => `<option value="${esc(v)}"${String(v) === String(cur) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
// a filament of one's own: every part of it can be changed
function refileOwn(s, ln, c) {
  const d = brandData, m = lineParts(ln), n = c.spools, empty = n - spoolsOf(c.id).length, key = "refile";
  const many = colsOf(c).map((x) => x.slice(0, 7)).filter(hexOk).slice(0, MAX_COLS).map(hexNorm);
  colDraft[key] = { cols: many.length > 1 ? many : [c.hex ? hexNorm(c.hex.slice(0, 7)) : "#888888"], at: 0 };
  let typed = false, all = true;
  const { wrap, close } = winFrame("orderdlg ordnew ordsmall brandwin refilewin", `<h3>${L("Edit filament")}</h3>
    <div class="optcard formcard">
      ${refileRow(L("Brand"), `<input id="rfBrand" type="text" autocomplete="off" list="rfBrands" value="${esc(ln.brand)}"><datalist id="rfBrands">${[...new Set(d.lines.map((x) => x.brand))].map((b) => `<option value="${esc(b)}">`).join("")}</datalist>`)}
      ${refileRow(L("Material"), refileSel("rfMat", d.materials.map((x) => [x, L(x)]), m.material))}
      ${refileRow(L("Suffix (optional)"), `<input id="rfExtra" type="text" autocomplete="off" value="${esc(m.extra)}" placeholder="${esc(L("e.g. Silk, Matte, HS"))}">`)}</div>
    <div class="optcard formcard">
      ${refileRow(L("Color name"), `<input id="rfName" data-cname type="text" autocomplete="off" value="${esc(c.color_name)}">`)}
      <div class="optrow rfcol"><span class="colpick" data-cpick>${colPick(key)}</span></div>
      ${refileRow(L("Item no. (optional)"), `<input id="rfSku" type="text" autocomplete="off" value="${esc(c.sku || "")}">`)}</div>
    ${n > 1 ? `<div class="rfscope"><span class="seg on-always" role="group" aria-label="${esc(L("Change for"))}"><button type="button" data-rfall="1">${esc(L("All {0} spools", n))}</button><button type="button" data-rfall="">${esc(L("Only this spool"))}</button></span>${empty > 0 ? `<p class="sub" id="rfEmpty">${esc(Lp(empty, "{0} of them is empty.", "{0} of them are empty."))}</p>` : ""}</div>` : ""}
    <p class="sub rfhint" id="rfHint" aria-live="polite"></p>
    <div class="actions"><button type="button" id="rfOther">${L("Choose another filament")}</button><span class="grow"></span><button data-ox>${L("Cancel")}</button><button class="primary" id="rfSave">${L("Save")}</button></div>`,
    { x: true, keep: () => typed, key: (e) => { if (e.key === "Enter" && e.target.matches("input:not([type=color])")) { e.preventDefault(); wrap.querySelector("#rfSave").click(); } } });
  const $w = (q) => wrap.querySelector(q), clean = (v) => v.replace(/\s+/g, " ").trim(), same = (a, b) => a.toLowerCase() === b.toLowerCase();
  const form = () => ({ brand: clean($w("#rfBrand").value), material: $w("#rfMat").value, extra: clean($w("#rfExtra").value), name: clean($w("#rfName").value), hex: colDraft[key].cols[0],
    colors: colDraft[key].cols.length > 1 ? [...colDraft[key].cols] : [], sku: clean($w("#rfSku").value) });
  const was = form();
  // what is sent: only what was changed; brand, material and suffix make the name of the line together
  const body = () => {
    const now = form(), ch = changedOnly(now, was), nm = ["brand", "material", "extra"];
    if (nm.some((k) => k in ch)) nm.forEach((k) => (ch[k] = now[k]));
    if ("hex" in ch || "colors" in ch) { ch.hex = now.hex; ch.colors = now.colors; }
    return ch;
  };
  // said before saving: where the filament goes, and that other colors stay
  const hint = () => {
    const f = form(), moved = ["brand", "material", "extra"].some((k) => f[k] !== was[k]), name = moved ? [f.brand, f.material, f.extra].filter(Boolean).join(" ") : ln.name;
    const to = moved ? d.lines.find((x) => x.name === name) || d.lines.find((x) => x.id !== ln.id && same(x.name, name)) : ln;
    const twin = to?.colors.find((x) => x.id !== c.id && same(x.color_name, f.name)), out = [];
    if (twin) out.push(L("“{0}” is there already. The spool joins it, with its color and item number.", `${to.name} ${twin.color_name}`));
    else if (moved && f.brand) out.push(to ? L("Goes to your line “{0}”.", to.name) : ln.colors.length > 1 || !all && n > 1 ? L("PixxelSpool adds the line “{0}”.", name) : "");
    if (moved && ln.colors.length > 1) out.push(L("The other colors of “{0}” stay as they are.", ln.name));
    $w("#rfHint").textContent = out.filter(Boolean).join(" ");
    wrap.querySelectorAll("[data-rfall]").forEach((b) => { const on = !!b.dataset.rfall === all; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
    if ($w("#rfEmpty")) $w("#rfEmpty").hidden = !all;
  };
  bindColPick($w("[data-cpick]"), key); hint();
  for (const ev of ["input", "change"]) wrap.addEventListener(ev, () => { typed = true; hint(); });
  wrap.querySelectorAll("[data-rfall]").forEach((b) => (b.onclick = () => { all = !!b.dataset.rfall; hint(); }));
  $w("[data-cpick]").addEventListener("click", (e) => { if (e.target.closest("button")) { typed = true; hint(); } });
  $w("#rfOther").onclick = () => { close(); refilePick(s); };
  $w("#rfSave").onclick = onceAtATime(async () => {
    if (!hexOk($w("[data-chext]").value)) return toast(L("Please enter the color as HEX, e.g. #1A2B3C"));
    const ch = body(); if (!Object.keys(ch).length) return close();
    await refileSave(s, { ...ch, all }, close);
  });
}
// a color that is there already, of Bambu Lab or of one's own: only this spool
function refilePick(s) {
  const brands = [BAMBU_BRAND, ...[...new Set(manLines.map((l) => l.brand))].sort()], of = (b) => products.filter((p) => (p.brand || BAMBU_BRAND) === b);
  const byName = (a, z) => String(a[1]).localeCompare(String(z[1]));
  const lines = (b) => [...new Set(of(b).map((p) => p.line))].sort().map((x) => [x, x]);
  const colors = (b, l) => of(b).filter((p) => p.line === l).map((p) => [p.id, cname(p) + (p.bambu_no ? " · " + p.bambu_no : "")]).sort(byName);
  const { wrap, close } = winFrame("orderdlg ordnew ordsmall brandwin refilewin", `<h3>${L("Choose another filament")}</h3>
    <p class="sub">${esc(L("For spool #{0}. Its slot, what is left, dates and history stay.", s.id))}</p>
    <div class="optcard formcard">${refileRow(L("Brand"), refileSel("rpBrand", brands.map((b) => [b, b]), s.brand || BAMBU_BRAND))}
      ${refileRow(L("Line"), refileSel("rpLine", [], ""))}${refileRow(L("Color"), `<span class="rpcol"><span class="swatch" id="rpSw" aria-hidden="true"></span>${refileSel("rpColor", [], "")}</span>`)}</div>
    <div class="actions"><span class="grow"></span><button data-ox>${L("Cancel")}</button><button class="primary" id="rpSave">${L("Save")}</button></div>`, { x: true });
  const $w = (q) => wrap.querySelector(q), fill = (q, opts, cur) => { $w(q).innerHTML = refileSel("x", opts, cur).replace(/^<select[^>]*>|<\/select>$/g, ""); };
  const draw = () => { const p = products.find((x) => x.id === +$w("#rpColor").value); $w("#rpSw").style.cssText = p ? swBg(p) : ""; $w("#rpSave").disabled = !p || p.id === s.product_id; };
  const drawColors = () => { fill("#rpColor", colors($w("#rpBrand").value, $w("#rpLine").value), s.product_id); draw(); };
  const drawLines = () => { fill("#rpLine", lines($w("#rpBrand").value), s.line); drawColors(); };
  $w("#rpBrand").onchange = drawLines; $w("#rpLine").onchange = drawColors; $w("#rpColor").onchange = draw; drawLines();
  $w("#rpSave").onclick = onceAtATime(() => refileSave(s, { product_id: +$w("#rpColor").value }, close));
}
