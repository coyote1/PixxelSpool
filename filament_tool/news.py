"""Messages that open after the start: what a release brings, notes about a printer model, questions to everyone.

All of them are in NEWS below, each with its conditions. The server picks the one that is due (pick), the window is
drawn by app.js (newsWindow). At most one opens per start; while the setup assistant, the tour or another window is
open, it waits. Texts are English and translated in locales/*.json like all others.

    python3 tools/news.py           # checks the list: dates, icons, places, translations, and names what has run out

An entry:
    id          unique and never used again: it is how PixxelSpool remembers that the message was seen
                (seen: closed with its button. Who leaves through a tile gets it again at the next start)
    version     the version that brings the message. It also decides who is "new" and who has updated
    release     True: what's new in this version, in place of the plain changelog. Comes once on every device that has
                used an older version; of several releases that were skipped only the newest comes
    title, text the headline and one or two sentences
    tiles       [{"icon", "title", "text", "more", "go", "size", "needs", "below"}], icon: a name from ICONS in app.js,
                more: two or three sentences, shown in the window when the tile is tapped, with a button to `go`,
                size: "" | "big" | "wide" (a row holds three small ones, big counts as two), below: "1.3.1-alpha.1":
                only for those who come from a version before this one, because the others know it already
    scene       "tree": a greeting with this animated picture on top (xmasScene in app.js), `lines` are its further
                paragraphs ([words] link to PixxelSpool on GitHub, [words](wish) to the form for a wish). It comes on its own before everything else, what's new follows right after it
                (if there is nothing new to show, for example on a new installation, its button says "Let's go")
                "year": the same with fireworks (yearScene), which write the year after `year`, and the numbers so far
                (nobody has used PixxelSpool for a whole year yet) when anything was printed.
                Two greetings never follow each other: the second one waits for the next start
    button      {"label", "go"} or {"label", "mail": subject}; go: the id of a section in Options, or "view:stats"

Conditions, all optional, all have to be met:
    who         "update": only installations that were set up before this version
                "new": only installations set up with this version or a later one
    came_from   ["1.0.0", "1.2.0"]: the version before the last update, from the first one up to below the second one
    start, end  "2027-01-15": first and last day
    hosts       ["haapp", "docker", "pi", "windows", "mac"]: where PixxelSpool runs (host.KIND)
    models      ["H3C"]: one of these printers is set up
    needs       ["orders", "!ha"]: what is in use, with ! what is not (the names are in FACTS)
    once        "device": once on every device. Without it: once for the installation, on whichever device is first

To look at a message without meeting its conditions: open PixxelSpool with ?news=<id>. That does not count as seen.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

FACTS = ("printer", "ha", "orders", "reader", "control")     # main._news_facts fills them in

NEWS = [
    {"id": "xmas-2026", "version": "1.4.0-beta.1", "end": "2027-01-01", "scene": "tree",
     "title": "Happy holidays!",
     "text": "What a start: PixxelSpool has already been downloaded more than 200 times. Thank you all for being part of it!",
     "lines": ["PixxelSpool is a hobby project, and your ideas keep making it better. What's still missing? Put it on the [wish list on GitHub](wish). Not everything happens right away, so thank you for your patience!",
               "The tree already has its star. PixxelSpool is still collecting some [on GitHub]. 😉",
               "All the best to you and your loved ones, and a happy new year!"],
     "button": {"label": "See what's new"}},
    {"id": "year-2026", "version": "1.4.0-beta.1", "start": "2026-12-31", "end": "2027-01-04", "scene": "year", "year": 2026,
     "title": "Here's to a great 2027!",
     "text": "2026 is printed. Thank you for being part of PixxelSpool!",
     "lines": ["Have fun printing in the new year!"],
     "button": {"label": "Let's go"}},
    {"id": "1.4.0-beta.1", "version": "1.4.0-beta.1", "release": True,
     "text": "Orders and invoices are the focus this time.",
     "tiles": [
         {"icon": "file", "title": "PixxelSpool reads your invoices", "size": "big", "go": "ordertool",
          "text": "Add the PDF from Bambu Lab: shipping, credits and the real price end up on every spool.",
          "more": ["Works for new orders, for recorded ones, and to add a past order.",
                   "Shipping, credits and gifts are shared out over the spools.",
                   "The PDF stays with the order. At the end of the year you download all receipts together."]},
         {"icon": "lock", "title": "More secure",
          "text": "Gaps in sign-in, files and backups are closed.",
          "more": ["Crafted print files, invoices and backups can no longer bring the app down.",
                   "The lock after wrong passwords can no longer be bypassed.",
                   "Signing out also ends connections that are still open."]},
         {"icon": "cash", "title": "Purchases from other shops", "go": "ordertool",
          "text": "With spools, other items and the receipt.",
          "more": ["Record what you bought elsewhere and pick the spools from your storage.",
                   "Other items such as tools or spare parts go in the same purchase.",
                   "PixxelSpool fills in what it recognizes on the receipt. Any other receipt can be kept all the same."]},
         {"icon": "truck", "title": "Suppliers", "go": "suptool",
          "text": "With website, carrier and everything you bought there.",
          "more": ["One entry per shop with website, usual carrier and a note.",
                   "See all purchases and what you have spent there.",
                   "The carrier is suggested when you record a parcel."]},
         {"icon": "wrench", "title": "Spare parts", "go": "parttool",
          "text": "Counts print hours and tells you when one is due.",
          "more": ["Nozzles, plates, fans and more, with stock, minimum and price.",
                   "Mount a part on a printer and it counts the print hours.",
                   "The bell tells you when a part is due or running low."]},
         {"icon": "home", "title": "PixxelSpool in Home Assistant", "size": "big", "go": "haouttool", "below": "1.3.1-alpha.1",
          "text": "Printers, spools and the print queue as entities, for your dashboards and automations.",
          "more": ["Install the integration from the Marketplace and pair it once with a code.",
                   "You choose which entities appear.",
                   "Events for your automations, for example when a print is finished."]},
         {"icon": "list", "title": "Print queue", "go": "view:print", "below": "1.3.1-alpha.1",
          "text": "Collect print files and print them one after the other.",
          "more": ["PixxelSpool says which printer a print fits on, and why if none does.",
                   "With advanced control on, you start the next print from here."]},
     ]},
    # printer models just out and not tried with PixxelSpool yet (by the last day they should work)
    *({"id": f"model-{m}", "version": "1.3.0-beta.1", "models": [m], "end": "2027-06-12", "title": f"New printer: {m}",
       "text": "This is a new model with new functions and has not been tested with PixxelSpool yet. Most things should work, but something may not yet. If you notice anything, write us an email: we will get back to you and improve it together.",
       "button": {"label": "Write an email", "mail": f"PixxelSpool – {m}"}} for m in ("H3C", "P3C")),
]


def _day(s) -> Optional[date]:
    try:
        return date.fromisoformat(str(s))
    except ValueError:
        return None


def applies(n: dict, c: dict, ver) -> bool:
    """Is this message due? c: the facts of this installation and of the device that asks (see pick)."""
    v = ver(n["version"])
    if not c["setup_done"] or v > ver(c["version"]):
        return False
    if (n.get("start") and c["today"] < _day(n["start"])) or (n.get("end") and c["today"] > _day(n["end"])):
        return False
    if n.get("release"):
        since = ver(c["since"])
        if not since or since >= v:         # a device that is new here has nothing to catch up on
            return False
    elif n["id"] in (c["device_seen"] if n.get("once") == "device" else c["seen"]):
        return False
    first = ver(c["first_version"])         # empty for installations from before this was remembered: those have updated
    is_new = bool(first and first >= v)
    if (n.get("who") == "update" and is_new) or (n.get("who") == "new" and not is_new):
        return False
    if n.get("came_from"):
        low, below = n["came_from"]
        prev = ver(c["prev_version"])
        if not prev or not ver(low) <= prev < ver(below):
            return False
    if n.get("hosts") and c["host"] not in n["hosts"]:
        return False
    if n.get("models") and not set(n["models"]) & set(c["models"]):
        return False
    return _needs(n, c)


def _needs(n: dict, c: dict) -> bool:
    return all((f[1:] not in c["facts"]) if f.startswith("!") else (f in c["facts"]) for f in n.get("needs") or [])


def pick(c: dict, ver, notes: str = "", items: Optional[list] = None) -> Optional[dict]:
    """The one message that is due now, or None. After an update what's new comes first (as tiles, or the plain
    changelog `notes` when the version has no entry here), only a greeting (scene) is shown before it; everything else waits for the next start, in the order of
    the list. c: version, since (what the device saw last), first_version, prev_version, setup_done, today, seen,
    device_seen, host, models, facts."""
    due = [n for n in (NEWS if items is None else items) if applies(n, c, ver)]
    hello = None if c.get("greeted") else next((n for n in due if n.get("scene")), None)
    if hello:
        return hello
    due = [n for n in due if not n.get("scene")]
    rel = [n for n in due if n.get("release")]
    if rel:
        return max(rel, key=lambda n: ver(n["version"]))
    return None if notes else next(iter(due), None)


def find(nid: str, version: str, ver) -> Optional[dict]:
    """A message by its id, whatever its conditions say; "latest": the newest release note up to the running version."""
    if nid == "latest":
        rel = [n for n in NEWS if n.get("release") and ver(n["version"]) <= ver(version)]
        return max(rel, key=lambda n: ver(n["version"])) if rel else None
    return next((n for n in NEWS if n["id"] == nid), None)


def shown(n: dict, c: dict, ver) -> dict:
    """What the browser needs of it: without the conditions, and without tiles that do not fit this installation."""
    out = {k: n[k] for k in ("id", "version", "release", "title", "text", "lines", "scene", "button", "once") if n.get(k)}
    since = ver(c["since"])         # none when the message is opened by hand: then with all tiles
    out["tiles"] = [{k: t[k] for k in ("icon", "title", "text", "more", "go", "size") if t.get(k)} for t in n.get("tiles") or []
                    if _needs(t, c) and not (t.get("below") and since and since >= ver(t["below"]))]
    return out
