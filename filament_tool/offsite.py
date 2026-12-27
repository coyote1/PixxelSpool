"""Additional backup to a network share (SMB: NAS, Fritzbox, Windows) or an FTP/FTPS server.

Credentials live in data/offsite.json (readable by the owner only); the password is never sent to the UI.
The upload is a ZIP with the database and settings (no credentials) in the same format as the downloadable
backup, so it can be restored in PixxelSpool. With `encrypt` on it is password-protected like the downloadable
.pspbackup (auth.encrypt_file); that password is stored next to the share password. Older uploads beyond `keep` are deleted.

FTPS: a certificate that is valid (public issuer, right name) is checked like that of any website and may change. Most NAS
sign theirs themselves: its fingerprint is kept with the first sign-in, and from then on nothing is sent to a server that
shows another one until the user trusts it (trust). It lies in offsite.json, which no backup contains and no restore touches.
"""
from __future__ import annotations

import ftplib
import hashlib
import io
import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import ssl
import tempfile
import zipfile
from datetime import datetime
from pathlib import PurePosixPath
from typing import Optional

from . import db, host, jsonfile, settings

log = logging.getLogger("backup")

CONFIG = db.DATA_DIR / "offsite.json"
PREFIX = "pixxelspool-"
TYPES = ("smb", "ftp", "ftps")
EXT_LOCKED = ".pspbackup"     # password-protected upload
PART = ".part"          # while it is uploading
_NAME = re.compile(re.escape(PREFIX) + r"\d{4}-\d\d-\d\d-\d{4}(?:-([0-9a-f]{4}))?\.")      # the last part says which PixxelSpool it is from
CHANGED = "The certificate of the server has changed"
EXPIRED = "The certificate of the server is no longer valid"
OTHER = "The server uses another certificate for the upload"


def load() -> dict:
    return jsonfile.load(CONFIG)


def public() -> dict:
    c = load()
    out = {k: c.get(k, "") for k in ("type", "host", "port", "share", "path", "user", "domain")}
    out.update(on=bool(c.get("on")), keep=int(c.get("keep") or 14), has_password=bool(c.get("password")),
               encrypt=bool(c.get("encrypt")), has_enc_password=bool(c.get("enc_password")), new_cert=_offered(c),
               last={k: v for k, v in (c.get("last") or {}).items() if k != "cert"})
    return out


def save(data: dict) -> dict:
    """Validate and store the network backup settings. Returns the public view (without password)."""
    cur = load()
    typ = str(data.get("type") or "smb")
    if typ not in TYPES:
        raise ValueError("Unknown type")
    host = str(data.get("host") or "").strip()
    if not host or any(ch in host for ch in "/\\ @"):
        raise ValueError("Please enter the server name or IP address")
    try:
        port = int(data.get("port") or 0)
    except (TypeError, ValueError):
        raise ValueError("Invalid port")
    keep = max(1, min(365, int(data.get("keep") or 14)))
    if cur.get("password") and not data.get("password") and (host.lower(), typ) != (str(cur.get("host", "")).lower(), cur.get("type")):
        # the stored password only goes to the server (and the kind of connection) it was entered for
        raise ValueError("Please enter the password again for the new server")
    new = {
        "type": typ, "host": host, "port": port if 0 < port < 65536 else 0,
        "share": str(data.get("share") or "").strip().strip("/\\"),
        "path": str(data.get("path") or "").strip().strip("/\\").replace("\\", "/"),
        "user": str(data.get("user") or "").strip(), "domain": str(data.get("domain") or "").strip(),
        "on": bool(data.get("on", True)), "keep": keep, "last": cur.get("last") or {}, **{k: cur[k] for k in ("tag", "cert") if cur.get(k)},
        # only replace the password when a new one was entered
        "password": data["password"] if data.get("password") else cur.get("password", ""),
        "encrypt": bool(data.get("encrypt")),
        "enc_password": str(data["enc_password"]) if data.get("enc_password") else cur.get("enc_password", ""),
    }
    if new["encrypt"] and len(new["enc_password"]) < 6:
        raise ValueError("The password needs at least 6 characters")
    if typ == "smb" and not new["share"]:
        raise ValueError("Please enter the share name")
    if ".." in new["path"].split("/"):
        raise ValueError("Invalid folder")
    _write(new)
    return public()


