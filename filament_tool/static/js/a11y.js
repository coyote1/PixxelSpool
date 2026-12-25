// Keyboard and screen readers: names, states and messages for what the page shows only by its look
// ------------------------------------------------------------ keys, states, messages
// KEYS makes the title inside a row, a tile or a heading a button for the keyboard and for screen readers. The click goes
// on to the row, which reacts as it does to the mouse; other buttons in it stay on their own
const KEYS = 'role="button" tabindex="0" data-key';
document.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" && e.key !== " " || !e.target.matches?.("[data-key]")) return;
  e.preventDefault(); if (e.repeat) return;
  const h = e.target.closest("h2, h3, .pcard"), by = ["fold", "catfold", "pid"].find((k) => h?.dataset[k]);
  const at = h?.id ? "#" + CSS.escape(h.id) : by ? `[data-${by}="${CSS.escape(h.dataset[by])}"]` : "";
  e.target.click();
  if (at) requestAnimationFrame(() => { if (!document.contains(e.target)) document.querySelector(at + " [data-key]")?.focus({ preventScroll: true }); });      // drawn anew
});
// say(): a message for screen readers only. The line is always there and stays outside of the message on the screen, so
// each one is read once
const sayBox = document.body.appendChild(Object.assign(document.createElement("div"), { id: "say", className: "vh" }));
sayBox.setAttribute("role", "status");
let sayT = 0;
function say(text) { clearTimeout(sayT); sayBox.textContent = ""; sayT = setTimeout(() => { sayBox.textContent = text; }, 80); }
// the classes "on" and "open" as states, and names for fields whose name only stands beside them
function sayStates() {
  const set = (el, k, v) => { if (v == null) { if (el.hasAttribute(k)) el.removeAttribute(k); } else if (el.getAttribute(k) !== String(v)) el.setAttribute(k, v); };
  const on = (el) => el.classList.contains("on"), all = (q) => document.querySelectorAll(q);
  all(":is(h2, h3) > [data-key]").forEach((k) => { const h = k.parentElement; set(k, "aria-expanded", h.dataset.catfold ? !h.parentElement.classList.contains("shut") : (h.matches(".cabfold") ? h : h.parentElement).classList.contains("open")); });
  all(".phead [data-key]").forEach((k) => set(k, "aria-expanded", k.closest(".pcard").classList.contains("open")));
  all(":is(.seg, .themepick, .cvslots) button:not([role], [aria-selected], [aria-expanded], [aria-haspopup]), .selbtn").forEach((b) => set(b, "aria-pressed", on(b)));
  all("button[data-view]").forEach((b) => set(b, "aria-current", on(b) ? "page" : null));
  all("#optnav button").forEach((b) => set(b, "aria-current", on(b) ? "true" : null));
  all(".chev:not([aria-hidden])").forEach((c) => c.setAttribute("aria-hidden", "true"));      // an arrow is no word
  set($(".bellbtn"), "aria-expanded", $("#bell").classList.contains("open"));
  set($("#q"), "aria-expanded", !$("#results").hidden);
  all(":is(.optrow, .optgrid, .cestep) :is(input, select, textarea):not([aria-label], [aria-labelledby], [type=hidden], [hidden])").forEach((f) => {
    const l = f.closest("label"); if (l?.control === f) return;
    let c = f; while (c.parentElement && !c.parentElement.matches(".optrow, .optgrid, label")) c = c.parentElement;
    const by = l || (c.parentElement?.matches(".optgrid") ? c.previousElementSibling : c.parentElement?.querySelector(":scope > span"));
    const name = by && by !== c && [...by.childNodes].find((n) => n.nodeType === 3 && n.data.trim() || n.nodeType === 1 && !n.matches("small, button, svg"))?.textContent.trim();
    const unit = f.nextSibling?.nodeType === 3 ? f.nextSibling.data.trim() : "";
    if (name) f.setAttribute("aria-label", unit ? `${name}, ${unit}` : name);
  });
}
let sayRaf = 0;
new MutationObserver(() => { sayRaf ||= requestAnimationFrame(() => { sayRaf = 0; if (!document.body.classList.contains("sidemove")) sayStates(); }); })      // not while the strip moves: its end is a change as well
  .observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden", "aria-expanded", "aria-pressed", "aria-current"] });
// The tour, the menu and, on phones, the card at the bottom lie over the page: Tab goes round in them (Escape closes them),
// or the focus would go on underneath. The bell and the "…" menu at the top close once the focus has left them
const sheetNow = () => tour?.box.querySelector(".tourtip") || (document.body.classList.contains("navopen") ? $("#nav") : strip.phone() && strip.want && !strip.el.card.hidden ? strip.el.card : null);
document.addEventListener("keydown", (e) => {
  if (e.key !== "Tab" || e.altKey || e.ctrlKey || e.metaKey || e.defaultPrevented) return;
  const box = sheetNow(), at = document.activeElement; if (!box || !tour && winTop() || winAside(at)) return;
  const stops = winStops(box); if (!stops.length) return;
  const way = e.shiftKey ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING;
  if (box.contains(at) && stops.some((x) => at.compareDocumentPosition(x) & way)) return;
  e.preventDefault(); (e.shiftKey ? stops.at(-1) : stops[0]).focus();
});
document.addEventListener("focusin", (e) => {
  for (const q of ["#bell", "#stats"]) {
    const el = $(q); if (!el?.classList.contains("open") || el.contains(e.target) || winTop() || winAside(e.target)) continue;
    el.classList.remove("open"); el.querySelector(".statsfold")?.setAttribute("aria-expanded", "false");
  }
});
