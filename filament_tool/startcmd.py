"""The start of a print as Bambu Studio sends it: how the printer calibrates before it ("Auto" leaves that to the
printer), the build plate of the file and, on printers with a hotend rack (H2C), which hotend prints which filament.
That last choice is the printer's own: it is asked first (get_auto_nozzle_mapping) and its answer goes into the command.
Without a usable answer the command says nothing about it, and the printer chooses when it starts."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
import zipfile
from typing import Optional

from . import zips

# they decide themselves whether to calibrate ("Auto"), and those with two nozzles
AUTO = ("H2", "H3", "P2S", "P3C", "X2D", "A2L")
TWO = ("H2D", "H2C", "H3C", "P3C", "X2D")
MODES = {"off": 0, "on": 1, "auto": 2}
BEDS = ("cool_plate", "eng_plate", "hot_plate", "textured_plate", "textured_cool_plate", "supertack_plate")
EXTERNAL = (254, 255)
RACK = 16                       # the positions of the rack start here, 0 is the right nozzle and 1 the left one
SLOTS = 32                      # as many filaments as the printer takes in a mapping
FLOW = {"HS": "Standard", "HH": "High Flow"}


def knows_auto(model: str) -> bool:
    return model.startswith(AUTO)


def mode(v, model: str) -> str:
    """"auto", "on" or "off" from what a page or the queue asks for (true / false: a switch)."""
    v = v if isinstance(v, str) and v in MODES else "off" if v is False else "on" if v is True else "auto"
    return "on" if v == "auto" and not knows_auto(model) else v


def _int(v, default: int = -1) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return default


def plate(path, number: int) -> dict:
    """What the start needs from a sliced file: {"bed", "dynamic", "fils": [{id, fid, color, side, group, dia, vol}]}.
    side: 1 left, 2 right. Files of older slicers name no nozzles: then "fils" is empty."""
    out: dict = {"bed": "", "dynamic": False, "fils": []}
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            js = f"Metadata/plate_{int(number)}.json"
            if js in names and z.getinfo(js).file_size <= 5 * 1024 * 1024:
                bed = (json.loads(zips.read(z, js)) or {}).get("bed_type")
                out["bed"] = bed if bed in BEDS else ""
            if "Metadata/slice_info.config" not in names or z.getinfo("Metadata/slice_info.config").file_size > 5 * 1024 * 1024:
                return out
            root = ET.fromstring(zips.read(z, "Metadata/slice_info.config"))
    except (OSError, ValueError, KeyError, AttributeError, zipfile.BadZipFile, ET.ParseError):
        return out
    for p in root.findall("plate"):
        meta = {m.get("key"): m.get("value") for m in p.findall("metadata")}
        if _int(meta.get("index")) != int(number):
            continue
        out["dynamic"] = str(meta.get("enable_filament_dynamic_map")).lower() == "true"
        side = {n.get("id"): _int(n.get("extruder_id")) for n in p.findall("nozzle")}
        # the order the filaments come in: the layers list them from 0
        order: list = []
        for x in p.iter("layer_filament_list"):
            order += [i for i in (_int(t) for t in str(x.get("filament_list") or "").split()) if i >= 0 and i not in order]
        for f in p.findall("filament"):
            fid, group = _int(f.get("id")), str(f.get("group_id") or "")
            if 0 < fid <= SLOTS and side.get(group) in (1, 2) and _int(f.get("nozzle_diameter"), 0) >= 0:
                out["fils"].append({"id": fid, "fid": f.get("tray_info_idx") or "", "side": side[group], "group": _int(group),
                                    "color": (f.get("color") or "").lstrip("#").upper()[:8], "dia": f.get("nozzle_diameter"),
                                    "vol": f.get("volume_type") or "", "at": order.index(fid - 1) if fid - 1 in order else len(order)})
        if len(out["fils"]) != len(p.findall("filament")):      # a filament without a clear nozzle: nothing to ask with
            out["fils"] = []
        break
    return out


def _dia(v) -> str:
    try:
        return "%.2f" % float(v)
    except (TypeError, ValueError):
        return ""


def _nozzles(state: dict) -> list:
    """The hotends the printer has, as the question lists them. The one on the right nozzle that came from the rack
    counts with its place there."""
    noz = ((state.get("device") or {}).get("nozzle")) or {}
    tar, out = _int(noz.get("tar_id")), []
    for n in noz.get("info") or []:
        pos, vol = _int(n.get("id")), FLOW.get(str(n.get("type") or "").upper()[:2], "")
        if pos < 0 or not _dia(n.get("diameter")) or not vol or _int(n.get("stat"), 0) >> 1 & 3:      # not known, or not in order
            continue
        out.append({"pos": tar if pos == 0 and tar >= 0 else pos, "nozzle_d": _dia(n.get("diameter")), "nozzle_v": vol,
                    "wear": n.get("wear") if isinstance(n.get("wear"), (int, float)) else 0,
                    "cate": n.get("fila_id") or "", "color": n.get("color_m") or "00000000"})
    return sorted(out, key=lambda n: n["pos"])


def question(state: dict, info: dict, picked: dict, flow: int) -> Optional[dict]:
    """What to ask the printer: which hotend for which filament. None when there is nothing to choose: no rack, only the
    left nozzle in use, or a file that does not say enough."""
    from .bambu import HT_BASE
    nozzles, fils = _nozzles(state), info.get("fils") or []
    if not any(n["pos"] >= RACK for n in nozzles) or info.get("dynamic") or not any(f["side"] == 2 for f in fils):
        return None
    if any(picked.get(f["id"]) is None or not _dia(f["dia"]) or not f["vol"] for f in fils):
        return None
    seq, ams = [-1] * (max(f["id"] for f in fils) + 1), [0xFFFF] * (SLOTS + 1)
    for i, f in enumerate(sorted(fils, key=lambda f: (f["at"], f["id"]))):
        seq[f["id"]] = i
        g = picked[f["id"]]
        ams[f["id"]] = g << 8 if g >= HT_BASE else g // 4 << 8 | g % 4       # AMS HT and the holders have one slot
    return {"print": {"command": "get_auto_nozzle_mapping", "calibration": flow, "extrude_cali_manual_mode": 0,
                      "filament_seq": seq, "ams_mapping": ams, "nozzle_info": nozzles,
                      "fila_info": [{"id": f["id"], "direction": f["side"], "group": f["group"], "nozzle_d": _dia(f["dia"]),
                                     "nozzle_v": f["vol"], "cate": f["fid"], "color": (f["color"] + "FF")[:8]} for f in fils]}}


def answer(reply, state: dict, info: dict) -> Optional[list]:
    """The mapping in the printer's answer, when it is complete and fits: a hotend of the sliced size on the sliced side
    for every filament. A wrong one would print in the air, so anything else counts as no answer."""
    got = reply.get("mapping") if isinstance(reply, dict) else None
    if not isinstance(got, list) or not all(type(v) is int for v in got):
        return None
    have = {n["pos"]: n for n in _nozzles(state)}
    for f in info["fils"]:
        pos = got[f["id"] - 1] if f["id"] <= len(got) else -1
        n = have.get(pos)
        if not n or (pos == 1) != (f["side"] == 1) or n["nozzle_d"] != _dia(f["dia"]) or n["nozzle_v"] != f["vol"]:
            return None
    return got[:SLOTS]


def command(model: str, remote: str, name: str, number: int, ams_mapping: list, ams_mapping2: list, level: str, flow: str,
            timelapse: bool, info: dict, nozzles: Optional[list] = None) -> dict:
    """The command itself. The A and P1 series take the file as file:///sdcard/…, the others (X1, H2 …) as ftp:///…"""
    two = model.startswith(TWO)
    both = len({f["side"] for f in info.get("fils") or []}) > 1
    out = {"command": "project_file", "param": f"Metadata/plate_{int(number)}.gcode",
           "url": ("file:///sdcard" if model.startswith(("A1", "A2", "P1")) else "ftp://") + remote, "file": remote,
           "subtask_name": name, "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0", "md5": "",
           "bed_type": info.get("bed") or "auto", "timelapse": bool(timelapse), "vibration_cali": True, "layer_inspect": True,
           "bed_leveling": level == "on", "auto_bed_leveling": MODES[level],
           "flow_cali": flow == "on", "extrude_cali_flag": MODES[flow], "extrude_cali_manual_mode": 0,
           # the distance between the nozzles only matters when both print
           "nozzle_offset_cali": MODES["auto" if two and both else "off"],
           "use_ams": any(m >= 0 and m not in EXTERNAL for m in ams_mapping),
           # with two nozzles only ams_mapping2 names the spool on the holder
           "ams_mapping": [-1 if two and m in EXTERNAL else m for m in ams_mapping], "ams_mapping2": ams_mapping2}
    if nozzles:
        out["nozzle_mapping"] = nozzles
    return {"print": out}

