"""Printer error messages (HMS and print errors) as readable text.

The printer only reports numbers. Bambu Lab publishes the texts per printer model and language (the same source
Bambu Studio uses). They are fetched once a week and cached in data/hms-<model>-<lang>.json.
Without internet access the UI falls back to the code plus a link to the wiki.
Which answers a print error takes (continue, try again …) is published there per model, too: see answers().
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.request
from typing import Optional

from . import db

log = logging.getLogger(__name__)

SOURCE = "https://e.bambulab.com/query.php?lang={lang}&d={dev}"
ACTIONS = "https://e.bambulab.com/hms/GetActionImage.php?v=0&d={dev}"
LINK = "https://e.bambulab.com/index.php?e={ecode}&d={dev}&s=device_hms&lang={lang}"
REFRESH = 7 * 24 * 3600
LANGS = {"de": "de", "en": "en", "es": "es", "fr": "fr", "nl": "nl"}
LEVEL = {1: "bad", 2: "bad", 3: "warn", 4: "info"}   # 1 fatal, 2 serious, 3 common, 4 info
# codes without a text that the printer does not show either, whatever their level (camera status at a print start)
SILENT = {"0C0001000002001B"}
# "The task was canceled." and "Job was cancelled.": nothing is broken, the printer's card leaves them out. The only two
# codes in Bambu Lab's lists (all models) that say nothing more than that; others cancelled because of a fault and stay
CANCELLED = {"0300400C", "0500400E"}
# part of the printer a code belongs to (first byte of the code), for codes Bambu Lab has no text for
AREA = {"03": "Motion system", "05": "Mainboard / network", "07": "AMS", "08": "Toolhead", "0C": "Camera",
        "12": "AMS lite", "18": "AMS HT", "1A": "Hotend rack", "29": "Air filter"}

_lock = threading.Lock()
_mem: dict = {}
_loading: set = set()


def _path(dev: str, lang: str):
    return db.DATA_DIR / f"hms-{dev}-{lang}.json"


def _fetch(dev: str, lang: str) -> None:
    try:
        req = urllib.request.Request(SOURCE.format(lang=lang, dev=dev), headers={"User-Agent": "PixxelSpool"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read(8 * 1024 * 1024))["data"]
        out = {"hms": {}, "err": {}}
        for key, src in (("hms", "device_hms"), ("err", "device_error")):
            block = data.get(src) or {}
            rows = block.get(lang) or block.get("en") or []
            out[key] = {str(r["ecode"]).upper(): (r.get("intro") or "").strip() for r in rows if r.get("ecode")}
        if out["hms"]:
            _path(dev, lang).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            with _lock:
                _mem[(dev, lang)] = (time.time(), out)
            log.info("HMS texts loaded: %s/%s (%d)", dev, lang, len(out["hms"]))
    except Exception as e:   # no internet: codes still work without texts
        log.info("HMS texts not loaded: %s", e)
    finally:
        with _lock:
            at, had = _mem.get((dev, lang)) or (0, {"hms": {}, "err": {}})
            if time.time() - at > REFRESH:      # nothing came: tried again in an hour, not at every question
                _mem[(dev, lang)] = (time.time() - REFRESH + 3600, had)
            _loading.discard((dev, lang))


def _texts(dev: str, lang: str) -> dict:
    key = (dev, lang)
    with _lock:
        hit = _mem.get(key)
    if not hit:
        p = _path(dev, lang)
        try:
            hit = (p.stat().st_mtime, json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            hit = (0, {"hms": {}, "err": {}})
        with _lock:
            _mem[key] = hit
    if time.time() - hit[0] > REFRESH:
        with _lock:
            start = key not in _loading
            _loading.add(key)
        if start:
            threading.Thread(target=_fetch, args=key, daemon=True, name="hms").start()
    return hit[1]


def _fetch_actions(dev: str) -> None:
    out = None
    try:
        req = urllib.request.Request(ACTIONS.format(dev=dev), headers={"User-Agent": "PixxelSpool"})
        with urllib.request.urlopen(req, timeout=30) as r:
            rows = json.loads(r.read(8 * 1024 * 1024)).get("data") or []
        out = {str(r["ecode"]).upper(): [int(a) for a in r.get("actions") or []] for r in rows
               if r.get("ecode") and r.get("device") in (dev, "default")}
        _path(dev, "actions").write_text(json.dumps(out), encoding="utf-8")
        log.info("Answers to printer errors loaded: %s (%d)", dev, len(out))
    except Exception as e:   # no internet, or none for this model: the few that are always right are left
        log.info("Answers to printer errors not loaded: %s", e)
    with _lock:         # not loaded: tried again in an hour
        old = _mem.get((dev, "actions"), (0, {}))[1]
        _mem[(dev, "actions")] = (time.time(), out) if out is not None else (time.time() - REFRESH + 3600, old)
        _loading.discard((dev, "actions"))


def _actions(dev: str) -> dict:
    """Bambu Lab's list for this model: {code of the print error: [numbers of the buttons]}. {} until it is there."""
    key = (dev, "actions")
    with _lock:
        hit = _mem.get(key)
    if not hit:
        try:
            hit = (_path(*key).stat().st_mtime, json.loads(_path(*key).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            hit = (0, {})
        with _lock:
            _mem[key] = hit
    if time.time() - hit[0] > REFRESH:
        with _lock:
            start = key not in _loading
            _loading.add(key)
        if start:
            threading.Thread(target=_fetch_actions, args=(dev,), daemon=True, name="hms").start()
    return hit[1]


# the buttons of Bambu Lab's list PixxelSpool offers, by their number there, and what each needs: a print that is on
# ("job"), or nothing. Left out: those that lead somewhere in Bambu Studio, those that need more than the code says, and
# switching off the fire alarm (29), which nobody should do from afar.
BUTTONS = {2: "job", 3: "job", 4: "job", 5: "job", 7: "", 8: "", 9: "", 11: "", 12: "job", 23: "", 24: "", 25: "job", 27: "job", 28: "job",
           34: "", 35: "", 51: "", 54: "job"}
NO_CLOSE = 39
# without that list (no internet, or none for the model), as Bambu Studio did it before there was one: errors while filament
# is loaded, that are tried again once they are dealt with, and those that ask whether filament comes out of the nozzle
RETRY = {"07018004", "07018005", "07018006", "07018007", "07008012", "07018012", "07028012", "07038012", "07FF8003", "07FF8004", "07FF8005",
         "07FF8006", "07FF8007", "07FF8010", "07FF8011", "07FF8012", "07FF8013", "12FF8007", "12008006"}
EXTRUDED = {"07FF8007", "12FF8007"}


def answers(print_error, serial: str, state: str, two_d: bool = False) -> list:
    """What can be answered to this print error now, the most likely first: numbers of Bambu Lab's list, or "done", "retry",
    "resume", "stop", "close" (clears the error) and "hide" (closes its window). state: that of the job. Nothing for laser
    and cutting jobs, they go on at the printer only."""
    try:
        ecode = f"{int(print_error or 0):08X}"
    except (TypeError, ValueError):
        return []
    dev = _dev(serial)
    if ecode == "00000000" or two_d or for_tool(ecode, dev):
        return []
    job = state in ("prepare", "slicing", "running", "pause")
    table = _actions(dev)
    if ecode in table:
        out = [a for a in table[ecode] if a in BUTTONS and (job or not BUTTONS[a])]
        return out or ([] if NO_CLOSE in table[ecode] else ["hide"])
    out = (["done"] if ecode in EXTRUDED else []) + (["retry"] if ecode in RETRY else [])
    if state == "pause":
        return (out or ["resume"]) + ["stop"]
    return out + ["close"]


def asks(msgs: list, print_error) -> Optional[dict]:
    """The message on the list that stands for the print error, which is the one that takes the answers: decode() leaves out
    the print error when a message says the same."""
    try:
        ecode = f"{int(print_error or 0):08X}"
    except (TypeError, ValueError):
        return None
    if ecode == "00000000":
        return None
    out = _runout(ecode)
    for same in (lambda m: m["ecode"] == ecode, lambda m: m["ecode"].startswith(ecode[:4]) and m["ecode"].endswith(ecode[4:]),
                 lambda m: by_hand(ecode) and by_hand(m["ecode"]), lambda m: out and (_runout(m["ecode"]) or ("?",))[0] == out[0]):
        if hit := next((m for m in msgs if same(m)), None):
            return hit
    return None


def _dev(serial: str) -> str:
    s = re.sub(r"[^0-9A-Za-z]", "", serial or "")[:3].upper()
    return s or "0"


# messages of the laser and cutting modules (H2 series), found by the English text of the code: PixxelSpool is about
# filament, it never shows them. The filament cutter of the extruders and the fire safety stay.
_TOOL = re.compile(r"laser|cutting (?:module|mat|platform|protection|mode)|cutting module|laser/cutting|blade|birdseye|"
                   r"module connector|engrav|2D production|crafttool|grip cutting mat|print ?then ?cut|visual marker was not|"
                   r"material not detected|no material detected|current material does not match|error detected on the mat", re.I)


# … but these stay: fire safety, the filament cutter, the camera's foreign object check, the homing laser and height
# probe of the printer itself, why a 3D print cannot start or was halted while a module or its mat is in the printer, and
# what happens to the filament then (drying stopped, loading not finished)
_KEEP = re.compile(r"fire|flame|extinguish|smoke|overheat|filament cutter|foreign object|horizontal laser|laser height probe|"
                   r"3D printing task|This is a printing task|install the build plate|task does not allow the installation|"
                   r"drying|loading/unloading process", re.I)


def text_of(ecode: str, dev: str, lang: str) -> str:
    """The text of one code in this language ("" while the list is still loading)."""
    return _texts(dev, LANGS.get(lang, "en"))["hms" if len(ecode) == 16 else "err"].get(ecode, "")


def for_tool(ecode: str, dev: str) -> bool:
    """A message of the laser or cutting module (decode leaves those out)."""
    return _tool_msg(_texts(dev, "en"), "hms" if len(ecode) == 16 else "err", ecode)


def alarm(ecode: str, dev: str) -> bool:
    """Fire, smoke or heat (or a code without a text): told while the laser or cutting module works as well. What else the
    printer says then is meant for the one who stands in front of it."""
    txt = _texts(dev, "en")["hms" if len(ecode) == 16 else "err"].get(ecode, "")
    return not txt or bool(re.search(r"\bfire\b|flame|extinguish|smoke|overheat", txt, re.I))


def _tool_msg(en: dict, sec: str, ecode: str) -> bool:
    txt = en[sec].get(ecode, "")
    return bool(txt) and bool(_TOOL.search(txt)) and not _KEEP.search(txt)


# a spool that ran out: the printer reports it in up to three ways at once, and in steps (wait while the rest is purged,
# then "insert a new one" or "switched to another slot"). Per slot (or AMS) only the most telling one is shown
_RUNOUT = re.compile(r"^(07|12|18)(\w\w)(?:2(\d)000002000[15]|2(\d)0000030002|(70)0000020007|(8011|[8C]030)|2(\d)0000030001)$")


def _runout(ecode: str) -> Optional[tuple]:
    """(AMS, slot or "", rank) of a message "filament ran out", the lowest rank says the most; None for others."""
    if ecode == "03008015":         # external spool of the A1
        return "", "", 3
    m = _RUNOUT.match(ecode)
    if not m:
        return None
    ams = m[1] if m[1] == "12" else m[1] + m[2]
    return (ams, m[3] or m[4], 0) if m[3] or m[4] else (ams, "", 2) if m[5] else (ams, "", 3) if m[6] else (ams, m[7], 4)


# loading or unloading the external spool by hand, the printer asks for each step: pull the filament out, push it in,
# does it come out of the nozzle? No error; it comes as an HMS code and as a print error at once
_HAND = re.compile(r"^(?:(?:07|12|18)F[EF](?:800[367]|C0(?:0[3689A]|1[012])|200000020004|700000020003)|12FF8005)$")


def by_hand(ecode: str) -> bool:
    """The printer asks for something while the external spool is loaded or unloaded by hand."""
    return bool(_HAND.match(ecode))


def passing(ecode: str) -> bool:
    """Only a step on the way ("filament ran out, please wait"): what comes of it follows within a minute."""
    r = _runout(ecode)
    return bool(r) and r[2] == 4


def ran_out(hms: list) -> dict:
    """The AMS slots whose spool just ran out, from the raw messages: {code: (AMS unit, slot, switched to another slot)};
    (None, None, False) for an external spool. Messages without a slot are left out: they come with one that has it."""
    out = {}
    for h in hms or []:
        try:
            ecode = f"{int(h.get('attr', 0)):08X}{int(h.get('code', 0)):08X}"
        except (TypeError, ValueError, AttributeError):
            continue
        r = _runout(ecode)
        if not r:
            continue
        if ecode[2:4] in ("FE", "FF"):
            out[ecode] = (None, None, False)
        elif r[1]:
            out[ecode] = ((128 if ecode[:2] == "18" else 0) + int(ecode[2:4], 16), int(r[1]), ecode.endswith("00030002"))
    return out


def _once(msgs: list) -> list:
    """The messages without those that say the same as another one: see _RUNOUT."""
    outs = {m["ecode"]: r for m in msgs if (r := _runout(m["ecode"]))}
    def told(a: tuple) -> bool:
        return any(b[2] < a[2] and (b[0] == a[0] or not a[0]) and (not a[1] or not b[1] or a[1] == b[1]) for b in outs.values())
    msgs = [m for m in msgs if m["ecode"] not in outs or not told(outs[m["ecode"]])]
    hand = [m for m in msgs if by_hand(m["ecode"])]     # one is enough: the print error is the step it waits for now
    return [m for m in msgs if m not in hand[:-1]]


def decode(hms: list, print_error: int, serial: str, lang: str, quiet: bool = False) -> list:
    """Current messages as a list of {code, ecode, text, level, area, quiet, url}. Codes without a text that are only
    "common" or "info", or in SILENT, are left out unless `quiet` (Options: show them as a quiet line)."""
    lang = LANGS.get(lang, "en")
    dev = _dev(serial)
    t = _texts(dev, lang)
    en = t if lang == "en" else _texts(dev, "en")
    out, seen = [], set()
    for h in hms or []:
        try:
            attr, code = int(h.get("attr", 0)), int(h.get("code", 0))
        except (TypeError, ValueError, AttributeError):
            continue
        ecode = f"{attr:08X}{code:08X}"
        if ecode in seen or _tool_msg(en, "hms", ecode):
            continue
        seen.add(ecode)
        text, level = t["hms"].get(ecode, ""), LEVEL.get(code >> 16, "bad")
        # #110: no text and only "common"/"info": the printer itself does not show these (e.g. network codes)
        out.append({"code": "_".join(ecode[i:i + 4] for i in range(0, 16, 4)), "ecode": ecode,
                    "text": text, "level": "info" if by_hand(ecode) else level, "area": AREA.get(ecode[:2], ""),
                    "quiet": not text and (level in ("warn", "info") or ecode in SILENT),
                    "url": LINK.format(ecode=ecode, dev=dev, lang=lang)})
    try:
        pe = int(print_error or 0)
    except (TypeError, ValueError):
        pe = 0
    if pe:
        ecode = f"{pe:08X}"
        if _tool_msg(en, "err", ecode):
            pass
        elif not any(e["ecode"].startswith(ecode[:4]) and e["ecode"].endswith(ecode[4:]) for e in out):
            out.append({"code": f"{ecode[:4]}_{ecode[4:]}", "ecode": ecode, "text": t["err"].get(ecode, ""),
                        "level": "info" if by_hand(ecode) else "bad", "area": AREA.get(ecode[:2], ""), "quiet": False,
                        "url": LINK.format(ecode=ecode, dev=dev, lang=lang)})
    out = _once(out)
    return out if quiet else [m for m in out if not m["quiet"]]