def delete() -> None:
    if CONFIG.exists():
        CONFIG.unlink()


def _write(c: dict) -> None:
    jsonfile.save(CONFIG, c, indent=2)


# ------------------------------------------------------------------ the certificate of an FTPS server
# "cert": {"at": server and port, "sha256": its fingerprint, "" for one that was valid}

class CertError(ValueError):
    """Not the certificate that was expected. seen: the fingerprint of this one, when the user may decide to trust it."""
    def __init__(self, text: str, seen: str = ""):
        super().__init__(text)
        self.seen = seen


def _at(c: dict) -> str:
    return f"{str(c.get('host') or '').lower()}:{c.get('port') or 21}"


def _known(c: dict) -> Optional[str]:
    """The fingerprint this server has to show, "" when it has to be valid, None before the first sign-in there."""
    k = c.get("cert")
    return str(k.get("sha256") or "") if isinstance(k, dict) and k.get("at") == _at(c) else None


def _offered(c: dict) -> str:
    """The fingerprint the last attempt was turned down for, "" when there is nothing to decide."""
    k = (c.get("last") or {}).get("cert")
    return str(k.get("sha256") or "") if c.get("type") == "ftps" and isinstance(k, dict) and k.get("at") == _at(c) else ""


def _remember(c: dict, sha256: str) -> None:
    """After a sign-in. c: the settings it was made with; whatever was changed meanwhile stays."""
    cur = load()
    if sha256 == _known(c) or cur.get("type") != c["type"] or _at(cur) != _at(c) or cur.get("cert") != c.get("cert"):
        return
    try:
        _write({**cur, "cert": {"at": _at(c), "sha256": sha256}})
    except OSError as e:
        log.warning("Certificate of the backup server not saved: %s", e)


def trust(sha256: str) -> dict:
    """The user trusts the certificate the last attempt was turned down for: exactly the one the page asked about."""
    c = load()
    if not sha256 or sha256 != _offered(c):
        raise ValueError(CHANGED)
    c["cert"] = c["last"].pop("cert")
    _write(c)
    log.info("Network backup: the new certificate of the server is trusted (SHA-256 %s)", sha256)
    return public()


def make_zip() -> tuple:
    """(file name, bytes) of the backup ZIP: database and settings, without credentials."""
    fd, tmpdb = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        src, dst = db.connect(), sqlite3.connect(tmpdb)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        if why := db.damaged(tmpdb):        # not uploaded: it would push out the good ones there
            raise ValueError(why)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmpdb, "inventory.db")
            if settings.PATH.exists():
                z.write(settings.PATH, "settings.json")
            if (db.DATA_DIR / "job_names.json").exists():
                z.write(db.DATA_DIR / "job_names.json", "job_names.json")
            from . import invoice
            for f in invoice.kept():            # shop invoices kept with orders
                z.write(f, f"invoices/{f.name}")
            z.writestr("pixxelspool.json", json.dumps({"app": "PixxelSpool", "created": datetime.now().isoformat(timespec="seconds"),
                                                      "with_ha": False}))
    finally:
        os.unlink(tmpdb)
    return f"{PREFIX}{datetime.now():%Y-%m-%d-%H%M}.zip", buf.getvalue()


# ------------------------------------------------------------------ transports

class _Smb:
    def __init__(self, c: dict):
        try:
            from smb.SMBConnection import SMBConnection
        except ImportError:
            if host.KIND == "pi":
                raise ValueError("SMB needs the pysmb package. Please update PixxelSpool or run ./install.sh again.")
            raise ValueError("SMB needs the pysmb package. Please install the current version of PixxelSpool.")
        self.c = c
        self.conn = SMBConnection(c.get("user") or "guest", c.get("password") or "", "pixxelspool", c["host"],
                                  domain=c.get("domain") or "", use_ntlm_v2=True, is_direct_tcp=True)
        if not self.conn.connect(c["host"], c.get("port") or 445, timeout=20):
            raise ValueError("Sign-in to the share was rejected")
        self.share, self.base = c["share"], c.get("path") or ""

    def _p(self, name: str = "") -> str:
        return "/" + "/".join(x for x in (self.base, name) if x)

    def ensure_dir(self) -> None:
        part = ""
        for seg in [s for s in self.base.split("/") if s]:
            part = f"{part}/{seg}"
            try:
                self.conn.listPath(self.share, part)
            except Exception:
                self.conn.createDirectory(self.share, part)

    def put(self, name: str, data: bytes) -> None:
        self.conn.storeFile(self.share, self._p(name), io.BytesIO(data))

    def rename(self, old: str, new: str) -> None:
        self.conn.rename(self.share, self._p(old), self._p(new))

    def list(self) -> list:
        return [f.filename for f in self.conn.listPath(self.share, self._p() or "/") if not f.isDirectory]

    def remove(self, name: str) -> None:
        self.conn.deleteFiles(self.share, self._p(name))

    def close(self) -> None:
        self.conn.close()


