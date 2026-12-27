"""#192: names for print jobs. The printer reports the file name ("Medaille_2_Platz_v6.gcode.3mf"); PixxelSpool shows
it readable ("Medaille 2 Platz v6") and remembers a name and project the user gives a print while it runs. The same file
printed again later gets that name again. Kept in data/job_names.json: {file name: {"name", "project"}}."""
from __future__ import annotations

import re
import threading

from . import bambu, db, jsonfile

PATH = db.DATA_DIR / "job_names.json"
KEEP = 300              # remembered files (oldest go first)
_lock = threading.Lock()


def pretty(raw: str) -> str:
    """File name as the printer reports it -> readable name: no extension, "_" as space."""
    s = re.sub(r"(\.gcode)?\.3mf$|\.gcode$", "", str(raw or "").strip(), flags=re.I)
    s = re.sub(r"[_]+", " ", s)
    return re.sub(r"\s+", " ", s).strip() or str(raw or "").strip()


def _load() -> dict:
    return jsonfile.load(PATH)


def _keys(raw) -> list:
    """The names a printer has for one file: switched on again in the middle of a print, the A1 adds the ending (bambu._bare)."""
    b = bambu._bare(raw)
    return [str(raw), b, b + ".gcode.3mf", b + ".3mf"]


def get(raw: str) -> dict:
    """{"name", "project"} the user gave this file, else {}."""
    d = _load() if raw else {}
    d = next((d[k] for k in _keys(raw) if k in d), None)
    return {k: str(d.get(k) or "") for k in ("name", "project")} if isinstance(d, dict) else {}


def projects(last: int = 10) -> list:
    """Projects of the files named last, newest first (a print only counts in the statistics once it is over)."""
    return [p for p in (str(d.get("project") or "") for d in list(_load().values())[::-1][:last] if isinstance(d, dict)) if p]


def shown(raw: str) -> str:
    """Name to show for a print of this file."""
    return (get(raw).get("name") or "").strip() or pretty(raw)


def of_job(jb: dict) -> str:
    """Name to show for the printer's job (bambu.job): a calibration is called that, not by the name of its file."""
    if jb.get("calibration"):
        from . import push
        return push._tr("Calibration")
    return shown(jb.get("name") or "")


def put(raw: str, name: str, project: str = "") -> dict:
    """Remember a name and project for this file ("" name = back to the file name)."""
    raw = str(raw or "").strip()
    if not raw:
        raise ValueError("No print job")
    name, project = str(name or "").strip()[:120], str(project or "").strip()[:80]
    with _lock:
        d = _load()
        for k in _keys(raw):
            d.pop(k, None)
        if name or project:
            d[raw] = {"name": name, "project": project}
        while len(d) > KEEP:
            d.pop(next(iter(d)))
        jsonfile.save(PATH, d, indent=1)
    return {"name": shown(raw), "project": project}
