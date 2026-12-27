"""How many installations there are: counted without a server and without knowing anybody.

Every release on GitHub has a tiny file for each way to run PixxelSpool (installed-docker.txt …, made by the workflow
.github/workflows/pi.yml). An installation downloads the file of its kind once per version, and GitHub shows how often each file
was downloaded. Nothing is sent along: no id, no name, no data. GitHub sees a download, like that of an update.

The number of image pulls says little: programs that look for updates pull images day and night without anybody starting them.

It counts unless somebody says no, but only after they were told and could say it: in the setup assistant or in the message after
the update (count_installs), and at any time under Options › About › Privacy. While the check for updates is off,
PixxelSpool does not ask GitHub for this file either.
"""
from __future__ import annotations

import logging
import os
import threading
import time

from . import __version__, host, settings, updater

log = logging.getLogger(__name__)

FILES = {"docker": "installed-docker.txt", "haapp": "installed-home-assistant.txt", "pi": "installed-pi.txt",
         "windows": "installed-windows.txt", "mac": "installed-mac.txt"}      # a copy of the source code is not counted
AGAIN = 6 * 3600        # no answer, or the release is so new that the file is not there yet
_next = 0.0


def due() -> bool:
    st = settings.load()
    return (host.KIND in FILES and st["count_installs"] is True and bool(st["setup_done"]) and __version__ not in st["counted"].split()
            and (host.KIND == "haapp" or st.get("update_check", True))      # the Home Assistant app has no check of its own to switch off
            and updater._ver(__version__) is not None)      # a test build like 1.5.0-local.7 has no release


def look() -> None:
    """From the regular look around (watcher.py), on its own: an answer that takes its time holds up nothing else."""
    if time.time() >= _next and not os.environ.get("FILAMENT_MOCK") and due():
        threading.Thread(target=count, daemon=True, name="count").start()


def count() -> bool:
    """Download the file of this version, if that has not happened yet. True: it was counted now."""
    global _next
    if time.time() < _next or os.environ.get("FILAMENT_MOCK") or not due():
        return False
    _next = time.time() + AGAIN
    try:
        updater._get(f"{updater.DL}/{updater.REPO}/releases/download/v{__version__}/{FILES[host.KIND]}", limit=4096)
    except ValueError as e:
        log.info("Installation not counted yet: %s", e)
        return False
    try:
        settings.note_counted(__version__)
    except OSError as e:      # disk full: not counted twice until the next start, and the checks after this one go on
        _next = float("inf")
        log.warning("Counting not noted: %s", e)
    return True
