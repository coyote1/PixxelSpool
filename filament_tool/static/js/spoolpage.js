// The page of one spool on the phone: opened by its NFC sticker or its label. The spool large, a few big buttons, and
// "Assign to the AMS" with every AMS drawn as it looks (AMS, AMS 2 Pro, AMS lite, AMS HT, the holder at the back or on top).
let spoolPage = null;      // { id, s, el, step: "spool" | "ams" | "wait" | "in", data, slot, t }
const PAGE_KIND = { ams: "AMS", pro: "AMS 2 Pro", lite: "AMS lite", ht: "AMS HT" };
let pageGrad = 0;
const PAGE_AMS = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13V9a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v4"/><rect x="2.5" y="13" width="19" height="7" rx="2"/><path d="M7 13V8.5M10.3 13V8.5M13.7 13V8.5M17 13V8.5"/></svg>';
// what Bambu Lab ships on its dark spool, which stands up to 90 °C; the light grey one is made for 70 °C
const pageHeat = (o) => /\b(ABS|ASA|PA\d*|PAHT|PC|PET-CF|PPA|PPS|PVA|TPU)\b/i.test(o?.line || o?.type || "");
const PAGE_GREY = [["#eceae5", "#cfcdc7", "#b4b2ac", "#9d9b95"], ["#5b5c5a", "#434442", "#333433", "#262726"]];      // of a spool: light, face, shade, holes
const pageStops = (list) => list.map(([at, c, o]) => `<stop offset="${at}" stop-color="${c}"${o == null ? "" : ` stop-opacity="${o}"`}/>`).join("");
// the paint of a spool in a drawing, from x0 to x1: one color, or a gradient with an id of its own
function pagePaint(o, x0, x1) {
  const cs = colsOf(o), one = cssCol(o?.hex || String(o?.color || "").slice(0, 7));
  if (!cs.length) return { defs: "", fill: one === "transparent" ? "#c9c9c4" : one };
  const id = `spg${++pageGrad}`;
  return { defs: `<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${x0}" y1="0" x2="${x1}" y2="0">${pageStops(cs.map((c, i) => [i / (cs.length - 1), cssCol(c)]))}</linearGradient>`, fill: `url(#${id})` };
}
const pageWound = (pct) => Math.sqrt(Math.max(.03, Math.min(1, (pct ?? 100) / 100)));
// the round holes in the flange of a Bambu Lab spool: a square grid, large in the middle of the flange and tiny at its edges.
// Drawn as dots, one path per size: [size, those with filament behind, those without]
const pageHoles = {};
function pageDots(R, pitch, f, label) {
  return pageHoles[[R, pitch, f.toFixed(1), label]] ||= (() => {
    const step = (a, b, v) => { const k = Math.max(0, Math.min(1, (v - a) / (b - a))); return k * k * (3 - 2 * k); }, by = {}, n = Math.ceil(1 / pitch);
    for (let i = -n; i < n; i++) for (let j = -n; j < n; j++) {
      const x = (i + .5) * pitch, y = (j + .5) * pitch, r = Math.hypot(x, y); if (r < .47 || r > .89) continue;
      if (label && Math.abs(y) < .12 && x < -.44 && x > -.9) continue;
      const s = Math.ceil(step(.40, .60, r) * step(.95, .74, r) * 5); if (!s) continue;
      (by[s] ||= ["", ""])[r * R < f - 1 ? 0 : 1] += `M${(x * R).toFixed(1)} ${(y * R).toFixed(1)}h0`;
    }
    return Object.entries(by).map(([s, d]) => [(pitch * R * .74 * (.24 + .7 * s / 5)).toFixed(2), ...d]);
  })();
}
// a spool turned a little to the side: the filament between two flanges, as thick as what is left.
// turn: [how wide the flange is seen, how deep the spool, both for a radius of 1]; a negative width shows the flange on the left
function pageDisc(o, pct, x, y, R, fine, turn = [.93, .36], cls = "") {
  const g = PAGE_GREY[+pageHeat(o)], d = R * turn[1], e = turn[1] > .5 ? .055 : .03, f = R * (.42 + .47 * pageWound(pct)), p = pagePaint(o, -R - d, R), id = `spd${++pageGrad}`, C = (cx, r, more) => `<circle cx="${cx.toFixed(1)}" r="${r.toFixed(1)}" ${more}/>`, n = fine ? 13 : 6;
  const dots = pageDots(R, fine ? .0525 : .115, f, fine), at = (k, paint) => dots.map((q) => q[k] ? `<path d="${q[k]}" stroke="${paint}" stroke-width="${q[0]}"/>` : "").join(""), name = o?.line || "", cut = name.length > 11 ? name.lastIndexOf(" ") : 0, lines = cut > 0 ? [name.slice(0, cut), name.slice(cut + 1)] : [name];      // the label: two lines for a long name
  return `<g class="sprol ${cls}"><defs>${p.defs}<linearGradient id="${id}f" x1=".15" y1="0" x2=".8" y2="1">${pageStops([[0, g[0]], [1, g[1]]])}</linearGradient><linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[1]], [1, g[2]]])}</linearGradient>
      <linearGradient id="${id}s" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, "#fff", .1], [.22, "#fff", .26], [.5, "#fff", 0], [1, "#000", .3]])}</linearGradient><linearGradient id="${id}h" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[3]], [1, g[0]]])}</linearGradient><linearGradient id="${id}d" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, g[2], .8], [1, "#fff", pageHeat(o) ? .12 : .55]])}</linearGradient>
      <clipPath id="${id}c"><circle r="${(R * .262).toFixed(1)}"/></clipPath><mask id="${id}m" maskUnits="userSpaceOnUse" x="${-3 * R}" y="${-1.2 * R}" width="${4.4 * R}" height="${2.4 * R}"><rect x="${-3 * R}" y="${-1.2 * R}" width="${4.4 * R}" height="${2.4 * R}" fill="#fff"/><g clip-path="url(#${id}c)">${C(-d, R * .262, 'fill="#000"')}</g></mask></defs>
    <g transform="translate(${x} ${y}) scale(${turn[0]} 1)"><g mask="url(#${id}m)">
      ${C(-d - R * e, R, `fill="${g[2]}"`)}${C(-d, R, `fill="url(#${id}b)"`)}
      <path d="M${-d} ${-f}H0V${f}H${-d}A${f} ${f} 0 0 1 ${-d} ${-f}z" fill="${p.fill}"/>${[...Array(n)].map((_, i) => `<path d="M${(-d + d * (i + .5) / n).toFixed(1)} ${(-f).toFixed(1)}a${f.toFixed(1)} ${f.toFixed(1)} 0 0 0 0 ${(2 * f).toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".1" stroke-width="${(R * .012).toFixed(2)}"/>`).join("")}
      <path d="M${-d} ${-f}H0V${f}H${-d}A${f} ${f} 0 0 1 ${-d} ${-f}z" fill="url(#${id}s)"/>${C(-R * .07, R, 'fill="#000" fill-opacity=".13"')}
      ${C(-R * e, R, `fill="${g[2]}"`)}${C(0, R, `fill="url(#${id}f)"`)}${C(0, R - .6, `fill="none" stroke="#fff" stroke-opacity="${pageHeat(o) ? .18 : .45}" stroke-width="1.2"`)}
      <g class="spface" fill="none" stroke-linecap="round">${at(2, g[3])}${at(1, g[3])}<g transform="translate(0 ${(R * .0075).toFixed(2)})">${at(1, p.fill)}</g>
        ${fine ? `${[[.155, .93], [-.155, .93], [.155, -.93], [-.155, -.93], [.93, .155], [.93, -.155], [-.93, .155], [-.93, -.155]].map(([a, b]) => `<path d="M${a * R} ${b * R}h0" stroke="${g[3]}" stroke-width="${R * .036}"/>`).join("")}
        <g stroke="none" class="spprint"><rect x="${-R * .875}" y="${-R * .1}" width="${R * .43}" height="${R * .2}" rx="${R * .1}" fill="${g[0]}" stroke="${g[2]}" stroke-width=".6"/>${lines.map((q, i) => `<text x="${-R * .66}" y="${(R * (lines.length > 1 ? -.01 + i * .062 : .026)).toFixed(1)}" font-size="${(R * Math.min(lines.length > 1 ? .058 : .078, .58 / q.length)).toFixed(2)}" text-anchor="middle" fill="${pageHeat(o) ? "#eee" : "#222"}">${esc(q)}</text>`).join("")}</g>` : ""}</g>
      ${C(0, R * .42, `fill="url(#${id}d)"`)}${C(0, R * .33, `fill="url(#${id}f)"`)}${C(0, R * .262, `fill="url(#${id}h)"`)}</g></g></g>`;
}
// a spool standing on its edge, seen from the front: two thin flanges with the filament between them
function pageRoll(o, pct, x, y, h, w = 54, cls = "") {
  const g = PAGE_GREY[+pageHeat(o)], p = pagePaint(o, x - w / 2, x + w / 2), id = `spr${++pageGrad}`, t = 4.5, f = h * (.42 + .47 * pageWound(pct)), l = x - w / 2, core = h * .42;
  const edge = (a) => `<rect x="${a}" y="${y - h / 2}" width="${t}" height="${h}" rx="${t / 2}" fill="url(#${id}f)"/>`;
  return `<g class="sprol ${cls}"><defs>${p.defs}<linearGradient id="${id}f" x1="0" x2="1" y1="0" y2="0">${pageStops([[0, g[1]], [.4, g[0]], [1, g[2]]])}</linearGradient><linearGradient id="${id}s" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, "#000", .22], [.16, "#fff", .06], [.32, "#fff", .3], [.52, "#fff", 0], [1, "#000", .38]])}</linearGradient></defs>
    <rect x="${l + 2}" y="${y - core / 2}" width="${w - 4}" height="${core}" fill="${g[1]}"/>
    <rect x="${l + 3}" y="${(y - f / 2).toFixed(1)}" width="${w - 6}" height="${f.toFixed(1)}" rx="1.5" fill="${p.fill}"/>${[...Array(11)].map((_, i) => `<path d="M${(l + 4 + (w - 8) * (i + .5) / 11).toFixed(1)} ${(y - f / 2 + 1).toFixed(1)}v${(f - 2).toFixed(1)}" stroke="#000" stroke-opacity=".08"/>`).join("")}
    <rect x="${l + 3}" y="${(y - f / 2).toFixed(1)}" width="${w - 6}" height="${f.toFixed(1)}" rx="1.5" fill="url(#${id}s)"/>${edge(l)}${edge(l + w - t)}</g>`;
}
const pageNo = (t) => (String(t.name).match(/Slot (\d)$/) || [])[1] || "";
const pageMine = (t) => t.spool?.id === spoolPage?.id;
// what a slot shows: the spool of this page where it is or is about to go, else what lies there
const pageHere = (t) => { const c = spoolPage; return !!c.slot && c.slot.entity === t.entity && c.slot.printer === t.printer; };
const pageWaits = (t) => spoolPage.step === "wait" && pageHere(t);
const pageRollOf = (t) => pageMine(t) || pageWaits(t) ? spoolPage.s : isEmptyTray(t) ? null : t.spool || t;
const pagePct = (t, o) => o === t ? 85 : restOf(o).pct ?? 100;
// what can be tapped over a drawing. hit: the area, mark: where the check mark or the warning goes, plus, num and mat (centers) for an empty slot, its number and material
function pageSlot(t, i, { hit: [x, y, w, h, r = 14], mark, plus, num, mat, off }) {
  const mine = pageMine(t), wait = pageWaits(t), o = pageRollOf(t), at = (p) => `translate(${p[0]} ${p[1]})`, bad = !mine && (t.against || []).some((e) => e.level === "no");
  const what = mine ? L("this spool") : !o || wait ? L("free") : t.spool ? `${t.spool.line} ${cname(t.spool)}` : t.type || L("unknown");
  return `<g class="spslot${mine ? " mine" : ""}${wait ? " wait" : ""}${off ? " plain" : ""}" role="button" tabindex="0" data-pageslot="${esc(t.entity)}" data-printer="${esc(t.printer)}" aria-label="${esc(`${traySlot(t.name, t.printer)}: ${what}`)}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" class="sphit"/>
    ${!o ? `<g class="spplus" transform="${at(plus)}"><circle r="15"/><path d="M-6 0h12M0-6v12"/></g>` : ""}${num ? `<text x="${num[0]}" y="${num[1]}" class="spnumt${off ? " off" : ""}">${esc(pageNo(t) || String(i + 1))}</text>` : ""}
    ${mat && o ? `<text x="${mat[0]}" y="${mat[1]}" class="spmat${off ? " off" : ""}">${esc(String((o === t ? t.type : o.material || o.line) || "?").slice(0, 9))}</text>` : ""}
    ${mine ? `<g transform="${at(mark)}"><circle r="10" class="spok"/><path d="M-4.5 .2l3 3.2 6-6.4" class="spokt"/></g>` : bad ? `<g transform="${at(mark)}"><path d="M0-10 10 8H-10z" class="spbad"/><path d="M0-4v6M0 5v.6" class="spbadt"/></g>` : ""}</g>`;
}
// a closed AMS from the front: the spools stand in the box, a clear lid over them. X: the middle of each slot
function pageBox(ts, W, X, pro) {
  const id = `spb${++pageGrad}`, one = X.length < 2, c = pro ? ["#3a3b3f", "#1d1e20", "#dcdde0", "#b3b4b9"] : ["#5a5c61", "#3a3c40", "#77797f", "#5a5c61"], R = W - 8, wait = ts.some(pageWaits);
  const lid = `M14 118V46Q14 14 46 14H${W - 46}Q${W - 14} 14 ${W - 14} 46V118z`;
  return `<svg viewBox="0 0 ${W} 214" class="${one ? "spone" : "spams"}${wait ? " open" : ""}"><defs><linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, c[0]], [1, c[1]]])}</linearGradient><linearGradient id="${id}r" x1="0" y1="0" x2="0" y2="1">${pageStops([[0, c[2]], [1, c[3]]])}</linearGradient>
      <linearGradient id="${id}g" x1="0" y1="0" x2=".35" y2="1">${pageStops([[0, "#fff", .5], [.45, "#fff", .1], [1, "#fff", .04]])}</linearGradient></defs>
    <ellipse cx="${W / 2}" cy="203" rx="${W / 2 - 14}" ry="6" class="spshade"/><path d="${lid}" class="splid"/>
    ${X.map((x) => `<rect x="${x - 32}" y="36" width="64" height="100" rx="10" class="spwell"/>`).join("")}
    ${ts.map((t, i) => { const o = pageRollOf(t); return o ? pageRoll(o, pagePct(t, o), X[i], 98, 134, 56, pageWaits(t) ? "drops" : "") : ""; }).join("")}
    <path d="${lid}" fill="url(#${id}g)" class="spglass"/><path d="M26 92V52Q26 26 52 26H78" class="spshine"/>
    <rect x="8" y="122" width="${R - 8}" height="80" rx="16" fill="url(#${id}b)"/><path d="M6 126a8 8 0 0 1 8-8H${W - 14}a8 8 0 0 1 8 8v1a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3z" fill="url(#${id}r)"/>
    ${ts.map((t, i) => pageSlot(t, i, { hit: one ? [4, 6, W - 8, 200, 20] : [X[i] - 37, 24, 74, 176], mark: [X[i] + 25, 36], plus: [X[i], 84], num: one ? null : [X[i], 160], mat: [X[i], one ? 171 : 182] })).join("")}</svg>`;
}
const PAGE_ART = {
  ams: (ts) => pageBox(ts, 340, [54, 131.3, 208.7, 286]),
  pro: (ts) => pageBox(ts, 340, [54, 131.3, 208.7, 286], true),
  ht: (ts) => pageBox(ts, 118, [59], true),
  // the open stand as in Bambu Lab's pictures, seen from the side: two spools at each end of a light beam, 2 and 3 low in front, 1 and 4 high behind, the feeders over them, a dark foot
  lite(ts) {
    const id = `spl${++pageGrad}`, P = [[92, 82], [152, 180], [222, 175], [162, 77]], T = [-.55, 1.12], E = [[136, 82, 92], [196, 176, 150], [204, 172, 262], [140, 80, 196]];      // E: the arm of an empty slot, it points outwards
    const feed = (x, y) => `<rect x="${x - 14}" y="${y - 21}" width="28" height="42" rx="7" fill="url(#${id}d)"/><ellipse cx="${x}" cy="${y - 17}" rx="13" ry="5" fill="#85878d"/><rect x="${x + 8}" y="${y - 2}" width="15" height="24" rx="5" fill="#5b5d62"/><circle cx="${x + 15.5}" cy="${y + 5}" r="4.6" fill="#f2a93b"/>`;
    const roll = (i) => { const t = ts[i], [x, y] = P[i], o = t && pageRollOf(t); return o ? pageDisc(o, pagePct(t, o), x, y, 52, false, T, pageWaits(t) ? "drops" : "") : `<path d="M${E[i][0]} ${E[i][1]}H${E[i][2]}" stroke="url(#${id}p)" stroke-width="25" stroke-linecap="round"/><ellipse cx="${E[i][2]}" cy="${E[i][1]}" rx="9" ry="12.5" fill="#6d6f75"/>`; };
    return `<svg viewBox="0 0 340 262" class="spams"><defs><linearGradient id="${id}c" gradientUnits="userSpaceOnUse" x1="140" y1="150" x2="196" y2="112">${pageStops([[0, "#c3c4c8"], [.45, "#f5f5f6"], [1, "#d4d5d8"]])}</linearGradient><linearGradient id="${id}d" x1="0" x2="1" y1="0" y2="0">${pageStops([[0, "#3f4145"], [.4, "#6b6d73"], [1, "#404246"]])}</linearGradient><linearGradient id="${id}f" x1="0" x2="1" y1="0" y2="1">${pageStops([[0, "#696b70"], [1, "#3b3d41"]])}</linearGradient><linearGradient id="${id}p" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="60" y2="200">${pageStops([[0, "#eeeeef"], [1, "#c6c7ca"]])}</linearGradient></defs>
      <ellipse cx="190" cy="250" rx="112" ry="6" class="spshade"/>
      <path d="M150 112L172 108 196 226 284 236Q290 238 288 246H262L176 240 160 250H116Q108 249 111 242z" fill="url(#${id}f)" stroke="#3b3d41" stroke-width="2" stroke-linejoin="round"/>
      ${roll(3)}${roll(2)}<path d="M138 82L198 172" stroke="url(#${id}c)" stroke-width="37" stroke-linecap="round"/>${feed(214, 104)}${roll(0)}${roll(1)}${feed(160, 110)}
      ${ts.slice(0, 4).map((t, i) => pageSlot(t, i, { hit: [[2, 22, 150, 100], [66, 122, 140, 118], [206, 122, 132, 118], [152, 18, 156, 104]][i], mark: [[66, 42], [126, 140], [276, 134], [213, 38]][i], plus: [E[i][2] + (i < 2 ? -8 : 8), E[i][1]], num: [[30, 78], [92, 190], [313, 172], [250, 62]][i], mat: [[30, 97], [92, 209], [313, 191], [250, 81]][i], off: true })).join("")}</svg>`;
  },
  // the holder of a single spool. At the back of the housing: a dark arm at its edge, the tube goes up to the inlet
  ext(ts) {
    const id = `spe${++pageGrad}`;
    return pageHolder(ts[0], `<defs><linearGradient id="${id}w" x1="0" x2="1" y1="0" y2="0">${pageStops([[0, "#5a5c61", 0], [.45, "#515358", 1], [1, "#36383c", 1]])}</linearGradient></defs><path d="M0 12H36a12 12 0 0 1 12 12V200H0z" fill="url(#${id}w)"/><rect x="28" y="30" width="16" height="9" rx="4.5" fill="#f2a93b"/><rect x="28" y="46" width="16" height="9" rx="4.5" fill="#f2a93b"/>
      <path d="M40 34.5C74 38 66 78 57 112" class="sptube"/><path d="M34 122H56L68 134H76" fill="none" stroke="#26272a" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><path d="M42 114H58" stroke="#3a3c40" stroke-width="7" stroke-linecap="round"/>`, "#26272a", "#4a4c51");
  },
  // on an A1: a light arm on top of the frame
  top(ts) {
    const id = `spt${++pageGrad}`;
    return pageHolder(ts[0], `<defs><linearGradient id="${id}a" x1="0" x2="0" y1="0" y2="1">${pageStops([[0, "#f1f1f2"], [1, "#bfc0c4"]])}</linearGradient></defs><rect x="6" y="182" width="106" height="15" rx="4" fill="url(#${id}a)"/><rect x="6" y="182" width="12" height="15" rx="4" fill="#55575c"/><rect x="100" y="182" width="12" height="15" rx="4" fill="#55575c"/>
      <path d="M36 184L44 134H76" fill="none" stroke="#cfd0d3" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/><rect x="26" y="174" width="24" height="12" rx="4" fill="#dcdde0"/>`, "#cfd0d3", "#8d8f95");
  },
};
// back: what is behind the spool; the end of the arm sticks out of it
function pageHolder(t, back, arm, end) {
  const o = pageRollOf(t);
  return `<svg viewBox="0 0 118 214" class="spone"><ellipse cx="66" cy="203" rx="46" ry="4" class="spshade"/>${back}${o ? pageDisc(o, pagePct(t, o), 78, 134, 47, false, [.55, 1.12]) : ""}
    <path d="M${o ? 80 : 74} 134H98" stroke="${arm}" stroke-width="${o ? 11 : 12}" stroke-linecap="round"/><ellipse cx="101" cy="134" rx="4" ry="6.5" fill="${end}"/>${pageSlot(t, 0, { hit: [2, 6, 114, 202, 20], mark: [100, 86], plus: [82, 104] })}</svg>`;
}
const pageArt = (kind, ts) => PAGE_ART[kind](ts.slice(0, 4));
const pageBig = (s, pct) => `<svg viewBox="0 0 220 220" aria-hidden="true">${pageDisc(s, pct, 126, 108, 96, true)}</svg>`;
const pageStill = () => calmOn() || SYS_CALM.matches;
// every printer with its units, the narrow ones beside each other
function pageUnits(trays, heads = true) {
  const ps = [...new Set(trays.map((t) => t.printer))];
  return ps.map((pid) => {
    const mine = trays.filter((t) => t.printer === pid), units = [...new Set(mine.map((t) => isExt(t) ? t.name : unitOf(t)))];
    // the AMS first, the external holders last
    const card = (u) => {
      const ts = mine.filter((t) => (isExt(t) ? t.name : unitOf(t)) === u), kind = isExt(ts[0]) ? (ts[0].kind === "top" ? "top" : "ext") : PAGE_ART[ts[0].kind] ? ts[0].kind : "ams", one = kind === "ht" || kind === "ext" || kind === "top";
      const name = isExt(ts[0]) ? traySlot(u, pid) : tr(u), type = PAGE_KIND[kind];
      return `<div class="spunit${one ? " one" : ""}"><div class="spunith"><b>${esc(name)}</b>${type && !u.startsWith(type) ? `<span class="sub">${esc(type)}</span>` : ""}</div>${pageArt(kind, ts)}</div>`;
    };
    const order = [...units.filter((u) => u.startsWith("AMS ") && !u.startsWith("AMS HT")), ...units.filter((u) => u.startsWith("AMS HT")), ...units.filter((u) => !u.startsWith("AMS "))];
    return `<section class="spprn">${heads && ps.length > 1 ? `<h3>${esc(mine[0].printer_name || "")}</h3>` : ""}<div class="spunits${order.filter((u) => !/^AMS \d/.test(u)).length % 3 ? "" : " three"}">${order.map(card).join("")}</div></section>`;
  }).join("");
}
const pageTrays = () => (spoolPage?.data?.trays || []).filter(extShown);
const pageWhere = (s) => s.ams_slot ? amsWhere(s) : s.slot_id || "–";
function drawSpoolPage() {
  const c = spoolPage; if (!c) return;
  const s = c.s, r = restOf(s), empty = s.status === "empty", gone = usedUp(s), body = c.el.querySelector(".spbody"), top = body.scrollTop;
  c.el.style.setProperty("--spcol", cssCol(s.hex || colsOf(s)[0] || "#888"));
  c.el.querySelector("[data-pageback]").hidden = c.step === "spool";
  const big = (act, ico, text, cls = "") => `<button type="button" class="${cls}" data-pageact="${act}">${icon(ico)}<span>${esc(text)}</span></button>`;
  const small = `<div class="spsmall">${sw(s, "lg")}<div><b>${esc(cname(s))}</b><span class="sub">${esc(s.line)}</span></div></div>`;
  if (c.step === "spool") {
    const anyAms = (overview?.ams || []).some(extShown), acts = [];
    if (s.status === "in_use" || empty) acts.push(big("return", "shelf", empty ? T("restore") : T("ret")));
    if (!empty && !s.is_refill) acts.push(big("weigh", "scale", L("Weigh")));
    if (!empty && s.opened_at && SET().dry_on !== false) acts.push(big(s.dryer_until ? "dryerstop" : "dryer", "heat", L(s.dryer_until ? "Take out now" : "Dry now")));
    if (!empty && !(s.is_refill && !s.ams_slot && !s.opened_at)) acts.push(big("empty", "trash", T("markEmpty")));
    const rest = empty || s.ran_out ? fmtW(0) : r.g != null ? gkg(r.g) : L("unknown");
    body.innerHTML = `<div class="sphero${c.turned || pageStill() ? "" : " turns"}">${pageBig(s, empty || gone ? 0 : r.pct)}</div>
      <h2>${esc(cname(s))}</h2><p class="sub spline">${esc([s.brand, s.line].filter(Boolean).join(" · "))} · #${s.id}</p>
      <div class="spfacts"><div><span class="sub">${L("Remaining")}</span><b>${rest}</b>${r.pct != null && !empty ? `<span class="dbar"><i class="${remainCls(r.pct)}" style="width:${r.pct}%"></i></span>` : ""}</div>
        <div><span class="sub">${L(s.ams_slot ? "Is in" : "Place")}</span><b>${esc(empty ? T("empty") : pageWhere(s))}</b></div></div>
      ${s.dryer_until ? `<div class="msg">${esc(L("In the dryer until {0}.", dateTimeShort(s.dryer_until)))}</div>` : ""}
      ${!empty && anyAms ? `<button type="button" class="primary spmain" data-pageact="ams">${PAGE_AMS}<span>${L(s.ams_slot ? "Another AMS slot" : "Assign to the AMS")}</span></button>` : ""}
      <div class="spacts">${acts.join("")}</div>
      <button type="button" class="plain spall" data-pageact="all">${L("All details")}</button>`;
  } else {
    const chip = c.data?.chip, where = c.slot ? traySlot(c.slot.name, c.slot.printer) : "", ht = c.slot?.kind === "ht";
    const full = c.step === "wait" && c.slot && !isEmptyTray(c.slot);
    body.innerHTML = c.step === "in" ? `<div class="spdone">${pageUnits(pageTrays().filter((t) => { const m = pageTrays().find(pageMine); return m && t.printer === m.printer && (isExt(m) ? t.name === m.name : unitOf(t) === unitOf(m)); }), false) || `<div class="sphero">${pageBig(s, r.pct)}</div>`}</div>
        <h2>${esc(amsWhere(s))}</h2><p class="spline">${esc(L("{0} is assigned.", `${s.line} ${cname(s)}`))}</p>
        <button type="button" class="primary spmain" data-pageact="done"><span>${L("Done")}</span></button>
        ${s.ams_bound ? `<button type="button" class="plain spall" data-pageact="undo">${L("Undo")}</button>` : ""}`
      : `${small}<h2 class="spq">${L("Which slot?")}</h2>${chip && c.step === "ams" ? `<p class="sub spline">${esc(L("This spool has a Bambu tag. Just put it into the AMS: it recognizes the slot by itself."))}</p>` : ""}
        ${pageUnits(pageTrays())}
        ${c.step === "wait" ? `<div class="spwait" role="status"><b>${esc(L("Now put the spool into {0}.", where))}</b><span class="sub">${esc(full ? L("Take out the spool that is in there first.") : ht && !chip ? L("The AMS HT reports a spool without a Bambu tag once its material is set on the printer.") : L("PixxelSpool notices when it is in, in another slot too."))}</span>
          <button type="button" data-pageact="stop">${L("Cancel")}</button></div>` : ""}`;
  }
  c.turned = true; body.scrollTop = top;
}
async function openSpoolPage(id) {
  const me = spoolPage && spoolPage.id === id ? spoolPage : null;
  if (me) return pageLoad();
  closeSpoolPage();
  const el = document.createElement("div"); el.className = "spage"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", L("Spool")); el.tabIndex = -1;
  el.innerHTML = `<div class="sptop"><button type="button" class="spback" data-pageback hidden aria-label="${esc(L("Back"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg></button><button type="button" class="sheetx" data-pagex aria-label="${esc(L("Close"))}">×</button></div><div class="spbody"></div>`;
  const c = spoolPage = { id, s: null, el, step: "spool", data: null, slot: null };
  try { c.s = await api(`api/spools/${id}`); } catch (e) { if (spoolPage === c) spoolPage = null; return toast(L("This spool doesn't exist any more.")); }
  if (spoolPage !== c) return;
  document.body.append(el); document.body.classList.add("spopen"); drawSpoolPage(); requestAnimationFrame(() => el.classList.add("in")); el.focus({ preventScroll: true });
  el.addEventListener("click", pageClick);
  el.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); c.step === "spool" ? closeSpoolPage() : pageStep("spool"); }
    const g = (e.key === "Enter" || e.key === " ") && e.target.closest("[data-pageslot]"); if (g) { e.preventDefault(); pagePick(g); }
  });
}
function closeSpoolPage() {
  const c = spoolPage; if (!c) return;
  pageStop(); spoolPage = null; document.body.classList.remove("spopen"); c.el.classList.remove("in"); setTimeout(() => c.el.remove(), 220);
}
function pageStop() {
  const c = spoolPage; if (!c || c.step !== "wait") return;
  clearTimeout(c.t); c.slot = null; api(`api/spools/${c.id}/ams`, { method: "DELETE" }).catch(() => {});
}
function pageStep(step) { pageStop(); spoolPage.step = step; drawSpoolPage(); spoolPage.el.querySelector(".spbody").scrollTop = 0; }
// what the server knows now; a spool that came into the AMS meanwhile: done
async function pageLoad() {
  const c = spoolPage; if (!c?.s) return;
  const was = c.s.ams_slot;
  try {
    if (c.step === "ams" || c.step === "wait") { c.data = await api(`api/spools/${c.id}/ams`); c.s = c.data.spool; } else c.s = await api(`api/spools/${c.id}`);
  } catch (e) { return; }
  if (spoolPage !== c) return;
  if (c.step === "wait" && c.s.ams_slot && (c.s.ams_slot !== was || c.s.ams_slot === c.slot?.name)) return pageIn();
  if (c.slot) c.slot = c.data?.trays.find((t) => t.entity === c.slot.entity && t.printer === c.slot.printer) || c.slot;
  drawSpoolPage();
}
async function pageIn() {
  const c = spoolPage; clearTimeout(c.t); c.step = "in"; c.slot = null; beep(true);
  try { c.data = await api(`api/spools/${c.id}/ams`); c.s = c.data.spool; } catch (e) { /* it is in, the picture stays the spool */ }
  if (spoolPage === c) { drawSpoolPage(); c.el.querySelector(".spbody").scrollTop = 0; }
}
async function pagePick(g) {
  const c = spoolPage, t = c.data?.trays.find((x) => x.entity === g.dataset.pageslot && x.printer === g.dataset.printer); if (!t || c.busy || pageMine(t)) return;
  c.busy = true;
  try {
    const no = (t.against || []).map((i) => L(FIT_TEXT[i.code]?.[i.level] || i.code));
    if (no.length && !await askConfirm(`${no.join(". ")}.`, { title: traySlot(t.name, t.printer), ok: L("Assign anyway") })) return;
    if (isExt(t) && t.spool && !await askConfirm(L("{0} still counts as there. Put it back and assign this one?", `${t.spool.line} ${cname(t.spool)}`), { title: traySlot(t.name, t.printer), ok: L("Assign") })) return;
    if (spoolPage !== c) return;
    const r = await api(`api/spools/${c.id}/ams`, { method: "POST", body: { entity: t.entity, printer: t.printer } });
    if (spoolPage !== c) return;
    if (r.spool) { c.s = r.spool; pageIn(); refresh(); return; }
    clearTimeout(c.t); c.step = "wait"; c.slot = t;
    c.t = setTimeout(() => { if (spoolPage === c && c.step === "wait") { pageStep("ams"); toast(L("No spool noticed in the AMS.")); } }, r.seconds * 1000);
    drawSpoolPage(); c.el.querySelector(".spslot.wait")?.closest(".spunit").scrollIntoView({ block: "center", behavior: pageStill() ? "auto" : "smooth" });
  } catch (e) { toast(tr(e.message)); } finally { c.busy = false; }
}
async function pageClick(e) {
  const c = spoolPage; if (!c) return;
  if (e.target.closest("[data-pagex]")) return closeSpoolPage();
  if (e.target.closest("[data-pageback]")) return pageStep("spool");
  const g = e.target.closest("[data-pageslot]"); if (g) return pagePick(g);
  const b = e.target.closest("[data-pageact]"), a = b?.dataset.pageact; if (!a) return;
  if (a === "all") { const s = c.s; closeSpoolPage(); return showSpool(s); }
  if (a === "ams") { b.disabled = true; try { c.data = await api(`api/spools/${c.id}/ams`); if (spoolPage === c) pageStep("ams"); } catch (err) { b.disabled = false; toast(tr(err.message)); } return; }
  if (a === "stop") return pageStep("ams");
  if (a === "done") return pageStep("spool");
  if (a === "undo") { try { await api(`api/spools/${c.id}/unassign`, { method: "POST" }); toast(L("Undone")); } catch (err) { toast(tr(err.message)); } await pageLoad(); return pageStep("spool"); }
  await spoolAction(c.s, a); if (spoolPage === c) pageLoad();
}
