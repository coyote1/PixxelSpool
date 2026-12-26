// A new reader, scale or pixel clock introduces itself
// ------------------------------------------------------------ the card to pair it
// As with new headphones: whoever has PixxelSpool open sees a card with the device that was just switched on and one button.
// The server looks for new devices only while a page in front of somebody asks for it (newdevices.py). The card waits until
// nobody is busy with something else, and once it was closed it does not come back by itself; the device then still stands
// in Options › Devices and connections. To look at it without a device: ?demo=pair-reader, pair-scale, pair-clock, pair-two, pair-error
const pairCard = (() => {
  const BEAT = 20000, QUIET = 1500, QUICK_FOR = 600000;
  let list = [], w = null, beatT = 0, showT = 0, touched = 0, resting = 0, pairing = false;      // w: { win, box, queue, i, step, off }
  let demo = (new URLSearchParams(location.search).get("demo") || "").match(/^pair-(reader|scale|clock|two|error)$/)?.[1] || "";
  const DEMO = { reader: { name: "demo-reader", kind: "reader", title: "PixxelSpool Reader a1b2c3" }, scale: { name: "demo-scale", kind: "scale", title: "PixxelScale neo d4e5f6" }, clock: { name: "demo-clock", kind: "clock", title: L("Workshop") } };
  if (demo) list = (demo === "two" ? [DEMO.reader, DEMO.scale] : [DEMO[demo] || DEMO.reader]).map((d) => ({ ...d, ip: "", card: true }));

  // ---------------------------------------------------------- the devices the server knows of
  const here = () => !document.hidden && !!overview && overview.settings?.setup_done !== false && !wiz.open && !document.body.classList.contains("locked") && SET().find_new !== false;
  const flashed = () => Date.now() - +pref("fwAt", 0) < QUICK_FOR;       // the firmware was just installed (readers.js)
  const quick = () => view === "tools" && optCat === "devices" || flashed();
  async function beat() {
    clearTimeout(beatT); beatT = setTimeout(beat, BEAT);
    if (demo) return plan();
    if (!here()) return;
    try { take((await api("api/wreader/new", { method: "POST", body: { quick: quick() } })).devices); } catch (e) { /* asked again in a moment */ }
  }
  function take(devices) {
    if (demo || !Array.isArray(devices)) return;
    const was = JSON.stringify(list); list = SET().find_new === false ? [] : devices;
    if (was !== JSON.stringify(list)) drawDevs();
    if (w?.step === "hello" || w?.step === "fail") {      // paired, closed or gone on another device: it goes here too, new ones join
      const now = w.queue[w.i]?.name, left = w.hand ? w.queue.filter((d) => list.some((x) => x.name === d.name)) : list.filter((d) => d.card);
      if (!left.length) shut();
      else if (left.map((d) => d.name).join() !== w.queue.map((d) => d.name).join()) { const i = left.findIndex((d) => d.name === now); w.queue = left; w.i = Math.max(0, i); if (i < 0) go("hello"); else pager(); }
    }
    plan();
  }
  // somebody is busy, or something else is on the screen: the card waits
  const busy = () => !here() && !demo || !!w || pairing || !refresh.done || newsBusy || weighing.now || readerTest.on || batch.active || audit.active || !!deliv || SORT.on || selMode || !!pick || TIDY && TIDY_OPEN || !!spoolPage
    || inWindow() || !!document.querySelector(".wnwrap, .spage, .swzoom, #tour, #boot, #wizard:not([hidden]), body > .pickmenu, #ihelpPop:not([hidden]), .menu:not([hidden])[role=menu]") || !!document.fullscreenElement
    || ["hintdue", "locked", "wizopen", "navopen", "booting", "landing"].some((c) => document.body.classList.contains(c)) || panel && panel.kind !== "spool" || panel && strip.phone()
    || !!document.activeElement?.matches("input:not([type=checkbox], [type=radio], [type=range]), textarea, select, [contenteditable=true]") || performance.now() < Math.max(touched + QUIET, resting);
  // a window is open. The one with the button for the firmware does not count right after that: there the new device is expected
  const inWindow = () => { const n = document.querySelectorAll(".dlgwrap").length; return n > 1 || n === 1 && !(flashed() && listDlg?.which === "readertool" && !wrCodeShown); };
  function plan() {
    clearTimeout(showT);
    const queue = list.filter((d) => d.card); if (w || !queue.length || document.hidden) return;
    if (busy()) { showT = setTimeout(plan, 700); return; }
    open(queue);
  }
  for (const ev of ["pointerdown", "keydown", "wheel", "touchmove"]) addEventListener(ev, () => { touched = performance.now(); }, { passive: true, capture: true });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) beat(); });

  // ---------------------------------------------------------- what it says
  const KIND = {
    reader: { title: () => L("New NFC reader"), text: () => L("Connect it, then hold it to your spools."), what: () => L("NFC reader"), ico: "nfc" },
    scale: { title: () => L("New PixxelScale neo"), text: () => L("Connect it, then it weighs your spools."), what: () => "PixxelScale neo", ico: "pixxelscale" },
    clock: { title: () => L("New pixel clock"), text: () => L("Connect it, then it shows scans, weights and prints."), what: () => L("Pixel clock"), ico: "pixelclock" } };
  const kind = (d) => KIND[d.kind] || KIND.reader;
  // which one it is: the name of a clock, the end of the address the others carry in their name
  const sign = (d) => d.kind === "clock" ? d.title : String(d.title || "").split(" ").pop();
  const field = (d) => `<label class="pcname"><span>${L("Name")}</span><input maxlength="40" autocomplete="off" enterkeyhint="done" value="${esc(d.paired.name)}"></label>`;
  const btn = (what, t, cls = "") => `<button type="button" class="${cls}" data-pc="${what}">${esc(t)}</button>`;
  const more = () => !!w && w.queue.length > 1;
  const STEPS = {
    hello: (d) => ({ title: kind(d).title(), text: kind(d).text(), acts: btn("pair", L("Connect"), "primary") }),
    pair: () => ({ title: L("Connecting …"), text: L("This takes a few seconds."), acts: "" }),
    done: (d) => {
      const end = btn("done", more() ? L("Next device") : L("Done"), "primary");
      if (d.kind === "scale") { const ready = scaleOf(d.paired.id)?.calibrated === true;
        return ready ? { title: L("Connected"), text: L("It is set up already. Hang a spool on it."), acts: end } : { title: L("Connected"), text: L("Now set it up: its place, zero it, calibrate it."), acts: btn("setup", L("Set up"), "primary") + btn("done", more() ? L("Next device") : L("Later"), "pcquiet") }; }
      if (d.kind === "clock") return { title: L("Connected"), text: L("Give it a name, or see how it looks."), extra: field(d), acts: end + `<span class="pctwo">${btn("test", L("Test the display"), "pcquiet")}${btn("setup", L("Choose what it shows"), "pcquiet")}</span>` };
      return { title: L("Connected"), text: L("Hold it to a spool. It beeps once it has read it."), extra: field(d), acts: end };
    },
    fail: (d) => ({ title: L("That did not work"), text: d.why || "", acts: d.sign ? btn("sign", L("Sign in"), "primary") + btn("pair", L("Try again"), "pcquiet") : btn("pair", L("Try again"), "primary") }),
  };

  // ---------------------------------------------------------- the pictures: the same devices as in the films and the news
  const scene = {
    reader(box) {
      box.innerHTML = `<div class="pf pcfilm">${Film.defs}<div class="pf-layer"></div></div>`;
      const film = box.firstElementChild, lay = film.lastElementChild, sp = Film.spool(lay, "#ff7a1a"), R = Film.reader(lay, lay, 160, 400);
      const size = () => { film.style.transform = `scale(${box.clientWidth / 320})`; }, ro = new ResizeObserver(size); ro.observe(box); size();
      let turn = 0, was = 0;      // 0: it shows itself, 1: it is held to a spool
      return { draw(t, step) {
        turn += ((step === "done" ? 1 : 0) - turn) * (calmOn() ? 1 : Math.min(1, (t - was) * 4.2)); was = t; if (turn < .001) turn = 0; if (turn > .999) turn = 1;
        const k = Film.ease.io(turn), near = .5 - .5 * Math.cos(Math.min(1, Math.max(0, (t % 5.2 - .5) / 1.1)) * Math.PI) - (.5 - .5 * Math.cos(Math.min(1, Math.max(0, (t % 5.2 - 3.7) / 1.1)) * Math.PI)), at = calmOn() ? 1 : near;
        sp.set({ x: Film.mix(40, 116, k), y: 112, s: 1.5, o: Math.max(0, k * 1.6 - .6) });
        const own = { x: 160, y: 110 + Math.sin(t * 1.5) * 3, r: -90 + Math.sin(t * .9) * 2.2, u: .86 + .14 * Math.sin(t * .75), s: 3.35 }, held = { x: 116 + 33 + 14.9 * .51 * 2.5 + 26 * (1 - at), y: 112 + 24.9 * .51 * 2.5, r: -90, u: 0, s: 2.5 };
        const m = (c) => Film.mix(own[c], held[c], k); R.set({ x: m("x"), y: m("y"), r: m("r"), u: Math.min(1, m("u")), s: m("s") }, k * at * .9, t);
      }, end() { ro.disconnect(); } };
    },
    scale(box) { box.innerHTML = `<div class="pcscale"><img src="static/neo-empty.webp" width="499" height="640" alt=""><img class="pcneo" src="static/neo.webp" width="499" height="640" alt=""></div>`; return { draw() {}, end() {} }; },
    clock(box) {
      box.innerHTML = `<div class="pcclock"><canvas width="576" height="144"></canvas></div>`; const c = box.querySelector("canvas"); let px = null, last = -1; clockPixels().then((p) => { px = p; last = -1; });
      return { draw(t) { const f = calmOn() ? 30 : Math.floor(t * 10); if (!px || f === last) return; last = f; clockDraw(c, px, ["scan", "weight", "print"][Math.floor(f / 80) % 3], f % 80); }, end() {} };
    },
  };
  let film = null;
  function play(d) {
    film?.end(); const box = w.box.querySelector(".pcdev"), t0 = performance.now(), me = film = scene[d.kind in scene ? d.kind : "reader"](box);
    w.box.dataset.kind = d.kind;
    const frame = (now) => { if (film !== me || !box.isConnected) return me.end(); if (!document.hidden) me.draw(Math.max(0, (now - t0) / 1000), w?.step || ""); if (!calmOn()) requestAnimationFrame(frame); };
    me.still = () => calmOn() && frame(t0 + 1500); requestAnimationFrame(frame); me.still();
  }

  // ---------------------------------------------------------- the card
  const dark = () => parseInt(getComputedStyle(document.documentElement).getPropertyValue("--bg").trim().slice(1, 3), 16) < 110;
  const shell = () => `<button type="button" class="sheetx pcx" data-pc="close" aria-label="${esc(L("Close"))}">×</button>
      <div class="pchead"><h3></h3><p></p></div>
      <div class="pcstage${dark() ? " dark" : ""}" aria-hidden="true"><span class="pcrings"><i></i><i></i><i></i></span><div class="pcdev"></div><span class="pcdots"><i></i><i></i><i></i><i></i></span><span class="pcapp"><img src="static/logo.svg?v=5" alt=""></span>
        <span class="pcok"><svg viewBox="0 0 24 24"><path d="M5.5 12.5l4.3 4.300L18.500 7.600"/></svg></span></div>
      <div class="pcpager" hidden></div><div class="pcextra"></div><div class="pcacts"></div>`;
  function open(queue, i = 0, hand = false, over = null) {      // over: what comes after it was closed (example)
    const win = winFrame("pairdlg", shell(), { layer: "pairwrap", esc: () => dismiss() });
    win.keep = () => true;      // a tap beside it does not send the device away
    w = { win, box: win.box, queue, i, step: "", hand }; const me = w;
    win.then(() => { if (w === me) { w = null; film?.end(); film = null; setTimeout(plan, 1500); } over?.(); });
    win.box.addEventListener("click", click);
    win.box.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && e.target.matches(".pcname input")) { e.preventDefault(); act("done"); }
      if (w?.step === "hello" && more() && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { e.preventDefault(); turn(e.key === "ArrowLeft" ? -1 : 1); }
    });
    swipe(win.box); go("hello");
    // when it comes by itself no button has the focus: a key pressed for something else must neither pair it nor send it away
    if (hand) win.box.querySelector("[data-pc=pair]").focus({ preventScroll: true });
    const low = matchMedia("(max-width: 700px)").matches;
    motion.run(win.box, [{ transform: low ? "translateY(calc(100% + 40px))" : "translateY(46px) scale(.9)" }, { transform: "none" }], low ? motion.S.open : motion.S.fly);
    motion.run(w.box.querySelector(".pcstage"), [{ transform: "translateY(26px) scale(.84)", opacity: 0 }, { opacity: 1, offset: .4 }, { transform: "none", opacity: 1 }], motion.S.fly, { delay: 90 });
  }
  // the next step in the same card: words and buttons fade over, the card grows or shrinks to them
  function go(step, way = 0) {
    const d = w.queue[w.i], s = STEPS[step](d), box = w.box, $b = (q) => box.querySelector(q), parts = [".pchead", ".pcextra", ".pcacts"].map($b), h0 = w.step ? box.offsetHeight : 0, other = w.shown !== d.name;
    // what was there a moment ago fades out over the new words; a button that stays the same stays where it is
    const stage = $b(".pcstage"), y0 = stage.offsetTop, stays = parts.filter((p, i) => i && p.innerHTML === (i > 1 ? s.acts : s.extra || ""));
    if (h0 && !calmOn()) for (const p of [...parts, way ? stage : null]) if (p?.offsetHeight && p.childNodes.length && !stays.includes(p)) {
      const old = p.cloneNode(true); old.classList.add("pcold"); old.inert = true; old.setAttribute("aria-hidden", "true");
      p.querySelectorAll("input, canvas").forEach((x, i) => { const to = old.querySelectorAll("input, canvas")[i]; if (x.matches("input")) to.value = x.value; else to.getContext("2d").drawImage(x, 0, 0); });
      Object.assign(old.style, { left: p.offsetLeft + "px", top: p.offsetTop + "px", width: p.offsetWidth + "px" });
      box.append(old); motion.run(old, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: way ? `translateX(${way * -(p === stage ? 70 : 26)}px)` : "translateY(-6px)" }], motion.ease(170), { fill: "both" }).finished.then(() => old.remove(), () => old.remove());
    }
    w.step = step; w.shown = d.name; box.dataset.step = step;
    $b("h3").textContent = s.title; $b(".pchead p").textContent = s.text; if (!stays.includes(parts[1])) parts[1].innerHTML = s.extra || ""; if (!stays.includes(parts[2])) parts[2].innerHTML = s.acts;
    if (other) play(d);
    pager(); film?.still?.(); box.classList.toggle("over", box.scrollHeight > box.clientHeight + 1); box.scrollTop = 0;
    if (!h0) return;
    const h1 = box.offsetHeight; if (h1 !== h0) motion.run(box, [{ height: h0 + "px", overflow: "hidden" }, { height: h1 + "px", overflow: "hidden" }], motion.S.soft);
    for (const p of parts) if (!stays.includes(p)) motion.run(p, [{ opacity: 0, transform: way ? `translateX(${way * 26}px)` : "translateY(6px)" }, { opacity: 1, transform: "none" }], motion.S.soft);
    const dy = y0 - stage.offsetTop;      // the words above it take more or less room now
    if (!way && Math.abs(dy) > 1) motion.run(stage, [{ transform: `translateY(${dy}px)` }, { transform: "none" }], motion.S.soft);
    if (way) motion.run(stage, [{ opacity: 0, transform: `translate(${way * 70}px, ${dy}px)` }, { opacity: 1, transform: "none" }], motion.S.open);
    say([s.title, s.text].join(". "));
    ($b(".pcacts .primary") && !matchMedia("(pointer: coarse)").matches ? $b(".pcacts .primary") : box).focus({ preventScroll: true });
  }
  // several new ones: one after the other in the same card, with the arrows, the dots or a swipe
  function pager() {
    const p = w.box.querySelector(".pcpager"), n = w.queue.length, d = w.queue[w.i], twins = w.queue.filter((x) => x.kind === d.kind).length > 1;
    p.hidden = w.step !== "hello" || n < 2 && d.kind !== "clock";
    const id = twins || d.kind === "clock" ? `<span class="pcid" translate="no">${esc(sign(d))}</span>` : "", arrow = (k, t, path) => `<button type="button" class="pcarrow" data-pc="${k}" aria-label="${esc(t)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg></button>`;
    setHtml(p, id + (n > 1 ? `<span class="pcdotrow">${arrow("prev", L("Previous device"), "M14.5 6l-6 6 6 6")}<span role="img" aria-label="${esc(L("Device {0} of {1}", w.i + 1, n))}">${w.queue.map((_, k) => `<i class="${k === w.i ? "on" : ""}"></i>`).join("")}</span>${arrow("next", L("Next device"), "M9.5 6l6 6-6 6")}</span>` : ""));
  }
  function turn(way) { if (!more() || w.step !== "hello") return; w.i = (w.i + way + w.queue.length) % w.queue.length; go("hello", way); }

  async function pair() {
    const me = w, d = me.queue[me.i]; if (me.step === "pair") return;
    d.why = ""; d.sign = false; pairing = !me.example; go("pair"); const t0 = performance.now();
    let r = null;
    try {
      r = demo ? await new Promise((ok, no) => setTimeout(() => demo === "error" && !d.tried ? (d.tried = true, no(new Error(L("The device does not answer. Is it switched on?")))) : ok({ id: "demo", name: d.kind === "clock" ? d.title : `${kind(d).what()} 1` }), 2600))
        : await api("api/wreader/find/pair", { method: "POST", body: { name: d.name } });
    } catch (e) { d.why = tr(e.message); d.sign = d.kind === "clock" && !!d.ip; }
    const rest = 1500 - (performance.now() - t0); if (rest > 0) await new Promise((ok) => setTimeout(ok, rest));      // long enough to see what happens
    if (me.example && w !== me) return;      // the example was closed meanwhile
    if (r) { d.paired = r; list = list.filter((x) => x.name !== d.name); beep("place").catch(() => {}); if (!me.example) $("#wrAuto").innerHTML = ""; if (!demo) { drawWreaders(); refresh().catch(() => {}); } else if (!me.example) drawDevs(); }
    pairing = false;
    if (w !== me) { toast(r ? L("{0} is paired.", r.name) : d.why); if (!r) aside([d.name]); return; }      // closed meanwhile
    go(r ? "done" : "fail");
  }
  async function act(what) {
    if (!w) return; const d = w.queue[w.i];
    if (what === "pair") return pair();
    if (what === "prev" || what === "next") return turn(what === "prev" ? -1 : 1);
    if (what === "close") return dismiss();
    if (what === "test") return demo ? toast(L("Only a preview.")) : testClock(d.paired.id);
    if (what === "sign") { shut(true); return addNgClock("", d.ip); }
    const name = w.box.querySelector(".pcname input")?.value.trim();
    if (name && name !== d.paired?.name && !demo) try { await api(`api/wreader/${d.paired.id}`, { method: "PATCH", body: { name } }); d.paired.name = name; drawWreaders(); } catch (e) { return toast(tr(e.message)); }
    if (!w) return;
    if (what === "setup") { if (demo) return toast(L("Only a preview.")); shut(true); await refresh().catch(() => {}); return d.kind === "clock" ? drawWreaders().then(() => setupClock(d.paired.id)) : setupScale(d.paired.id); }
    if (what === "done") { const i = w.i; w.queue = w.queue.filter((x, k) => k !== i && list.some((l) => l.name === x.name)); if (!w.queue.length) return shut(); w.i = i % w.queue.length; go("hello", 1); }
  }
  const click = (e) => { const b = e.target.closest("[data-pc]"); if (b) act(b.dataset.pc); };
  // the card as an example in the news (demopair.js): two devices that are not there. The real ones wait until it is closed; false: a real one is being paired
  function example(over) {
    if (w || pairing) return false;
    const was = { list, demo }; clearTimeout(showT); demo = "two"; list = [DEMO.reader, DEMO.clock].map((d) => ({ ...d, ip: "", card: true }));
    open(list, 0, true, () => { ({ list, demo } = was); over?.(); }); w.example = true; return true;
  }
  // closed by the user: not again by itself, on no device
  function dismiss() {
    if (!w) return; const names = w.step === "done" ? w.queue.filter((d) => !d.paired).map((d) => d.name) : w.step === "pair" ? [] : w.queue.map((d) => d.name), hand = w.hand, own = w.example;
    shut(); if (!names.length || own) return;      // the example: nobody has to know, the server least of all
    aside(names); if (!hand) toast(L("You find it in the options under “Devices and connections”."));
  }
  function aside(names) {
    list = list.map((d) => names.includes(d.name) ? { ...d, card: false } : d);
    if (!demo) api("api/wreader/new/close", { method: "POST", body: { names } }).then((r) => take(r.devices)).catch(() => {});
  }
  function shut(now = false) {
    if (!w) return; const { win, box } = w;
    if (now || calmOn()) return win.close(null, now);
    const low = matchMedia("(max-width: 700px)").matches, y = new DOMMatrix(getComputedStyle(box).transform).m42;
    box.animate([{ transform: `translateY(${y}px)` }, { transform: low ? "translateY(calc(100% + 40px))" : `translateY(${y + 26}px) scale(.94)`, opacity: low ? 1 : 0 }], { duration: 240, easing: "cubic-bezier(.4,0,.8,.5)", fill: "forwards" });
    win.close();
  }
  // a finger takes it along: down and away, sideways to the next one
  function swipe(box) {
    let at = null;
    box.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse" || e.target.closest("button, input")) return; at = { x: e.clientX, y: e.clientY, t: e.timeStamp, id: e.pointerId, way: "" }; });
    box.addEventListener("pointermove", (e) => {
      if (!at || e.pointerId !== at.id || !w) return; const dx = e.clientX - at.x, dy = e.clientY - at.y;
      if (!at.way && Math.hypot(dx, dy) > 8) { at.way = Math.abs(dx) > Math.abs(dy) ? "x" : box.classList.contains("over") ? "-" : "y"; try { box.setPointerCapture(at.id); } catch (x) {} }
      if (at.way === "y") box.style.transform = `translateY(${dy > 0 ? dy : dy / 6}px)`;
      if (at.way === "x" && more() && w.step === "hello") box.querySelector(".pcstage").style.transform = `translateX(${dx * .6}px)`;
    });
    const up = (e) => {
      if (!at || e.pointerId !== at.id) return; const dx = e.clientX - at.x, dy = e.clientY - at.y, v = (at.way === "x" ? Math.abs(dx) : dy) / Math.max(1, e.timeStamp - at.t), way = at.way, stage = box.querySelector(".pcstage"); at = null;
      if (!w || !way) return;
      if (way === "y" && e.type === "pointerup" && (dy > 110 || dy > 30 && v > .5)) return dismiss();
      const go2 = way === "x" && e.type === "pointerup" && more() && w.step === "hello" && (Math.abs(dx) > 70 || Math.abs(dx) > 24 && v > .4), el = way === "y" ? box : stage, was = el.style.transform;
      el.style.transform = ""; if (go2) return turn(dx < 0 ? 1 : -1);
      if (was) motion.run(el, [{ transform: was }, { transform: "none" }], motion.S.snap);
    };
    box.addEventListener("pointerup", up); box.addEventListener("pointercancel", up);
  }

  // ---------------------------------------------------------- the same card in "What's new": it goes through its steps by itself, one device after the other
  function show(host) {
    const el = document.createElement("div"); el.className = "pairdlg pcshow"; el.inert = true; el.innerHTML = shell(); host.append(el);
    const $e = (q) => el.querySelector(q), acts = $e(".pcacts"), kinds = ["reader", "scale", "clock"], still = calmOn() || matchMedia("(prefers-reduced-motion: reduce)").matches;
    const dev = (k) => ({ ...DEMO[k], paired: { id: "", name: k === "clock" ? DEMO.clock.title : `${KIND[k].what()} 1` } });
    let i = 0, step = "", scn = null, t0 = 0, later = 0, seen = true, dead = false, raf = 0;
    const words = (d, st) => { const s = STEPS[st](d); $e("h3").textContent = s.title; $e(".pchead p").textContent = s.text; $e(".pcextra").innerHTML = s.extra || ""; acts.innerHTML = s.acts; $e(".pctwo")?.remove(); el.dataset.kind = d.kind; el.dataset.step = st; };
    // the tile and the topic both have it: the color gradients of the one that is hidden paint nothing, so only the one in sight has their names
    const own = () => document.querySelectorAll(".pcshow").forEach((x) => x.querySelectorAll("[id], [data-was]").forEach((y) => { const id = y.id || y.dataset.was; y.dataset.was = id; if (x === el ? el.offsetWidth : !el.offsetWidth && x.offsetWidth) y.id = id; else y.removeAttribute("id"); }));
    let high = 0; for (const k of kinds) for (const st of ["hello", "done"]) { words(dev(k), st); high = Math.max(high, el.offsetHeight); }      // so that it never leaves its picture
    const fit = () => { const W = host.clientWidth, H = host.clientHeight, tile = host.closest(".bnpic"); if (W) el.style.transform = tile ? `translateX(-50%) scale(${host.closest(".bn-top") ? Math.min(W / 404, H / 350) : W / 404})` : `translate(-50%, -50%) scale(${Math.min((H - 28) / high, (W - 24) / 392)})`; };
    const frame = (now) => { raf = 0; if (dead || !el.isConnected) return end(); if (!seen) return; scn.draw(Math.max(0, (now - t0) / 1000), step); if (!still) raf = requestAnimationFrame(frame); };
    const wake = () => { if (!raf && !dead && seen) raf = requestAnimationFrame(frame); };
    function go(st, next = false) {
      const h0 = el.offsetHeight, d = dev(kinds[i]); step = st; words(d, st);
      if (next) { scn?.end(); scn = scene[d.kind]($e(".pcdev")); own(); t0 = performance.now(); }
      if (still) { frame(t0 + 1500); return; }
      if (h0 && h0 !== el.offsetHeight) motion.run(el, [{ height: h0 + "px", overflow: "hidden" }, { height: el.offsetHeight + "px", overflow: "hidden" }], motion.S.soft);
      for (const q of [".pchead", ".pcextra", ".pcacts", next && high && ".pcstage"]) if (q) motion.run($e(q), [{ opacity: 0, transform: q === ".pcstage" ? "scale(.84)" : "translateY(6px)" }, { opacity: 1, transform: "none" }], motion.S.soft);
      wake();
      later = setTimeout(() => {
        if (dead || !el.isConnected) return end();
        if (st !== "hello") { if (st === "done") i = (i + 1) % kinds.length; return go(st === "pair" ? "done" : "hello", st === "done"); }
        acts.firstElementChild?.animate([{ transform: "none" }, { transform: "scale(.95)", filter: "brightness(1.25)", offset: .4 }, { transform: "none" }], { duration: 340, easing: "ease-out" });      // the tap
        later = setTimeout(() => go("pair"), 260);
      }, { hello: 3200, pair: 2000, done: 3600 }[st]);
    }
    const size = new ResizeObserver(fit), sight = new IntersectionObserver((es) => { const was = seen; seen = es.at(-1).isIntersecting; if (seen && !was) own(); wake(); }, { rootMargin: "80px" });
    function end() { if (dead) return; dead = true; clearTimeout(later); cancelAnimationFrame(raf); scn?.end(); size.disconnect(); sight.disconnect(); }
    size.observe(host); sight.observe(host); fit(); go("hello", true);
    return { fit, dispose: end };
  }

  setTimeout(beat, 1200);
  return { take, beat, show, example, rest: (ms = 8000) => { resting = performance.now() + ms; },
    // the scale said meanwhile whether it is calibrated
    heard: () => { if (w?.step === "done" && w.queue[w.i].kind === "scale" && scaleOf(w.queue[w.i].paired?.id)?.calibrated === true && w.box.querySelector("[data-pc=setup]")) go("done"); },
    found: () => list.map((d) => ({ name: d.name, what: kind(d).what(), sign: sign(d), ico: kind(d).ico })),
    open: (name) => { const i = list.findIndex((d) => d.name === name); if (i < 0 || w) return; closeWins(); open(list.slice(i, i + 1), 0, true); } };
})();
