"""Spools that belong back in the storage, on the pixel clock (32 x 8 or 52 x 16). Of each first the spool: the whole clock lights up in its
color, then the name of the color stands on it. Then its slot: what is on the label, and the storage as a small picture in which the slot
blinks. Several take turns. clocks.py gives a view what is needed here with about(), clock_ng.py sends the pictures."""
from __future__ import annotations

import colorsys
from typing import Optional

from . import settings
from .clock_wide import AMBER, BIG, CHEVRON, SMALL, SUB, WHITE, Screen, _rgb, plain, width

COLOR_MS, NAME_MS, ON_MS, OFF_MS, BLINKS = 600, 1300, 550, 250, 4       # the color alone, with its name; the blinking slot on, off, how often
SPOOL_MS = COLOR_MS + NAME_MS + BLINKS * (ON_MS + OFF_MS)          # what one spool takes
MOST = 8                # spools in one message (a TC001 takes 8 KB); the next ones follow when one is put away
CELL, CELL_LIT = (46, 46, 52), (92, 92, 104)            # a slot of the small storage; those in the row and column of the right one
BLACK = (0, 0, 0)

# a color in one word, for a name that is too long for the clock
WORDS = {"black": ("SCHWARZ", "BLACK", "NEGRO", "NOIR", "ZWART"), "white": ("WEISS", "WHITE", "BLANCO", "BLANC", "WIT"),
         "grey": ("GRAU", "GREY", "GRIS", "GRIS", "GRIJS"), "red": ("ROT", "RED", "ROJO", "ROUGE", "ROOD"),
         "orange": ("ORANGE", "ORANGE", "NARANJA", "ORANGE", "ORANJE"), "brown": ("BRAUN", "BROWN", "MARRON", "BRUN", "BRUIN"),
         "beige": ("BEIGE",) * 5, "yellow": ("GELB", "YELLOW", "AMARIL.", "JAUNE", "GEEL"), "green": ("GRÜN", "GREEN", "VERDE", "VERT", "GROEN"),
         "cyan": ("TÜRKIS", "CYAN", "TURQ.", "TURQ.", "TURKOOIS"), "blue": ("BLAU", "BLUE", "AZUL", "BLEU", "BLAUW"),
         "purple": ("LILA", "PURPLE", "MORADO", "VIOLET", "PAARS"), "pink": ("ROSA", "PINK", "ROSA", "ROSE", "ROZE"),
         "clear": ("KLAR", "CLEAR", "TRANSP.", "TRANSP.", "HELDER"),
         "several": ("BUNT", "MULTI", "MULTI", "MULTI", "MULTI")}
LANGS = ("de", "en", "es", "fr", "nl")


def family(colors: list) -> str:
    """The color as one would call it across the room."""
    if len(colors) > 1:
        return "several"
    if not colors:
        return ""
    hue, light, sat = colorsys.rgb_to_hls(*(v / 255 for v in _rgb(colors[0])))
    hue, chroma = hue * 360, sat * (1 - abs(2 * light - 1))
    if light < 0.13:
        return "black"
    if light > 0.9 or light > 0.82 and chroma < 0.12:
        return "white"
    if chroma < 0.1:
        return "grey"
    if hue < 15 or hue >= 345:
        return "pink" if light > 0.68 else "brown" if light < 0.24 or light < 0.45 and chroma < 0.5 else "red"
    if hue < 41:
        return "beige" if light > 0.68 else "brown" if light < 0.42 and chroma < 0.62 or light < 0.3 or chroma < 0.4 else "orange"
    if hue < 70:
        return "beige" if light > 0.68 and chroma < 0.45 else "brown" if light < 0.25 else "yellow"
    if hue < 165:
        return "green"
    if hue < 195:
        return "cyan"
    if hue < 248:
        return "blue"
    return "purple" if hue < 292 else "pink"


