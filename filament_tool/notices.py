"""Notifications (the bell): collect events with history and read/unread state.

Texts are stored as an English template plus arguments ({0}, {1} …) and translated in the browser.
Every notification has a key; the same key is never reported twice. New notifications are also sent as push.
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Optional

from . import db, push, settings

log = logging.getLogger(__name__)


def add(kind: str, key: str, title: str, args: Optional[list] = None, level: str = "info", link: str = "",
        push_too: bool = True, printer: str = "", more: Optional[list] = None, buttons: Optional[list] = None) -> bool:
    """Store a new notification. Returns False if the key already exists. push_too=False: only in the bell.
    printer: the push through Home Assistant shows what its camera sees now.
    more: what only the push says as well, buttons: below it on the phone, see push.notify."""
    with db.session() as conn:
        cur = conn.execute("INSERT OR IGNORE INTO notices (kind, key, level, title, args, link) VALUES (?, ?, ?, ?, ?, ?)",
                           (kind, key, level, title, json.dumps(args or [], ensure_ascii=False), link))
        new = cur.rowcount > 0
    if new and push_too:
        push.notify(kind, title, args, level, link, key, printer, more, buttons)
    if new:
        try:
            from . import clocks
            clocks.noticed(kind, key, args or [], level, link)
        except Exception:
            log.exception("clock notice")
    return new


def known(like: str) -> bool:
    """Is there a notice whose key looks like this (SQL LIKE)?"""
    with db.session() as conn:
        return conn.execute("SELECT 1 FROM notices WHERE key LIKE ? LIMIT 1", (like,)).fetchone() is not None


def remember(kind: str, key: str, title: str, args: Optional[list] = None) -> bool:
    """DRU-9: note an event only to know it later (also after a restart), not shown in the bell. False if it was
    noted before."""
    with db.session() as conn:
        cur = conn.execute("INSERT OR IGNORE INTO notices (kind, key, title, args, read, hidden) VALUES (?, ?, ?, ?, 1, 1)",
                           (kind, key, title, json.dumps(args or [], ensure_ascii=False)))
        return cur.rowcount > 0


def listing(limit: int = 60) -> dict:
    with db.session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM notices WHERE hidden = 0 ORDER BY id DESC LIMIT ?", (limit,))]
        unread = conn.execute("SELECT COUNT(*) FROM notices WHERE read = 0 AND hidden = 0").fetchone()[0]
    for r in rows:
        try:
            r["args"] = json.loads(r["args"] or "[]")
        except ValueError:
            r["args"] = []
    return {"unread": unread, "items": rows}


# ---------------------------------------------------------------- messages of the printers, switched off one by one
MSG_SHOWN = 10
MSG_DAYS = 7         # ... and how often each one came in this many days


def muted() -> set:
    with db.session() as conn:
        return {r["ecode"] for r in conn.execute("SELECT ecode FROM printer_msgs WHERE off = 1")}


def hidden(pid: str) -> set:
    """Messages of this printer that are hidden until the printer takes them back."""
    with db.session() as conn:
        return {r["ecode"] for r in conn.execute("SELECT ecode FROM printer_msgs_hidden WHERE printer = ?", (pid,))}


def set_hidden(pid: str, ecode: str, on: bool) -> None:
    with db.session() as conn:
        if on:
            conn.execute("INSERT OR IGNORE INTO printer_msgs_hidden (printer, ecode) VALUES (?, ?)", (pid, ecode))
        else:
            conn.execute("DELETE FROM printer_msgs_hidden WHERE printer = ? AND ecode = ?", (pid, ecode))


def saw_message(m: dict, dev: str, pid: str, first: bool = False) -> None:
    """A printer shows this message (hms.decode): remembered with its time, so it can be switched off later.
    first: PixxelSpool just started, the message may be the one it already noted before."""
    with db.session() as conn:
        _seed_messages(conn)
        if first and conn.execute("SELECT 1 FROM printer_msgs WHERE ecode = ?", (m["ecode"],)).fetchone():
            return
        old = conn.execute("SELECT * FROM printer_msgs WHERE ecode = ?", (m["ecode"],)).fetchone()
        days, today = _msg_days(conn, old) if old else {}, time.strftime("%Y-%m-%d")
        days[today] = days.get(today, 0) + 1
        conn.execute("INSERT INTO printer_msgs (ecode, dev, printer, level, text, days) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(ecode) DO UPDATE SET "
                     "days = excluded.days, dev = excluded.dev, printer = excluded.printer, level = excluded.level, n = n + 1, last = datetime('now', 'localtime'), "
                     "text = CASE WHEN excluded.text != '' THEN excluded.text ELSE text END", (m["ecode"], dev, pid, m["level"], m["text"], json.dumps(days)))


def _msg_days(conn, r) -> dict:
    """How often this message came on each of the last MSG_DAYS days: {"2026-12-18": 3}. Noted before it was counted per
    day: taken from the bell."""
    since = time.strftime("%Y-%m-%d", time.localtime(time.time() - (MSG_DAYS - 1) * 86400))
    try:
        days = json.loads(r["days"] or "null")
    except ValueError:
        days = None
    if not isinstance(days, dict):
        days = {x["d"]: x["n"] for x in conn.execute("SELECT substr(ts, 1, 10) AS d, COUNT(*) AS n FROM notices WHERE key LIKE 'hms:%' "
                                                     "AND key LIKE ? GROUP BY d", ("%:" + r["ecode"],))} or {r["last"][:10]: 1}
    return {d: n for d, n in days.items() if d >= since}


def _seed_messages(conn) -> None:
    """The first time: the messages the bell still knows from before this list existed."""
    if conn.execute("SELECT 1 FROM printer_msgs LIMIT 1").fetchone():
        return
    for r in conn.execute("SELECT key, ts, level, args, link FROM notices WHERE key LIKE 'hms:%' ORDER BY id").fetchall():
        ecode, dev = r["key"].rsplit(":", 1)[-1], (re.findall(r"[?&]d=(\w+)", r["link"]) or [""])[0]
        try:
            a = json.loads(r["args"] or "[]")
        except ValueError:
            a = []
        text = a[1] if len(a) > 1 and " " in str(a[1]) else ""      # a code without a text has the printer's name there
        conn.execute("INSERT INTO printer_msgs (ecode, dev, level, text, last) VALUES (?, ?, ?, ?, ?) ON CONFLICT(ecode) DO UPDATE SET "
                     "n = n + 1, last = excluded.last", (ecode, dev, r["level"], text, r["ts"]))


def messages() -> list:
    """The last MSG_SHOWN messages of the printers, newest first, then every one that is switched off, however old."""
    from . import hms
    with db.session() as conn:
        _seed_messages(conn)
        rows = [{**dict(r), "week": sum(_msg_days(conn, r).values())}
                for r in conn.execute("SELECT * FROM printer_msgs ORDER BY last DESC, rowid DESC").fetchall()]
    rows = [r for r in rows if not (r["dev"] and hms.for_tool(r["ecode"], r["dev"]))]
    rows = [r for r in rows if not r["off"]][:MSG_SHOWN] + [r for r in rows if r["off"]]
    lang = settings.lang()
    return [{"ecode": r["ecode"], "code": "_".join(r["ecode"][i:i + 4] for i in range(0, len(r["ecode"]), 4)), "last": r["last"],
             "n": r["n"], "week": r["week"], "level": r["level"], "printer": r["printer"], "off": bool(r["off"]), "area": hms.AREA.get(r["ecode"][:2], ""),
             "text": (hms.text_of(r["ecode"], r["dev"], lang) if r["dev"] else "") or r["text"]}
            for r in rows]


def set_muted(ecode: str, off: bool) -> bool:
    with db.session() as conn:
        return conn.execute("UPDATE printer_msgs SET off = ? WHERE ecode = ?", (int(off), ecode)).rowcount > 0


def unread() -> dict:
    with db.session() as conn:
        n = conn.execute("SELECT COUNT(*) FROM notices WHERE read = 0 AND hidden = 0").fetchone()[0]
        last = conn.execute("SELECT MAX(id) FROM notices WHERE hidden = 0").fetchone()[0] or 0
    return {"unread": n, "last": last}


def mark_read(ids: Optional[list] = None) -> None:
    with db.session() as conn:
        if ids:
            q = ",".join("?" * len(ids))
            conn.execute(f"UPDATE notices SET read = 1 WHERE id IN ({q})", [int(i) for i in ids])
        else:
            conn.execute("UPDATE notices SET read = 1 WHERE read = 0")


def hide(notice_id: int) -> None:
    """Hide one notification. Its key stays, so the same event does not come back."""
    with db.session() as conn:
        conn.execute("UPDATE notices SET read = 1, hidden = 1 WHERE id = ?", (notice_id,))


def hide_key(key: str) -> None:
    """Hide the notification with this key (it is done), if there is one."""
    with db.session() as conn:
        conn.execute("UPDATE notices SET read = 1, hidden = 1 WHERE key = ?", (key,))


def clear() -> None:
    """Hide everything. Keys are remembered so nothing pops up again right away."""
    with db.session() as conn:
        conn.execute("UPDATE notices SET read = 1, hidden = 1")


BACK = "Back in its slot"      # the button below a message, on the phone and the watch


def back_button(conn, spool_id: int) -> list:
    """The button of a message about a spool that came out of the AMS. Its name says which time it came out:
    an old message on a phone does nothing once the spool was put back and used again."""
    r = conn.execute("SELECT MAX(id) FROM events WHERE spool_id = ? AND action = 'from_ams'", (spool_id,)).fetchone()
    return [(f"PIXXELSPOOL_BACK_{spool_id}_{r[0]}", BACK)] if r and r[0] else []
