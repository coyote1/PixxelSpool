// Use up leftovers
// ------------------------------------------------------------ what a nearly empty spool is still enough for (1.4.2)
// Prints from the archive that take one filament of the same material and fit on the rest, those with a star first; below
// them small parts that come with PixxelSpool (static/parts, STL to slice).
const LEFT_MAX = 250;                       // grams: more than that is no leftover
const LEFT_SPARE = [3, 10];                 // grams kept back: weighed, by the AMS (its reading is rough)
// cm³ of each part, printed solid; soft: also for flexible filament
const LEFT_PARTS = [
  { id: "swatch", cm3: 4.92, soft: true, name: "Color swatch", text: "Shows color and coverage, with room for an NFC sticker" },
  { id: "holder16", cm3: 6.77, name: "Swatch holder, thin rod", text: "For the color swatch on the 16 mm rod of IKEA RÄCKA" },
  { id: "holder19", cm3: 7.33, name: "Swatch holder, thick rod", text: "For the color swatch on the 19 mm rod of IKEA RÄCKA" },
  { id: "spoolclip", cm3: 2.01, name: "Spool clip", text: "Goes on the rim of the spool and holds the end of the filament" },
  { id: "cableclip", cm3: 1.62, name: "Cable clip", text: "To stick on, for cables up to 6 mm" },
  { id: "bagclip", cm3: 11.2, name: "Bag clip", text: "Closes bags up to 12 cm wide" },
  { id: "nfctag", cm3: 1.67, soft: true, name: "NFC tag holder", text: "Holds a 25 mm NFC sticker, with an eyelet" }];
const LEFT_DENSITY = { PLA: 1.24, PETG: 1.27, PET: 1.35, PCTG: 1.23, ABS: 1.05, ASA: 1.07, TPU: 1.22, PC: 1.2, PA: 1.15 };
// "PLA Matte" -> PLA, "PA6-CF" -> PA-CF: a print file has the temperatures of its material, so only the same one fits
function leftMat(type) {
  const t = String(type || "").toUpperCase(), m = (t.match(/(?:^|[^A-Z])(SUPPORT|PVA|BVOH|HIPS|TPU|TPE|PETG|PCTG|PET|ABS|ASA|PLA|PAHT|PA(?=[\d\s-]|$)|PPA|PPS|PC)(?![A-Z])/) || [])[1] || "";
  return !m ? "" : (m === "PAHT" ? "PA" : m === "TPE" ? "TPU" : m) + (/[^A-Z](CF|GF)(?![A-Z])/.test(t) ? "-" + t.match(/[^A-Z](CF|GF)(?![A-Z])/)[1] : "");
}
const leftG = (s) => restOf(s).g;
const isLeft = (s) => s.status !== "empty" && !usedUp(s) && s.remain_pct != null && s.remain_pct < 100 && leftG(s) >= 3 && leftG(s) <= LEFT_MAX;
const leftSpools = () => allSpools().filter(isLeft).sort((a, b) => leftG(a) - leftG(b));      // the smallest rest first
let leftYield = {};         // grams by the print files per gram on the spool, per line (what the scale learned)
// what can be printed from it: grams by the print files
const leftHave = (s) => Math.max(0, leftG(s) * (leftYield[s.line] || 1) - LEFT_SPARE[s.weighed ? 0 : 1]);
// per archived file the plate that uses up most of the rest
function leftPrints(s, files = arcData?.files || [], models = (printerData?.printers || []).map((p) => p.model)) {
  const mat = leftMat(s.line), have = leftHave(s), out = [];
  if (!mat || mat === "SUPPORT") return out;
  for (const f of files) {
    if (f.failed && !f.prints && !f.star) continue;                                          // never came out well
    if (models.length && !models.some((m) => qFits(f.model, m))) continue;                    // sliced for a printer that is not here
    const p = (f.plates || []).filter((x) => x.filaments?.length === 1 && leftMat(x.filaments[0].type) === mat && x.filaments[0].grams > 0 && x.filaments[0].grams <= have)
      .sort((a, b) => b.filaments[0].grams - a.filaments[0].grams)[0];
    if (p) out.push({ f, p, g: p.filaments[0].grams });
  }
  return out.sort((a, b) => !!b.f.star - !!a.f.star || b.g - a.g);
}
function leftParts(s) {
  const mat = leftMat(s.line), base = mat.split("-")[0], have = leftHave(s);
  if (!LEFT_DENSITY[base]) return [];                                                         // support material, unknown
  return LEFT_PARTS.filter((x) => base !== "TPU" || x.soft).map((x) => ({ ...x, g: x.cm3 * LEFT_DENSITY[base] })).map((x) => ({ ...x, n: Math.floor(have / x.g) })).filter((x) => x.n > 0);
}
const LEFT_SHOW = 6;
// the card of a part: a tap downloads its file. n: how many the rest is enough for, img: its color
const leftPart = (x, img = "") => `<a class="leftcard" href="static/parts/${x.id}.stl" download="PixxelSpool ${esc(L(x.name))}.stl" title="${esc(L("Download the STL file"))}">
    <span class="leftpic"><img${img} src="static/parts/${x.id}.webp" loading="lazy" alt=""></span>
    <span class="leftinfo"><b>${esc(L(x.name))}</b><span class="sub">${esc(L(x.text))}</span><span class="sub">${esc([L("about {0}", gkg(Math.max(1, Math.round(x.g)))), x.n ? Lp(x.n, "enough for one", "enough for {0}") : ""].filter(Boolean).join(" · "))}</span></span>${icon("download")}</a>`;
