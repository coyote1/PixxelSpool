"""New readers, scales and pixel clocks introduce themselves: whoever has PixxelSpool open gets a card to pair the one that
was just switched on (static/js/paircard.js).

- It is only looked for while a page is open in front of somebody: the page says so every 20 seconds (watch). One question
  goes out every CALM seconds, every QUICK seconds while the page with the devices is open or shortly after the firmware was
  installed. In between it only listens: a device that starts says so by itself.
- Only devices that belong to nobody count, and only when they say so themselves (findreader.sift). All they get from here
  is the question how they stand. The pairing code follows with the tap on "Connect" (findreader.pair), never by itself.
- One that was closed is not offered again by itself, on no device. One that was removed here waits until it is switched on
  the next time. The options list both (wireless_reader.aside).
"""
from __future__ import annotations

import logging
import os
import re
import select
import socket
import sys
import threading
import time
from typing import Callable, Optional

from . import findreader, host, settings, wireless_reader

CALM, QUICK = 25, 8         # seconds between two questions
LISTEN = 1.5                # so long the answers to one may take
PAGE_S = 30                 # a page counts as open this long after it said so
KEEP_S = 100                # a device not heard for so long is gone
BUSY_S = 120                # one that belongs to somebody is asked again after this long, just started: START_S
START_S, STARTED_S = 4, 90
AGAIN = 1.5                 # one that is just starting is asked again this often
GONE_AFTER = 3              # unanswered questions until a removed device counts as switched off
MAX_NEW = 20
# never on a test server (PIXXELSPOOL_FIND=1: there too, to try it with a real device)
MOCK = os.environ.get("FILAMENT_MOCK") == "1" and os.environ.get("PIXXELSPOOL_FIND") != "1"

log = logging.getLogger("newdevices")
broadcast: Callable[[dict], None] = lambda msg: None
_lock = threading.RLock()
_open = _quick = 0.0        # until then a page is open, and in a hurry
_thread: Optional[threading.Thread] = None
_new: dict = {}             # name -> {"name", "ip", "title", "kind", "clock", "first", "at"}
_later: dict = {}           # name -> (do not ask it again before, its address)
_started: dict = {}         # name or address -> when it was switched on (or removed here)
_silent: dict = {}          # name of a removed device -> questions it did not answer
_told: list = []


def on() -> bool:
    return not MOCK and settings.load().get("find_new") is not False


def watch(quick: bool = False) -> list:
    """A page is open in front of somebody. Returns the devices to pair now; later ones come as an event ("newdevices")."""
    global _open, _quick, _thread
    if not on():
        return []
    now = time.monotonic()
    with _lock:
        _open = now + PAGE_S
        if quick:
            _quick = now + PAGE_S
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_run, daemon=True, name="new-devices")
            _thread.start()
    return view()


def _wanted() -> bool:
    return on() and time.monotonic() < _open


def view() -> list:
    """What the pages show. card: it may introduce itself, else it is only in the list of the options."""
    if not on():
        return []
    aside, now = wireless_reader.aside(), time.monotonic()
    with _lock:
        return [{"name": d["name"], "kind": d["kind"], "title": d["title"], "ip": d["ip"], "card": d["name"] not in aside}
                for d in sorted(_new.values(), key=lambda d: (d["first"], d["name"])) if now - d["at"] < KEEP_S]


def tell() -> None:
    """All open pages, when something is different now."""
    global _told
    with _lock:
        now = view()
        if now == _told:
            return
        _told = now
    broadcast({"type": "newdevices", "devices": now})


def close(names: list) -> None:
    """Closed by the user: not by itself again, on no device."""
    with _lock:
        names = [n for n in names if n in _new]
    if names:
        wireless_reader.set_aside(names, "later")
    tell()


def paired(name: str) -> None:
    with _lock:
        _new.pop(name, None)
        _silent.pop(name, None)
    wireless_reader.set_aside([name])
    tell()


def changed() -> None:
    """Something is different with the paired devices: one of them may have been paired by hand."""
    with _lock:
        if not _new:
            return
        names, ips = _ours()
        gone = [n for n, d in _new.items() if n in names or d["ip"] in ips]
        for n in gone:
            del _new[n]
    if gone:
        wireless_reader.set_aside(gone)
        tell()


def removed(reader: dict) -> None:
    """Removed in the options just now: it would be new again at once, but somebody just sent it away."""
    name, ip = reader.get("dev") or "", reader.get("ip") or str(reader.get("host") or "").split(":")[0]
    if name:
        with _lock:
            _silent.pop(name, None)
            _later.pop(name, None)
            _started[name] = time.monotonic()       # with its next hello it notices: asked again soon
        wireless_reader.set_aside([name], "removed", ip)
        tell()


def _due(name: str, now: float) -> bool:
    return _later.get(name, (0, ""))[0] <= now


def _ours() -> tuple:
    here = [r for r in wireless_reader.entries() if wireless_reader.online(r["id"])]
    return {r.get("dev") for r in here} - {None}, {r.get("ip") for r in here} - {None, ""}


