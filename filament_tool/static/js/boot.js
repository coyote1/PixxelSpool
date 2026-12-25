// The loading screen (index.html #boot, boot.css) and how it opens into the page
// ------------------------------------------------------------ start
// The icon flies to the logo in the header and is the logo from then on; the page behind settles at the same time. Where no header is in sight (sign-in, setup wizard) or without motion it only fades.
const BOOT_MS = 1300;
function bootDone() {
  const boot = $("#boot"), body = document.body;
  if (!boot || boot._done) return body.classList.remove("booting");
  boot._done = true;
  const go = () => {
    const logo = $("header img.logo"), word = $("header h1"), plain = calmOn() || document.hidden || body.classList.contains("locked") || wiz.open || !logo || !boot.animate;
    body.classList.remove("booting");
    const to = logo?.getBoundingClientRect();
    if (plain || !to.width || to.bottom < 0 || !logo.checkVisibility?.({ visibilityProperty: true })) return setTimeout(() => boot.remove(), 400);
    boot.classList.add("fly"); body.classList.add("landing");
    const badge = boot.querySelector(".booticon"), roll = boot.querySelector(".bootroll svg");
    const s = motion.S.page, how = { duration: s.duration, easing: s.easing, fill: "both" };
    const over = (el, r) => { const a = el.getBoundingClientRect(); return `translate(${r.left + r.width / 2 - a.left - a.width / 2}px, ${r.top + r.height / 2 - a.top - a.height / 2}px) scale(${r.height / a.height})`; };
    // the spool ends its turn on the way
    const m = new DOMMatrix(getComputedStyle(roll).transform), now = Math.atan2(m.b, m.a) * 180 / Math.PI;
    if (boot.getAnimations({ subtree: true }).every((a) => a.animationName !== "bootroll" || a.playState === "finished"))
      roll.animate([{ transform: `rotate(${now > 0 ? now - 360 : now}deg)` }, { transform: "rotate(-360deg)" }], how);
    boot.querySelector(".bootglow").animate([{ opacity: 0 }], { duration: 220, fill: "forwards" });
    boot.querySelector(".bootbg").animate([{ opacity: 1 }, { opacity: 0 }], { duration: 320, easing: "ease-out", fill: "forwards" });
    // the word has left below the icon (see leave) and comes back beside the logo, so the two never cross
    word?.animate([{ opacity: 0, transform: "translateX(-14px)" }, { opacity: 1, transform: "none" }], { duration: 380, delay: s.duration * .42, easing: s.easing, fill: "backwards" });
    const fly = badge.animate([{ transform: "none" }, { transform: over(badge, to) }], how);
    bootOpen(s);
    const land = () => { body.classList.remove("landing"); boot.remove(); };
    fly.finished.then(land, land);
  };
  // the word goes first, then the icon takes off: nothing stands there any more when the page appears
  const leave = () => {
    const name = boot.querySelector(".bootname"), t = setTimeout(go, 260);      // (not every browser ends an animation of a page nobody sees)
    if (calmOn() || document.hidden || !name.animate) { clearTimeout(t); return go(); }
    const a = name.animate([{ opacity: getComputedStyle(name).opacity, transform: "none" }, { opacity: 0, transform: "translateY(-5px) scale(.97)" }], { duration: 130, easing: "ease-out", fill: "forwards" });
    const on = () => { clearTimeout(t); go(); }; a.finished.then(on, on);
  };
  // the data can be there at once: the spool still rolls in all the way and stands for a moment, counted from when it was first seen
  const shown = +boot.querySelector(".booticon").getAnimations?.()[0]?.currentTime || 0, wait = calmOn() || document.hidden ? 0 : BOOT_MS - shown;
  if (wait > 0) setTimeout(leave, wait); else leave();
}
// the page settles into place, part after part: the strip from its side, the bars of the phone from below, the rest upwards
function bootOpen(s) {
  const how = (i) => ({ duration: s.duration + 90, easing: s.easing, delay: i * 35, fill: "backwards" });
  const from = (el, t, i = 0) => el?.checkVisibility?.() && el.animate([{ transform: t }, { transform: "none" }], how(i));
  from($("#strip"), "translateX(-40px)");
  from($("#stripbar"), "translateY(90px)"); from($("#tabbar"), "translateY(110px)", 1);
  let i = 0;
  for (const el of $("#" + view)?.children || []) { const r = el.getBoundingClientRect(); if (r.height && r.top < innerHeight) from(el, `translateY(${26 + i * 8}px)`, i++); }
}