class _Ftps(ftplib.FTP_TLS):
    """FTPS to a server whose certificate has to be valid, or (valid=False) is only looked at: `seen` is its fingerprint."""

    def __init__(self, c: dict, valid: bool):
        ctx = ssl.create_default_context()
        if not valid:
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
        super().__init__(context=ctx, timeout=20)
        self.valid = valid
        try:
            self.connect(c["host"], c.get("port") or 21)
            self.auth()
            self.seen = self._sha(self.sock)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _sha(sock) -> str:
        return hashlib.sha256(sock.getpeercert(True)).hexdigest()

    def ntransfercmd(self, cmd, rest=None):
        """Each file and list has a connection of its own: the same server has to be at its other end."""
        try:
            conn, size = super().ntransfercmd(cmd, rest)
        except ssl.SSLCertVerificationError:
            raise CertError(OTHER)
        if not self.valid and self._sha(conn) != self.seen:
            conn.close()
            raise CertError(OTHER)
        return conn, size


def _ftps(c: dict) -> tuple:
    """(connection, what to remember of its certificate), before the user name and the password are sent."""
    known, seen = _known(c), ""
    if known:
        f = _Ftps(c, False)
        if f.seen == known:
            return f, known
        f.close()
        seen = f.seen
    try:
        return _Ftps(c, True), ""
    except ssl.SSLCertVerificationError as e:
        why = e.verify_message
    if not seen:
        f = _Ftps(c, False)
        if known is None:
            return f, f.seen
        f.close()
        seen = f.seen
    log.warning("Network backup: the server shows another certificate than before (%s). SHA-256 now %s, before %s", why, seen, known or "valid")
    raise CertError(CHANGED if known else EXPIRED, seen)


class _Ftp:
    def __init__(self, c: dict):
        if c["type"] == "ftps":
            self.ftp, self.cert = _ftps(c)
        else:
            self.ftp = ftplib.FTP(timeout=20)
            self.ftp.connect(c["host"], c.get("port") or 21)
        self.ftp.login(c.get("user") or "anonymous", c.get("password") or "")
        if c["type"] == "ftps":
            self.ftp.prot_p()
        self.base = c.get("path") or ""

    def ensure_dir(self) -> None:
        for seg in [s for s in self.base.split("/") if s]:
            try:
                self.ftp.cwd(seg)
            except Exception:
                self.ftp.mkd(seg)
                self.ftp.cwd(seg)

    def put(self, name: str, data: bytes) -> None:
        self.ftp.storbinary(f"STOR {name}", io.BytesIO(data))

    def rename(self, old: str, new: str) -> None:
        self.ftp.rename(old, new)

    def list(self) -> list:
        return [PurePosixPath(n).name for n in self.ftp.nlst()]

    def remove(self, name: str) -> None:
        self.ftp.delete(name)

    def close(self) -> None:
        try:
            self.ftp.quit()
        except Exception:
            self.ftp.close()


def _connect(c: dict):
    try:
        return _Smb(c) if c["type"] == "smb" else _Ftp(c)
    except ValueError:
        raise
    except (socket.timeout, TimeoutError):
        raise ValueError("Server not responding")
    except OSError as e:
        raise ValueError(f"Server not reachable ({e.__class__.__name__})")
    except Exception as e:
        msg = str(e).strip().splitlines()[0][:160] if str(e).strip() else e.__class__.__name__
        raise ValueError(f"Sign-in failed: {msg}")


