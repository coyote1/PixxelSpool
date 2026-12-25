// a choice among colors or spools: with a search field, each with its color, the chosen one with a check mark.
// choiceList(id, groups) gives the HTML: groups [{label, items: [{id, c (color or spool), t, s (second line), r (at the right)}]}]; the
// value stands in the hidden field #id. More than one screenful of others stays behind the search.
const clRow = (x, on) => `<button type="button" role="radio" aria-checked="${on}" data-cv="${esc(x.id)}" data-cq="${esc(`${x.t} ${x.s || ""} ${x.r || ""}`.toLowerCase())}">${sw(x.c)}<span class="clt"><b>${esc(x.t)}</b>${x.s ? `<small>${esc(x.s)}</small>` : ""}</span>${x.r ? `<span class="clr">${esc(x.r)}</span>` : ""}<i aria-hidden="true"></i></button>`;
function choiceList(id, groups, value = "") {
  const gs = groups.filter((g) => g.items.length), n = gs.reduce((s, g) => s + g.items.length, 0);
  return `<div class="clist"><input type="hidden" id="${id}" value="${esc(value)}">
    ${n > 6 ? `<label class="arcsearch">${icon("search")}<input type="search" data-clq placeholder="${esc(L("Search"))}" aria-label="${esc(L("Search"))}" autocomplete="off"></label>` : ""}
    <div class="clbox" role="radiogroup">${gs.map((g) => `<div class="clgroup">${g.label && gs.length > 1 ? `<h5>${esc(g.label)}</h5>` : ""}${g.items.map((x) => clRow(x, String(x.id) === String(value))).join("")}</div>`).join("")}<p class="sub clnone" hidden>${esc(L("Nothing found"))}</p></div></div>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest?.(".clist [data-cv]"); if (!b) return;
  const l = b.closest(".clist"), f = l.querySelector("input[type=hidden]");
  l.querySelectorAll("[data-cv]").forEach((x) => x.setAttribute("aria-checked", x === b)); f.value = b.dataset.cv;
  f.dispatchEvent(new Event("change", { bubbles: true }));
});
document.addEventListener("input", (e) => {
  if (!e.target.matches?.("[data-clq]")) return;
  const l = e.target.closest(".clist"), q = e.target.value.trim().toLowerCase().split(/\s+/); let any = false;
  l.querySelectorAll(".clgroup").forEach((g) => {
    let on = false; g.querySelectorAll("[data-cv]").forEach((b) => { b.hidden = !q.every((w) => b.dataset.cq.includes(w)); on ||= !b.hidden; }); g.hidden = !on; any ||= on; });
  l.querySelector(".clnone").hidden = any;
});
document.addEventListener("keydown", (e) => {
  const b = e.target.closest?.(".clist [data-cv]"); if (!b || !/^Arrow(Up|Down)$/.test(e.key)) return;
  const all = [...b.closest(".clist").querySelectorAll("[data-cv]")].filter((x) => x.getClientRects().length), t = all[all.indexOf(b) + (e.key === "ArrowDown" ? 1 : -1)];
  e.preventDefault(); t?.focus(); t?.click();
});
