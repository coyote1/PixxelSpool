"""Nightly database backup.  Usage: python -m filament_tool.daily_backup [--keep 30]

Writes a consistent copy to data/backups/inventory-YYYY-MM-DD.db, deletes copies older than --keep days and then
uploads to the network share if one is configured (see offsite.py). Run by the systemd timer from install.sh."""
import argparse
import logging
from datetime import date, timedelta

from . import db

log = logging.getLogger("backup")
KEEP_MIN = 7        # the newest nightly backups stay however old they are: after a long break or a jump of the clock all would be too old


def run(keep: int = 30) -> str:
    """Back up the database for today and delete backups older than `keep` days, never the newest ones (KEEP_MIN).
    Returns the file path."""
    folder = db.DATA_DIR / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"inventory-{date.today():%Y-%m-%d}.db"
    with db._copying:
        db.copy_to(target, sound=True)      # else nothing is deleted below: the older ones may be the last good ones
    db.prune_backups(keep)                          # backups before actions (deleting, stock check …)
    day = f"{date.today() - timedelta(days=keep):%Y-%m-%d}"
    for old in sorted(folder.glob("inventory-????-??-??.db"), reverse=True)[max(1, min(keep, KEEP_MIN)):]:
        if old.name < f"inventory-{day}.db":
            old.unlink()
            old.with_name(old.stem + "-settings.json").unlink(missing_ok=True)
    from . import invoice
    invoice.tidy(keep)
    return target.name


def nightly(keep: int = 30) -> tuple:
    """Tonight's backup, here and on the network share. One that fails does not take the other along, and it is told in
    the bell (once a week). Returns (file name or "", result of the upload or None)."""
    from . import notices, offsite
    name = ""
    try:
        name = run(keep)
    except Exception as e:
        log.warning("Nightly backup failed: %s", e)
        try:
            # hidden: the watcher tells it in the morning (watcher.Watcher._nightly)
            notices.remember("backup", f"nightly-night:{date.today().isoformat()}", "Nightly backup failed: {0}", [db.cannot_write(e) or str(e)[:200]])
        except Exception as e2:         # no room for that either
            log.warning("Not told: %s", e2)
        last = offsite.load().get("last") or {}
        if last.get("ok") and str(last.get("ts"))[:10] == date.today().isoformat():      # tried again during the day: uploaded already
            return "", None
    else:
        try:
            notices.forget(f"nightly-night:{date.today().isoformat()}")     # an earlier try today failed: nothing to tell in the morning any more
        except Exception as e:
            log.warning("Still told as failed: %s", e)
    return name, offsite.run()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=None)
    keep = ap.parse_args().keep
    if keep is None:
        from . import settings
        keep = settings.load()["backup_keep_days"]
    name, res = nightly(keep)
    print("Sicherung:", name or "Error, see the log")
    if res is not None:
        print("Network backup:", res.get("file") if res.get("ok") else "Error: " + str(res.get("error")))
