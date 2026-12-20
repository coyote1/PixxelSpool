"""Reading one entry of a ZIP file (print files, backups) without trusting its header: ZipFile.read unpacks up to 1 GB
before it cuts the result to the size the header names, so a small prepared file could fill the memory."""
from __future__ import annotations

import zipfile


def entry(z: zipfile.ZipFile, name) -> zipfile.ZipInfo:
    info = name if isinstance(name, zipfile.ZipInfo) else z.getinfo(name)
    # the other methods unpack as much as they like in one go
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise zipfile.BadZipFile(f"compression {info.compress_type} not supported")
    return info


def read(z: zipfile.ZipFile, name) -> bytes:
    """Like z.read(name), never more than the size its header names."""
    info = entry(z, name)
    with z.open(info) as f:
        return f.read(info.file_size)