def one_word(name: str, colors: list, lang: str) -> str:
    """The color in one word: the one its name ends with ("Jade White", "Kakaobraun"), else what the color looks like."""
    at = LANGS.index(lang if lang in LANGS else "en")
    name = plain(name)
    if name.startswith(("TRANSPAR", "DURCHSICHT", "CLEAR", "NATUR")) and " " not in name or name == "KLAR":      # its color is only a stand-in
        return WORDS["clear"][at]
    words = [w[at] for k, w in WORDS.items() if k != "several" and "." not in w[at]]
    hits = [w for w in words if name.endswith(w)]
    return max(hits, key=len) if hits and len(colors) == 1 else WORDS[f][at] if (f := family(colors)) else ""


def about(conn, sp: dict, colors: list) -> dict:
    """What the pictures need besides color and slot: "cn" the name of the color, "cw" in one word, "m" its place in the
    storage as [rows, columns, row, column] (none for a slot outside of it)."""
    lang = settings.lang()
    name = (sp.get("name_de") if lang == "de" else sp.get("name_en")) or sp.get("color_name") or ""
    out = {"cn": plain(name)[:30], "cw": one_word(name, colors, lang)}
    at = conn.execute("SELECT cabinet, row, pos FROM slots WHERE id = ? AND kind = 'cabinet'", (sp.get("slot_id"),)).fetchone()
    if at:      # behind another one (from 100 on): the same place in the picture
        rows, cols = conn.execute("SELECT MAX(row), MAX(pos % 100) FROM slots WHERE cabinet = ? AND kind = 'cabinet'", (at["cabinet"],)).fetchone()
        if rows and cols and at["pos"] % 100:
            out["m"] = [rows, cols, at["row"], at["pos"] % 100]
    return out