const leftAllParts = () => `<div class="leftgrid">${LEFT_PARTS.map((x) => leftPart({ ...x, g: x.cm3 * LEFT_DENSITY.PLA })).join("")}<p class="leftmore">${esc(L("More designs will follow."))}</p></div>`;
// all of them, whatever is left on the spools (from "What's new")
function openParts() {
  const sh = ordSheet(L("Designed by PixxelSpool"), esc(L("STL files to slice in Bambu Studio. They print without supports.")), `<div class="leftbody">${leftAllParts()}</div>`,
    leftSpools().length ? `<button type="button" class="small" data-toleft>${esc(L("Use up leftovers"))}</button>` : "", "leftdlg");
  sh.wrap.onclick = (e) => { const go = e.target.closest("[data-toleft]"); if (go || e.target === sh.wrap || e.target.closest("[data-ox]")) sh.close(null); if (go) openLeft(); };
}
let leftOpen = null;      // its window, true while it is on the way
async function openLeft(id) {
  if (leftOpen === true || leftOpen?.isConnected) return;      // a double click
  leftOpen = true;
  if (!arcData) await loadArchive().catch(() => {});      // then only the parts from PixxelSpool
  try { const y = await api("api/yields"); leftYield = Object.fromEntries((y.on ? y.lines : []).filter((x) => x.factor).map((x) => [x.line, x.factor])); } catch (e) { leftYield = {}; }
  const sh = ordSheet(L("Use up leftovers"), "", `<div class="leftbar" role="radiogroup" aria-label="${esc(L("Spool"))}"></div><div class="leftbody"></div>`, "", "leftdlg"); leftOpen = sh.wrap; sh.then(() => { leftOpen = null; });
  const w = sh.wrap; let cur = id, all = false;
  const draw = () => {
    const list = leftSpools(), s = list.find((x) => x.id === cur) || list[0];
    if (!s) { w.querySelector(".leftbar").innerHTML = ""; w.querySelector(".leftbody").innerHTML = `${jobEmpty("spool", L("No spool with a small rest right now."))}<h4>${L("Designed by PixxelSpool")}</h4><p class="sub">${esc(L("STL files to slice in Bambu Studio. They print without supports."))}</p>${leftAllParts()}`; return; }
    cur = s.id;
    setHtml(w.querySelector(".leftbar"), list.map((x) => `<button type="button" role="radio" aria-checked="${x === s}" class="leftsp${x === s ? " on" : ""}" data-left="${x.id}">${sw(x)}<span><b>${esc(gkg(leftG(x)))}</b><span class="sub">${esc(`${x.line} ${cname(x)}`)}</span></span></button>`).join(""));
    const pr = leftPrints(s), parts = leftParts(s), hex = /^#[0-9a-f]{6}/i.test(s.hex || "") ? s.hex.slice(0, 7) : "";
    const dyed = (from) => hex && /^#[0-9a-f]{6}$/i.test(from || "") ? recolAttr([[1, from, hex]]) : "";
    const place = s.ams_slot ? amsBadge(s) : s.slot_id || "";
    const print = ({ f, p, g }) => `<button type="button" class="leftcard" data-leftprint="${esc(f.sha)}" data-plate="${p.plate}" data-fil="${p.filaments[0].id}">
        <span class="leftpic"><img${dyed(p.filaments[0].color)} src="api/archive/${esc(f.sha)}/thumb?big=1&plate=${p.plate}" loading="lazy" alt=""></span>
        <span class="leftinfo"><b>${f.star ? `<span class="starmini" role="img" aria-label="${esc(L("With a star"))}">${MARK_STAR}</span>` : ""}${esc(fileStem(f.name))}</b><span class="sub">${[(f.plates || []).length > 1 ? L("Plate {0}", p.plate) : "", gkg(g), p.minutes ? fmtMin(p.minutes) : ""].filter(Boolean).map(esc).join(" · ")}</span></span></button>`;
    setHtml(w.querySelector(".leftbody"), `<div class="lefthead"><span>${sw(s)}<b>${esc(`${s.line} ${cname(s)}`)}</b> <span class="sub">${[gkg(leftG(s)), place].filter(Boolean).map(esc).join(" · ")}</span></span>
        ${s.is_refill ? "" : `<button type="button" class="small" data-leftweigh>${L("Weigh")}</button>`}</div>
      ${s.weighed ? "" : `<p class="sub">${esc(amsTag(s) ? L("This is what the AMS says, and it is only a rough value. Weigh the spool before you start a print.") : L("The rest is only estimated. Weigh the spool before you start a print."))}</p>`}
      <h4>${L("From your prints")}</h4>
      ${pr.length ? `<div class="leftgrid">${pr.slice(0, all ? pr.length : LEFT_SHOW).map(print).join("")}</div>${!all && pr.length > LEFT_SHOW ? `<div class="actions"><button type="button" class="small" data-leftall>${esc(L("Show all {0}", pr.length))}</button></div>` : ""}`
        : `<p class="sub">${esc(arcData?.on === false ? L("Keeping print files is off (Options › Print archive).") : L("No print in the archive fits: it has to be a single color, of the same material and small enough."))}</p>`}
      ${parts.length ? `<h4>${L("Designed by PixxelSpool")}</h4><p class="sub">${esc(L("STL files to slice in Bambu Studio. They print without supports."))}</p><div class="leftgrid">${parts.map((x) => leftPart(x, dyed("#A8A8A8"))).join("")}</div>` : ""}`);
    w.querySelectorAll(".leftpic img").forEach((i) => (i.onerror = () => { const b = i.closest(".leftpic"); b.classList.add("none"); b.innerHTML = icon("file"); }));
  };
  draw(); w.querySelector(".leftsp.on")?.scrollIntoView({ block: "nearest", inline: "center" });
  w.onclick = async (e) => {
    if (e.target === w || e.target.closest("[data-ox]")) return sh.close(null);
    const s = leftSpools().find((x) => x.id === cur), b = e.target.closest("[data-left]"), p = e.target.closest("[data-leftprint]");
    if (b) { cur = +b.dataset.left; all = false; draw(); w.querySelector(".leftsp.on")?.focus({ preventScroll: true }); }
    else if (e.target.closest("[data-leftall]")) { all = true; draw(); }
    else if (e.target.closest("[data-leftweigh]")) return orSay(api(`api/spools/${s.id}`).then((x) => spoolAction(x, "weigh")).then(refresh).then(() => { if (w.isConnected) draw(); }));
    // the spool is chosen there when it is loaded; else the window says where it lies
    else if (p) printAgain(p.dataset.leftprint, { plate: +p.dataset.plate, prefer: { [p.dataset.fil]: s.product_id } });
  };
}
