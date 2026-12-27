// One detail view for spools, colors and prints
// ------------------------------------------------------------ one detail view for spools, colors and prints
// the same layout everywhere: a head (swatch, name, "…" menu for the rare steps), one main action, two tiles
// and the values as a list. A row or tile with "attr" can be tapped (pencil = change it, › = go there).
const PEN_ICO = icon("pen", "pen");
const CHEV = `<span class="chev" aria-hidden="true">›</span>`;
function moreMenu(items) {
  items = items.filter(Boolean);
  return items.length ? `<span class="moremenu"><button type="button" class="morebtn" aria-haspopup="menu" aria-label="${esc(L("More"))}" title="${esc(L("More"))}">•••</button><div class="menu" role="menu" hidden>${items.join("")}</div></span>` : "";
}
// "more" only where there is no main action: then the "…" menu sits in the head
const detHead = (icon, name, sub, more = []) => `<div class="dhead">${icon}<div class="dname"><h3>${name}</h3>${sub ? `<div class="sub">${sub}</div>` : ""}</div>${moreMenu(more)}</div>`;
// the main action (at most two buttons) with the "…" menu right next to it
const detMain = (main, more = []) => `<div class="dmain">${main.filter(Boolean).join("")}${moreMenu(more)}</div>`;
function detTile(label, value, { foot = "", attr = "", cls = "", mark = "", tip = "" } = {}) {
  const tag = attr ? "button" : "div";
  // tip: a short note on hover or tap (as the spool number)
  return `<${tag} class="dtile${cls ? " " + cls : ""}"${attr ? ` type="button" ${attr}` : ""}${tip ? ` tabindex="0" data-tip="${esc(tip)}"` : ""}><span class="dlab">${label}${mark === "pen" ? PEN_ICO : mark === "chev" ? CHEV : ""}</span><b>${value}</b>${foot ? `<span class="dfoot">${foot}</span>` : ""}</${tag}>`;
}
const detTiles = (...t) => `<div class="dtiles">${t.filter(Boolean).join("")}</div>`;
const detRow = (label, value, { attr = "", mark = "", fit = false, cls = "" } = {}) =>
  `<div class="drow${attr ? " tap" : ""}${cls ? " " + cls : ""}"${attr ? ` role="button" tabindex="0" ${attr}` : ""}><dt>${label}</dt><dd${fit ? ' class="fit"' : ""}>${value}${mark === "pen" ? PEN_ICO : mark === "chev" ? CHEV : ""}</dd></div>`;
const detList = (rows, cls = "") => { rows = rows.filter(Boolean); return rows.length ? `<dl class="dlist${cls ? " " + cls : ""}">${rows.join("")}</dl>` : ""; };
// a tappable row reacts to Enter and Space like a button
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches?.(".drow.tap, [data-age]")) { e.preventDefault(); e.target.click(); }
});
// dates in the card: either the date or "… days ago"; a tap on one switches all of them (remembered on this device)
const ageAgo = () => pref("dateMode", "date") === "ago";
function ageVal(v) {
  const d = parseDay(v); if (!d) return "–";
  const date = fmtDay(d), ago = T("ago", daysSince(d)), [shown, other] = ageAgo() ? [ago, date] : [date, ago];
  return `<span class="dage" data-age role="button" tabindex="0" title="${esc(other)}" aria-label="${esc(`${shown} (${other})`)}">${esc(shown)}</span>`;
}
// B/F: cans, boxes and vacuum bags (Options › Set up storage) and the drying clock of a spool
const CONTS = () => SET().containers || [];
const contKind = (k) => L(k === "vacuum" ? "Vacuum bag" : k === "box" ? "Dry box" : "Can");
const contIco = (c) => c ? `<svg class="contico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[{ box: "drybox", vacuum: "vacuum" }[c.kind] || "can"]}</svg>` : "";
const contOf = (sp) => sp.container ? CONTS().find((x) => x.id === sp.container) : null;
const contName = (c) => c ? (c.name || contKind(c.kind)) : L("open");
const DRY_WHY = { open: "counts normally", humid: "counts normally (humidity above the limit)", dry_place: "counts half as fast (dry place)",
  container: "counts half as fast (in a container without desiccant)", sensor: "humidity below the limit",
  desiccant: "in a container with desiccant", vacuum: "vacuum-sealed" };