def _own(name: str, tag: str) -> bool:
    """Several PixxelSpool may use the same folder: each tidies up its own backups, and those from before 1.5, which do not
    say whose they are."""
    m = _NAME.match(name)
    return bool(m) and m[1] in (None, tag)


def _upload(t, name: str, data: bytes, tag: str = "") -> None:
    """Under its own name only when complete: an upload that broke off must not count as a backup and push out a good one."""
    part = name + PART
    try:
        there = t.list()
    except CertError:
        raise
    except Exception:           # some FTP servers refuse to list an empty folder
        there = []
    for old in there:           # what uploads that broke off left
        if old.endswith(PART) and _own(old, tag):
            _drop(t, old)
    try:
        t.put(part, data)
    except Exception:
        _drop(t, part)          # a full share gets its room back
        raise
    if name in there:           # one of the same minute
        _drop(t, name)
    try:
        t.rename(part, name)
    except Exception:           # a server that does not rename
        t.put(name, data)
        _drop(t, part)


def _drop(t, name: str) -> bool:
    try:
        t.remove(name)
        return True
    except Exception:
        return False


def run(force: bool = False) -> Optional[dict]:
    """Upload a backup and prune old ones. Returns None when not configured or switched off (unless forced)."""
    c = load()
    if not c.get("host") or (not c.get("on") and not force):
        return None
    result = {"ts": datetime.now().isoformat(timespec="seconds"), "ok": False}
    try:
        if not re.fullmatch(r"[0-9a-f]{4}", str(c.get("tag") or "")):
            c["tag"] = secrets.token_hex(2)
            _write(c)
        tag = c["tag"]
        name, data = make_zip()
        name = f"{name[:-4]}-{tag}.zip"
        if c.get("encrypt"):
            from . import auth
            name, data = name[:-4] + EXT_LOCKED, auth.encrypt_file(data, c.get("enc_password") or "")
        t = _connect(c)
        if getattr(t, "cert", None) is not None:
            _remember(c, t.cert)
        try:
            t.ensure_dir()
            try:
                _upload(t, name, data, tag)
            except Exception as e:      # (pysmb has errors of its own for a server that is gone)
                if isinstance(e, (ConnectionError, EOFError, TimeoutError, ssl.SSLEOFError, ssl.SSLZeroReturnError)) or type(e).__name__ in ("NotConnectedError", "SMBTimeout"):
                    raise ValueError("The connection broke off during the upload")
                raise
            mine = sorted((n for n in t.list() if n.endswith((".zip", EXT_LOCKED)) and _own(n, tag)),
                          key=lambda n: n.rsplit(".", 1)[0])   # by date, whether protected or not
            removed = 0
            for old in mine[:-int(c.get("keep") or 14)]:
                if old != name:     # never this one: it is not the newest by its name when the clock was ahead for a while
                    removed += _drop(t, old)
        finally:
            t.close()
        result.update(ok=True, file=name, size=len(data), removed=removed)
    except ValueError as e:
        result["error"] = str(e)
        if getattr(e, "seen", ""):
            result["cert"] = {"at": _at(c), "sha256": e.seen}
    except Exception as e:
        result["error"] = db.FULL if db.disk_full(e) else (str(e).strip().splitlines() or [e.__class__.__name__])[0][:200]
    ran, c = c, load()
    if any(c.get(k) != ran.get(k) for k in ("type", "host", "port", "share", "path")):      # removed or another server meanwhile: not its result
        return result
    c["last"] = result
    if result["ok"]:
        c.pop("fail", None)
    elif not force:      # a nightly run nobody watched: watcher.py reports it. "since": the first failed night in a row
        c["fail"] = {"since": (c.get("fail") or {}).get("since") or result["ts"], "ts": result["ts"], "error": result["error"]}
    try:
        _write(c)
    except OSError as e:        # a full disk: the upload itself counts all the same
        log.warning("Result of the network backup not saved: %s", e)
    return result


def failed() -> dict:
    """The failed nightly backups since the last good one ({} when all is well or the backup is switched off)."""
    c = load()
    return (c.get("fail") or {}) if c.get("host") and c.get("on") else {}