def _clean(d: dict) -> Optional[dict]:
    """What a device says about itself is foreign text: short, one line, nothing invisible that turns it around."""
    name = d["name"]
    if not (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", name) and findreader._home(d["ip"])):
        return None
    title = " ".join("".join(c if c.isprintable() else " " for c in d["title"]).split())[:40]
    return {**d, "title": title or name}


# ---------------------------------------------------------------- the search

def _run() -> None:
    ear, asked, waiting = _ear(), 0.0, {}       # waiting: heard, but they did not say yet how they stand (they are just starting)
    try:
        while _wanted():
            now, heard = time.monotonic(), {}
            ask = not asked or now - asked >= (QUICK if now < _quick else CALM)
            if ask:
                asked = now
                try:
                    heard = findreader._ask(LISTEN, once=True)
                except OSError as e:            # no network, or multicast is not possible here (some containers)
                    log.debug("Search not possible: %s", e)
            else:
                heard = _hear(ear, AGAIN if waiting else min(3.0, asked + CALM - now))
            if not _wanted():
                break
            _look({**{n: d for n, (d, until) in waiting.items() if until > now}, **heard}, waiting, set(heard) if ask else None)
    except Exception:
        log.exception("Search for new devices")
        time.sleep(CALM)
    finally:
        if ear:
            ear.close()


def _look(heard: dict, waiting: dict, answered: Optional[set]) -> None:
    """Which of the devices heard are new. answered: those that answered a question just now (None: none was asked)."""
    now = time.monotonic()
    names, ips = _ours()
    if answered is not None:
        _absent(answered)
    with _lock:
        # what is shown already and was silent this time is asked itself: a question to all is easily lost in the Wi-Fi
        more = {n: d for n, d in _new.items() if n not in heard and answered is not None and not d["clock"]}
    ask = {}
    for n, d in {**more, **heard}.items():
        d = _clean({k: d[k] for k in ("name", "ip", "title", "fw", "clock")})
        if d and n not in names and d["ip"] not in ips and _due(n, now) and len(ask) < MAX_NEW:
            ask[n] = d
    if ask:
        said = {d["name"]: d for d in findreader.sift([dict(d) for d in ask.values()], sure=True)}
        now = time.monotonic()
        with _lock:
            for n, d in ask.items():
                s = said.get(n)
                if s is None and not d["clock"]:            # no answer: it is asked again for a while when it was just heard
                    if n in heard:
                        waiting.setdefault(n, (d, now + 30))
                    continue
                if s and not s["paired"]:
                    waiting.pop(n, None)
                    if n in _new or len(_new) < MAX_NEW:
                        _new[n] = {**d, "kind": s["kind"], "at": now, "first": _new.get(n, {}).get("first", now)}
                    _later[n] = now + START_S, d["ip"]
                    continue
                _new.pop(n, None)
                # it belongs to somebody. Just switched on, it may still notice that it was removed there
                fresh = any(now - _started.get(k, -1e9) < STARTED_S for k in (n, d["ip"]))
                _later[n] = now + (START_S if fresh else BUSY_S), d["ip"]
                if fresh:
                    waiting.setdefault(n, (d, now + STARTED_S))
                else:
                    waiting.pop(n, None)
    with _lock:
        for n in [n for n, (_, until) in waiting.items() if until <= now]:
            del waiting[n]
        for n in [n for n, d in _new.items() if now - d["at"] >= KEEP_S]:
            del _new[n]
        for n in [n for n in _later if _due(n, now)]:
            del _later[n]
        for k in [k for k, t in _started.items() if now - t >= STARTED_S]:
            del _started[k]
    tell()


def _ear() -> Optional[socket.socket]:
    """Hears what devices say to everybody. Bound to the address of the group, so that answers to other programs on this
    computer (Avahi, Bonjour, Home Assistant) still reach them. Not possible on Windows: there it only asks."""
    if sys.platform == "win32":
        return None
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if sys.platform == "darwin":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        s.bind(findreader.GROUP)
        ip = host.lan_ip()
        s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(findreader.GROUP[0]) + socket.inet_aton(ip or "0.0.0.0"))
        s.setblocking(False)
        return s
    except OSError as e:
        log.debug("Listening not possible: %s", e)
        s.close()
        return None


def _hear(ear: Optional[socket.socket], seconds: float) -> dict:
    """The readers, scales and clocks heard meanwhile; back at once with the first one, or as soon as no page is open."""
    end, out = time.monotonic() + max(0.0, seconds), {}
    while (left := end - time.monotonic()) > 0 and _wanted():
        if ear is None:
            time.sleep(min(left, 0.5))
            continue
        if not select.select([ear], [], [], min(left, 0.5))[0]:
            if out:
                break
            continue
        try:
            data, sender = ear.recvfrom(9000)
        except OSError:
            continue
        if b"_esphomelib" not in data and b"_awtrixng" not in data:
            continue
        for name in findreader.starting(data):
            _starts(name, sender[0])
        with _lock:
            now = time.monotonic()
            out.update({d["name"]: d for d in findreader.parse(data, sender[0])
                        if _due(d["name"], now) and d["name"] not in _new and len(out) < MAX_NEW})
    return out


def _starts(name: str, ip: str) -> None:
    """It was just switched on: also one that belonged to somebody is asked now, and one that was removed is new again."""
    with _lock:
        if len(_started) < 200:
            _started[name] = _started[ip] = time.monotonic()
        for n in [n for n, (_, at) in _later.items() if n == name or at == ip]:
            del _later[n]
    back = [n for n, a in wireless_reader.aside().items() if a.get("why") == "removed" and (n == name or a.get("ip") == ip)]
    if back:
        wireless_reader.set_aside(back)


def _absent(answered: set) -> None:
    """A removed device that is silent for a while was switched off: the next time it is there it counts as new."""
    back = []
    for n, a in wireless_reader.aside().items():
        if a.get("why") != "removed":
            continue
        _silent[n] = 0 if n in answered else _silent.get(n, 0) + 1
        if _silent[n] >= GONE_AFTER and not (findreader._home(a.get("ip") or "") and findreader._status(a["ip"])):
            back.append(n)
            _silent.pop(n, None)
    if back:
        with _lock:
            now = time.monotonic()
            _started.update({n: now for n in back})
            for n in back:
                _later.pop(n, None)
        wireless_reader.set_aside(back)
