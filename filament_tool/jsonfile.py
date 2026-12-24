"""The small files in the data folder (settings, sign-in, printers …): written in one step, so that a power cut never leaves
half a file and another thread never reads one, and readable for this user only from the first byte on."""
import json
import os
import time
from pathlib import Path


def load(path: Path, kind: type = dict):
    """What is in the file; an empty kind() when it is missing, damaged or something else."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return kind()
    return data if isinstance(data, kind) else kind()


def save(path: Path, data, indent=None, sync: bool = False) -> None:
    """sync: on the disk before it takes the place of the old file (for what must survive a power cut in any case)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    text = json.dumps(data, ensure_ascii=False, indent=indent, default=str)
    tmp.unlink(missing_ok=True)         # one left over by a crash would keep its own rights
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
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
