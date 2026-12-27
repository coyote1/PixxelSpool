// The moving picture of "A new design" (news.js): PixxelSpool itself, small. On the computer the strip unfolds into the column of
// the printers and the shelf makes room, on the phone the card of a printer grows out of the bar, then a spool is weighed.
// Both pages are written at their real size (1120 and 390 px wide) with invented prints and scaled down as a whole, so their
// letters stay sharp; only transform and opacity move, all on one clock. newsLayout(box) shows it and gives { fit(), dispose() };
// in calm mode it stands still where there is most to see. The look is that of the page in css/newslayout.css.
// The shelf: article number, line, name, name in German, colors
const NL_SHELF = `16200|PLA Lite|Red|Rot|C6001A
13801|PLA Wood|Clay Brown|Lehmbraun|995F11
10902|PLA Basic Gradient|Ocean to Meadow|Meer und Wiese|307FE2,54FF9B
13501|PLA Sparkle|Alpine Green Sparkle|Glitzerndes Alpengrün|3F5443
18400|PLA Palette|Yellow|Gelb|FCE300
10101|PLA Basic|Black|Schwarz|000000
13405|PLA Silk+|Gold|Gold|F4A925
13904|PLA Silk Multi-Color|Blue Hawaii|Hawaii-Blau|418FDE,70C884
10202|PLA Basic|Magenta|Magenta|EC008C
11601|PLA Matte|Ice Blue|Eisblau|A3D8E1
10503|PLA Basic|Bright Green|Hellgrün|BECF00
11802|PLA Matte|Dark Chocolate|Dunkle Schokolade|4D3324
13104|PLA Silk|Silver|Silber|EAECEB
13909|PLA Silk Multi-Color|Aurora Purple|Aurora-Lila|7F3696,006EC9
13207|PLA Silk+|Pink|Pink|F7ADA6
10601|PLA Basic|Blue|Blau|0A2989
16401|PLA Lite|Sunflower Yellow|Sonnenblumen-Gelb|FFB549
13500|PLA Metal|Oxide Green Metallic|Metallisches Oxidgrün|1D7C6A
10906|PLA Basic Gradient|Dusk Glare|Leuchtende Abenddämmerung|CE4406,ED9558
11700|PLA Matte|Lilac Purple|Fliederlila|AE96D4
17100|PLA Pure|Pure White|Reinweiß|FFFFFF
16600|PLA Lite|Cyan|Cyan|4DAFDA
11203|PLA Matte|Terracotta|Terrakotta|B15533
10701|PLA Basic|Indigo Purple|Indigo-Violett|482960
13507|PLA Silk+|Mint|Minze|96DCB9
10104|PLA Basic|Light Gray|Hellgrau|D1D3D5
13205|PLA Silk+|Candy Red|Candy-Rot|D02727
13106|PLA Wood|White Oak|Weiße Eiche|D6CCA3
14601|PLA-CF|Royal Blue|Königsblau|2842AD
10400|PLA Basic|Yellow|Gelb|F4EE2A
13101|PLA Sparkle|Onyx Black Sparkle|Glitzerndes Onyx-Schwarz|2D2B28
15600|PLA Glow|Glow Blue|Leuchtend-Blau|7AC0E9
11202|PLA Matte|Dark Red|Dunkelrot|BB3D43
13402|PLA Sparkle|Classic Gold Sparkle|Klassisches Glitzer-Gold|CEA629
14700|PLA-CF|Iris Purple|Iris-Violett|69398E
13404|PLA Silk+|Champagne|Champagner|F3CFB2`;
function newsLayout(box) {
  const W = 1000, H = 500, T = 10800, SPRING = [motion.S.page, motion.S.open], still = calmOn() || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const OPEN = 900, SHUT = 4300, CARD = 5200, SPOOL = 7300, DONE = 10000, runs = [], stage = document.createElement("div"); stage.className = "nl"; stage.setAttribute("translate", "no");
  const colors = NL_SHELF.split("\n").map((r) => { const [no, line, en, de, c] = r.split("|"), hex = c.split(",").map((x) => "#" + x); return { no, line, name_en: en, name_de: de, colors: hex.length > 1 ? hex : null, hex: hex[0], bg: hex.length > 1 ? `linear-gradient(135deg,${hex})` : hex[0] }; });
  const by = (no) => colors.find((c) => c.no === no), AMS = [["10902", 72], ["13909", 41], ["10400", 88], ["10101", 23]].map(([no, pct]) => ({ ...by(no), pct }));
  // pictures and words of the menu as they are in the page
  const tab = (v) => { const b = document.querySelector(`#nav [data-view="${v}"]`), g = b?.querySelector("svg"); return `${g ? g.outerHTML : ""}<span>${esc(b?.querySelector("span")?.textContent || "")}</span>`; };
  const logo = `<img src="static/icon-180.png" alt=""><b class="nlword">Pi<em>xx</em>elSpool</b>`, bell = `<span class="nlround">${icon("bell")}<u>2</u></span>`, find = `<span class="nlround">${icon("search")}</span>`;
  const ring = (pct, cls = "") => `<span class="nlring ${cls}"><svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="17.5"/><circle cx="20" cy="20" r="17.5" pathLength="100" style="stroke-dashoffset:${100 - pct}"/></svg>${pct < 100 ? `<b>${pct}</b>` : SR_ICO.done}</span>`;
  const dots = (list) => `<span class="nldots">${list.map((c, i) => `<i style="background:${c}"${i === 1 && list === inAms ? ' class="now"' : ""}></i>`).join("")}</span>`, inAms = AMS.map((c) => c.bg), inLite = ["#ffc60a", "", "", ""];
  const today = [["printer", "blue", `${L("Printing")} · ${L("{0} left", fmtMin(142))}`], ["spool", "red", L("Spool almost empty")]], G = 742, clock = "02:04";
  const slot = (c, i) => `<span class="nlslot${i === 1 ? " now" : ""}"><span><i data-nl="fill" style="background:${c.bg.replace("135deg", "90deg")};height:${c.pct}%"></i><em style="${c.pct > 26 ? textOnSp(c) : `color:#fff;bottom:calc(${c.pct}% + 6px)`}">${c.pct} %</em></span><small>${esc(cname(c))}</small></span>`;

  // ---- the computer
  const X0 = 132, PITCH = 107.6, X1 = 413, SLIM = (1120 - 20 - X1) / 9 / PITCH;      // the shelf beside the strip, and beside the column
  const loaded = (c) => AMS.some((a) => a.no === c.no);
  const tile = (c, k, r) => `<span class="nltile${loaded(c) ? " in" : ""}" style="background:${c.bg};${textOnSp(c)}"><small>A-${r + 1}-${k + 1}</small><b>${c.no}</b><span><b>${esc(c.line)}</b>${esc(cname(c))}</span>${loaded(c) ? "<u>AMS</u>" : ""}</span>`;
  const pc = `<div class="nlpc"><div class="nlpage">
    <div class="nlhead">${logo}<span class="nlgap"></span>${find}<span class="nltabs">${["storage", "print", "shop", "catalog", "statsview"].map((v, i) => `<span${i ? "" : ' class="on"'}>${tab(v)}</span>`).join("")}</span>${bell}</div>
    <div class="nltoday" data-nl="go"><b>${esc(L("Today"))}</b>${today.map(([i, c, t]) => `<span class="${c}">${icon(i)}${esc(t)}</span>`).join("")}</div>
    <div class="nltitle" data-nl="go"><b>${esc(L("Storage"))}</b><small>22 °C · 41 %</small></div><div class="nlacts"><span>${esc(L("Arrange"))}</span><span class="on">${esc(L("Grid"))}</span><span>${esc(L("List"))}</span></div>
    <div class="nlrows" data-nl="rows">${[1, 2, 3, 4, 5, 6].map((r) => `<i>${r}</i>`).join("")}</div>
    ${Array.from({ length: 9 }, (_, k) => `<div class="nlcol" data-nl="col" style="left:${X0 + k * PITCH}px">${[0, 1, 2, 3, 4, 5].map((r) => tile(colors[(r * 9 + k) % colors.length], k, r)).join("")}</div>`).join("")}
    <div class="nlstrip" data-nl="strip">${SR_ICO.fold}<hr>${SR_ICO.reader}<hr>${ring(40)}<b>H2C</b>${dots(inAms)}<hr>${ring(100)}<b>A1</b>${dots(inLite)}</div>
    <div class="nlside"><div data-nl="in" class="nlsidet"><b>${esc(L("Printers"))}</b>${SR_ICO.fold}</div><div data-nl="in" class="nlbox1 nlread">${SR_ICO.reader}<span>${esc(L("Place a spool on the reader"))}</span></div>
      <div data-nl="in" class="nlbox1"><div class="nlprn">${icon("printer")}<span><b>H2C</b><em class="run">${esc(L("Printing"))}</em></span></div><div class="nltwo"><span><small>${esc(L("Progress"))}</small><b>40 %</b><i class="nlbar"><i style="width:40%"></i></i></span><span><small>${esc(L("Ends"))}</small><b>${clock}</b><small>${esc(L("{0} left", fmtMin(142)))}</small></span></div><div class="nlams"><b>AMS 1</b><em class="run">${icon("drop")}16 %</em>${dots(inAms)}</div></div>
      <div data-nl="in" class="nlbox1"><div class="nlprn">${icon("printer")}<span><b>A1</b><em>${esc(L("Finished"))}</em></span></div><div class="nlams"><b>AMS 1</b><em class="run">${icon("drop")}30 %</em>${dots(inLite)}</div></div></div>
  </div></div>`;

  // ---- the phone
  const cells = Array.from({ length: 110 }, (_, i) => { const c = colors[(i * 7 + (i / 11 | 0) * 4) % colors.length], x = i % 11 * 32.2, y = (i / 11 | 0) * 42; return `<rect x="${x.toFixed(1)}" y="${y}" width="28.5" height="37.5" rx="5.5" ${i > 105 ? `fill="none" stroke="${c.hex}" stroke-dasharray="5 3.500" stroke-width="1.6"` : `fill="${c.colors ? `url(#nlg${c.no})` : c.hex}" stroke="#ffffff1f"`}/>`; }).join("");
  const grads = colors.filter((c) => c.colors).map((c) => `<linearGradient id="nlg${c.no}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${c.colors[0]}"/><stop offset="1" stop-color="${c.colors[1]}"/></linearGradient>`).join("");
  const roll = by("11601"), cross = `<span class="nlx">${SR_ICO.close}</span>`;
  const phone = `<div class="nlphone"><div class="nlpage">
    <div class="nlhead">${logo}<span class="nlgap"></span>${find}${bell}</div>
    <div class="nltoday"><b>${esc(L("Today"))}</b><div>${today.map(([i, c, t]) => `<span class="${c}"><i>${icon(i)}</i>${esc(t)}<em>›</em></span>`).join("")}</div></div>
    <div class="nltitle"><b>${esc(L("Storage"))}</b><small>22 °C · 41 %</small><span>${esc(L("Arrange"))}</span><span>${esc(L("View"))}</span></div>
    <svg class="nlcells" viewBox="0 0 351 420"><defs>${grads}</defs>${cells}</svg>
    <div class="nldim" data-nl="dim"></div>
    <div class="nlcard" data-nl="card"><hr>
      <div data-nl="print"><div class="nlhd">${ring(40)}<span><b>H2C</b><small>${esc(L("Printing"))}</small></span>${cross}</div><b class="nljob">${esc(L("Small rocket"))}</b><i class="nlbar"><i style="width:40%"></i></i><div class="nlends"><span>${clock}</span><span>${esc(L("{0} left", fmtMin(142)))}</span></div>
        <div class="nlends nlair"><span>AMS 2 Pro</span><span class="run">${icon("drop")}16 %</span></div><div class="nlslots">${AMS.map(slot).join("")}</div>
        <div class="nltemps"><span>${esc(L("Nozzle"))} <b>220°</b></span><span>${esc(L("Bed"))} <b>60°</b></span><span>${esc(L("Chamber"))} <b>38°</b></span></div><div class="nlbtns"><span>${esc(L("Control"))}</span><span>${esc(L("All details"))}</span></div></div>
      <div data-nl="weigh"><div class="nlhd"><span class="nlsw" style="background:${roll.bg}"></span><span><b>${esc(`${roll.line} ${cname(roll)}`)}</b><small>#42 · Bambu ${roll.no}</small></span>${cross}</div>
        <div class="nlweigh"><span class="nlturn"><span><i data-nl="half1"></i></span><span><i data-nl="half2"></i></span><em style="background:radial-gradient(circle,#26262a 0 21%,transparent 22%),${roll.hex}"></em></span>
          <span class="nlsays"><small>${esc(L("Remaining"))}</small>${[210, 480, 640, 705, 734, G].map((g) => `<b data-nl="g">${esc(gkg(g))}</b>`).join("")}<small data-nl="ok">74 % <em class="run">${SR_ICO.done}${esc(L("Taken into your stock"))}</em></small></span><span class="nlbtn">${esc(L("Undo"))}</span></div>
        <div class="nlweigh nldry"><span>${esc(L("Open for {0} days. Drying recommended.", 150))}</span><span class="nlbtns"><span>${esc(L("Dry now"))}</span><span>${esc(L("Dried"))}</span></span></div><div class="nlbtns"><span class="blue">${esc(L("Move"))}</span></div></div></div>
    <div class="nlpill nlstat"><i class="nlmark" data-nl="mark"></i><i class="nlmark at" data-nl="mark2"></i>${ring(40)}<span><b>H2C</b>${dots(inAms)}</span>${ring(100)}<span><b>A1</b>${dots(inLite)}</span>${SR_ICO.reader}</div>
    <div class="nlpill nlnav">${["storage", "print", "shop"].map((v, i) => `<span${i ? "" : ' class="on"'}>${tab(v)}</span>`).join("")}</div><div class="nlpill nlmore"><i></i><i></i><i></i></div>
  </div></div>`;
  stage.innerHTML = pc + phone;

  // ---- what moves: [when, how it looks from then on, spring 0 or 1, ms instead of a spring]; it ends as it began
  const all = (n) => [...stage.querySelectorAll(`[data-nl="${n}"]`)], one = (n) => all(n)[0];
  const track = (e, start, ...steps) => {
    if (still) { const s = steps.filter((x) => x[0] < 9000).reduce((a, x) => ({ ...a, ...x[1] }), start); return void Object.assign(e.style, s); }
    const f = [{ ...start, offset: 0 }]; let now = start;
    for (const [t, to, k = 0, ms, easing] of steps) {
      const how = ms ? { duration: ms, easing: easing || "ease" } : SPRING[k];
      f.push({ ...now, offset: t / T, easing: how.easing }); now = { ...now, ...to }; f.push({ ...now, offset: Math.min(1, (t + how.duration) / T) });
    }
    if (f.at(-1).offset < 1) f.push({ ...now, offset: 1 });
    runs.push(e.animate(f, { duration: T, iterations: Infinity }));
  };
  const hide = { opacity: 0 }, show = { opacity: 1 }, none = "translate(0px,0px) scale(1)";
  // the strip becomes the column of the printers, and back; standing still it is unfolded
  track(one("strip"), { opacity: 1, transform: none }, [OPEN, { opacity: 0, transform: "translate(0px,0px) scale(1.06)" }, 0, 220], ...(still ? [] : [[SHUT + 160, { opacity: 1, transform: none }, 0, 320]]));
  all("in").forEach((e, i) => track(e, { opacity: 0, transform: "translate(-46px,0px) scale(.96)" }, [OPEN + 60 + i * 55, { opacity: 1, transform: none }], ...(still ? [] : [[SHUT + i * 25, { opacity: 0, transform: "translate(-46px,0px) scale(.96)" }, 0, 240]])));
  all("go").forEach((e) => track(e, { transform: "translate(0px,0px)" }, [OPEN, { transform: `translate(${X1 - X0}px,0px)` }], ...(still ? [] : [[SHUT, { transform: "translate(0px,0px)" }]])));
  track(one("rows"), { transform: none }, [OPEN, { transform: `translate(${X1 - X0}px,0px) scale(1,${SLIM.toFixed(4)})` }], ...(still ? [] : [[SHUT, { transform: none }]]));
  all("col").forEach((e, k) => track(e, { transform: none }, [OPEN + k * 14, { transform: `translate(${(X1 - X0 + k * PITCH * (SLIM - 1)).toFixed(1)}px,0px) scale(${SLIM.toFixed(4)})` }], ...(still ? [] : [[SHUT + (8 - k) * 14, { transform: none }]])));

  const DARK = DONE + 400;
  track(one("dim"), hide, [CARD, show, 0, 260], [DONE, hide, 0, 260]);
  track(one("card"), { opacity: 0, transform: "scale(.24)" }, [CARD, { opacity: 1, transform: "scale(1)" }, 1], [DONE, { opacity: 0, transform: "scale(.3)" }, 0, 260]);
  track(one("mark"), hide, [CARD - 60, show, 0, 160], [SPOOL, hide, 0, 200]); track(one("mark2"), { opacity: 0, transform: "scale(.7)" }, [SPOOL, { opacity: 1, transform: "scale(1)" }, 1], [DONE, { opacity: 0, transform: "scale(.7)" }, 0, 200]);
  track(one("print"), show, [SPOOL, hide, 0, 180], [DARK, show, 0, 10]); track(one("weigh"), hide, [SPOOL + 90, show, 0, 240], [DARK, hide, 0, 10]);
  all("fill").forEach((f, i) => track(f, { transform: "scaleY(0)" }, [CARD + 140 + i * 60, { transform: "scaleY(1)" }], [DARK, { transform: "scaleY(0)" }, 0, 10]));
  // the ring around the spool, in two halves that turn into view one after the other; 74 %
  const turn = (d) => ({ transform: `rotate(${d}deg)` });
  track(one("half1"), turn(-180), [SPOOL + 300, turn(0), 0, 420, "ease-in"], [DARK, turn(-180), 0, 10]); track(one("half2"), turn(-180), [SPOOL + 720, turn(-93.6), 0, 560, "ease-out"], [DARK, turn(-180), 0, 10]);
  // the weight runs up in a few steps, one number after the other
  all("g").forEach((e, i, list) => { const t = SPOOL + 300 + i * 170, last = i === list.length - 1; if (still) return void (e.style.opacity = last ? 1 : 0); track(e, hide, [t, show, 0, 1], last ? [DARK, hide, 0, 1] : [t + 170, hide, 0, 1]); });
  track(one("ok"), { opacity: 0, transform: "translate(0px,6px)" }, [SPOOL + 1350, { opacity: 1, transform: "translate(0px,0px)" }], [DARK, { opacity: 0, transform: "translate(0px,6px)" }, 0, 10]);

  box.append(stage);
  // it fills its place; where that is narrow the phone stays in sight and the computer runs out on the left
  const fit = () => { const w = box.clientWidth, h = box.clientHeight; if (w) { const slim = w / h < 1.55, k = slim ? h / H : Math.min(w / W, h / H); stage.style.transform = `translate(${slim ? w - W * k : (w - W * k) / 2}px,${(h - H * k) / 2}px) scale(${k})`; } };
  const size = new ResizeObserver(fit); size.observe(box); fit();
  return { fit, dispose() { size.disconnect(); runs.forEach((a) => a.cancel()); } };
}
