"""The small files in the data folder (settings, sign-in, printers …): written in one step, so that a power cut never leaves
half a file and another thread never reads one, and readable for this user only from the first byte on."""
import json
import os
import threading
import time
from pathlib import Path

_locks = [threading.Lock() for _ in range(16)]      # one file, one writer: two at once would share the copy it is written to


def load(path: Path, kind: type = dict):
    """What is in the file; an empty kind() when it is missing, damaged or something else."""
    for n in range(20):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            break
        except PermissionError:         # Windows: it is being replaced, or a virus scanner holds it for a moment. Never go on
            if n == 19:                 # as if it were empty: with the next save all paired devices would be gone
                return kind()
            time.sleep(0.02)
        except (OSError, ValueError):
            return kind()
    return data if isinstance(data, kind) else kind()


def save(path: Path, data, indent=None, sync: bool = False) -> None:
    """sync: on the disk before it takes the place of the old file (for what must survive a power cut in any case)."""
    write(path, json.dumps(data, ensure_ascii=False, indent=indent, default=str).encode("utf-8"), sync)


def write(path: Path, data: bytes, sync: bool = False) -> None:
    """The same for any other file: whole or not at all, a full disk leaves the old one and nothing beside it."""
    with _locks[hash(str(path)) % len(_locks)]:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.unlink(missing_ok=True)         # one left over by a crash would keep its own rights
        try:
            with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
                f.write(data)
                if sync:
                    f.flush()
                    os.fsync(f.fileno())
            for n in range(20):
                try:
                    return os.replace(tmp, path)
                except PermissionError:         # Windows: another thread is reading the file right now
                    if n == 19:
                        raise
                    time.sleep(0.02)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
