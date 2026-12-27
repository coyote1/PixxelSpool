"""Star and tags of prints: what you mark in Jobs › Prints to find it again.

A mark belongs to the print file (its id in the print archive), so every print of that file shows it, also when the file
is no longer kept; a print without a file has its own ("print:<id>"). The tags themselves are a list of their own
(Options › Print archive): one that is deleted there disappears everywhere.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Optional

from .logic import InventoryError

MAX_TAGS, MAX_NAME = 200, 40
_KEY = re.compile(r"[0-9a-f]{64}|print:\d{1,12}")


def key_of(row) -> str:
    """The key of a recorded print (a row of prints)."""
    return row["archive"] or f"print:{row['id']}"


def clean(name) -> str:
    return " ".join(str(name or "").replace("#", " ").split())[:MAX_NAME].strip()


def tags(conn: sqlite3.Connection) -> list:
    """All tags by name: {id, name, used} (used: how many files and prints have it)."""
    used: dict = {}
    for m in every(conn).values():
        for i in m["tags"]:
            used[i] = used.get(i, 0) + 1
    rows = [{"id": r["id"], "name": r["name"], "used": used.get(r["id"], 0)} for r in conn.execute("SELECT id, name FROM print_tags")]
    return sorted(rows, key=lambda x: x["name"].casefold())


def _free(conn: sqlite3.Connection, name: str, but: int = 0) -> None:
    """COLLATE NOCASE only knows A to Z: "Küche" and "KÜCHE" are the same tag here."""
    if any(r["name"].casefold() == name.casefold() and r["id"] != but for r in conn.execute("SELECT id, name FROM print_tags")):
        raise InventoryError("This tag already exists")


def add(conn: sqlite3.Connection, name) -> int:
    name = clean(name)
    if not name:
        raise InventoryError("Enter a name")
    _free(conn, name)
    if conn.execute("SELECT COUNT(*) FROM print_tags").fetchone()[0] >= MAX_TAGS:
        raise InventoryError("Too many tags")
    return conn.execute("INSERT INTO print_tags (name) VALUES (?)", (name,)).lastrowid


def rename(conn: sqlite3.Connection, tag: int, name) -> bool:
    name = clean(name)
    if not name:
        raise InventoryError("Enter a name")
    _free(conn, name, tag)
    return conn.execute("UPDATE print_tags SET name = ? WHERE id = ?", (name, tag)).rowcount > 0


def remove(conn: sqlite3.Connection, tag: int) -> bool:
    """The tag goes, also from everything that has it."""
    for k, m in every(conn).items():
        if tag in m["tags"]:
            put(conn, k, tags=[t for t in m["tags"] if t != tag])
    return conn.execute("DELETE FROM print_tags WHERE id = ?", (tag,)).rowcount > 0


def every(conn: sqlite3.Connection) -> dict:
    """All marks: {key: {"star", "tags": [ids]}}."""
    out = {}
    for r in conn.execute("SELECT key, star, tags FROM print_marks"):
        try:
            ids = [int(x) for x in json.loads(r["tags"] or "[]")]
        except (ValueError, TypeError):
            ids = []
        out[r["key"]] = {"star": bool(r["star"]), "tags": ids}
    return out


def put(conn: sqlite3.Connection, key: str, star: Optional[bool] = None, tags: Optional[list] = None) -> dict:
    """Set star and/or tags (what is None stays). Returns the mark as it is now."""
    if not _KEY.fullmatch(str(key or "")):
        raise InventoryError("Print not found")
    cur = every(conn).get(key) or {"star": False, "tags": []}
    if star is not None:
        cur["star"] = bool(star)
    if tags is not None:
        known = {r["id"] for r in conn.execute("SELECT id FROM print_tags")}
        cur["tags"] = [t for t in dict.fromkeys(tags) if isinstance(t, int) and t in known]
    if cur["star"] or cur["tags"]:
        conn.execute("INSERT INTO print_marks (key, star, tags) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET star = excluded.star, "
                     "tags = excluded.tags", (key, int(cur["star"]), json.dumps(cur["tags"])))
    else:
        conn.execute("DELETE FROM print_marks WHERE key = ?", (key,))
    return cur


def move(conn: sqlite3.Connection, print_id: int, sha: str) -> None:
    """A print got its file only later: its own mark becomes one of the file."""
    old = f"print:{print_id}"
    all_ = every(conn)
    if old in all_:
        m, to = all_[old], all_.get(sha) or {"star": False, "tags": []}
        put(conn, sha, m["star"] or to["star"], to["tags"] + m["tags"])
        conn.execute("DELETE FROM print_marks WHERE key = ?", (old,))


def fits(mark: Optional[dict], star: bool, want: list) -> bool:
    """The filter: with a star (when asked) and with every tag asked for."""
    m = mark or {"star": False, "tags": []}
    return (m["star"] or not star) and all(t in m["tags"] for t in want)