def _fill(s: Screen, colors: list, w: int) -> None:
    cols = [_rgb(c) for c in colors] or [SUB]
    for y in range(s.h):
        for x in range(w):
            c = cols[min(x * len(cols) // w, len(cols) - 1)]
            if sum(c) < 90:             # black filament: a grey edge
                c = (88, 88, 92) if y in (0, s.h - 1) or x in (0, w - 1) else (30, 30, 34)
            s.set(x, y, c)


def _name(v: dict, w: int, h: int, named: bool) -> Screen:
    """The whole clock in the color, named: with its name, white on black (on the color itself it is hard to read)."""
    colors, full, word = v.get("c") or [], plain(v.get("cn")), plain(v.get("cw"))
    s, room = Screen(w, h), w - 2
    _fill(s, colors, w)
    words = full.split()
    halves = [" ".join(words[:i]) for i in range(1, len(words))]
    lines, font = [], SMALL
    if not named:
        return s
    for text in filter(None, (full, word)):
        if width(BIG, text) <= room and (h > 8 or text == word):
            lines, font = [text], BIG
        elif width(SMALL, text) <= room:
            lines = [text]
        elif h > 8 and text == full and (fit := [a for a in halves if max(width(SMALL, a), width(SMALL, full[len(a) + 1:])) <= room]):
            a = min(fit, key=lambda a: abs(len(a) * 2 - len(full)))
            lines = [a, full[len(a) + 1:]]
        if lines:
            break
    tall = 7 if font is BIG else 5
    y = (h - len(lines) * tall - (len(lines) - 1) * 2) // 2
    most = max((width(font, text) for text in lines), default=0)
    side = 2 if most + 8 <= w else 1            # around the name; something of the color stays on both sides
    for j in range(y - 1, y + len(lines) * (tall + 2) - 1) if lines else ():
        for i in range((w - most) // 2 - side, (w - most) // 2 + most + side):
            s.set(i, j, BLACK)
    for text in lines:
        s.text(font, (w - width(font, text)) // 2, y, text, WHITE, w)
        y += tall + 2
    return s


def _label(text: str, font: dict) -> tuple:
    """The code of a slot in parts, with gaps instead of dashes where it is tight: (parts, width)."""
    parts = [p for p in text.split("-") if p]
    return parts, sum(width(font, p) for p in parts) + 3 * (len(parts) - 1)


def _slot(v: dict, w: int, h: int, on: bool) -> Optional[Screen]:
    """The code of its slot, and where that is in the storage. None: the code is too long for this clock."""
    s, text, m = Screen(w, h), plain(v.get("t")), v.get("m")
    edge = 6 if h > 8 else 0
    gap, wide, high = (0, 0, 0)
    if m:
        rows, cols, r, k = m
        cw, ch = max(1, min(3, (11 if h > 8 else 12) // cols)), max(1, min(3, h // rows))
        wide, high, gap = min(cols * cw, 12), min(rows * ch, h), 2
    for with_map in ([True, False] if m else [False]):
        left = edge + 2 if edge else 0 if with_map else 5
        room = w - left - (wide + gap if with_map else 0)
        dashes = width(BIG, text) <= room
        fonts = [f for f in (BIG, SMALL) if (width(f, text) if dashes else _label(text, f)[1]) <= room]
        if fonts:
            break
    else:
        if h <= 8:
            return None
        fonts = [SMALL]         # cut off at the end
    font = fonts[0]
    if edge or not with_map:
        _fill(s, v.get("c") or [], edge or 3)
    x0 = left if edge or not with_map else wide + gap + (room - (width(font, text) if dashes else _label(text, font)[1])) // 2
    name = next((n for n in (plain(v.get("cn")), plain(v.get("cw"))) if n and width(SMALL, n) <= room), "") if h > 8 else ""
    y = 0 if h <= 8 or name else (h - 7) // 2
    if font is SMALL:
        y += 1
    if dashes:
        s.text(font, x0, y, text, WHITE, w)
    else:
        x = x0
        for p in _label(text, font)[0]:
            x = s.text(font, x, y, p, WHITE, w) + 2
    if name:
        s.text(SMALL, x0, 10, name, SUB, w)
    if h <= 8:                  # a line in its color below the code
        inks = [_rgb(c) for c in v.get("c") or []] or [AMBER]
        a = wide + gap if with_map else 5
        for x in range(a, w):
            c = inks[(x - a) * len(inks) // (w - a)]
            s.set(x, 7, c if sum(c) >= 90 else (88, 88, 92))
    if with_map:
        mx, my = (w - wide if edge else 0), (h - high) // 2
        col = lambda i: i // cw if cols * cw <= wide else i * cols // wide          # noqa: E731
        row = lambda j: j // ch if rows * ch <= high else j * rows // high          # noqa: E731
        at = ({i for i in range(wide) if col(i) == k - 1} or {(k - 1) * wide // cols}, {j for j in range(high) if row(j) == r - 1} or {(r - 1) * high // rows})
        for j in range(high):
            for i in range(wide):
                here = i in at[0] and j in at[1]
                s.set(mx + i, my + j, (WHITE if on else BLACK) if here else CELL_LIT if i in at[0] or j in at[1] else CELL)
    elif h > 8 and w - left >= 5 + width(font, text):
        s.rows(w - 4, y + 1, CHEVRON, AMBER if on else BLACK)
    return s


def pages(view: dict, w: int, h: int) -> tuple:
    """The pictures of a "back" view and how long each stays (ms). ([], []): a slot has a name too long for the display."""
    out, ms, every = [], [], [view, *(view.get("more") or [])][:MOST]
    times = 1 if len(every) <= 4 else 2         # many: it blinks half as often, half as fast
    for v in every:
        lit, dark = (_slot(v, w, h, on) for on in (True, False))
        if not lit:
            return [], []
        if v.get("c"):
            out += [_name(v, w, h, named).px for named in (False, True)]
            ms += [COLOR_MS, NAME_MS]
        for _ in range(BLINKS // times):
            out += [lit.px, dark.px]
            ms += [ON_MS * times, OFF_MS * times]
    return out, ms
