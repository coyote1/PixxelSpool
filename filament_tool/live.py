"""What the running server shares: the connected printers, the reader, Home Assistant, and the events for all open pages."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Optional

from . import bambu, host, logs, settings
from .reader import ReaderThread

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
logs.setup()
logs.set_detail(bool(settings.load().get("log_detail")))

MOCK = os.environ.get("FILAMENT_MOCK") == "1"
started = time.time()

subscribers: "set[asyncio.Queue]" = set()
WAITING = 1000      # messages at most for a page that does not read them (a tab the browser froze, a computer asleep)
loop: Optional[asyncio.AbstractEventLoop] = None
watch = None
# as a Home Assistant app there is no reader on a cable, only wireless ones
reader_state = {"status": "simulated" if MOCK else "missing" if host.HAAPP else "starting", "detail": "", "kind": None}
reader: Optional[ReaderThread] = None


def broadcast(msg: dict) -> None:
    """Send an event to all open pages (thread-safe)."""
    data = json.dumps(msg, ensure_ascii=False, default=str)
    if loop is None:
        return
    for q in list(subscribers):
        loop.call_soon_threadsafe(_pass_on, q, data)


def _pass_on(q: asyncio.Queue, data: str) -> None:
    """Too many wait already: they are dropped and the connection ends (None). When the page wakes up it connects again and
    loads everything anew, instead of working through the messages of days."""
    if q.qsize() < WAITING:
        q.put_nowait(data)
    elif q in subscribers:
        subscribers.discard(q)
        while not q.empty():
            q.get_nowait()
        q.put_nowait(None)


ha = None
printers: dict = {}      # printer id -> bambu.BambuThread (one connection per printer)


def _multi() -> bool:
    return len(printers) > 1


def printer_label(pid: str) -> str:
    """Printer name for labels, empty with a single printer (the UI then shows no printer names)."""
    return bambu.name_of(pid) if _multi() else ""


def printer_id(printer: str) -> str:
    """Printer id from a request parameter; empty means the first printer (pages from before several printers). An id
    that is not known gives "" (no printer), never another printer: a command must not reach the wrong one."""
    if not printer:
        return next(iter(printers), "")
    return printer if printer in printers else ""
