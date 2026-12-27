"""Do Bambu printers change their certificate in everyday life, e.g. with a new firmware? Nobody knows, so it is only written
down for now: data/printer_certs.json has the fingerprint per printer and port and the last changes with their date, each
change is one line in the log. Nothing is refused and nothing is asked for: note() looks at a connection that is open anyway.
Not seen: the camera of the X1 and H2 series, there FFmpeg makes the connection and does not tell the certificate."""
from __future__ import annotations

import hashlib
import logging
import threading
from datetime import datetime
from typing import Callable

from . import db, jsonfile

log = logging.getLogger("bambu")
PATH = db.DATA_DIR / "printer_certs.json"
KEEP = 20       # changes per printer and port
_lock = threading.Lock()


def note(cfg: dict, port: int, sock: Callable) -> None:
    """Call it once the printer has accepted the access code, so that another device at its address does not count.
    sock: gives the connection. It never waits (the file is written in a thread of its own) and never raises: the connection comes first."""
    try:
        cert = sock().getpeercert(True)
        if cert and cfg.get("serial"):
            threading.Thread(target=_keep, args=(str(cfg.get("id") or "?"), cfg["serial"], port, hashlib.sha256(cert).hexdigest()),
                             daemon=True, name="printer-cert").start()
    except Exception as e:
        log.debug("Certificate of a printer not noted: %s", e)


def _keep(pid: str, serial: str, port: int, sha256: str) -> None:
    from . import bambu
    try:
        with _lock:
            all_, key = jsonfile.load(PATH), f"{bambu._mark(serial)}:{port}"        # (no serial number in the file)
            was = all_.get(key) if isinstance(all_.get(key), dict) else {}
            old = was.get("sha256")
            if old == sha256:
                return
            now, changes = datetime.now().isoformat(timespec="seconds"), was.get("changes") if isinstance(was.get("changes"), list) else []
            if old:
                changes = [*changes, {"ts": now, "from": old, "since": was.get("since"), "to": sha256}][-KEEP:]
            all_[key] = {"printer": pid, "port": port, "sha256": sha256, "since": now, "changes": changes}
            jsonfile.save(PATH, all_, indent=2)
        if old:
            log.info("Printer %s: another certificate on port %s than before (%s…, was %s… since %s)", pid, port, sha256[:12], str(old)[:12], was.get("since"))
    except Exception as e:
        log.debug("Certificate of printer %s not noted: %s", pid, e)
