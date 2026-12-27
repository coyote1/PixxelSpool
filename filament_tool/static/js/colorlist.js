// a choice among colors or spools: with a search field, each with its color, the chosen one with a check mark.
// choiceList(id, groups) gives the HTML: groups [{label, items: [{id, c (color or spool), t, s (second line), r (at the right)}]}]; the
// value stands in the hidden field #id. More than one screenful of others stays behind the search.
const clRow = (x, on, stop = on) => `<button type="button" role="radio" tabindex="${stop ? 0 : -1}" aria-checked="${on}" data-cv="${esc(x.id)}" data-cq="${esc(`${x.t} ${x.s || ""} ${x.r || ""}`.toLowerCase())}">${sw(x.c)}<span class="clt"><b>${esc(x.t)}</b>${x.s ? `<small>${esc(x.s)}</small>` : ""}</span>${x.r ? `<span class="clr">${esc(x.r)}</span>` : ""}<i aria-hidden="true"></i></button>`;
function choiceList(id, groups, value = "") {
  const gs = groups.filter((g) => g.items.length), n = gs.reduce((s, g) => s + g.items.length, 0), none = !gs.some((g) => g.items.some((x) => String(x.id) === String(value)));
  return `<div class="clist"><input type="hidden" id="${id}" value="${esc(value)}">
    ${n > 6 ? `<label class="arcsearch">${icon("search")}<input type="search" data-clq placeholder="${esc(L("Search"))}" aria-label="${esc(L("Search"))}" autocomplete="off"></label>` : ""}
    <div class="clbox" role="radiogroup">${gs.map((g) => `<div class="clgroup">${g.label && gs.length > 1 ? `<h5>${esc(g.label)}</h5>` : ""}${g.items.map((x) => clRow(x, String(x.id) === String(value), none && x === gs[0].items[0])).join("")}</div>`).join("")}<p class="sub clnone" hidden>${esc(L("Nothing found"))}</p></div></div>`;
}
// one row is chosen (or none, b = null): its value goes to the hidden field, and a window that waits for the choice locks its button without one
function clSet(l, b) {
  const f = l.querySelector("input[type=hidden]"), v = b?.dataset.cv || ""; if (f.value === v) return clStop(l);
  l.querySelectorAll("[data-cv]").forEach((x) => x.setAttribute("aria-checked", x === b)); f.value = v; clStop(l);
  const ok = l.closest(".dlg")?.querySelector("[data-dok]"); if (ok) ok.disabled = !v;
  f.dispatchEvent(new Event("change", { bubbles: true }));
}
// Tab stops once in the list, at the chosen row or the first one that is there; the arrow keys go on from there
function clStop(l) { const all = [...l.querySelectorAll("[data-cv]")], on = all.find((x) => x.getAttribute("aria-checked") === "true") || all.find((x) => !x.hidden); all.forEach((x) => (x.tabIndex = x === on ? 0 : -1)); }
document.addEventListener("click", (e) => { const b = e.target.closest?.(".clist [data-cv]"); if (b) { const l = b.closest(".clist"); l._was = null; clSet(l, b); } });
document.addEventListener("input", (e) => {
  if (!e.target.matches?.("[data-clq]")) return;
  const l = e.target.closest(".clist"), q = e.target.value.trim().toLowerCase().split(/\s+/); let any = false;
  l.querySelectorAll(".clgroup").forEach((g) => {
    let on = false; g.querySelectorAll("[data-cv]").forEach((b) => { b.hidden = !q.every((w) => b.dataset.cq.includes(w)); b.classList.toggle("clfirst", !b.hidden && !on); on ||= !b.hidden; }); g.hidden = !on; any ||= on; });
  l.querySelector(".clnone").hidden = any;
  // what the search hides is not chosen any more (it would be taken without being seen); it comes back with it
  const now = l.querySelector('[data-cv][aria-checked="true"]');
  if (now?.hidden) { l._was = now; clSet(l, null); } else if (!now && l._was && !l._was.hidden) { clSet(l, l._was); l._was = null; } else clStop(l);
});
document.addEventListener("keydown", (e) => {
  const l = e.target.closest?.(".clist"); if (!l || !/^Arrow(Up|Down)$/.test(e.key)) return;
  const all = [...l.querySelectorAll("[data-cv]")].filter((x) => x.getClientRects().length), t = all[all.indexOf(e.target.closest("[data-cv]")) + (e.key === "ArrowDown" ? 1 : -1)];
  e.preventDefault(); t?.focus(); t?.click();
});
