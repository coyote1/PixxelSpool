#!/usr/bin/env python3
"""Who sees which message after the start: checks the conditions of filament_tool/news.py with made-up messages.

    python3 tools/dev/news_test.py
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from filament_tool import news  # noqa: E402
from filament_tool.updater import _ver  # noqa: E402

BASE = {"version": "1.4.0", "since": "1.4.0", "first_version": "", "prev_version": "1.3.1", "setup_done": True, "today": date(2027, 2, 10),
        "seen": [], "device_seen": [], "host": "pi", "models": ["H2C"], "facts": {"printer", "orders"}}
A = {"id": "a", "version": "1.4.0", "title": "A"}
R = {"id": "r14", "version": "1.4.0", "release": True}
R0 = {"id": "r131", "version": "1.3.1", "release": True}
bad = 0


def t(what, want, items, notes="", **facts):
    global bad
    n = news.pick({**BASE, **facts}, _ver, notes, items)
    ok = (n or {}).get("id") == want
    bad += not ok
    print("ok  " if ok else "FAIL", what, "" if ok else f"-> {n}")


t("everyone", "a", [A])
t("not before the setup is finished", None, [A], setup_done=False)
t("already seen", None, [A], seen=["a"])
t("once per device: seen on another one", "a", [{**A, "once": "device"}], seen=["a"])
t("once per device: seen on this one", None, [{**A, "once": "device"}], device_seen=["a"])
t("a later version brings it (went back to an older one)", None, [{**A, "version": "1.4.1"}])
UP, NEW = {**A, "who": "update"}, {**A, "who": "new"}
t("update: from before it was remembered", "a", [UP])
t("update: set up with an older version", "a", [UP], first_version="1.3.1-beta.1")
t("update: new installation", None, [UP], first_version="1.4.0")
t("new: new installation", "a", [NEW], first_version="1.4.0")
t("new: updated", None, [NEW], first_version="1.3.1")
t("new: from before it was remembered", None, [NEW])
CF = {**A, "came_from": ["1.2.0", "1.3.1"]}
t("came_from: below the second version", "a", [CF], prev_version="1.3.0")
t("came_from: the second version itself", None, [CF], prev_version="1.3.1")
t("came_from: an alpha of the second version", "a", [CF], prev_version="1.3.1-alpha.1")
t("came_from: older than the first version", None, [CF], prev_version="1.1.0")
t("came_from: never updated", None, [CF], prev_version="")
D = {**A, "start": "2027-02-01", "end": "2027-02-28"}
for day, want in ((date(2027, 1, 31), None), (date(2027, 2, 1), "a"), (date(2027, 2, 28), "a"), (date(2027, 3, 1), None)):
    t(f"period: {day}", want, [D], today=day)
t("host fits", "a", [{**A, "hosts": ["pi", "haapp"]}])
t("host does not fit", None, [{**A, "hosts": ["haapp"]}])
t("model fits", "a", [{**A, "models": ["H2C", "H3C"]}])
t("model does not fit", None, [{**A, "models": ["H3C"]}])
t("needs orders", "a", [{**A, "needs": ["orders"]}])
t("needs Home Assistant", None, [{**A, "needs": ["orders", "ha"]}])
t("needs no Home Assistant", "a", [{**A, "needs": ["!ha"]}])
t("release after an update, before the other ones", "r14", [A, R], "notes", since="1.3.1")
t("release: skipped one, the newest comes", "r14", [R, R0], "notes", since="1.3.0-beta.1")
t("release: device is new here", None, [R], since="")
t("release: seen", None, [R], since="1.4.0")
t("plain changelog first, the rest at the next start", None, [A], "notes", since="1.3.1")
t("one at a time, in the order of the list", "a", [A, {**A, "id": "b"}])
t("then the next one", "b", [A, {**A, "id": "b"}], seen=["a"])
H = {"id": "h", "version": "1.4.0", "scene": "year", "year": 2025, "end": "2027-02-10"}
t("greeting before the release", "h", [R, A, H], "notes", since="1.3.1")
t("greeting seen: the release follows", "r14", [R, A, H], "notes", since="1.3.1", seen=["h"])
t("greeting: the day after its last one", "r14", [R, A, H], "notes", since="1.3.1", today=date(2027, 2, 11))
H2 = {"id": "h2", "version": "1.4.0", "scene": "year", "year": 2026}
t("two greetings: the first in the list", "h", [R, A, H, H2], "notes", since="1.3.1")
t("two greetings: not one right after the other", "r14", [R, A, H, H2], "notes", since="1.3.1", seen=["h"], greeted=True)
t("two greetings: nothing else is due", None, [H2], greeted=True)
t("two greetings: the second one at the next start", "h2", [A, H, H2], seen=["h"])
s = news.shown({**R, "tiles": [{"icon": "home", "title": "x", "text": "y", "needs": ["ha"]}, {"icon": "box", "title": "x", "text": "y"}]}, BASE, _ver)
ok = len(s["tiles"]) == 1 and "needs" not in s["tiles"][0]
bad += not ok
print("ok  " if ok else "FAIL", "tiles that do not fit are left out")
B = {**R, "tiles": [{"icon": "box", "title": "x", "text": "y", "below": "1.3.1-alpha.1"}]}
for since, want in (("1.3.0-beta.1", 1), ("1.3.1-alpha.1", 0), ("1.3.1", 0), ("", 1)):
    ok = len(news.shown(B, {**BASE, "since": since}, _ver)["tiles"]) == want
    bad += not ok
    print("ok  " if ok else "FAIL", f"tile below 1.3.1-alpha.1 for someone from {since or '(opened by hand)'}")
sys.exit(1 if bad else 0)
