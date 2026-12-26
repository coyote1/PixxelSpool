// "Preview" of the messages that can be answered, in the news: a phone and a watch, drawn here, show the two messages that have
// buttons (taps.py) with the words the server sends. The message on the phone is held (from the keyboard: Enter), then its
// buttons are there; on the watch they are below it from the start. A tap answers on both, as in real life. Nothing is sent.
function openDemoPush() {
  const at = new Date(); at.setHours(at.getHours() + 2, 0, 0, 0); const time = fmtTime(at), job = L("Small rocket"), spool = `PLA Basic ${L("Red")}`, PLACE = "B-2-3", HOLD = 420;
  // headline and text of a message, parted as in push.py
  const parts = (t) => { const i = t.indexOf(": "); return i < 0 ? [t, ""] : [t.slice(0, i).trim(), t.slice(i + 2)]; };
  const MSGS = [
    { text: parts(L("Planned for {1}: {0}. Is the build plate empty?", job, time)), pic: true, acts: [L("It is empty")], then: parts(L("Confirmed. Starts at {1}: {0}", job, time)), says: L("Answered. The print starts at the time you set.") },
    { text: parts(L("Taken out of the AMS: {0} goes back to slot {1}", spool, unbroken(PLACE))), acts: [L("Back in its slot"), L("All {0} put back", 3)], then: null, says: L("Answered. The message is gone, and PixxelSpool knows that the spool is back.") },
  ];
  let no = 0, step = "wait", timer = 0, press = 0, short = 0;
  const app = `<img src="static/icon-180.png" alt="">`, pic = `<svg class="pdpic" viewBox="0 0 280 168" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><path fill="#22252f" d="M0 0h280v168H0z"/><path fill="#2e323f" d="M34 0h212v92H34z"/><path fill="#171921" d="M34 0 0 0v168l34-76zM246 0h34v168l-34-76z"/><path fill="#fff" fill-opacity=".85" d="M70 7h140v4H70z"/><path fill="#8d7a55" d="M66 88h148l40 62H26z"/><path fill="#b39c6c" d="M69 90h142l34 55H35z"/><path stroke="#fff" stroke-opacity=".2" fill="none" d="M61 103h158M52 117h176M44 131h192M104 90l-17 55M140 90v55M176 90l17 55"/><path fill="#0f1016" d="M26 150h228v7H26zM58 26h164v9H58zM124 20h32v26l-10 12h-12l-10-12z"/></svg>`;
  const words = ([h, t]) => `<span class="pdtx"><b>${esc(h)}</b><span>${esc(t)}</span></span>`, now = new Date();
  const win = ordSheet(L("Answer right in the message"), "", `<p class="demotag">${esc(L("Example, nothing is saved"))}</p><p class="sub pdsay" role="status"></p>
    <div class="pdstage"><div class="pdphone"><i class="pdcam"></i><div class="pdclock" aria-hidden="true"><small>${esc(now.toLocaleDateString(LANG, { weekday: "long", day: "numeric", month: "long" }))}</small><b>${esc(fmtTime(now))}</b></div><i class="pddim"></i><div class="pdhost" data-pd="phone"></div></div>
      <div class="pdwatch"><i class="pdband"></i><i class="pdband"></i><i class="pdcrown"></i><div class="pdface"><b class="pdtime" aria-hidden="true">${esc(fmtTime(now))}</b><div class="pdhost" data-pd="watch"></div></div></div></div>`, `<button type="button" data-pdnext>${esc(L("Show another message"))}</button>`, "pushdemo");
  const $w = (q) => win.box.querySelector(q), phone = $w('[data-pd="phone"]'), watch = $w('[data-pd="watch"]'), next = $w("[data-pdnext]");
  const tell = (t) => { $w(".pdsay").textContent = t; };
  const come = (el, y = -26) => { if (!el) return; motion.run(el, [{ transform: `translateY(${y}px) scale(.94)` }, { transform: "none" }], motion.C.open); motion.run(el, [{ opacity: 0 }, { opacity: 1 }], motion.ease(180)); };
  const acts = (m) => m.acts.map((a) => `<button type="button" data-pdact>${esc(a)}</button>`).join("");
  const arrive = () => {
    const m = MSGS[no]; step = "there"; short = 0; win.box.classList.remove("open");
    phone.innerHTML = `<button type="button" class="pdmsg" data-pdmsg>${app}${words(m.text)}${m.pic ? pic : ""}</button>`;
    watch.innerHTML = `<div class="pdmsg">${app}${words(m.text)}</div>${acts(m)}`;
    come(phone.firstElementChild); [...watch.children].forEach((e) => come(e, 18)); tell(L("Hold the message on the phone, or tap a button on the watch."));
  };
  const unfold = () => {
    if (step !== "there") return; const m = MSGS[no], had = phone.contains(document.activeElement); step = "open"; clearTimeout(press); win.box.classList.add("open");
    phone.innerHTML = `<div class="pdmsg pdbig">${m.pic ? pic : ""}<span class="pdrow">${app}${words(m.text)}</span></div><div class="pdacts">${acts(m)}</div>`;
    come(phone.firstElementChild, 0); come(phone.lastElementChild, -16); tell(L("Now tap an answer."));
    if (had) phone.querySelector("button").focus({ preventScroll: true });
  };
  const answer = () => {
    if (!["there", "open"].includes(step)) return; const m = MSGS[no], had = win.box.contains(document.activeElement); step = "done"; clearTimeout(press); win.box.classList.remove("open");
    const done = `<span class="pdok">${icon("tick")}</span>`;
    phone.innerHTML = m.then ? `<div class="pdmsg">${app}${words(m.then)}</div>` : ""; watch.innerHTML = m.then ? `<div class="pdmsg">${done}${words(m.then)}</div>` : done;
    come(phone.firstElementChild); come(watch.firstElementChild, 0); tell(m.says); next.classList.add("primary"); if (had) next.focus({ preventScroll: true });
  };
  const start = () => { step = "wait"; next.classList.remove("primary"); phone.innerHTML = watch.innerHTML = ""; tell(L("A message is on its way.")); clearTimeout(timer); timer = setTimeout(arrive, calmOn() ? 0 : 900); };
  const let_go = () => { clearTimeout(press); phone.querySelector(".pdmsg")?.classList.remove("held"); };
  phone.addEventListener("pointerdown", (e) => { const m = e.target.closest("[data-pdmsg]"); if (!m || e.button) return; m.classList.add("held"); clearTimeout(press); press = setTimeout(unfold, HOLD); });
  for (const e of ["pointerup", "pointercancel", "pointerleave"]) phone.addEventListener(e, let_go);
  phone.addEventListener("contextmenu", (e) => e.preventDefault());
  win.box.addEventListener("click", (e) => {
    if (e.target.closest("[data-pdnext]")) { no = (no + 1) % MSGS.length; return start(); }
    if (e.target.closest("[data-pdact]")) return answer();
    // let go too early: said once, the second time it opens all the same
    if (e.target.closest("[data-pdmsg]")) { if (!e.detail || short++) unfold(); else tell(L("Hold it a little longer.")); }
  });
  win.then(() => { clearTimeout(timer); clearTimeout(press); }); start();
}
(window.NEWS_DEMOS ||= {}).push = openDemoPush;
