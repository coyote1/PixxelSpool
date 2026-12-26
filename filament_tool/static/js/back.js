// "Back" of the browser or the phone closes what lies open first, only then it leaves the page
// For every layer that opens, one step is put into the history (state.pxWin: how many below this one belong to layers).
// Closing takes none out again, that would come late and could meet a window that just opened: a step nothing belongs to
// any more is passed over when "back" reaches it.
const backSteps = (() => {
  let at = history.state?.pxWin || 0, busy = false;      // after a reload the steps are still there
  const open = () => [...document.querySelectorAll(".dlgwrap, .spage, .swzoom")].filter((w) => !w._gone).length
    + (document.body.classList.contains("navopen") || tour || wiz.open && wiz.again ? 1 : 0) + (strip.want || panel ? 1 : 0)
    + (document.querySelector("#bell")?.classList.contains("open") ? 1 : 0);
  function sync() {
    if (document.body.classList.contains("booting") || wiz.open && !wiz.again && !document.querySelector(".dlgwrap")) return;
    // a step put in without a tap is skipped by the browser on the way back, and with it the page: wait for the next tap
    if (navigator.userActivation && !navigator.userActivation.isActive) return;
    for (const n = open(); at < n;) history.pushState({ ...history.state, pxWin: ++at }, "");
  }
  addEventListener("popstate", (e) => {
    const was = at, to = e.state?.pxWin || 0; at = to;
    if (to >= was || busy) { busy = false; return; }      // forwards, or our own way out
    if (!open()) { busy = true; history.go(-(to + 1)); setTimeout(() => { busy = false; }, 400); return; }
    // the same as Escape, with everything the open layer does then
    document.activeElement?.blur?.();
    document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    setTimeout(sync, 250);      // one below it is still open, or it stays (a question before something is lost)
  });
  // layers come and go in the body itself, or by a class on it; the column is drawn after a click
  new MutationObserver(sync).observe(document.body, { childList: true, attributes: true, attributeFilter: ["class"] });
  document.addEventListener("click", () => setTimeout(sync, 60), true);
  return { sync, at: () => at };
})();
