// Strip: a spool is put on the PixxelScale
// No window: its card opens at the scan with what it is and where it belongs, then a part grows below the name that shows
// that the scale is weighing, and at last what is left. It folds up again by itself. A spool whose tag the scale has not
// read yet shows up in the card of the reader.
const weighing = (() => {
  const WAIT = 20000, UNDO = 10000;      // no weight until then: the part goes. So long "Undo" stays (server: scales.UNDO_S)
  let w = null, loose = null, own = false;      // w: { scale, sid, sp, el, step, g }. loose: a scale with a spool it has not read. own: it opened the card of the reader
  const was = {}, q = (s) => w?.el.querySelector(s);
  // somebody is busy with something that a card must not cover: only the short note then
  const busy = () => !!document.querySelector(".dlgwrap, #tour, .swzoom, #wizard:not([hidden])") || document.body.classList.contains("locked") || !!spoolPage || batch.active || audit.active || !!deliv || TIDY && TIDY_OPEN || SORT.on || selMode || !!pick
    || !!document.activeElement?.matches("input:not([type=checkbox]), textarea, select");
  const shown = () => panel?.kind === "spool" && panel.spool?.id === w?.sid;
  const tareOf = (s) => s.spool_g ?? SET().spool_g_default ?? 250, fullOf = (s) => s.weight_g || s.net_g || 1000;
  const calm = () => calmOn() || !w?.el.isConnected;

  function begin(scale, sp) {
    end(true);
    const el = document.createElement("div"); el.className = "wgl";
    el.innerHTML = `<div class="wglin"><div class="wglrow"><span class="wglring" aria-hidden="true"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="35"/><circle class="wglarc" cx="40" cy="40" r="35" pathLength="100"/></svg><span class="wglroll">${sw(sp, "lg")}</span></span>
      <div class="wgltext"><small></small><b></b><span class="sub"></span></div></div><div class="wglnote"></div></div><span class="vh" role="status"></span>`;
    w = { scale, sid: sp.id, sp, el, step: "", g: null, timers: [] };
    el.onclick = click; return w;
  }
  const later = (ms, f) => { const me = w; me.timers.push(setTimeout(() => { if (w === me) f(); }, ms)); };
  const say = (small, big, sub) => { q("small").textContent = small; if (big != null) q(".wgltext b").textContent = big; q(".wgltext .sub").innerHTML = sub; };
  // said aloud: only what came out, once, not the number while it runs (a moment later, when the part is in the page)
  const tell = (g) => later(350, () => { const t = (s) => q(s)?.textContent.trim() || "", ok = t(".wglok"); q(".vh").textContent = [`${t("small")} ${scaleKg(scaleOf(w.scale) || {}, Math.round(g))}`, t(".wgltext .sub").replace(ok, ""), ok, t(".wglnote p")].filter(Boolean).join(". "); });
  const step = (s) => { w.step = s; w.el.dataset.step = s; };
  // the number runs from what was shown to g, the ring with it
  function count(g, ms = 900) {
    const me = w, from = w.g ?? 0, c = scaleOf(w.scale) || {}, arc = q(".wglarc"), full = fullOf(w.sp), turn = w.turn = (w.turn || 0) + 1;
    const put = (v) => { me.g = v; me.el.querySelector(".wgltext b").textContent = scaleKg(c, Math.round(v)); };
    arc.style.strokeDashoffset = 100 - Math.max(0, Math.min(100, g * 100 / full));
    if (calm() || Math.abs(g - from) < 1) return put(g);
    const t0 = performance.now(), run = (t) => {
      if (me.turn !== turn) return;
      const x = Math.min(1, (t - t0) / ms); put(from + (g - from) * (1 - Math.pow(1 - x, 4))); if (x < 1) requestAnimationFrame(run);
    };
    requestAnimationFrame(run);
  }
  // the card carries it below the name; drawn anew the same part stays, with its number and its bar
  const hole = (sid) => (w?.sid === sid && w.in ? `<div class="wglhole"></div>` : "");
  const put = (root) => { const h = root.querySelector(".wglhole"); if (h && w) h.replaceWith(w.el); };
  const focused = () => (w?.el.contains(document.activeElement) ? document.activeElement : null);
  // it grows or shrinks to what is in it now
  function fit(change) {
    const el = w.el, h0 = el.isConnected ? el.offsetHeight : 0; el._fit?.cancel(); change?.(); if (!el.isConnected) return;
    const h1 = el.offsetHeight; if (calm() || h0 === h1) return;
    el._fit = el.animate([{ height: h0 + "px", ...(h0 ? {} : { marginTop: "0px", opacity: 0 }) }, { height: h1 + "px" }], motion.S.soft);
  }
  async function grow() {
    const me = w; await strip.settled(); if (w !== me || me.in || !shown()) return;
    me.in = true; const head = $("#panel .dhead"); if (!head) return;
    fit(() => head.after(me.el));
    if (!calm()) {      // the spool is put on, the ring starts to look for its weight
      q(".wglroll").animate([{ transform: "translateY(-30px) scale(.8)", opacity: 0 }, { opacity: 1, offset: .3 }, { transform: "none" }], { ...motion.S.fly, delay: 90, fill: "backwards" });
      q(".wgltext").animate([{ opacity: 0, transform: "translateX(-8px)" }, { opacity: 1, transform: "none" }], { ...motion.S.soft, delay: 150, fill: "backwards" });
    }
    if (strip.phone()) strip.el.host.scrollTo({ top: 0, behavior: calmOn() ? "auto" : "smooth" });
  }
  function end(now = false) {
    if (!w) return; const me = w, el = me.el; me.timers.forEach(clearTimeout); me.stop?.(); me.turn = -1; w = null;
    if (now || calmOn() || !el.isConnected) return el.remove();
    el._fit?.cancel(); el.inert = true;
    el.animate([{ height: el.offsetHeight + "px", opacity: 1 }, { opacity: 0, offset: .6 }, { height: "0px", marginTop: "0px", opacity: 0 }], { ...motion.S.close, fill: "both" }).finished.then(() => el.remove(), () => el.remove());
  }

  // the scan: the card with name and place is open already
  function scanned(id, sp) {
    loose = null; own = false; const c = scaleOf(id); if (!c) return;
    begin(id, sp); step("wait"); say(c.name || "PixxelScale", L("Weighing …"), esc(L("Leave the spool hanging for a moment.")));
    grow(); later(WAIT, () => { if (w.step === "wait") end(); });
    const me = w, t0 = Date.now(); let on = false;      // its weight every second, until it is steady
    me.stop = scaleWatch(id, (d) => {
      if (w !== me || me.step !== "wait" || !d) return;
      if (d.on) on = true; else if (on || me.g != null && d.grams < 30) return end();      // taken off too early, also between two looks
      if (d.grams >= 60) { if (me.g == null) fit(() => say(c.name || "PixxelScale", null, esc(L("Weighing …")))); count(Math.max(0, scaleStep(c, "rest", d.grams - tareOf(sp))), 800); }
      if (d.on && d.steady && Date.now() - t0 > 6000) quiet(scaleOf(id), d);
    });
  }
  // nothing was entered: it is the weight of a moment ago, or one that cannot be
  function quiet(c, d) {
    if (!c || c.spool !== w.sid || w.step !== "wait") return;
    const bad = { "too light": L("Lighter than its empty spool: check the empty spool weight of this filament, or zero the scale again."),
      "too heavy": L("Heavier than a full spool: zero the scale again, or check the weights of this filament."), empty: L("This spool is marked as empty, its weight was not taken.") }[c.why];
    const g = Math.max(0, scaleStep(c, "rest", d.grams - tareOf(w.sp)));
    if (c.pending) return result({ scale: c.id, state: c.pending.why, spool: w.sp, ...c.pending });
    w.stop?.(); step(bad ? "ask" : "done");
    fit(() => { say(L("Remaining"), null, `${Math.min(100, Math.round(g * 100 / fullOf(w.sp)))} %`); note(bad ? "warn" : "", bad || "", ""); });
    count(g); tell(g); later(bad ? 30000 : 5000, () => end());
  }
  const note = (cls, text, acts, bar = false) => { q(".wglnote").innerHTML = (text ? `<p class="${cls}">${icon(cls === "warn" ? "alert" : "info")}<span>${text}</span></p>` : "") + (acts ? `<div class="wglacts">${acts}</div>` : "") + (bar ? `<div class="wglbar"><i></i></div>` : ""); };
  const btn = (what, t, cls = "") => `<button type="button" class="${cls}" data-wg="${what}">${esc(t)}</button>`;

  function result(msg) {
    const used = msg.state === "used", heavy = msg.state === "heavier", taken = used || msg.state === "taken", diff = msg.before_g == null ? null : msg.rest_g - msg.before_g;
    w.stop?.(); w.timers.splice(0).forEach(clearTimeout); w.msg = msg; step(taken && !used ? "done" : "ask"); w.el.classList.toggle("warn", heavy || used); beep(taken && !used ? "weigh" : "note");
    const change = !diff ? "" : diff < 0 ? L("{0} less than before", gkg(-diff)) : L("{0} more than before", gkg(diff));
    fit(() => {
      say(L("Remaining"), null, `${msg.pct} %${change ? ` · <span class="${diff < 0 ? "wgdown" : "wgup"}">${esc(change)}</span>` : ""}${taken && !used ? `<span class="wglok"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>${esc(L("Taken into your stock"))}</span>` : ""}`);
      if (used) note("warn", `<b>${esc(L("Is the spool empty?"))}</b> ${esc(L("It weighs as much as the empty spool"))}.`, btn(msg.undo ? "undo" : "shut", L("Not empty")) + btn("gone", L("Mark as empty"), "primary"));
      else if (taken) note("", "", msg.undo ? btn("undo", L("Undo")) : "", !!msg.undo);
      else if (heavy) note("warn", `<b>${esc(L("Heavier than expected"))}</b> ${esc(L("In your stock: {0}. A spool only gets lighter: does it rub, or does something hang on it?", gkg(msg.before_g)))}`, btn("take", L("Take the weight")) + btn("keep", L("Keep the stock"), "primary"));
      else note("", `<b>${esc(L("Not in your stock yet"))}</b>${msg.before_g == null ? "" : " " + esc(L("In your stock: {0}.", gkg(msg.before_g)))}`, btn("keep", L("Don't take it")) + btn("take", L("Take it"), "primary"));
    });
    count(msg.rest_g); tell(msg.rest_g);
    if (!calm()) q(".wglring").animate([{ transform: "scale(1)" }, { transform: "scale(1.07)" }, { transform: "scale(1)" }], { ...motion.S.nudge, delay: 620 });
    if (!taken || used) return;
    const bar = q(".wglbar i"); if (!bar) return later(6000, () => end());
    const a = bar.animate([{ transform: "scaleX(1)" }, { transform: "scaleX(0)" }], { duration: UNDO, fill: "both" });      // paused while pointed at
    const me = w; a.finished.then(() => w === me && end(), () => {});
    me.el.onpointerenter = (e) => e.pointerType === "mouse" && a.pause(); me.el.onpointerleave = () => a.playState === "paused" && a.play();
  }
  async function click(e) {
    const b = e.target.closest("[data-wg]"); if (!b || !w) return; const me = w, what = b.dataset.wg;
    if (what === "shut") return end();
    if (what === "gone") { end(); try { await spoolAction(await api(`api/spools/${me.sid}`), "empty"); } catch (x) { toast(tr(x.message)); } return; }
    b.disabled = true; if (!await scaleWeight(me.scale, what, me.sid)) return void (b.disabled = false);
    if (w !== me) return;      // "taken" may have come over the line already
    if (what === "take") { if (me.msg.state !== "taken") result({ ...me.msg, state: "taken", undo: false }); } else end();
  }

  // its weight has come (live.js). false: a short note has to do
  async function weighed(msg) {
    if (!(w && w.sid === msg.spool.id && shown())) {
      if (w?.sid === msg.spool.id || busy()) return false;      // the card was closed meanwhile
      const sp = await api(`api/spools/${msg.spool.id}`); begin(msg.scale, sp); w.g = msg.before_g; showSpool(sp); grow();
    }
    result(msg); return true;
  }
  // the scales say something new: a spool without a tag that was read
  function live() {
    let l = null;
    for (const c of scales()) {
      const fresh = c.on && was[c.id] === false; was[c.id] = !!c.on;
      if (c.on && !c.spool && !c.at && c.popup !== false && scaleReady(c) && (fresh || loose?.id === c.id)) l = c;
    }
    const before = loose; loose = l; if (!l && !before) return;
    if (l && !before && !panel && !strip.want && !busy()) { own = true; if (strip.phone() || strip.folded()) return strip.openCard(SR_READER); }
    if (!l && own && strip.want === SR_READER) strip.closeCard(); if (!l) own = false;
    if (strip.shown === SR_READER) strip.draw(); if (!panel) paintPanel();
  }
  return { hole, put, focused, scanned, weighed, live, loose: () => loose, get now() { return w; } };
})();
