// The moving picture of "Everything in its place" (news.js): on the computer the strip unfolds and the shelf glides along,
// on the phone the card of a printer grows out of the bar, then a spool is weighed. All tracks run on one clock, with the
// springs of the real thing (motion.js). newsLayout(box) shows it and gives { fit(), dispose() }; in calm mode it stands still where there is most to see.
function newsLayout(box) {
  const W = 496, H = 292, T = 10800, SPRING = [motion.S.page, motion.S.open], still = calmOn() || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const runs = [], stage = document.createElement("div"); stage.className = "nl";
  const add = (to, cls, css = {}, text = "") => { const e = document.createElement("i"); e.className = cls; for (const [k, v] of Object.entries(css)) k.startsWith("--") ? e.style.setProperty(k, v) : e.style[k] = typeof v === "number" ? v + "px" : v; e.textContent = text; to.append(e); return e; };
  // what an element does: [when, how it looks from then on, spring 0 or 1, ms instead of a spring]; it ends as it began
  const track = (e, start, ...steps) => {
    if (still) { const s = steps.filter((x) => x[0] < 7900 && !x[4]).reduce((a, x) => ({ ...a, ...x[1] }), start); return void Object.assign(e.style, s); }
    const f = [{ ...start, offset: 0 }]; let now = start;
    for (const [t, to, k = 0, ms] of steps) {
      const how = ms ? { duration: ms, easing: "ease" } : SPRING[k];
      f.push({ ...now, offset: t / T, easing: how.easing }); now = { ...now, ...to }; f.push({ ...now, offset: Math.min(1, (t + how.duration) / T) });
    }
    if (f.at(-1).offset < 1) f.push({ ...now, offset: 1 });
    runs.push(e.animate(f, { duration: T, iterations: Infinity }));
  };
  const COL = ["#ff6a13", "#ff9016", "#5b6579", "#0056b8", "#00b1b7", "#0086d6", "#fff", "#161616", "#00ae42", "#c12e1f", "#fec600", "#f55a74", "#1f5fd0", "#8e9089", "#9d432c", "#847d48", "#bb3d43", "#5e43b7"];
  const ring = (to, css, pct, col = "") => { const r = add(to, "nlring" + col, css); r.innerHTML = `<svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="17"/><circle cx="20" cy="20" r="17" pathLength="100" style="stroke-dashoffset:${100 - pct}"/></svg>`; return r; };

  // the computer
  const OPEN = 900, SHUT = 4300, pc = add(stage, "nlpc"), top = add(pc, "nltop"); add(top, "nllogo"); add(add(top, "nltabs"), "");
  const back = add(pc, "nlstrip", { width: 34, height: 138 });
  track(back, { width: "34px", height: "138px" }, [OPEN, { width: "112px", height: "207px" }], [SHUT, { width: "34px", height: "138px" }]);
  [["P2S", 94, ["#1f5fd0"]], ["H2C", 36, ["#fff", "#161616", "#00ae42", "#c12e1f"]], ["A1", 0, ["#fec600", "#f55a74"]]].forEach(([name, pct, dots], i) => {
    const g = add(pc, "nlprn", { left: 10, top: 40 + i * 43 }), at = (t) => t + i * 35;
    track(g, { transform: "translate(0px,0px)" }, [at(OPEN), { transform: `translate(7px,${8 + i * 22}px)` }], [at(SHUT), { transform: "translate(0px,0px)" }]);
    ring(g, { left: 5, top: 3 }, pct); if (pct) add(g, "nlnum", { left: 5, top: 3 }, pct);
    const d = add(g, "nldots", { left: 0, top: 31, width: 34 }); dots.forEach((c) => add(d, "", { background: c }));
    track(d, { transform: "translate(0px,0px)" }, [at(OPEN), { transform: `translate(${dots.length === 1 ? 27 : 20 + dots.length * 3.5}px,-13px)` }], [at(SHUT), { transform: "translate(0px,0px)" }]);
    const n = add(g, "nlname", { left: 38, top: 3 }, name), b = add(g, "nlbar", { left: 5, top: 37 }); add(b, "", { width: pct + "%" });
    for (const e of [n, b]) track(e, { opacity: 0, transform: "translate(-8px,0px)" }, [at(OPEN) + 160, { opacity: 1, transform: "translate(0px,0px)" }], [SHUT, { opacity: 0, transform: "translate(-6px,0px)" }, 0, 160]);
  });
  for (let i = 0; i < 18; i++) {      // the shelf: every tile glides to its new place
    const c = i % 6, r = Math.floor(i / 6), x = 54 + c * 52, y = 40 + r * 52, k = .752, dx = 132 + c * 52 * k - x, dy = 40 + r * 52 * k - y;
    const e = add(pc, "nltile" + (i > 13 ? " no" : ""), { left: x, top: y, "--c": COL[i], "--l": i === 6 ? "#0000004d" : "#ffffffb3" });
    track(e, { transform: "translate(0px,0px) scale(1)" }, [OPEN + c * 14, { transform: `translate(${dx}px,${dy}px) scale(${k})` }], [SHUT + (5 - c) * 14, { transform: "translate(0px,0px) scale(1)" }]);
  }

  // the phone
  const ph = add(stage, "nlphone"), CARD = 5200, SPOOL = 7300, DONE = 10000;
  for (let i = 0; i < 20; i++) add(ph, "nltile" + (i > 17 ? " no" : ""), { left: 9 + (i % 4) * 27, top: 30 + Math.floor(i / 4) * 27, "--c": COL[(i * 5 + 2) % 18] });
  const dim = add(ph, "nldim"); track(dim, { opacity: 0 }, [CARD, { opacity: 1 }, 0, 260], [DONE, { opacity: 0 }, 0, 260]);
  const bar = add(ph, "nlpill", { bottom: 34, height: 26 }), mark = add(bar, "nlmark");
  track(mark, { opacity: 0, transform: "translateX(35px)" }, [CARD - 60, { opacity: 1 }, 0, 160], [SPOOL, { transform: "translateX(78px)" }, 1], [DONE, { opacity: 0 }, 0, 200]);
  [94, 36, 0].forEach((p, i) => ring(bar, { left: 6 + i * 25, top: 3 }, p)); add(bar, "nldisc");
  const tabs = add(ph, "nlpill", { bottom: 8, height: 22 }); for (let i = 0; i < 4; i++) add(tabs, "nltab" + (i ? "" : " on"));
  const card = add(ph, "nlcard"), hide = { opacity: 0 }, show = { opacity: 1 };
  track(card, { opacity: 0, transform: "scale(.24)" }, [CARD, { opacity: 1, transform: "scale(1)" }, 1], [DONE, { opacity: 0, transform: "scale(.3)" }, 0, 260]);
  const a = add(card, "nlin"), b = add(card, "nlin");
  track(a, show, [SPOOL, hide, 0, 180], [DONE + 400, show, 0, 10]); track(b, hide, [SPOOL + 90, show, 0, 240], [DONE + 400, hide, 0, 10]);
  ring(a, { left: 9, top: 9 }, 36); add(a, "nlnum", { left: 9, top: 9 }, 36); add(a, "nlname", { left: 42, top: 9 }, "H2C"); const pb = add(a, "nlbar", { left: 42, top: 25, width: 56 }); add(pb, "", { width: "36%" });
  [["#fff", .72], ["#161616", .41], ["#00ae42", .88], ["#c12e1f", .23]].forEach(([c, v], i) => {
    const s = add(a, "nlslot" + (i === 2 ? " now" : ""), { left: 9 + i * 24 }), f = add(s, "", { background: c, height: v * 100 + "%" });
    track(f, { transform: "scaleY(0)" }, [CARD + 140 + i * 60, { transform: "scaleY(1)" }], [DONE + 400, { transform: "scaleY(0)" }, 0, 10]);
  });
  const big = ring(b, { left: 10, top: 27 }, 0, " wide"), arc = big.querySelector("circle:last-child"); add(big, "nlroll");
  track(arc, { strokeDashoffset: "100", stroke: "#4c8dff" }, [SPOOL + 250, { strokeDashoffset: "15" }, 0, 1100], [SPOOL + 1400, { stroke: "#34c25e" }, 0, 250], [DONE + 400, { strokeDashoffset: "100", stroke: "#4c8dff" }, 0, 10]);
  // the weight runs up in a few steps, one number after the other
  const G = [210, 480, 690, 800, 838, 845], ready = SPOOL + 300;
  G.forEach((g, i) => { const e = add(b, "nlgram", {}, `${g} g`), t = ready + i * 170, last = i === G.length - 1; if (still) return void (e.style.opacity = last ? 1 : 0); track(e, hide, [t, show, 0, 1], last ? [DONE + 400, hide, 0, 1] : [t + 170, hide, 0, 1]); });
  const ok = add(b, "nlok"); ok.innerHTML = `<svg viewBox="0 0 24 24"><path d="m5 12.5 4.500 4.500L19 7.500"/></svg>`; track(ok, { opacity: 0, transform: "scale(.4)" }, [SPOOL + 1450, { opacity: 1, transform: "scale(1)" }, 1], [DONE + 400, { opacity: 0, transform: "scale(.4)" }, 0, 10]);

  box.append(stage);
  const fit = () => { const w = box.clientWidth, h = box.clientHeight; if (w) { const k = box.closest(".bnpic") ? w / W : Math.min(w / W, h / H); stage.style.transform = `translate(${(w - W * k) / 2}px,${box.closest(".bnpic") ? 0 : (h - H * k) / 2}px) scale(${k})`; } };
  const size = new ResizeObserver(fit); size.observe(box); fit();
  return { fit, dispose() { size.disconnect(); runs.forEach((a) => a.cancel()); } };
}
