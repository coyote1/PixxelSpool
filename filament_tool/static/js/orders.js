// Shopping list, orders, parcels
// ------------------------------------------------------------ shopping list, drying, usage
// (for href="…": escaped; a shop link typed in by hand without http(s) gets https://, never another scheme)
const shopUrl = (p) => esc(p.brand
  ? (p.shop_url ? (/^https?:\/\//i.test(p.shop_url) ? p.shop_url : "https://" + p.shop_url.replace(/^[a-z][\w+.-]*:\/*/i, ""))
    : "https://www.google.com/search?q=" + encodeURIComponent(`${p.line} ${p.color_name || ""} filament`))
  : `https://${STORE()}.store.bambulab.com/search?q=` + encodeURIComponent(`${p.line} ${p.name_en || p.color_name || ""}`));
// #58/#62: status of a listed color (only a note for you) and "buy as refill"
const SHOP_STATES = () => [["", L("Noted")], ["cart", L("In cart")], ["ordered", L("Ordered")], ["soldout", L("Out of stock")]];
const stateSel = (p, attr) => `<select class="stsel st-${esc(p.state || "open")}" ${attr}="${p.id}" aria-label="${esc(L("Status"))}" title="${esc(L("Status"))}">${
  SHOP_STATES().map(([v, l]) => `<option value="${v}"${(p.state || "") === v ? " selected" : ""}>${esc(v === "ordered" && p.parcel ? L("Shipped") : l)}</option>`).join("")}</select>`;   // #121: in a parcel = shipped
// beta.15: only with a spool -> no refill button; only as a refill -> always on
const refillBtn = (p, attr) => p.sold_as === "spool" ? "" : p.sold_as === "refill" ? `<button class="small rfl on" disabled aria-pressed="true" title="${esc(L("Bambu Lab sells this color only as a refill."))}">✓ ${L("Refill")}</button>` : `<button class="small rfl${p.refill ? " on" : ""}" ${attr} aria-pressed="${p.refill ? "true" : "false"}" title="${esc(L("Buy as refill (no spool)"))}">${p.refill ? "✓ " : ""}${L("Refill")}</button>`;
// #69: a color can be on the list once not ordered yet and once per order; openOf is the one not ordered yet
const openOf = (pid) => insights?.shopping?.noted?.find((x) => x.id === pid && x.state !== "ordered");
const orderedOf = (pid) => (insights?.shopping?.noted || []).filter((x) => x.id === pid && x.state === "ordered").reduce((a, x) => a + (x.qty || 1), 0);
// "+N to the shopping list": what is still missing to the minimum, spools already ordered count as there (as for "below minimum"); at least one
const needOf = (p) => Math.max(1, wantOf(p) - p.owned - orderedOf(p.id));
// #70: one status per color for the catalog: shipped > ordered > in cart > on the list > out of stock
function catState(pid) {
  const es = (insights?.shopping?.noted || []).filter((x) => x.id === pid);
  if (!es.length) return "";
  if (es.some((x) => x.state === "ordered" && x.parcel)) return "shipped";
  if (es.some((x) => x.state === "ordered")) return "ordered";
  const o = es.find((x) => x.state !== "ordered");
  return o.state === "cart" ? "cart" : o.state === "soldout" ? "soldout" : "list";
}
const notedLabel = (pid) => ({ shipped: L("shipped"), ordered: L("ordered"), cart: L("in cart"), soldout: L("out of stock") })[catState(pid)] || L("on the list");
const chipP = (p, extra = "", unnote = false, note = false) => `<li${unnote ? ` data-k="${p.id}${p.state === "ordered" ? "-" + esc(p.order || "") : ""}"` : ""}${unnote && p.state ? ` class="st-${esc(p.state)}"` : ""}${unnote && p.state === "ordered" ? ` data-o="${esc(p.order || "")}"` : ""}>${sw(p)}<span class="grow">${esc(p.line)} ${esc(cname(p))} <span class="sub">${esc(p.bambu_no ?? "")}${extra}</span></span>
  ${unnote ? refillBtn(p, `data-refill="${p.id}"`) || `<span class="rflgap" aria-hidden="true"></span>` : ""}${p.discontinued ? `<span class="discmark" title="${esc(L("Bambu Lab no longer sells this color"))}">${L("no longer available")}</span>` : `<a class="btn small" href="${shopUrl(p)}" target="_blank" rel="noopener">${L("Shop")}</a>`}${unnote ? stateSel(p, "data-state") : ""}${unnote ? `<span class="qty" role="group" aria-label="${esc(L("Number of spools"))}"><button class="small" data-qty="${p.id}" data-d="-1" title="${esc(p.qty > 1 ? L("One less") : L("Remove from shopping list"))}" aria-label="${esc(p.qty > 1 ? L("One less") : L("Remove from shopping list"))}">${p.qty > 1 ? "−" : "×"}</button><b>${p.qty || 1}</b><button class="small" data-qty="${p.id}" data-d="1" title="${esc(L("One more"))}" aria-label="${esc(L("One more"))}">+</button></span>` : ""}${note ? `<button class="small" data-note="${p.id}" title="${esc(L("Add to shopping list"))}" aria-label="${esc(L("Add to shopping list"))}">+</button>` : ""}</li>`;
// FLIP: remember where keyed rows are before a redraw, then let them glide from there to their new place;
// the row that travels furthest is lifted above the others, new rows fade in
function flipKeep(root, sel) { const m = new Map(); root?.querySelectorAll(sel).forEach((el) => m.set(el.dataset.k, el.getBoundingClientRect())); return m; }
// lead: the key of the row the user moved, it is the one that is lifted
function flipPlay(root, sel, before, lead = null) {
  if (CALM.matches || !before.size || !root) return;
  const moves = [];
  root.querySelectorAll(sel).forEach((el) => el.getAnimations().forEach((a) => a.id === "flip" && a.cancel()));
  root.querySelectorAll(sel).forEach((el) => {
    const a = before.get(el.dataset.k);
    if (!a) return el.animate([{ opacity: 0, transform: "scale(.97)" }, { opacity: getComputedStyle(el).opacity, transform: "none" }], { duration: 320, easing: "ease-out" });
    const b = el.getBoundingClientRect(), dx = a.left - b.left, dy = a.top - b.top;
    if (Math.abs(dx) >= 1 || Math.abs(dy) >= 1) moves.push({ el, dx, dy });
  });
  const far = moves.reduce((m, x) => (!m || Math.abs(x.dy) > Math.abs(m.dy) ? x : m), null);
  for (const { el, dx, dy } of moves) {
    const lift = lead != null ? el.dataset.k === String(lead) : el === far.el && Math.abs(dy) > el.offsetHeight * 1.2;
    if (lift) { el.classList.add("fliplift"); setTimeout(() => el.classList.remove("fliplift"), 560); }
    el.animate(lift ? [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: `translate(${dx / 2}px, ${dy / 2}px) scale(1.025)`, offset: .45 }, { transform: "none" }]
      : [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { id: "flip", duration: lift ? 560 : 420, easing: "cubic-bezier(.25,.8,.25,1)" });
  }
}
let shopTurn = Promise.resolve();
async function setNoted(pid, on) {
  try { insights = await api("api/shoplist", { method: "POST", body: { product_id: pid, on } }); drawInsights(); drawCatalog();
        toast(L(on ? "Added to the shopping list" : "Removed from the shopping list")); }
  catch (e) { toast(e.message); }
}
// minimum stock per color (Options › shopping list): below it the color goes on the shopping list
const minStock = (pid) => +(SET().min_stock?.[String(pid)] || 0);
async function askMinStock(pid, name) {
  const cur = minStock(pid);
  const v = await ask(L("How many spools of {0} do you always want to have? Below that number the color goes on the shopping list. 0 = only when the last spool is used up.", name),
    { input: { inputmode: "numeric", value: String(cur), step: [0, 99] }, ok: L("Save"), title: L("Minimum stock") });
  if (v === null) return false;
  const n = parseInt(String(v).trim() || "0", 10);
  if (isNaN(n) || n < 0 || n > 99) { toast(L("Please enter a number from 0 to 99.")); return false; }
  try { insights = await api("api/minstock", { method: "POST", body: { product_id: pid, n } }); await refresh(); toast(L("Saved")); return true; }
  catch (e) { toast(e.message); return false; }
}
function foldHead(id, title, sum, open) {
  return `<h3 class="fold" id="${id}"><span ${KEYS}>${title}</span> <span class="sub foldsum">${sum}</span><span class="chev" aria-hidden="true">›</span></h3>`;
}
// #172: Bambu Lab volume discount (page Shopping): steps from n spools, counted per line or over all lines
const bulkCfg = () => ({ on: false, per: "line", tiers: [], skip: [], add: [], ...(SET().bulk || {}) });
// lines with the shop's volume discount (as listed in the store), changed by hand with skip/add
const bulkLine = (line, c = bulkCfg()) => (insights?.shopping?.bulk_lines || []).includes(line) ? !c.skip.includes(line) : (c.add || []).includes(line);
const bulkOn = (line, brand) => { const c = bulkCfg(); return c.on && !brand && !!line && bulkLine(line, c); };
// the shop counts all discounted spools of an order together, lines may be mixed
const bulkKey = () => "*";
const bulkRate = (n) => bulkCfg().tiers.reduce((r, t) => n >= t.n ? t.pct : r, 0);
const bulkNext = (n) => bulkCfg().tiers.find((t) => t.n > n) || null;
const nIn = (i, n) => `<input data-bn="${i}" type="number" min="1" max="999" inputmode="numeric" value="${n}">`;
const bulkTyping = () => document.activeElement?.matches("#bulkbox [data-bn], #bulkbox [data-bp]");
// changed on another device: shown here too, a switch tapped here would save the old steps again
function followBulk() { const box = $("#bulkbox"); if (box?._cfg && box._cfg !== JSON.stringify(bulkCfg()) && !bulkTyping()) drawBulk(); }
function drawBulk(draft) {
  const box = $("#bulkbox"); if (!box) return;
  const c = draft || JSON.parse(JSON.stringify(bulkCfg()));
  box._cfg = JSON.stringify(bulkCfg());
  const lines = [...new Set((products || []).filter((p) => !p.brand && !p.discontinued).map((p) => p.line))].sort();
  const open = !!box.querySelector(".bulklines")?.open;
  box.innerHTML = `<div class="optcard"><div class="optrow"><span>${L("Volume discount is on")}</span><label class="tgl"><input type="checkbox" role="switch" id="bulkOn" aria-label="${esc(L("Volume discount is on"))}" ${c.on ? "checked" : ""}><span class="tglui" aria-hidden="true"></span></label></div>
    <div class="bulktiers">${c.tiers.map((t, i) => `<div class="optrow"><span class="btfrom">${L("from {0} spools", nIn(i, t.n))}</span><span class="inline"><input type="text" data-bp="${i}" inputmode="decimal" aria-label="${esc(L("Discount"))}" value="${String(t.pct).replace(".", DEC())}"> % <button type="button" class="small" data-bdel="${i}" aria-label="${esc(L("Remove"))}">×</button></span></div>`).join("")}
</div>
    <div class="optfoot"><button class="small" id="bulkAdd">+ ${L("Step")}</button><button class="small" id="bulkReset">${L("Current Bambu Lab steps")}</button></div></div>
    <div class="optcard"><details class="bulklines winfold"${open ? " open" : ""}><summary>${L("Lines with discount")} <span class="sub">${esc(L("{0} of {1}", lines.filter((l) => bulkLine(l, c)).length, lines.length))}</span></summary>
      <p class="sub">${L("Not every line is part of a sale. Ticked: the lines with volume discount in the Bambu Lab store.")}</p>
      <div class="bulkgrid">${lines.map((l) => `<label class="chk"><input type="checkbox" data-bl="${esc(l)}" ${bulkLine(l, c) ? "checked" : ""}> ${esc(l)}</label>`).join("")}</div></details></div>`;
  $("#bulkI").dataset.ihelp = L("Bambu Lab often gives a discount from 4 spools on during a sale. The steps change from sale to sale: switch it on while one runs and adjust the steps. Recording an order then suggests the discounted prices, and the shopping list shows how many spools are missing for the next step.");
  const read = () => ({ on: $("#bulkOn").checked, per: "all",
    tiers: c.tiers.map((t, i) => ({ n: parseInt(box.querySelector(`[data-bn="${i}"]`).value, 10) || t.n, pct: parseFloat(String(box.querySelector(`[data-bp="${i}"]`).value).replace(",", ".")) || t.pct })),
    ...bulkPick() });
  const bulkPick = () => { const std = insights?.shopping?.bulk_lines || [], bl = [...box.querySelectorAll("[data-bl]")];
    if (!std.length) return { skip: c.skip || [], add: c.add || [] };      // not loaded yet: the choice stays as it is
    return { skip: bl.filter((x) => !x.checked && std.includes(x.dataset.bl)).map((x) => x.dataset.bl), add: bl.filter((x) => x.checked && !std.includes(x.dataset.bl)).map((x) => x.dataset.bl) }; };
  $("#bulkAdd").onclick = () => { const d = read(); const last = d.tiers[d.tiers.length - 1]; d.tiers.push({ n: (last?.n || 0) + 2, pct: Math.min(99, (last?.pct || 0) + 5) }); store(d); };
  box.querySelectorAll("[data-bdel]").forEach((b) => (b.onclick = () => { const d = read(); d.tiers.splice(+b.dataset.bdel, 1); store(d); }));
  $("#bulkReset").onclick = () => store({ ...read(), tiers: [{ n: 4, pct: 25 }, { n: 6, pct: 35 }, { n: 10, pct: 43 }, { n: 14, pct: 47 }] });
  // every change is kept right away, as in the other settings
  const store = async (d, stay) => { await saveSettings({ bulk: d }); if (!stay || !bulkTyping()) drawBulk(); drawInsights(); };
  box.onchange = () => store(read(), true);      // whoever types on in the next field keeps it
  box.onmousedown = (e) => { if (bulkTyping() && e.target.closest("button")) e.preventDefault(); };      // the field keeps the focus: drawing anew would take the button away under the tap
}
// shopping list: how many spools are missing for the next step (counts what is noted and not ordered yet)
function bulkHint(list) {
  if (!bulkCfg().on) return "";
  const cnt = {};
  for (const p of list) if (p.state !== "ordered" && p.state !== "soldout" && bulkOn(p.line, p.brand)) cnt[bulkKey(p.line)] = (cnt[bulkKey(p.line)] || 0) + (p.qty || 1);
  const pctT = (x) => String(x).replace(".", DEC());
  const out = Object.entries(cnt).map(([k, n]) => ({ k, n, now: bulkRate(n), next: bulkNext(n) })).filter((x) => x.next || x.now)
    .sort((a, b) => (a.next ? a.next.n - a.n : 99) - (b.next ? b.next.n - b.n : 99)).slice(0, 3)
    .map((x) => { const who = x.k === "*" ? "" : x.k + ": ";
      return esc(who + (x.next ? L("{0} more for {1} % off", x.next.n - x.n, pctT(x.next.pct)) + (x.now ? " " + L("(now {0} %)", pctT(x.now)) : "") : L("{0} % off", pctT(x.now)))); });
  return out.length ? `<span class="sub bulkhint">${out.join(" · ")}</span>` : "";
}
// #64: record a shop order: which listed colors, how many, shop price per spool, shipping and Bambu Lab credits.
// Shipping and credits are shared out by price; the result is filled in when the new spools are scanned.
// ed: "Edit order" in the same window: {order, lines (its colors, api/orders/…/lines), balance (credits now)}. The colors
// of the order are ticked, those on the shopping list below them can be added; unticked ones go back on the list.
// the credits an order added to the balance (creditbook.added_credits): none for one imported as a past order
const credAdded = (o) => o.credits_booked === false ? 0 : o.credits_added != null ? +o.credits_added : o.imported && !o.credits_due ? 0 : +o.credits_earned || 0;
// the credits balance after changing an order to used/earned; have: what there is for it without the order
function credAfter(o, balance, used, earned) {
  if (o.cred_fixed) return { have: Infinity, after: Math.max(0, balance + (o.cred_late ? earned - (+o.credits_earned || 0) : 0)) };       // compared with Bambu Lab since: that number stays
  const diff = credAdded(o) ? earned - (+o.credits_earned || 0) : 0;
  if (o.imported) return { have: Infinity, after: Math.max(0, balance + diff) };
  const have = balance + (o.credits_taken != null ? +o.credits_taken : +o.credits_used || 0);
  return { have, after: Math.max(0, have - Math.min(have, used) + diff) };
}
function orderDialog(ed = null) {
  const extraNames = (ed?.extra || []).map((x) => `${x.qty}× ${x.name} (${money(x.total)})`).join(", ");
  const o0 = ed?.order, inOrd = new Set((ed?.lines || []).map((p) => p.id));
  const open = (insights?.shopping?.noted || []).filter((p) => p.state !== "ordered" && p.state !== "soldout" && !inOrd.has(p.id));
  const all = ed ? [...ed.lines.map((p) => ({ ...p, ordLine: true })), ...open] : open;
  if (!all.length) return;
  const inCart = all.some((p) => p.state === "cart");
  const num = numOf;
  const rowHtml = (p) => `<li data-oi="${p.id}"${p.free ? ' data-free="1"' : ""} data-line="${esc(p.line)}" data-uvp="${p.uvp ?? ""}" data-uvpr="${p.uvp_refill ?? ""}" data-brand="${p.brand ? 1 : ""}">
      <label class="ordchk"${p.arrived ? ` title="${esc(L("Spools of it have arrived already: it stays part of the order."))}"` : ""}><input type="checkbox" ${(ed ? p.ordLine : !inCart || p.state === "cart") ? "checked" : ""}${p.arrived ? " disabled" : ""}>${sw(p)}<span class="grow"><span class="oname">${esc(p.line)} ${esc(cname(p))}</span>
        <span class="ometa"><span class="sub">${esc(p.bambu_no ?? "")}</span>${p.arrived ? `<span class="oarr">${esc(L("{0} arrived", p.arrived))}</span>` : ""}<button type="button" class="small rfl${p.refill ? " on" : ""}" data-orf aria-pressed="${p.refill ? "true" : "false"}"${p.sold_as === "spool" ? " hidden" : p.sold_as === "refill" ? " disabled" : ""}>${p.refill ? "✓ " : ""}${L("Refill")}</button></span></span></label>
      <span class="ordf">${ceStep(`class="oq"${p.arrived ? ` data-min="${p.arrived}"` : ""} aria-label="${esc(L("Number of spools"))}"`, p.qty || 1, p.arrived || 1, 99)}
      ${p.ordLine   // a line of the order being edited: its price as recorded, it follows the number of spools until typed
        ? `<input class="op" inputmode="decimal" data-money data-follow="1" data-unit="${p.total != null ? p.total / (p.qty || 1) : ""}" value="${esc(p.total != null ? priceStr(p.total) : "")}" placeholder="–" aria-label="${esc(L("Price for this line"))}">`
        : `<input class="op" inputmode="decimal" data-money data-auto="1" data-unit="${p.price_hint ?? ""}" data-unitr="${p.price_hint_refill ?? ""}" value="${esc(((u) => u != null ? priceStr(u * (p.qty || 1)) : "")(p.refill && p.price_hint_refill != null ? p.price_hint_refill : p.price_hint))}" placeholder="–" aria-label="${esc(L("Price for this line"))}">`}<span class="sub">${esc(CUR())}</span><span class="obulk" hidden></span></span>
      <span class="ordgrip" title="${esc(L("Hold and drag to match your order"))}" aria-hidden="true">${icoSvg("grip")}</span></li>`;
  // laid out like the print archive: an invoice card, the lines on one surface, tiles for shipping, credits and total
  const w = winFrame(`orderdlg ordnew${ed ? " ordedit" : ""}`, `<h3>${ed ? L("Edit order") : L("Record an order")}</h3>
    <p class="sub">${ed ? L("A color you uncheck goes back to your shopping list. Prices per spool are calculated anew, also for spools that are here already.")
      : L("New spools get their price from it when you scan them, with shipping and credits.")}</p>
    <div class="ordcols">
    <div class="oa-list">
    <ul class="shop orditems" id="oItems">${all.map(rowHtml).join("")}</ul>
    <p class="sub ordhint">${L("Price of the whole line as in the cart, with volume discount.")}</p>
    ${ed?.extra?.length ? `<p class="sub ordhint">${esc(L("Not in the catalog yet: {0}", extraNames))}</p>` : ""}
    <div class="ordrestbox" id="oRestBox" hidden><h4>${L("Not on this invoice")}</h4><p class="sub">${L("They stay on your shopping list.")}</p>
      <ul class="shop orditems ordrest" id="oRest"></ul></div>
    </div>
    <div class="oa-side">
    ${ed ? "" : `<div class="advcard ordinv oa-inv"><span class="advico" aria-hidden="true">${icoSvg("file")}</span><div class="grow">
      <div class="oinvhead"><b>${L("Add the invoice (PDF)")}</b><p class="sub">${L("Optional: fills in the order from your Bambu Lab invoice.")}</p>
      <button type="button" class="small" data-oinvp>${L("Choose PDF")}</button></div>
      <div class="ordinvmsg" id="oInvMsg" role="status"></div></div></div>`}
    <div class="kpis ordkpis oa-kpis">
      ${ed ? `<label class="kpi odate"><span class="sub">${L("Ordered on")}</span><span class="kin">${dayIn(`id="oDay" max="${todayIso()}"`, o0.date || "")}</span></label>` : ""}
      <label class="kpi"><span class="sub">${L("Shipping")}</span><span class="kin"><input id="oShip" inputmode="decimal" data-money value="${ed ? esc(priceStr(o0.shipping || 0)) : priceStr(0)}"><span>${esc(CUR())}</span></span></label>
      <label class="kpi" title="${esc(L("A gift card or credit from a referral, in money. These are not Bambu Lab credits."))}"><span class="sub">${L("Store credit used")}</span><span class="kin"><input id="oGift" inputmode="decimal" data-money value="${ed ? esc(priceStr(o0.gift || 0)) : priceStr(0)}"><span>${esc(CUR())}</span></span></label>
      <label class="kpi"><span class="sub">${L("Credits used")}</span><span class="kin"><input id="oUsed" inputmode="numeric" value="${ed ? +o0.credits_used || 0 : 0}"></span></label>
      <label class="kpi oearn"><span class="sub">${L("Credits earned")} <span class="oest">${L("estimated")}</span></span><span class="kin"><input id="oEarn" inputmode="numeric" value="${ed ? +o0.credits_earned || 0 : 0}"></span></label>
    </div>
    <div class="ordsum oa-sum" id="oSum"></div>
    </div>
    </div>
    <div class="actions"><span class="grow"></span><button data-ox>${L("Cancel")}</button><button class="primary" data-ook>${ed ? L("Save") : L("Save order")}</button></div>`, { x: true }), { wrap, close } = w;
  const rows = () => [...wrap.querySelectorAll("[data-oi]")].map((li) => ({ li, id: +li.dataset.oi, on: li.querySelector("input[type=checkbox]").checked,
    qty: Math.max(1, Math.min(99, parseInt(li.querySelector(".oq").value, 10) || 1)), total: li.querySelector(".op").value.trim(),
    refill: li.querySelector("[data-orf]").classList.contains("on") }));
  // #172: volume discount: prices nobody typed are the list price minus the step reached (per line or over all lines)
  const applyBulk = () => {
    const c = bulkCfg(), rs = rows(), cnt = {};
    for (const x of rs) if (x.on && bulkOn(x.li.dataset.line, x.li.dataset.brand)) cnt[bulkKey(x.li.dataset.line)] = (cnt[bulkKey(x.li.dataset.line)] || 0) + x.qty;
    for (const x of rs) {
      const tag = x.li.querySelector(".obulk"), on = x.on && bulkOn(x.li.dataset.line, x.li.dataset.brand);
      const pct = on ? bulkRate(cnt[bulkKey(x.li.dataset.line)] || 0) : 0;
      // refills have their own list price (3 € less at Bambu Lab)
      const op = x.li.querySelector(".op"), uvp = parseFloat(x.refill ? x.li.dataset.uvpr : x.li.dataset.uvp);
      // the discount mark only on prices it worked out (not on typed ones or those from the invoice)
      tag.hidden = !pct || !op.dataset.auto; tag.textContent = pct ? `−${String(pct).replace(".", DEC())} %` : "";
      if (!op.dataset.auto) continue;
      if (c.on && on && uvp > 0) op.value = priceStr(uvp * x.qty * (1 - pct / 100));
      else if ((x.refill && op.dataset.unitr !== "" ? op.dataset.unitr : op.dataset.unit) !== "") op.value = priceStr(+(x.refill && op.dataset.unitr !== "" ? op.dataset.unitr : op.dataset.unit) * x.qty);
    }
  };
  // lines without a color of the catalog: from the order being edited, or from the invoice just read
  let saving = false, extras = ed?.extra || [], inv0 = o0 || null;
  const extraSum = () => extras.reduce((a, x) => a + (+x.total || 0), 0);
  const sum = () => {
    applyBulk();
    const r = rows().filter((x) => x.on), sub = r.reduce((a, x) => a + num(x.total), 0) + extraSum(), ship = num($("#oShip").value), used = credInt($("#oUsed").value), gift = num($("#oGift").value);
    // with an invoice the credits earned are estimated (it does not say them): rate × paid for the spools, rounded up
    const eo = $("#oEarn"); if (eo.dataset.rate) eo.value = String(Math.ceil(+eo.dataset.rate * Math.max(0, sub - credVal(used, inv0)) - 1e-6));
    // editing: the credits this order took are back in what there is; earned ones already booked change by the difference
    const was = +o0?.credits_earned || 0, earn = credInt(eo.value), ca = ed ? credAfter(o0, ed.balance, used, earn) : null, cr = ed ? ca.have : +SET().credits || 0;
    const n = r.reduce((a, x) => a + x.qty, 0);
    const after = ed ? ca.after : Math.max(0, cr - used);
    const later = ed ? (o0.credits_booked === false || !was ? earn : 0) : earn;
    $("#oSum").innerHTML = `<div class="ordtot"><span class="sub">${L("Total")}</span><b>${money(Math.max(0, sub + ship - credVal(used, inv0) - gift))}</b>
      <span class="sub">${esc(Lp(n, "{0} spool", "{0} spools"))} · ${L("credits afterwards: {0}", after.toLocaleString(NUMLOC()))}${later ? " · " + esc(L("+{0} 14 days after delivery", later.toLocaleString(NUMLOC()))) : ""}</span></div>
      <dl class="ordbrk"><dt>${L("Subtotal")}</dt><dd>${money(sub)}</dd><dt>${L("Shipping")}</dt><dd>${money(ship)}</dd>
      <dt>${L("Credits")}</dt><dd>${used ? "−" : ""}${money(credVal(used, inv0))}</dd>${gift ? `<dt>${L("Store credit")}</dt><dd>−${money(gift)}</dd>` : ""}</dl>
      ${used > cr ? `<span class="sub span2 owarn" role="status">${esc(L("That is more than the {0} credits PixxelSpool knows of. Compare your credits with the Bambu Lab shop once.", cr.toLocaleString(NUMLOC())))}</span>` : ""}
      <span class="span2 ocrcmp"><button type="button" class="small${used > cr ? " primary" : ""}" data-ocrcmp>${L("Compare with Bambu Lab")}</button></span>`;
    // more credits typed in than PixxelSpool knows of: the tile itself turns orange right away, not only the note below
    $("#oUsed").closest(".kpi").classList.toggle("over", used > cr);
    wrap.querySelector("[data-ook]").disabled = !r.length || saving;
  };
  wrap.oninput = (e) => {
    // a price nobody typed follows the number of spools; once typed, it stays as typed
    if (e.target.matches(".op")) { delete e.target.dataset.auto; delete e.target.dataset.follow; }
    if (e.target.id === "oEarn" && e.target.dataset.rate) { delete e.target.dataset.rate; e.target.closest(".kpi").classList.remove("est"); }
    if (e.target.matches(".oq")) { const op = e.target.closest("li").querySelector(".op");
      if ((op.dataset.auto || op.dataset.follow) && op.dataset.unit !== "") op.value = priceStr(+op.dataset.unit * Math.max(+e.target.dataset.min || 1, parseInt(e.target.value, 10) || 1)); }
    sum();
  };
  wrap.onchange = sum;
  wrap.addEventListener("click", (e) => { const b = e.target.closest(".cestep [data-step]"), i = b?.parentNode.querySelector(".oq"); if (!i) return;
    i.value = Math.min(+i.max, Math.max(+i.min, (parseInt(i.value, 10) || 1) + +b.dataset.step)); i.dispatchEvent(new Event("input", { bubbles: true })); });
  // the shop invoice: fills in the lines (ticked, number, price, refill), shipping and credits; colors that are not on
  // the shopping list come in as lines of their own. Each line says where it stands with the invoice.
  let invTok = "", invPaid = null;
  const invMsg = (html) => { wrap.querySelector("#oInvMsg").innerHTML = html; };
  const tag = (li, cls, text) => { li.querySelector(".oinvtag")?.remove();
    if (text) li.querySelector(".ordchk .grow").insertAdjacentHTML("beforeend", `<span class="oinvtag ${cls}">${esc(text)}</span>`); };
  let invBusy = false, picking = false;
  w.keep = () => invBusy || picking;       // a click from the file chooser landing on the backdrop
  // the lines put aside as "not on this invoice" back into the order, ticked as before
  const unsplit = () => { const ul = wrap.querySelector("#oItems");
    for (const li of [...wrap.querySelectorAll("#oRest > li")]) { li.querySelector("input[type=checkbox]").checked = li.dataset.was === "1"; ul.append(li); }
    wrap.querySelector("#oRestBox").hidden = true; };
  const linesWas = new Map();     // what a line said before an invoice filled it in
  const unfill = () => {
    for (const [li, b] of linesWas) {
      const op = li.querySelector(".op"), rf = li.querySelector("[data-orf]");
      li.querySelector("input[type=checkbox]").checked = b.on; li.querySelector(".oq").value = b.qty; op.value = b.price;
      if (b.auto) op.dataset.auto = "1";
      rf.classList.toggle("on", b.refill); rf.setAttribute("aria-pressed", b.refill); rf.textContent = (b.refill ? "✓ " : "") + L("Refill");
    }
    linesWas.clear();
  };
  let costsWas = null;       // shipping and credits used before an invoice filled them in
  const dropInvoice = () => {
    if (costsWas) { [$("#oShip").value, $("#oUsed").value] = costsWas; costsWas = null; }
    invTok = ""; invPaid = inv0 = null; extras = []; invMsg(""); wrap.querySelector(".ordinv").classList.remove("has");
    wrap.querySelectorAll(".oinvtag").forEach((x) => x.remove()); wrap.querySelectorAll("[data-frominv]").forEach((x) => x.remove()); unsplit(); unfill();
    if ($("#oEarn").dataset.rate) { delete $("#oEarn").dataset.rate; $("#oEarn").value = "0"; $("#oEarn").closest(".kpi").classList.remove("est"); }
    sum();
  };
  const noInvoice = (msg) => { dropInvoice(); invMsg(`<p class="owarn">${inIcon("alert")} ${esc(msg)}</p>`); };
  const useInvoice = async (file) => {
    const btn = wrap.querySelector("[data-oinvp]");
    invBusy = true; btn.disabled = true;
    try { await showInvoice(file); }
    catch (e) { noInvoice(tr(e.message || String(e))); }
    finally { invBusy = false; btn.disabled = false; }
  };
  const showInvoice = async (file) => {
    invMsg(`<p class="sub">${esc(L("Reading the invoice …"))}</p>`);
    let d, paid = null;
    try {
      d = await invRead(file, "draft");
      if (d.foreign && !d.same && d.items.length && !wrap._gone) {
        if ((paid = await invForeign(d.foreign)) === null) return wrap._gone || dropInvoice();
        d = await invRead(file, "draft", paid);
      }
    } catch (e) { return wrap._gone || noInvoice(tr(e.message)); }
    if (wrap._gone) return;      // closed meanwhile: the fields may be those of the next window
    if (d.same) return noInvoice(L("This invoice belongs to your order of {0} already.", dateShort(d.same.date)));
    if (!d.items.length) return noInvoice(L("There is no filament of the catalog on this invoice."));
    invTok = d.token; invPaid = paid; inv0 = d.invoice || null; extras = d.unknown || [];
    wrap.querySelectorAll("[data-frominv]").forEach((x) => x.remove()); unsplit(); unfill();     // a second invoice replaces the first
    const ul = wrap.querySelector("#oItems"), seen = new Set();
    for (const it of d.items) {
      let li = ul.querySelector(`[data-oi="${it.id}"]`);
      if (!li) { ul.insertAdjacentHTML("beforeend", rowHtml({ ...it, state: "cart" })); li = ul.lastElementChild; li.dataset.frominv = "1"; tag(li, "new", L("Taken from the invoice")); }
      else {
        tag(li, "ok", "✓ " + L("As on the invoice"));
        if (!li.dataset.frominv && !linesWas.has(li)) linesWas.set(li, { on: li.querySelector("input[type=checkbox]").checked, qty: li.querySelector(".oq").value,
          price: li.querySelector(".op").value, auto: !!li.querySelector(".op").dataset.auto, refill: li.querySelector("[data-orf]").classList.contains("on") });
      }
      seen.add(String(it.id));
      li.querySelector("input[type=checkbox]").checked = true;
      li.querySelector(".oq").value = it.qty;
      const op = li.querySelector(".op"); op.value = priceStr(it.total); delete op.dataset.auto;
      const rf = li.querySelector("[data-orf]");
      if (!rf.disabled) { rf.classList.toggle("on", !!it.refill); rf.setAttribute("aria-pressed", !!it.refill); rf.textContent = (it.refill ? "✓ " : "") + L("Refill"); }
    }
    const rest = wrap.querySelector("#oRest");
    for (const li of [...ul.querySelectorAll("[data-oi]")]) if (!seen.has(li.dataset.oi)) {
      const cb = li.querySelector("input[type=checkbox]"); li.dataset.was = cb.checked ? "1" : ""; cb.checked = false; tag(li, "", ""); rest.append(li); }
    wrap.querySelector("#oRestBox").hidden = !rest.children.length;
    costsWas ??= [$("#oShip").value, $("#oUsed").value];
    $("#oShip").value = priceStr(d.shipping || 0);
    $("#oUsed").value = String(d.credits_used || 0);
    if (d.earn_rate > 0 && (credInt($("#oEarn").value) === 0 || $("#oEarn").dataset.rate)) {    // a typed number stays
      $("#oEarn").dataset.rate = d.earn_rate; $("#oEarn").closest(".kpi").classList.add("est"); }
    const inv = d.invoice || {}, more = inv.exchange ? [L("Converted: {0} = {1}", moneyIn(inv.exchange.amount, inv.exchange.currency), money(inv.exchange.amount * inv.exchange.rate))] : [], list = (xs) => xs.map((x) => `${x.qty}× ${x.name}`).join(LIST_SEP);
    if (d.other?.length) more.push(!d.part ? L("Also on the invoice, not filament: {0}", list(d.other)) : d.part.order
      ? L("Not filament: {0}. It goes to your order without filament of {1} ({2}).", list(d.other), dateShort(d.part.date), money(d.part.total))
      : L("Not filament: {0}. It becomes an order without filament of its own ({1}).", list(d.other), money(d.part.total)));
    if (d.other?.length) more.push(L("Printers and AMS have shipping of their own. The spools get their share of the shipping for filament and accessories and of the credits."));
    if (d.unknown?.length) more.push(L("Not in the catalog yet: {0}", list(d.unknown)));
    invMsg(`<b class="oinvok">${esc(L("Invoice {0} of {1}", inv.invoice_no || inv.order_no || "", dateShort(inv.date)))}</b>
      ${more.map((t) => `<p class="sub">${esc(t)}</p>`).join("")}<button type="button" class="small" data-oinvx>${L("Remove")}</button>`);
    wrap.querySelector(".ordinv").classList.add("has");
    sum();
  };
  const dlg = wrap.querySelector(".dlg");
  dlg.addEventListener("dragover", (e) => { if (!ed && [...(e.dataTransfer?.items || [])].some((x) => x.kind === "file")) { e.preventDefault(); dlg.classList.add("drop"); } });
  dlg.addEventListener("dragleave", (e) => { if (!dlg.contains(e.relatedTarget)) dlg.classList.remove("drop"); });
  dlg.addEventListener("drop", (e) => { const f = [...(e.dataTransfer?.files || [])].find((x) => /\.pdf$/i.test(x.name) || x.type === "application/pdf");
    dlg.classList.remove("drop"); if (!e.dataTransfer?.files?.length) return; e.preventDefault();
    if (f) useInvoice(f); else invMsg(`<p class="owarn">${inIcon("alert")} ${esc(L("Please choose the invoice as a PDF file."))}</p>`); });
  // #68: sort the lines like the order in the shop: hold the grip at the end of a line and drag (mouse, touch, pen)
  const ul = wrap.querySelector("#oItems");
  ul.addEventListener("pointerdown", (e) => {
    const grip = e.target.closest(".ordgrip"); if (!grip) return;
    e.preventDefault();
    const li = grip.closest("li"); li.classList.add("dragging");    // no pointer capture: moving the line in the DOM would drop it
    let at = e, on = true;
    const sort = (ev) => {
      const sibs = [...ul.children].filter((x) => x !== li);
      const cols = getComputedStyle(ul).gridTemplateColumns.split(" ").length > 1;    // two columns: in reading order
      const after = sibs.find((x) => { const r = x.getBoundingClientRect();
        return cols ? ev.clientY < r.top || (ev.clientY <= r.bottom && ev.clientX < r.left + r.width / 2) : ev.clientY < r.top + r.height / 2; });
      if (after) { if (li.nextElementSibling !== after) ul.insertBefore(li, after); } else if (ul.lastElementChild !== li) ul.append(li);
    };
    const move = (ev) => { if (ev.pointerId === e.pointerId) sort(at = ev); };
    // held near an edge of what is in sight (on phones the title and the button stay there) the dialog scrolls
    const box = wrap.querySelector(".dlg"), stuck = (q) => { const x = box.querySelector(q); return x && getComputedStyle(x).position === "sticky" ? x.offsetHeight : 0; };
    const head = stuck(":scope > h3"), foot = stuck(":scope > .actions");
    const roll = () => {
      if (!on || !wrap.isConnected) return;
      const r = box.getBoundingClientRect(), l = ul.getBoundingClientRect(), was = box.scrollTop, y = at.clientY, a = r.top + head, b = r.bottom - foot;
      const up = l.top < a + 8 ? a + 40 - y : 0, low = l.bottom > b - 8 ? y - b + 40 : 0;      // only as far as the lines go
      if (up > 0) box.scrollTop -= Math.min(10, 1 + up / 5); else if (low > 0) box.scrollTop += Math.min(10, 1 + low / 5);
      if (box.scrollTop !== was) sort(at);
      requestAnimationFrame(roll);
    };
    requestAnimationFrame(roll);
    const up = (ev) => { if (ev.pointerId !== e.pointerId) return; on = false; li.classList.remove("dragging");
      // keep the order for next time (and in the shopping list)
      if (!ed) api("api/shoplist/order", { method: "POST", body: { ids: [...ul.children].map((x) => +x.dataset.oi) } }).then((r) => { insights = r; drawInsights(); }).catch(() => {}); removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); };
    addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
  });
  const itemsNow = () => rows().filter((x) => x.on).map(({ li, id, qty, total, refill }) => ({ id, qty, total, refill, ...(li.dataset.free ? { free: true } : {}) }));
  // editing: only what was changed here is sent, another device may have changed the rest meanwhile. The colors go along
  // with those the window opened with: the server refuses them when they are others by now
  const edNow = () => ({ date: $("#oDay").value, items: itemsNow(), shipping: $("#oShip").value.trim(), gift: $("#oGift").value.trim(), credits_used: $("#oUsed").value.trim(), credits_earned: $("#oEarn").value.trim() });
  let edWas = null;
  const changed = () => {
    const b = changedOnly(edNow(), edWas);
    return b.items ? { ...b, was: ed.lines.map(({ id, qty, total, refill, free }) => ({ id, qty, total, refill, free })) } : b;
  };
  wrap.onclick = async (e) => {
    const rf = e.target.closest("[data-orf]");
    if (e.target.closest("[data-oinvp]")) { picking = true; const f = await invoicePick(false); setTimeout(() => { picking = false; }, 500); if (f.length) useInvoice(f[0]); return; }
    if (e.target.closest("[data-oinvx]")) return dropInvoice();
    if (rf) { const on = !rf.classList.contains("on"); rf.classList.toggle("on", on); rf.setAttribute("aria-pressed", on); rf.textContent = (on ? "✓ " : "") + L("Refill"); sum(); return; }
    // bring the credits up to date with the Bambu Lab shop without leaving the order
    const cc = e.target.closest("[data-ocrcmp]");
    if (cc) { cc.disabled = true; try { await credReconcile(await api("api/orders")); if (ed) { const d = await api("api/orders"); ed.balance = +d.credits || 0; Object.assign(o0, (d.orders || []).find((x) => x.id === o0.id) || {}); } } catch (err) { toast(tr(err.message)); } sum(); return; }
    if (!e.target.closest("[data-ook]")) return;
    const items = itemsNow();
    if (ed) {
      const ok = wrap.querySelector("[data-ook]"); ok.disabled = saving = true;
      try {
        const res = await api(`api/orders/${encodeURIComponent(o0.id)}`, { method: "PATCH", body: changed() });
        close(); await refresh(); await loadInsights(); drawInsights(); loadOrders();
        toast([L("Saved"), res.spools ? Lp(res.spools, "{0} spool has a new price", "{0} spools have a new price") : "", res.kept ? Lp(res.kept, "{0} keeps its own price", "{0} keep their own price") : ""].filter(Boolean).join(" · "));
      } catch (err) { ok.disabled = saving = false; toast(tr(err.message)); }
      return;
    }
    const okb = wrap.querySelector("[data-ook]"); if (okb.disabled) return;
    if (credInt($("#oUsed").value) > 0) await creditsInfo();
    okb.disabled = saving = true;
    try {
      const res = await api("api/orders", { method: "POST", body: { items, shipping: $("#oShip").value.trim(), credits_used: $("#oUsed").value.trim(), credits_earned: $("#oEarn").value.trim(), gift: $("#oGift").value.trim(), invoice: invTok, paid: invPaid } });
      insights = res; close(); await orSay(refresh()); loadOrders(); toast(L("Order saved: {0}", money(res.order.total))); spaceInfo();
    } catch (err) { okb.disabled = saving = false; toast(tr(err.message)); }
  };
  sum();
  if (ed) edWas = edNow();
}
const LIST_SEP = ", ";
// credits used in an order: once explain how they lower the price of each spool (until "don't show again")
async function creditsInfo() {
  if (pref("creditsInfoOff", "") === "1") return;
  const off = await noteOnce(`<p>${esc(L("Bambu Lab takes the credits off the total of the order. PixxelSpool shares this discount out over all spools by their price, so each spool gets the price you really paid."))}</p>
    <p class="sub">${esc(L("Example: credits worth {0} on goods worth {1} make every spool 25 % cheaper. A refill for {2} then costs {3}.", money(30), money(120), money(9), money(6.75)))}</p>`,
    { title: L("How credits are counted") });
  if (off) setPref("creditsInfoOff", "1");
}
// #71: parcels: carrier, tracking number (link to the carrier's tracking page) and which spools are in it
const CARRIER_NAMES = { dhl: "DHL", dpd: "DPD", ups: "UPS", gls: "GLS", hermes: "Hermes", fedex: "FedEx", post_at: "Österreichische Post" };
const CARRIER_URLS = { dhl: "https://www.dhl.de/de/privatkunden/pakete-empfangen/verfolgen.html?piececode=", dpd: "https://tracking.dpd.de/status/de_DE/parcel/",
  ups: "https://www.ups.com/track?tracknum=", gls: "https://gls-group.com/DE/de/paketverfolgung?match=", hermes: "https://www.myhermes.de/empfangen/sendungsverfolgung/sendungsinformation#",
  fedex: "https://www.fedex.com/fedextrack/?trknbr=", post_at: "https://www.post.at/s/sendungsdetails?snr=" };