const dryDue = (d) => { const n = d.limit - Math.floor(d.days); return n > 0 ? Lp(n, "in {0} day", "in {0} days") : n ? Lp(-n, "overdue by {0} day", "overdue by {0} days") : L("due now"); };
// while the clock stands there are no days to wait for: the spool is dry where it is. Due before that, it took up moisture and stays due
const dryText = (d) => d.why === "dryer" ? L("Being dried right now") : !d.rate && Math.floor(d.days) < d.limit ? L("Not needed, stored dry") : dryDue(d);
const dryRows = (s) => {
  if (s.status === "empty") return [];
  const c = CONTS().find((x) => x.id === s.container), d = s.dry_clock;
  return [
    CONTS().length || s.container ? detRow(L("In"), contIco(c) + esc(contName(c)) + penBtn('data-act="container"'), { fit: true }) : "",
    d && d.days != null && SET().dry_on !== false ? detRow(L("Dry the filament"), `<span>${esc(dryText(d))}${d.why === "open" || d.why === "dryer" ? "" : `<small class="sub drywhy">${esc(L(DRY_WHY[d.why] || "counts normally"))}</small>`}</span>`) : "",
  ];
};
const ageRows = (s) => [
  parseDay(s.production) ? detRow(T("produced"), ageVal(s.production) + PEN_PAD, { fit: true }) : "",
  detRow(T("received"), ageVal(s.received_at) + penBtn('data-edit="received_at"'), { fit: true }),
  detRow(T("opened"), (s.opened_at ? ageVal(s.opened_at) : T("notOpened")) + penBtn('data-edit="opened_at"'), { fit: true }),
  s.last_used ? detRow(L("Last used"), ageVal(s.last_used) + PEN_PAD, { fit: true }) : "",
  s.ran_g ? detRow(L("Printed from it"), gkg(s.ran_g) + PEN_PAD, { fit: true }) : "",
];
// received / opened: its own window, like the other values of the card. Typed in the chosen format, or with the
// calendar button in the browser's own picker; "Today" and "Unopened" save at once
async function editDate(s, field) {
  const start = s[field] ? String(s[field]).slice(0, 10) : isoDay(new Date()), today = isoDay(new Date()), clear = field === "opened_at" && !!s.opened_at;
  const like = fmtDay(new Date(2026, 11, 31)).replace("2026", L("YYYY")).replace("12", L("MM")).replace("31", L("DD"));
  let val = start;
  const save = async (v) => {
    try { const sp = await api(`api/spools/${s.id}`, { method: "PATCH", body: { [field]: v } }); if (panel?.kind === "spool" && panel.spool.id === s.id) { panel.spool = sp; render(); } toast(L("Saved")); return true; }
    catch (e) { toast(tr(e.message)); return false; }
  };
  const pr = ask(`<div class="datein"><input id="datepick" inputmode="numeric" autocomplete="off" aria-label="${esc(L(field === "opened_at" ? "Opened on" : "Received on"))}" value="${esc(fmtDay(parseDay(start)))}" placeholder="${esc(like)}">
      <button type="button" class="small calbtn" id="calbtn" aria-label="${esc(L("Calendar"))}" title="${esc(L("Calendar"))}">${icon("calendar")}</button>
      <input type="date" id="datenative" tabindex="-1" aria-hidden="true" value="${esc(start)}" max="${today}"></div>
    <div class="dlgquick"><button type="button" class="small" data-dx="0">${L("Today")}</button>${clear ? `<button type="button" class="small" data-dx="1">${L("Unopened")}</button>` : ""}</div>`,
    { block: true, cls: "spedit", title: L(field === "opened_at" ? "Opened on" : "Received on"), ok: L("Save"),
      extra: [{ hidden: true, value: { v: today } }, { hidden: true, value: { v: null } }],
      before: async () => val && val <= today ? save(val) : (toast(inp.value.trim() ? L("Date not recognised, please enter it like this: {0}", like) : L("Please choose a date")), false) });
  const inp = $("#datepick"), nat = $("#datenative");
  inp.oninput = () => { val = parseFmtDay(inp.value); inp.classList.toggle("bad", !!inp.value.trim() && !val); };
  nat.onchange = () => { if (nat.value) { val = nat.value; inp.value = fmtDay(parseDay(nat.value)); inp.classList.remove("bad"); } };
  $("#calbtn").onclick = () => { try { nat.showPicker(); } catch (e) { nat.focus(); nat.click(); } };
  inp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); inp.closest(".dlg").querySelector("[data-dok]").click(); } };
  if (matchMedia("(hover: hover)").matches) inp.select();      // a phone would cover the calendar button with its keyboard
  const v = await pr; if (v && typeof v === "object") await save(v.v);
}

