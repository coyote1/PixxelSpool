"""Is there newer firmware for a printer?

What the printer itself reports counts first (upgrade_state: it asks Bambu Lab while it is connected to the cloud).
In LAN-only mode it does not know, so there is a list of the newest versions per model: firmware.json, shipped with
PixxelSpool and read once a day from its GitHub repository, as the check for updates (switched off together with it).
PixxelSpool only tells: the update itself is started on the printer or in Bambu Studio.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional

from . import bambu, settings, updater

log = logging.getLogger("firmware")
FILE = Path(__file__).resolve().parent / "firmware.json"
EVERY, AGAIN = 24 * 3600, 6 * 3600      # seconds: read the list anew, try again after a failure
_VER = re.compile(r"\d{2}(\.\d{2}){3}")
_lock = threading.Lock()
_list: dict = {}
_next = 0.0


def _key(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def _clean(d) -> dict:
    """{"asof", "versions"} with only what is a version of a known model; {} when it is no such list."""
    v = d.get("versions") if isinstance(d, dict) else None
    if not isinstance(v, dict) or not re.fullmatch(r"\d{4}-\d\d-\d\d", str(d.get("asof") or "")):
        return {}
    known = set(bambu.MODELS.values())
    return {"asof": d["asof"], "versions": {k: x for k, x in v.items() if k in known and isinstance(x, str) and _VER.fullmatch(x)}}


def newest() -> dict:
    """The list as known now: the shipped one, or the one of the repository when that is as new."""
    global _list
    with _lock:
        if not _list:
            try:
                _list = _clean(json.loads(FILE.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                _list = {}
            _list = _list or {"asof": "", "versions": {}}
        return _list


def refresh() -> None:
    """Once a day; it can take seconds, so only from the background (notices)."""
    global _list, _next
    if time.time() < _next or os.environ.get("FILAMENT_MOCK") or not settings.load().get("update_check", True):
        return
    _next = time.time() + EVERY
    try:
        d = _clean(json.loads(updater._get(f"{updater.RAW}/{updater.REPO}/main/filament_tool/firmware.json", limit=64 * 1024)))
    except ValueError as e:         # also JSONDecodeError; no internet is normal for some
        _next = time.time() + AGAIN
        log.debug("Firmware list: %s", e)
        return
    if d and d["asof"] >= newest()["asof"]:
        with _lock:
            _list = d


def installed(state: dict) -> str:
    """The version on the printer, from its answer to get_version."""
    mods = (state.get("info") or {}).get("module")
    for m in mods if isinstance(mods, list) else []:
        if isinstance(m, dict) and m.get("name") == "ota" and _VER.fullmatch(str(m.get("sw_ver") or "")):
            return m["sw_ver"]
    return ""


def _reported(state: dict) -> str:
    """A newer version the printer has heard of itself."""
    u = (state.get("print") or {}).get("upgrade_state")
    if not isinstance(u, dict):
        return ""
    lst = u.get("new_ver_list")
    found = [m.get("new_ver") for m in (lst if isinstance(lst, list) else []) if isinstance(m, dict) and m.get("name") == "ota"]
    found.append(u.get("ota_new_version_number"))
    return max((v for v in found if isinstance(v, str) and _VER.fullmatch(v)), default="", key=_key)


def check(state: dict, model: str) -> Optional[dict]:
    """{"now": installed, "new": a newer version or "", "asof": day of the list, "" when the printer said so itself};
    None while the printer has not told its version."""
    now = installed(state or {})
    if not now:
        return None
    own = _reported(state)
    if own and _key(own) > _key(now):
        return {"now": now, "new": own, "asof": ""}
    known = newest() if settings.load().get("update_check", True) else {"asof": "", "versions": {}}
    v = known["versions"].get(model, "")
    return {"now": now, "new": v if v and _key(v) > _key(now) else "", "asof": known["asof"]}