const trackUrl = (pa) => pa?.tracking && CARRIER_URLS[pa.carrier] ? CARRIER_URLS[pa.carrier] + encodeURIComponent(pa.tracking) : "";
// the window of a parcel: what is in it, then the carrier (tap one, tap again for none) and the tracking number
function parcelSheet(title, body, pa, car, foot) {
  const cars = [...Object.entries(CARRIER_NAMES), ["other", L("Other")]];
  const { wrap, close } = winFrame("orderdlg ordnew ordsmall parceldlg", `<h3>${esc(title)}</h3>
    ${body}
    <div class="optcard formcard"><label class="optrow"><span>${L("Carrier")}</span><select id="pCar"><option value="">–</option>${cars.map(([k, v]) => `<option value="${k}"${car === k ? " selected" : ""}>${esc(v)}</option>`).join("")}</select></label>
    <label class="optrow"><span>${L("Tracking number")}</span><input id="pTrk" type="text" placeholder="${esc(L("optional"))}" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="done" value="${esc(pa?.tracking || "")}"></label></div>
    <div class="actions">${foot}<span class="grow"></span><button data-ox>${L("Cancel")}</button><button class="primary" data-pok>${L("Save")}</button></div>`,
    { x: true, key: (e) => { if (e.key === "Enter" && e.target.id === "pTrk") { e.preventDefault(); wrap.querySelector("[data-pok]").click(); } } });
  if (matchMedia("(hover: hover)").matches) wrap.querySelector("#pTrk").focus({ preventScroll: true });      // a finger first picks the spools: no keyboard over them
  return { wrap, close, values: () => ({ carrier: wrap.querySelector("#pCar").value, tracking: wrap.querySelector("#pTrk").value.trim() }) };
}
// what is in a parcel, as tiles to tick: all = [{id, n, max, on, tile}] (of max, n are in it), unit(n, k): the sentence that counts them.
// save(picked, values) gets the ticked ones, none = remove the parcel
function parcelPick({ title, all, unit, each, pa, car, edit, save }) {
  const cnt = (c) => c.max > 1 ? `<span class="pqty" role="group" aria-label="${esc(each)}"><button type="button" class="small" data-pq="${c.id}" data-d="-1" aria-label="${esc(L("One less"))}">−</button><b><span data-pn="${c.id}">${c.n}</span><small>/${c.max}</small></b><button type="button" class="small" data-pq="${c.id}" data-d="1" aria-label="${esc(L("One more"))}">+</button></span>` : "";
  const { wrap, close, values } = parcelSheet(title,
    `<div class="prnday"><span>${L("What is in it?")}</span><span class="sub" data-psum></span>${all.length > 1 ? `<button type="button" class="linkbtn" data-pall></button>` : ""}</div>
    <ul class="otiles ptiles">${all.map((c) => `<li><label class="ordchk"><input type="checkbox" data-pi="${c.id}" ${c.on ? "checked" : ""}>${c.tile}</label>${cnt(c)}</li>`).join("")}</ul>`,
    pa, car, edit ? `<button class="danger" data-pdel>${L("Remove parcel")}</button>` : "");
  const on = (c) => wrap.querySelector(`[data-pi="${c.id}"]`).checked;
  let busy = false;       // tapped twice: one parcel, not two
  const done = async (picked) => { if (busy) return; busy = true; try { await save(picked, values()); close(); } catch (err) { busy = false; toast(tr(err.message)); } };
  // #114: one button ticks or unticks all ("Select none" while all are ticked)
  const sync = () => {
    wrap.querySelector("[data-pok]").disabled = !all.some(on);
    const b = wrap.querySelector("[data-pall]");
    if (b) b.textContent = all.every(on) ? L("Select none") : L("Select all");
    wrap.querySelector("[data-psum]").textContent = unit(all.reduce((a, c) => a + (on(c) ? c.n : 0), 0), all.reduce((a, c) => a + c.max, 0));
  };
  wrap.onchange = sync;
  sync();
  wrap.onclick = (e) => {
    if (e.target.closest("[data-pall]")) { const v = !all.every(on); wrap.querySelectorAll("[data-pi]").forEach((x) => (x.checked = v)); return sync(); }
    const q = e.target.closest("[data-pq]");
    if (q) {      // how many of it are in the parcel; setting a number ticks it
      const c = all.find((x) => x.id === +q.dataset.pq); c.n = Math.max(1, Math.min(c.max, c.n + +q.dataset.d));
      wrap.querySelector(`[data-pn="${c.id}"]`).textContent = c.n; wrap.querySelector(`[data-pi="${c.id}"]`).checked = true; return sync();
    }
    if (e.target.closest("[data-pdel]")) return done([]);
    if (e.target.closest("[data-pok]")) return done(all.filter(on));
  };
}
function parcelDialog(order, id) {
  const rows = (insights?.shopping?.noted || []).filter((x) => x.state === "ordered" && (x.order || "") === order);
  // per color: the spools in this parcel and those not shipped yet (a color can come in several parcels)
  const all = [];
  for (const x of rows) {
    const mine = id && x.parcel?.id === id, free = !x.parcel;
    if (!mine && !free) continue;
    let c = all.find((y) => y.id === x.id);
    if (!c) { c = { ...x, inThis: 0, free: 0 }; all.push(c); }
    if (mine) c.inThis += x.qty || 1; else c.free += x.qty || 1;
  }
  if (!all.length) return;
  for (const c of all) { c.max = c.inThis + c.free; c.n = id ? c.inThis || c.max : c.max; c.on = !id || c.inThis > 0;
    c.tile = `${sw(c)}<span class="otn"><b>${esc(cname(c))}</b><small>${esc([c.line, c.bambu_no].filter(Boolean).join(" · "))}${c.refill ? ` · <span class="orf">${L("Refill")}</span>` : ""}</small></span>`; }
  const pa = id ? rows.find((x) => x.parcel?.id === id)?.parcel : null;
  parcelPick({ title: L(id ? "Edit parcel" : rows.some((x) => x.parcel) ? "Add another parcel" : "Add a parcel"), all, unit: (n, k) => L(k === 1 ? "{0} of {1} spool" : "{0} of {1} spools", n, k), each: L("Spools in this parcel"),
    pa, car: pa?.carrier, edit: !!id, save: async (picked, v) => {
      const counts = Object.fromEntries(picked.filter((c) => c.max > 1).map((c) => [c.id, c.n]));
      insights = await api("api/parcels", { method: "POST", body: { order, id: id || null, ids: picked.map((c) => c.id), counts, ...v } });
      drawInsights(); drawCatalog();
    } });
}
// #76: scan a delivery: a bar at the bottom ticks off the spools of an order (or one parcel of it) as they are scanned.
// The spools of an order count down by themselves when scanned; the bar remembers what was expected when it started.
let deliv = null;
try { deliv = JSON.parse(pref("deliv", "null")); } catch (e) { deliv = null; }
function delivWhere(id, slot) { deliv.where = deliv.where || {}; (deliv.where[id] = deliv.where[id] || []).push(slot); setPref("deliv", JSON.stringify(deliv)); }
function startDelivery(order, parcel, pname) {
  const its = [];     // a color split over parcels comes in rows per parcel: one line per color here
  for (const x of (insights?.shopping?.noted || []).filter((x) => x.state === "ordered" && (x.order || "") === order && (!parcel || x.parcel?.id === parcel))) {
    const y = its.find((z) => z.id === x.id); if (y) y.qty = (y.qty ?? 1) + (x.qty ?? 1); else its.push({ ...x });
  }
  if (!its.length) return;
  // what came in before (e.g. unpacked early and put into the AMS) is in the list too, already ticked, with its slot
  const came = (insights.shopping.arrived || []).filter((x) => (x.order || "") === order && (!parcel || x.parcel?.id === parcel));
  const before = (id) => came.filter((x) => x.id === id).reduce((a, x) => a + (x.qty || 1), 0);
  its.push(...came.filter((x) => !its.some((y) => y.id === x.id)).map((x) => ({ ...x, qty: 0 })));
  // of one parcel: the color may be in another one too; what comes in counts from what is on the way now
  const allLeft = (id) => (insights?.shopping?.noted || []).filter((x) => x.id === id && x.state === "ordered" && (x.order || "") === order).reduce((a, x) => a + (x.qty || 1), 0);
  delivLast = null;
  deliv = { order, parcel: parcel || "", title: pname || L("Delivery"), auto: pref("delivAuto", "0") === "1",
    items: its.map((x) => ({ id: x.id, line: x.line, cn: cname(x), name: `${x.line} ${cname(x)}`, hex: x.hex, colors: x.colors, want: (x.qty ?? 1) + before(x.id), from: allLeft(x.id) + before(x.id), refill: !!x.refill, price: x.price })), seen: {} };
  deliv.seen = Object.fromEntries(deliv.items.map((it) => [it.id, before(it.id)]));
  deliv.where = Object.fromEntries(came.filter((x) => x.slots?.some(Boolean)).map((x) => [x.id, x.slots.filter(Boolean)]));
  setPref("deliv", JSON.stringify(deliv)); drawDelivery();
}
// the bars fixed at the bottom (delivery, the "Move the spools" pill) cover the end of the page: main gets as much
// room below as the highest of them reaches (--barh in style.css), so the last heading can still be scrolled above them
const barRoom = (() => {
  const seen = new Set();
  const ro = typeof ResizeObserver === "function" ? new ResizeObserver(() => fit()) : null;
  const room = (el) => (!el || el.hidden || el.classList.contains("out") || !el.offsetHeight || getComputedStyle(el).position !== "fixed" ? 0
    : el.offsetHeight + (parseFloat(getComputedStyle(el).bottom) || 0));
  function fit() {
    const db = $("#delivbar"), pill = $("#tidypill"), root = document.documentElement;
    for (const el of [db, pill]) if (el && ro && !seen.has(el)) { ro.observe(el); seen.add(el); }
    for (const el of seen) if (!el.isConnected) { ro?.unobserve(el); seen.delete(el); }
    const d = room(db);
    root.style.setProperty("--delivh", `${Math.ceil(d)}px`);     // the tidy pill stands above the delivery bar
    root.style.setProperty("--delivb", `${d ? db.offsetHeight : 0}px`);     // its height alone: on phones it moves with --floor, d is the place it just leaves
    root.style.setProperty("--barh", `${Math.ceil(Math.max(d, room(pill)))}px`);
  }
  addEventListener("resize", () => fit());
  return fit;
})();
// the order was corrected while its delivery is scanned (here or on another device): a color taken out of it, or fewer
// spools of one, have not come in. of: how many the order had of the color so far
function delivFollow(d, order) {
  if (!order?.items?.length) return false;
  let changed = false;
  d.items = d.items.filter((it) => {
    const n = order.items.reduce((a, x) => a + (+x.id === it.id ? x.qty || 1 : 0), 0), by = n - (it.of ?? n);
    if (it.of !== n) changed = true;
    it.of = n;
    if (!by && n) return true;
    if (d.last === it.id) delete d.last;
    it.from = (it.from ?? it.want) + by;
    it.want = d.parcel ? Math.min(it.want, it.from) : it.want + by;     // more of it: not in this parcel
    return n > 0 && it.want > 0;
  });
  return changed;
}
function drawDelivery() {
  let bar = $("#delivbar");
  if (deliv && !overview) return;      // a reader event came before the first data (it threw at overview.slots)
  // its order was deleted (here or on another device): the bar closes instead of counting every spool as in
  // (not for colors marked as ordered by hand: their order "m…" was never recorded)
  if (deliv?.order && !deliv.order.startsWith("m") && Array.isArray(overview?.settings?.orders) && !overview.settings.orders.some((o) => o.id === deliv.order)) {
    deliv = null; setPref("deliv", "null"); toast(L("The order of this delivery was deleted."));
  }
  // it slides in when it opens and out when it closes
  if (!deliv) {
    document.body.classList.remove("hasdeliv", "delivwait");
    if (bar && !bar.classList.contains("out")) { bar.id = ""; bar.classList.add("out"); setTimeout(() => { bar.remove(); barRoom(); }, 280); }
    return;
  }
  if (!bar) { bar = document.createElement("div"); bar.id = "delivbar"; bar.className = "delivbar in"; document.body.append(bar); setTimeout(() => bar.classList.remove("in"), 450); }
  document.body.classList.add("hasdeliv");
  const left = (it) => (insights?.shopping?.noted || []).filter((x) => x.id === it.id && x.state === "ordered" && (x.order || "") === deliv.order).reduce((a, x) => a + (x.qty || 1), 0);
  const rows = deliv.items.map((it) => ({ ...it, got: Math.max(0, Math.min(it.want, (it.from ?? it.want) - left(it))) }));
  // #80: what came in since the last look is highlighted
  const was = deliv.seen || {}, fresh = rows.filter((r) => r.got > (was[r.id] || 0));
  deliv.seen = Object.fromEntries(rows.map((r) => [r.id, r.got]));
  if (fresh.length) { deliv.last = fresh[fresh.length - 1].id; setPref("deliv", JSON.stringify(deliv)); }
  const got = rows.reduce((a, r) => a + r.got, 0), all = rows.reduce((a, r) => a + r.want, 0), done = got >= all;
  const lines = [...new Set(rows.map((r) => r.line || ""))];
  const nameOf = (r) => r.cn || r.name;
  const placed = (r) => deliv.where?.[r.id]?.length ? deliv.where[r.id] : null;     // slots the spools of this color went to
  const last = rows.find((r) => r.id === deliv.last);
  // BES-11: only spools of a color without a place in the storage; a spare of a color that has one is where it belongs
  const homed = new Set(overview.slots.filter((sl) => sl.kind === "cabinet").flatMap((sl) => sl.spools.map((s) => s.product_id)));
  const inRes = overview.slots.some((sl) => sl.kind !== "cabinet" && sl.spools.some((s) => s.order_id === deliv.order && !homed.has(s.product_id)));
  const gap = done ? null : readerGap(), missed = deliv.missed || [];
  // a spool of this delivery that was just scanned but not stored yet: marked, counted once it is stored
  const wait = panel?.kind === "new" ? rows.find((r) => r.id === panel.product?.id && r.got < r.want) : null;
  document.body.classList.toggle("delivwait", !!wait);     // phones: the bar has the store buttons, the sheet stays hidden
  bar.classList.toggle("min", !!deliv.min); bar.classList.toggle("done", done);
  const ring = `<svg class="dbring" viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15.5"/><circle class="v" cx="18" cy="18" r="15.5" stroke-dasharray="${(97.4 * got / Math.max(1, all)).toFixed(1)} 97.4"/></svg>`;
  setHtml(bar, `<div class="dbhead" data-dbmin role="button" tabindex="0" aria-expanded="${!deliv.min}">
      <span class="dbcount">${ring}<b>${got}</b><span>/${all}</span></span>
      <span class="dbtitle"><b>${esc(deliv.title)}</b><span class="sub">${done ? esc(L("All spools of this delivery are in. Nice!")) : wait ? esc(L("Recognized. Store it, then scan the next one.")) : gap && deliv.min ? esc(gap.text) : last ? `✓ ${esc(L("Just scanned: {0}", nameOf(last)))}` : esc(L("Hold the new spools to the reader one after the other."))}</span></span>
      <span class="chev">›</span></div>
    ${missed.length ? `<div class="dbstore dbmiss"><span class="grow"><b>${esc(Lp(missed.length, "{0} spool was not stored yet:", "{0} spools were not stored yet:"))}</b> ${esc(missed.map((m) => cname(m.product)).join(", "))}</span>
      <button class="small" data-dbdrop>${L("Discard")}</button><button class="small primary" data-dbmissed>${L("Store")}</button></div>` : ""}
    ${gap && !wait ? `<div class="dbstore dbgap"><span class="grow">${esc(gap.text)}</span><button class="small" data-gap>${esc(gap.go)}</button></div>` : ""}
    ${!wait && deliv.auto && delivLast ? `<div class="dbstore dbin"><span class="dbsw">${sw(delivLast)}</span><span class="grow"><b>${esc(delivLast.name)}</b> → <b class="dbslot">${esc(delivLast.slot || "–")}</b></span>
      <button class="small" data-dbmove>${T("otherSlot")}</button></div>` : ""}
    ${wait ? `<div class="dbstore"><span class="dbsw">${sw(wait)}</span><span class="grow"><b>${esc(nameOf(wait))}</b>${lines.length > 1 ? ` <span class="sub">${esc(wait.line)}</span>` : ""} → <b class="dbslot">${esc((deliv.reserve && panel.in_cabinet && panel.reserve_id) || panel.slot_id || "–")}</b></span>
      <button class="small" data-dbother>${T("otherSlot")}</button>${panel.in_cabinet && panel.reserve_id && !deliv.reserve ? `<button class="small" data-dbres>${L("To reserve")}</button>` : ""}<button class="small primary" data-dbstore>${T("storeHere")}</button></div>` : ""}
    ${wait && panel.msg ? `<div class="dbstore dbmsg"><span class="grow msg err">${esc(panel.msg)}</span></div>` : ""}
    ${wait && panel.swap && !deliv.reserve ? `<div class="dbstore dbswap"><span class="grow sub">${L("Storage full: {0} ({1}) goes into the reserve {2}, {3} becomes free.", `<b>${esc(panel.swap.name)}</b>`,
      esc(Lp(Math.floor(panel.swap.days / 30), "{0} month not used", "{0} months not used")), `<b>${esc(panel.swap.reserve_id)}</b>`, `<b>${esc(panel.swap.slot_id)}</b>`)}</span></div>` : ""}
    <div class="dbbody">
      ${lines.length === 1 ? `<p class="sub dbline">${esc(lines[0])}${done ? "" : " · " + esc(L("price and refill come from the order"))}</p>` : ""}
      <div class="dbgrid">${rows.sort((a, b) => (a.got >= a.want) - (b.got >= b.want)).map((r) => `<div class="dbt${r.got >= r.want ? " ok" : ""}${r === wait ? " wait" : r.id === deliv.last ? " last" : ""}${placed(r) ? " placed" : ""}" title="${esc(r.name)}"${placed(r) ? ` data-dbgo="${esc(placed(r).at(-1))}"` : ""}>
        <span class="dbsw">${sw(r)}${r.got >= r.want ? `<i>✓</i>` : r === wait ? `<i>…</i>` : ""}</span><span class="dbn">${esc(nameOf(r))}${((t) => (t ? `<small>${t}</small>` : ""))([placed(r) ? `<b class="dbat">→ ${placed(r).map(esc).join(", ")}</b>` : "", r.refill ? L("Refill") : "", lines.length > 1 ? esc(r.line) : ""].filter(Boolean).join(" · "))}</span>${r.want > 1 ? `<b>${r.got}/${r.want}</b>` : ""}</div>`).join("")}</div>
      ${done ? (inRes ? `<p class="sub dbhint">${esc(L("Spools of this delivery wait in the reserve without a place in the storage. PixxelSpool suggests free slots for them, the rest of the storage stays as it is."))}</p>` : "")
        : deliv.reserve ? `<p class="sub dbhint">${esc(L("Leave the spools in the box: they count as reserve for now. When all deliveries are scanned, PixxelSpool sorts them in together with your storage."))}</p>` : ""}
      <div class="actions">${done ? "" : `<label class="tgl" title="${esc(L("Every scanned spool of this delivery goes to the suggested slot right away, without a tap"))}"><input type="checkbox" role="switch" data-dbauto ${deliv.auto ? "checked" : ""}><span class="tglui" aria-hidden="true"></span>${L("Store automatically")}</label><label class="tgl" title="${esc(L("Every spool scanned now goes to the reserve first. Afterwards PixxelSpool sorts them in together with your storage."))}"><input type="checkbox" role="switch" data-dbres-all ${deliv.reserve ? "checked" : ""}><span class="tglui" aria-hidden="true"></span>${L("Sort in later")}</label>`}<span class="grow"></span>${done && inRes ? `<button class="small primary" data-dbsort>${L("Suggest order")}</button>` : ""}<button class="small${done && !inRes ? " primary" : ""}" data-dbx>${L(done ? "Done" : "Stop scanning")}</button></div>
    </div>`);
  barRoom();
  const on = (q, f) => { const b = bar.querySelector(q); if (b) b.onclick = f; };
  on("[data-gap]", () => openOpt("readertool"));
  // BES-11: only the spools of this delivery without a place (a spare of a color that has one stays in the reserve)
  on("[data-dbsort]", () => { const ids = overview.slots.filter((sl) => sl.kind !== "cabinet").flatMap((sl) => sl.spools)
    .filter((s) => s.order_id === deliv.order && !homed.has(s.product_id)).map((s) => s.id);
    deliv = null; setPref("deliv", "null"); drawDelivery(); sortIn(ids); });
  on("[data-dbmove]", async () => { try { showSpool(await api(`api/spools/${delivLast.id}`)); $("#panel [data-act=move]")?.click(); } catch (e) { toast(tr(e.message)); } });
  on("[data-dbdrop]", () => { delete deliv.missed; setPref("deliv", JSON.stringify(deliv)); drawDelivery(); });
  on("[data-dbmissed]", (e) => {
    e.target.disabled = true;
    autoQ = autoQ.then(async () => {
      const wasNew = panel?.kind === "new" ? panel : null;
      for (const m of [...(deliv?.missed || [])]) try { await autoStore(m.tag, m.product); } catch (err) { toast(tr(err.message)); break; }
      if (wasNew) {         // the spool scanned last still waits for its own tap; BES-2: its slot may be taken now
        try { Object.assign(wasNew, await api(`api/propose/${wasNew.product.id}`), { msg: "" }); } catch (err) { wasNew.msg = tr(err.message); }
        panel = wasNew; render();
      }
      drawDelivery();
    });
  });
  const au = bar.querySelector("[data-dbauto]");
  if (au) au.onchange = () => {
    deliv.auto = au.checked; setPref("delivAuto", au.checked ? "1" : "0"); setPref("deliv", JSON.stringify(deliv));
    if (au.checked && wait && !panel.swap) { const p = panel; autoQ = autoQ.then(async () => { try { await autoStore(p.tag, p.product); } catch (e) { toast(tr(e.message)); } }); }
    drawDelivery();
  };
  bar.querySelector("[data-dbx]").onclick = async () => {
    if (deliv.missed?.length && !(await ask(Lp(deliv.missed.length, "{0} scanned spool is not stored yet. It is dropped.", "{0} scanned spools are not stored yet. They are dropped."),
      { title: L("Stop scanning?"), ok: L("Discard"), cancel: L("Keep scanning"), danger: true }))) return;
    deliv = null; setPref("deliv", "null"); drawDelivery(); };
  // store right from the bar: the same as the buttons of the new spool on the left (price and refill from there)
  const st = bar.querySelector("[data-dbstore]"), ot = bar.querySelector("[data-dbother]");
  if (st) st.onclick = () => $("#store")?.click();
  if (ot) ot.onclick = () => $("#other")?.click();
  const rs = bar.querySelector("[data-dbres]"), ra = bar.querySelector("[data-dbres-all]");
  if (rs) rs.onclick = () => $("#toreserve")?.click();
  if (ra) ra.onchange = () => { deliv.reserve = ra.checked; setPref("deliv", JSON.stringify(deliv)); if (panel?.kind === "new") render(); drawDelivery(); };
  bar.querySelectorAll("[data-dbgo]").forEach((t) => (t.onclick = () => { if (view !== "storage") showView("storage"); highlight(t.dataset.dbgo); }));
  const h = bar.querySelector("[data-dbmin]");
  h.onclick = () => { deliv.min = !deliv.min; setPref("deliv", JSON.stringify(deliv)); drawDelivery(); };
  h.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); h.onclick(); } };
}
// #79: the shopping list as text, to copy or send to someone who orders for you
function shareList() {
  const sh = insights?.shopping || {}, open = (sh.noted || []).filter((p) => p.state !== "ordered" && p.state !== "soldout");
  const need = (id) => (sh.below_min || []).find((p) => p.id === id)?.need || 0;      // still missing after what is noted: on top of it, as in the heading
  const lines = [...open.map((p) => ({ p, n: (p.qty || 1) + need(p.id) })), ...(sh.below_min || []).filter((p) => !open.some((x) => x.id === p.id)).map((p) => ({ p, n: p.need || 1 }))];
  const txt = [L("Shopping list ({0})", dateShort(todayIso())), "",
    ...lines.map(({ p, n }) => `${n}× ${p.line} ${cname(p)}${p.bambu_no ? " (" + p.bambu_no + ")" : ""}${p.refill ? " – " + L("Refill") : ""}`), "",
    Lp(lines.reduce((a, x) => a + x.n, 0), "{0} spool in total", "{0} spools in total")].join("\n");
  const { wrap, close } = winFrame("sharedlg", `<h3>${L("Share list")}</h3>
    <textarea readonly aria-label="${esc(L("Shopping list"))}" rows="${Math.min(16, lines.length + 4)}">${esc(txt)}</textarea>
    <div class="actions" style="justify-content:flex-end"><button data-ox>${L("Close")}</button>${navigator.share ? `<button data-sshare>${L("Share")}</button>` : ""}<button class="primary" data-scopy>${L("Copy")}</button></div>`);
  const ta = wrap.querySelector("textarea");
  wrap.onclick = async (e) => {
    if (e.target.closest("[data-sshare]")) { try { await navigator.share({ text: txt }); } catch (err) {} return; }
    if (e.target.closest("[data-scopy]")) {
      // the clipboard API only works over https; on the local network the old way still copies
      let ok = false;
      try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(txt); ok = true; } } catch (err) {}
      if (!ok) { ta.focus(); ta.select(); try { ok = document.execCommand("copy"); } catch (err) {} }
      toast(L(ok ? "Copied" : "Select the text and copy it")); if (ok) close();
    }
  };
  ta.focus({ preventScroll: true }); ta.select();
}
// #69: "Ordered, on the way": folded (count in the heading), grouped by order
// a card of the page in a window (a sheet from the bottom on phones). The card itself is moved into the window, so
// everything that redraws it keeps working while it is open.
let listDlg = null, listWin = null;
function openListDlg(which, title = "") {
  closeListDlg(true);
  const el = $("#" + which); if (!el || el.hidden) return;
  if (which === "imgpick") { imgOpen = true; drawImgPick(); }
  else if (which === "arctool") { prnCalm = performance.now() + 240; drawArchive(); loadArchive(); if (prnMode === "log") loadPrnLog(); else if (prnMode === "lapse") loadLapse(); }      // what is known already shows at once, the new comes when the window stands
  else if (which === "tmf") { $("#tmfout")._tmfHtml = ""; drawTmf(); }      // the empty view too (in the language now set)
  el.classList.add("open");
  const w = listWin = winFrame("detsheet listdlg", "", { x: true, name: title || el.querySelector("h3")?.firstChild?.textContent.trim() });
  const ph = document.createComment(which); el.before(ph); w.box.append(el);
  if (title) { el.before(Object.assign(document.createElement("h3"), { className: "wintitle", textContent: title })); }      // one device of several: its name
  listDlg = { which, el };
  // steps that continue elsewhere: scanning a delivery, a slot in the storage
  w.wrap.onclick = (e) => { if (e.target.closest("[data-dscan], [data-arrgo]")) w.close(); };
  w.then(() => { listDlg = null; setTimeout(syncCam, 0); devOnly(""); });      // (another window may open right after)
  w.gone = () => ph.replaceWith(el);      // faded out: the card goes back to the page
  syncCam();
}
// now: without fading, also when it is just fading out
function closeListDlg(now = false) { listWin?.close(null, now); }
// a spool tapped in a window: its card would open unseen behind it, so the window closes (what it shows is kept)
const spoolFromDlg = (id) => orSay(api(`api/spools/${id}`).then((sp) => { closeListDlg(); showSpool(sp); }));
// the running orders: one card per order. On top what it is, how far it is and its one main step (invoice, prices
// and Edit are under "Show order"), below its colors as small tiles, parcel by parcel. Folded it shows its colors as dots
const ORD_PEN = icoSvg("pen");
function ordCard({ id, title, sub, on, edit, arrived = 0, way = 0, rest = 0, main, more, peek, body }) {
  const seg = [["ok", arrived, L("{0} arrived", arrived)], ["way", way, L("{0} on the way", way)], ["", rest, L("{0} not shipped yet", rest)]].filter((x) => x[1] > 0);
  return `<div class="ordbox${on ? " open" : ""}${edit ? " edit" : ""}"><div class="ordtop"><h4 class="fold" data-ogt="${esc(id)}" role="button" tabindex="0" aria-expanded="${!!on}"><span class="chev">›</span><span class="otitle"><span>${esc(title)}</span><span class="sub">${esc(sub.filter(Boolean).join(" · "))}</span></span></h4>
      <span class="ordacts">${main}${more}</span></div>
    <div class="ordstat"><span class="ordprog" aria-hidden="true">${seg.map(([c, n]) => `<i class="${c}" style="flex-grow:${n}"></i>`).join("")}</span><span class="ordleg">${seg.map(([c, , t]) => `<span class="${c}">${esc(t)}</span>`).join("")}</span></div>
    <div class="ordpeek">${peek}</div><div class="foldbody">${body}</div></div>`;
}
// the line above the tiles of a parcel, or of what is not shipped yet
const ordGroup = (cls, title, sub, acts) => `<div class="ordpk ${cls}">${icon(cls === "ok" ? "arrived" : cls === "way" ? "truck" : "box")}<span class="grow"><b>${esc(title)}</b> <span class="sub">${sub}</span></span>${acts ? `<span class="ordpa">${acts}</span>` : ""}</div>`;
const ordTrack = (pa) => { const url = trackUrl(pa); return url ? `<a class="btn small" href="${esc(url)}" target="_blank" rel="noopener" title="${esc(pa.tracking)}">${L("Track parcel")}</a>` : ""; };
const ordShipped = (pa) => esc(L("shipped {0}", dateShort(pa.date))) + (pa.tracking && !trackUrl(pa) ? ` · <span class="track">${esc(pa.tracking)}</span>` : "");
// an order without filament: its things, as tiles
const goodsOf = (o) => o.goods.length ? o.goods : [{ name: o.kind === "shop" ? L("Other things") : L("Order without filament"), qty: 1 }];
const goodsTile = (g) => `<span class="gico" aria-hidden="true">${icon("box")}</span><span class="otn"><b>${esc(g.name)}</b></span>`;
const goodsTiles = (its) => `<ul class="otiles">${its.map((g) => `<li>${goodsTile(g)}${(g.qty || 1) > 1 ? `<span class="oqn">${g.qty}×</span>` : ""}</li>`).join("")}</ul>`;
const goodsSum = (its) => its.reduce((a, g) => a + (g.qty || 1), 0);
const goodsIn = (o, p) => goodsOf(o).map((g, i) => ({ ...g, qty: p.items[i] || 0 })).filter((g) => g.qty);      // what is in this parcel
const goodsLeft = (o) => goodsOf(o).map((g, i) => ({ ...g, qty: (g.qty || 1) - o.parcels.reduce((a, p) => a + (p.items[i] || 0), 0) })).filter((g) => g.qty > 0);   // in none yet
// one on its way (nozzles, plates, things from another shop): its things, parcel by parcel, "Arrived"
function goodsBox(o, on) {
  const its = goodsOf(o), k = goodsSum(its), rest = goodsLeft(o), way = k - goodsSum(rest), np = o.parcels.length;
  const nOf = (list) => esc(Lp(goodsSum(list), "{0} item", "{0} items"));
  return ordCard({ id: o.id, on, title: L("Order of {0}", dateShort(o.date)), sub: [o.kind === "shop" ? o.shop : "", Lp(k, "{0} item", "{0} items"), o.total != null ? money(o.total) : "", np > 1 ? Lp(np, "{0} parcel", "{0} parcels") : ""],
    way, rest: k - way,
    main: `<button class="small${way ? " primary" : ""}" data-garr="${esc(o.id)}">${L("Arrived")}</button>`, more: `<button class="small" data-gview="${esc(o.id)}">${L("Show order")}</button>`,
    peek: `<span class="sub">${its.map((g) => esc(g.name)).join(" · ")}</span>`,
    body: o.parcels.map((pa, i) => { const cn = CARRIER_NAMES[pa.carrier] || "", list = goodsIn(o, pa);
      return ordGroup("way", L("Parcel {0}", i + 1) + (cn ? " · " + cn : ""), `${nOf(list)} · ${ordShipped(pa)}`, ordTrack(pa)
        + `<button class="small pedit" data-gpar="${esc(o.id)}" data-pid="${esc(pa.id)}" title="${esc(L("Edit parcel"))}" aria-label="${esc(L("Edit parcel"))}">${ORD_PEN}</button>`) + goodsTiles(list); }).join("")
      + (rest.length ? ordGroup("", L("Not shipped yet"), nOf(rest), `<button class="small" data-gpar="${esc(o.id)}">${L(np ? "Add another parcel" : "Add a parcel")}</button>`) + goodsTiles(rest) : "") });
}
// a parcel of an order without filament: what is in it, carrier and tracking number
async function goodsParcel(o, id) {
  const pa = id ? o.parcels.find((p) => p.id === id) : null; if (id && !pa) return;
  if (o.supplier && !SUPS.length) { try { SUPS = (await api("api/suppliers")).suppliers; } catch (e) { /* only a suggestion */ } }
  const all = goodsOf(o).map((g, i) => { const mine = pa?.items[i] || 0, free = (g.qty || 1) - o.parcels.reduce((a, p) => a + (p.items[i] || 0), 0);
    return { id: i, max: mine + free, n: mine || free, on: !id || mine > 0, tile: goodsTile(g) }; }).filter((c) => c.max > 0);
  parcelPick({ title: L(id ? "Edit parcel" : o.parcels.length ? "Add another parcel" : "Add a parcel"), all, unit: (n, k) => L(k === 1 ? "{0} of {1} item" : "{0} of {1} items", n, k), each: L("Items in this parcel"),
    pa, car: pa ? pa.carrier : SUPS.find((s) => s.id === o.supplier)?.carrier || "", edit: !!id, save: async (picked, v) => {     // a new one: the supplier's usual carrier
      await api(`api/orders/${encodeURIComponent(o.id)}/parcel`, { method: "POST", body: { id: id || null, items: Object.fromEntries(picked.map((c) => [c.id, c.n])), ...v } });
      await loadInsights(); drawInsights();
    } });
}
function ordSection(ordered, goods = []) {
  const n = ordered.reduce((a, p) => a + (p.qty || 1), 0), groups = [];
  for (const p of ordered) { const g = groups.find((x) => x.id === (p.order || "")); if (g) g.items.push(p); else groups.push({ id: p.order || "", items: [p] }); }
  groups.sort((a, b) => b.id.localeCompare(a.id));   // #115: newest first
  // spools of a running order that already came in stay in it (ticked) until the whole order is in
  for (const p of insights?.shopping?.arrived || []) { const g = groups.find((x) => x.id === (p.order || "")); if (g) g.items.push(p); }
  const open = (list) => list.filter((x) => !x.arrived), nArr = (list) => list.filter((x) => x.arrived).reduce((a, x) => a + (x.qty || 1), 0);
  const day = (id) => { const m = /(\d{4})(\d\d)(\d\d)/.exec(id); return m ? dateShort(`${m[1]}-${m[2]}-${m[3]}`) : ""; };
  // #115: slim rows (count, color, price); shop, refill, status and quantity only after "Edit"
  const arrRow = (p) => `<li class="arrived">${sw(p)}<b class="oqty">${p.qty || 1}×</b><span class="grow">${esc(p.line)} ${esc(cname(p))} <span class="sub">${esc(p.bambu_no ?? "")}${p.refill ? " · " + L("Refill") : ""}${p.price != null ? " · " + L("{0} per spool", money(p.price)) : ""}</span></span>${(p.slots || []).filter(Boolean).length ? `<button class="small arrat" data-arrgo="${esc(p.slots.filter(Boolean)[0])}" title="${esc(L("Arrived"))}"><span class="arrok">✓</span> ${p.slots.filter(Boolean).map(esc).join(", ")}</button>` : `<span class="arrok">✓ ${L("Arrived")}</span>`}</li>`;
  const rows = (list) => `<ul class="shop ordrows">${open(list).map((p) => chipP(p, (p.refill ? " · " + L("Refill") : "") + (p.price != null ? " · " + L("{0} per spool", money(p.price)) : ""), true)
    .replace(/<span class="grow">/, `<b class="oqty">${p.qty || 1}×</b><span class="grow">`)).join("")}${list.filter((x) => x.arrived).map(arrRow).join("")}</ul>`;
  // to look at: a small tile per color; the parcel or "not shipped yet" stands above them
  const tiles = (list) => `<ul class="otiles">${[...open(list), ...list.filter((x) => x.arrived)].map((p) => {
    const at = (p.slots || []).filter(Boolean), q = p.qty || 1;
    return `<li class="${p.arrived ? "arrived" : ""}">${sw(p)}<span class="otn"><b>${esc(cname(p))}</b><small>${esc([p.line, p.bambu_no].filter(Boolean).join(" · "))}${p.refill ? ` · <span class="orf">${L("Refill")}</span>` : ""}</small></span>
      ${q > 1 ? `<span class="oqn">${q}×</span>` : ""}${!p.arrived ? "" : at.length ? `<button class="small arrat" data-arrgo="${esc(at[0])}" title="${esc(L("Arrived"))}">✓ ${at.map(esc).join(", ")}</button>` : `<span class="arrok" title="${esc(L("Arrived"))}">✓</span>`}</li>`; }).join("")}</ul>`;
  const wayOf = (g) => [...new Set(open(g.items).filter((x) => x.parcel).map((x) => x.parcel.id))];      // its parcels still on their way
  let editing = false;     // set per order while its body is drawn
  const items = (list) => editing ? rows(list) : tiles(list);
  // #71: an order can come in several parcels: each with carrier and tracking number, then what is not shipped yet
  const body = (g) => {
    editing = ordEdit.has(g.id);
    const pids = [...new Set(g.items.filter((x) => x.parcel).map((x) => x.parcel.id))];
    // the only parcel on its way: "Scan delivery" above takes it, it needs no button of its own
    const solo = wayOf(g).length < 2;
    const loose = g.items.filter((x) => x.arrived && !x.parcel);     // arrived, parcel not known
    const nOf = (list) => esc(T("spools", list.reduce((a, x) => a + (x.qty || 1), 0)));
    const rest = open(g.items).filter((x) => !x.parcel);
    return pids.map((id, i) => { const its = g.items.filter((x) => x.parcel?.id === id), pa = its[0].parcel, came = !open(its).length, cn = CARRIER_NAMES[pa.carrier] || "";
      return ordGroup(came ? "ok" : "way", L("Parcel {0}", i + 1) + (cn ? " · " + cn : ""), `${nOf(its)} · ${came ? esc(L("arrived")) : ordShipped(pa)}`, came ? "" : ordTrack(pa)
        + (solo ? "" : `<button class="small" data-dscan="${esc(id)}" data-pord="${esc(g.id)}" data-pname="${esc(L("Parcel {0}", i + 1))}">${L("Scan")}</button>`)
        + `<button class="small pedit" data-parcel="${esc(id)}" data-pord="${esc(g.id)}" title="${esc(L("Edit parcel"))}" aria-label="${esc(L("Edit parcel"))}">${ORD_PEN}</button>`) + items(its); }).join("")
      + (loose.length ? ordGroup("ok", L("Arrived"), nOf(loose), "") + items(loose) : "")
      + (rest.length ? ordGroup("", L("Not shipped yet"), nOf(rest), `<button class="small" data-parcel="" data-pord="${esc(g.id)}">${L(pids.length ? "Add another parcel" : "Add a parcel")}</button>`) + items(rest) : "");
  };
  // #73: a card of its own; every order folds on its own. #115: only the newest is open unless opened or closed on this device ("!id" = closed)
  const isOn = (id) => ordOpenIds.includes(id) || (id === (groups[0] || goods[0])?.id && !ordOpenIds.includes("!" + id));
  const fold = (g) => { const p = open(g.items)[0] || g.items[0], k = g.items.reduce((a, x) => a + (x.qty || 1), 0), na = nArr(g.items), way = open(g.items).filter((x) => x.parcel).reduce((a, x) => a + (x.qty || 1), 0);
    const d = p.order_date ? dateShort(p.order_date) : day(g.id), t = p.order_date ? L("Order of {0}", d) : d ? L("Marked as ordered on {0}", d) : L("Marked as ordered");
    const np = new Set(g.items.filter((x) => x.parcel).map((x) => x.parcel.id)).size, edit = ordEdit.has(g.id);
    const ed = `<button class="small${edit ? " primary" : ""}" data-oedit="${esc(g.id)}">${L(edit ? "Done" : "Edit")}</button>`;
    return ordCard({ id: g.id, on: isOn(g.id), edit, title: t, sub: [T("spools", k), p.order_total != null ? money(p.order_total) : "", np > 1 ? Lp(np, "{0} parcel", "{0} parcels") : ""],
      arrived: na, way, rest: k - na - way,
      main: (edit ? ed : "") + `<button class="small${way && !edit ? " primary" : ""}" data-dscan="${wayOf(g).length === 1 ? esc(wayOf(g)[0]) : ""}" data-pord="${esc(g.id)}" data-pname="${esc(t)}">${L("Scan delivery")}</button>`,
      more: p.order_date ? `<button class="small" data-gview="${esc(g.id)}">${L("Show order")}</button>` : edit ? "" : ed,      // invoice and Edit are in there
      peek: g.items.slice(0, 16).map((x) => sw(x)).join("") + (g.items.length > 16 ? `<span class="sub">+${g.items.length - 16}</span>` : ""), body: body(g) }); };
  const shipped = ordered.filter((x) => x.parcel).reduce((a, x) => a + (x.qty || 1), 0);
  return foldHead("ordfold", L("Running orders"), (n ? esc(Lp(n, "{0} spool", "{0} spools")) : "") + (groups.length + goods.length > 1 || !n ? (n ? " · " : "") + esc(Lp(groups.length + goods.length, "{0} order", "{0} orders")) : "") + (shipped ? " · " + esc(L("{0} shipped", shipped)) : "")) +
    `<div class="foldbody">${groups.map(fold).join("")}${goods.map((o) => goodsBox(o, isOn(o.id))).join("")}${groups.some((g) => nArr(g.items)) ? `<p class="sub ordnote">${L("Spools that came in stay here with a tick until the whole order is in.")}</p>` : ""}</div>`;
}
// #59: live updates (printer, scale) redraw often; replacing unchanged content would swallow clicks (Shop link)
// The new content goes in before the old one leaves. With innerHTML Safari lays the page out in between (at an svg with a
// viewBox, at a focused button inside): the element is empty then, the page shorter, and it jumped up, at the queue every minute
function setHtml(el, html) {
  if (el._html === html) return;
  el._html = html;
  if (!(el instanceof HTMLElement)) { el.innerHTML = html; return; }      // inside an svg
  const t = document.createElement("template"), old = [...el.childNodes]; t.innerHTML = html;
  el.append(t.content); if (el.contains(document.activeElement)) el.offsetHeight;      // measured: the new content counts from now on
  old.forEach((n) => n.remove());
}
// the same for a large part where only little differs (the storage): what stays the same keeps its elements, only the rest
// is changed. Building all tiles anew with every update cost time, and Safari never let go of tiles that move with the
// scroll position (slotflow in style.css): about 3 MB each time, several times a minute during a print
function patchHtml(el, html, keep) {      // keep: an element that stays as it is
  const node = (a, b) => {
    if (a.isEqualNode(b) || keep && a.nodeType === 1 && keep(a)) return;
    if (a.nodeType !== b.nodeType || a.nodeName !== b.nodeName) return a.replaceWith(b);
    if (a.nodeType !== 1) { a.data = b.data; return; }
    for (const { name } of [...a.attributes]) if (!b.hasAttribute(name)) a.removeAttribute(name);
    for (const { name, value } of b.attributes) if (a.getAttribute(name) !== value) a.setAttribute(name, value);
    kids(a, b);
  };
  const kids = (a, b) => {
    const now = [...a.childNodes], next = [...b.childNodes];
    next.forEach((n, i) => (now[i] ? node(now[i], n) : a.append(n)));
    now.slice(next.length).forEach((n) => n.remove());
  };
  const t = document.createElement("template"); t.innerHTML = html; kids(el, t.content);
}
function drawInsights() {
  if (!insights) return;
  drawToday(); if (overview) drawStats();
  const ot = $("#statsbox .ordtool");     // BES-8: the running orders of the statistics follow scans and changes
  if (ot) { const h = ordOverview(); if (!h) ot.remove(); else { ot.outerHTML = h; bindOrdOv($("#statsbox")); } }
  if ($("#contsbox")) drawConts();      // the suggestions for cans come with the insights
  // drying (storage view)
  const dry = insights.drying, dn = $("#drynote");
  dn.hidden = !dry.length || todayOn("dry") && !dryOpen;      // "Today" says it already: the list only opens from there
  dn.classList.toggle("open", dryOpen);
  setHtml(dn, foldHead("dryfold", L("Drying recommended"), T("spools", dry.length)) +
    `<div class="foldbody">` + dry.map((sp) => `<span class="chip" data-spool="${sp.id}" ${KEYS}>${sw(sp)}${title(sp)} · ${L("open for {0} days", sp.open_days)}</span>`).join("") + `</div>`);
  $("#dryfold").onclick = () => {
    dryOpen = !dryOpen; if (!todayOn("dry")) return foldTo(dn, dryOpen);
    slideHeight(dn, dn.offsetHeight, 0, () => { dn.hidden = true; }, [dn]);
  };
  // shopping list (colors view)
  const sh = insights.shopping, noted = sh.noted || [], below = sh.below_min || [], n = noted.length + below.length + sh.low.length + sh.used_up.length, se = $("#shopping");
  const onList = noted.filter((p) => p.state !== "ordered").length + below.length;   // #73: orders have a card of their own
  // #66: the heading counts spools, not entries: noted ones (not "out of stock") plus what is missing below the minimum
  const spoolsOnList = noted.filter((p) => p.state !== "soldout" && p.state !== "ordered").reduce((a, p) => a + (p.qty || 1), 0) + below.reduce((a, p) => a + (p.need || 0), 0);
  // out of stock goes to the end of the list (stable sort keeps the rest in order)
  const open = noted.filter((p) => p.state !== "ordered").sort((a, b) => (a.state === "soldout") - (b.state === "soldout")), ordered = noted.filter((p) => p.state === "ordered");
  // #63: spool balance: every refill (in storage, on the list, in the cart, ordered) needs an empty spool
  const rq = (f) => noted.filter((p) => p.refill && f(p.state || "")).reduce((a, p) => a + (p.qty || 1), 0);
  const empt = +(SET().empty_spools ?? 0), rStock = sh.refills_stored || 0, rList = rq((s) => s === ""), rCart = rq((s) => s === "cart"), rOrd = rq((s) => s === "ordered");
  const rNeed = rStock + rList + rCart + rOrd, short = rNeed - empt;
  // #63/#65: one line: what is missing (big) and the sum behind it; terms that are 0 are left out
  const terms = [[rStock, L("in storage")], [rList, L("noted")], [rCart, L("in cart")], [rOrd, L("ordered")]].filter((t) => t[0] > 0);
  const balance = !rNeed ? `<p class="sub">${esc(Lp(empt, "{0} empty spool available for refills.", "{0} empty spools available for refills."))}</p>`
    : `<div class="spoolbal${short > 0 ? " short" : " ok"}">
    <div class="sbres"><b>${short > 0 ? short : "✓"}</b><span>${short > 0 ? esc(Lp(short, "empty spool missing", "empty spools missing")) : esc(L("enough empty spools"))}</span></div>
    <div class="sbcalc"><div class="sbeq">${terms.map((t) => `<span><b>${t[0]}</b> ${esc(t[1])}</span>`).join("<i>+</i>")}${terms.length > 1 ? `<i>=</i><span class="sum"><b>${rNeed}</b> ${esc(L("refills"))}</span>` : ` <span>${esc(L("refills"))}</span>`}</div>
      <div class="sub">${short > 0 ? esc(Lp(rNeed, "They need {0} empty spool, you have {1}.", "They need {0} empty spools, you have {1}.", empt))
        : esc(Lp(rNeed, "They need {0} empty spool, you have {1}: {2} left over.", "They need {0} empty spools, you have {1}: {2} left over.", empt, -short))}</div></div></div>`;   // the count in the heading: colors put on the list and below their minimum, not the suggestions
  const free = (pid) => !open.some((x) => x.id === pid);      // suggestions get a + of their own: an order is recorded from what is noted
  setHtml(se, foldHead("shopfold", L("Shopping list"), onList ? Lp(spoolsOnList, "{0} spool", "{0} spools") : L("list is empty")) + `<div class="foldbody">` +
    balance +
    (open.some((p) => p.state !== "soldout") || below.length ? `<div class="ordbar"><button class="small" data-share>${L("Share list")}</button>
      <span class="sub">${L("Bambu Lab credits: {0} ({1})", (+SET().credits || 0).toLocaleString(NUMLOC()), money((+SET().credits || 0) / 100))}${credPending() ? " · " + esc(L("+{0} pending", credPending().toLocaleString(NUMLOC()))) : ""}</span>${bulkHint(open)}</div>` : "") +
    (open.length ? `<h4>${L("Noted by you")}</h4><ul class="shop">${open.map((p) => chipP(p, "", true)).join("")}</ul>` : "") +
    (below.length ? `<h4>${L("Below your minimum stock")}</h4><ul class="shop">${below.map((p) => chipP(p, ` · <span class="nobr">${esc(L("{0} of {1} in stock", p.have, p.want))}</span>` + (p.noted ? " · " + L("{0} noted", p.noted) : "")).replace(/<\/li>$/,
      `<button class="small" data-need="${p.id}" data-n="${p.need}" title="${esc(L("Put {0} on the shopping list", p.need))}" aria-label="${esc(L("Put {0} on the shopping list", p.need))}">+${p.need}</button></li>`)).join("")}</ul>` : "") +
    (sh.low.length ? `<h4>${L("Almost empty, no spare spool")}</h4><ul class="shop">${sh.low.map((p) => chipP({ ...p, id: p.product_id }, " · " + L("{0} % remaining", +p.remain_pct.toFixed(1)) + (reachText(p.product_id) ? " · " + L("lasts {0}", reachText(p.product_id)) : ""), false, free(p.product_id))).join("")}</ul>` : "") +

    (sh.used_up.length ? `<h4>${L("Used up")}</h4><ul class="shop">${sh.used_up.map((p) => chipP(p, "", false, free(p.id)).replace(/<\/li>$/,
      `<button class="small" data-uphide="${p.id}" data-upat="${esc(p.emptied || "")}" title="${esc(L("Remove from the list"))}" aria-label="${esc(L("Remove from the list"))}">✕</button></li>`)).join("")}</ul>` : "") +
    (n ? "" : blankCard("list", L("Nothing on the shopping list"), L("Tap + at a color to put it on the list."), "catalog", L("To the colors"))) + `</div>`);
  // #73: running orders
  const oe = $("#orders"), goods = sh.goods_orders || [];     // orders without filament on their way too
  oe.hidden = !ordered.length && !goods.length;
  setHtml(oe, !oe.hidden ? ordSection(ordered, goods) : "");
  shopCount = spoolsOnList; drawShopTabs(); drawShopKpis();
  const both = (q) => [...se.querySelectorAll(q), ...oe.querySelectorAll(q)];
  oe.querySelectorAll("[data-parcel]").forEach((b) => (b.onclick = () => parcelDialog(b.dataset.pord, b.dataset.parcel)));
  oe.querySelectorAll("[data-gpar]").forEach((b) => (b.onclick = () => { const o = goods.find((x) => x.id === b.dataset.gpar); if (o) goodsParcel(o, b.dataset.pid); }));
  oe.querySelectorAll("[data-garr]").forEach((b) => (b.onclick = async () => {     // arrived today: off the list, its credits come in 14 days
    try { await api(`api/orders/${encodeURIComponent(b.dataset.garr)}/arrived`, { method: "POST", body: { day: todayIso() } }); await loadInsights(); drawInsights(); loadOrders(); toast(L("Marked as arrived")); }
    catch (err) { toast(tr(err.message)); }
  }));
  oe.querySelectorAll("[data-dscan]").forEach((b) => (b.onclick = () => startDelivery(b.dataset.pord, b.dataset.dscan, b.dataset.pname)));
  oe.querySelectorAll("[data-arrgo]").forEach((b) => (b.onclick = () => { showView("storage"); highlight(b.dataset.arrgo); }));
  // only here, with the shopping list as new as the order: with the old one, spools that are not here would show as just recognized
  if (deliv?.order && delivFollow(deliv, overview?.settings?.orders?.find((o) => o.id === deliv.order))) {
    if (!deliv.items.length) deliv = null;
    setPref("deliv", JSON.stringify(deliv));
  }
  drawDelivery();
  oe.querySelectorAll("[data-oedit]").forEach((b) => (b.onclick = () => {
    const id = b.dataset.oedit;
    ordEdit.has(id) ? ordEdit.delete(id) : ordEdit.add(id); oe._html = ""; drawInsights();
  }));
  oe.querySelectorAll("[data-gview]").forEach((b) => (b.onclick = () => orderView(b.dataset.gview)));
  oe.querySelectorAll("[data-ogt]").forEach((h) => (h.onclick = () => {
    const id = h.dataset.ogt, box = h.closest(".ordbox"), on = !box.classList.contains("open");
    ordOpenIds = [...ordOpenIds.filter((x) => x !== id && x !== "!" + id), on ? id : "!" + id].slice(-20);
    setPref("ordOpenIds", JSON.stringify(ordOpenIds)); box.classList.toggle("open", on); h.setAttribute("aria-expanded", on);
  }));
  oe.querySelectorAll("[data-ogt]").forEach((h) => (h.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); h.click(); } }));
  se.querySelectorAll("[data-note]").forEach((b) => (b.onclick = () => setNoted(+b.dataset.note, true)));
  // #58/#62: status (noted / in cart / ordered / not available) and refill of a listed color
  // #69: an ordered entry is addressed with its order (data-o on its line)
  const ordOf = (el) => { const o = el.closest("li")?.dataset.o; return o === undefined ? {} : { order: o }; };
  const entryOf = (pid, el) => { const o = el.closest("li")?.dataset.o; return (insights.shopping.noted || []).find((x) => x.id === pid && (o === undefined ? x.state !== "ordered" : x.state === "ordered" && (x.order || "") === o)); };
  // one after the other: quick taps on + each count from what the one before it left. body(x): what to send for the entry as it is then
  const entry = (pid, body, el) => (shopTurn = shopTurn.catch(() => {}).then(async () => {
    const x = entryOf(pid, el), b = x && body(x); if (!b) return;
    try {
      const mine = inTurn(loadInsights), r = await api("api/shoplist", { method: "POST", body: { product_id: pid, ...b, ...ordOf(el) } });
      if (mine()) insights = r; else await loadInsights();
      const sh = $("#shopping"), before = flipKeep(sh, "ul.shop li[data-k]");   // e.g. "out of stock" glides to the end
      drawInsights(); drawCatalog(); flipPlay($("#shopping"), "ul.shop li[data-k]", before);
      return true;
    }
    catch (e) { toast(tr(e.message)); }
  }));
  const sb = se.querySelector("[data-share]"); if (sb) sb.onclick = () => shareList();
  both("[data-state]").forEach((sel) => (sel.onchange = async () => {
    const v = sel.value;      // not saved: what is stored shows again
    if (!await entry(+sel.dataset.state, () => ({ state: v }), sel)) sel.value = sel.querySelector("[selected]")?.value ?? ""; else if (v === "ordered") spaceInfo();
  }));
  both("[data-refill]").forEach((b) => (b.onclick = () => entry(+b.dataset.refill, (x) => ({ refill: !x.refill }), b)));
  // #56: below the minimum: put the missing number on the list in one go (on top of what is already noted)
  se.querySelectorAll("[data-uphide]").forEach((b) => (b.onclick = async () => {   // until a spool of the color is used up again
    try { await saveSettings({ used_up_hidden: { [b.dataset.uphide]: b.dataset.upat || "-" } }); await loadInsights(); drawInsights(); }
    catch (e) { toast(tr(e.message)); }
  }));
  se.querySelectorAll("[data-need]").forEach((b) => (b.onclick = async () => {
    const pid = +b.dataset.need, have = openOf(pid)?.qty || 0;
    try { insights = await api("api/shoplist", { method: "POST", body: { product_id: pid, on: true, qty: Math.min(99, have + +b.dataset.n) } }); drawInsights(); drawCatalog(); }
    catch (e) { toast(tr(e.message)); }
  }));
  both("[data-qty]").forEach((b) => (b.onclick = async () => {
    let n; const ok = await entry(+b.dataset.qty, (x) => (n = (x.qty_entry ?? x.qty ?? 1) + +b.dataset.d) < 1 ? { on: false } : { on: true, qty: Math.min(99, n) }, b);
    if (ok && n < 1 && ordOf(b).order === undefined) toast(L("Removed from the shopping list"));
  }));
}

