"""The views of clocks.py drawn for a wide pixel clock (TC002, 52 x 16) as one picture: AWTRIX NG shows a GIF of that
size as it is, so PixxelSpool draws the whole display itself (clock_ng.py sends it as the icon, without text).

The spool reaches beyond the left edge: a big arc that turns, and 42 pixels for the text next to it (top: the main value in the
big font, below: what it is in the small one). Fonts and colors as in the pictures of the clock window (tools/dev/clock_face.h).
"""
from __future__ import annotations

import math
from typing import Optional

W, H = 52, 16
X = 10                  # the text starts here, next to the arc of the spool
FRAMES = 12             # pictures of an animation, MS each
MS = 100
WHITE, SUB, QUIET, TRACK = (235, 235, 225), (150, 150, 145), (95, 95, 90), (38, 38, 38)
AMBER, RED, GREEN, BLUE, PINK = (255, 140, 0), (255, 25, 15), (30, 210, 70), (40, 130, 255), (255, 20, 110)

BIG = {
    " ": "..|..|..|..|..|..|..", "!": "#|#|#|#|#|.|#", "$": ".#.|###|#..|###|..#|###|.#.",
    "%": "##...|##..#|...#.|..#..|.#...|#..##|...##", "+": "...|...|.#.|###|.#.|...|...", ",": "..|..|..|..|..|.#|#.",
    "-": "..|..|..|##|..|..|..", ".": ".|.|.|.|.|.|#", "0": ".##.|#..#|#..#|#..#|#..#|#..#|.##.",
    "1": "..#.|.##.|..#.|..#.|..#.|..#.|.###", "2": ".##.|#..#|...#|..#.|.#..|#...|####",
    "3": ".##.|#..#|...#|.##.|...#|#..#|.##.", "4": "#..#|#..#|#..#|####|...#|...#|...#",
    "5": "####|#...|###.|...#|...#|#..#|.##.", "6": ".##.|#...|#...|###.|#..#|#..#|.##.",
    "7": "####|...#|...#|..#.|..#.|.#..|.#..", "8": ".##.|#..#|#..#|.##.|#..#|#..#|.##.",
    "9": ".##.|#..#|#..#|.###|...#|...#|.##.", ":": ".|.|#|.|#|.|.", "?": ".##.|#..#|...#|..#.|.#..|....|.#..",
    "A": ".##.|#..#|#..#|####|#..#|#..#|#..#", "B": "###.|#..#|#..#|###.|#..#|#..#|###.",
    "C": ".##.|#..#|#...|#...|#...|#..#|.##.", "D": "###.|#..#|#..#|#..#|#..#|#..#|###.",
    "E": "####|#...|#...|###.|#...|#...|####", "F": "####|#...|#...|###.|#...|#...|#...",
    "G": ".##.|#..#|#...|#.##|#..#|#..#|.###", "H": "#..#|#..#|#..#|####|#..#|#..#|#..#",
    "I": "###|.#.|.#.|.#.|.#.|.#.|###", "J": "..##|...#|...#|...#|...#|#..#|.##.",
    "K": "#..#|#..#|#.#.|##..|#.#.|#..#|#..#", "L": "#...|#...|#...|#...|#...|#...|####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#", "N": "#..#|##.#|##.#|#.##|#.##|#..#|#..#",
    "O": ".##.|#..#|#..#|#..#|#..#|#..#|.##.", "P": "###.|#..#|#..#|###.|#...|#...|#...",
    "Q": ".##.|#..#|#..#|#..#|#..#|#.#.|.#.#", "R": "###.|#..#|#..#|###.|#.#.|#..#|#..#",
    "S": ".###|#...|#...|.##.|...#|...#|###.", "T": "###|.#.|.#.|.#.|.#.|.#.|.#.",
    "U": "#..#|#..#|#..#|#..#|#..#|#..#|.##.", "V": "#...#|#...#|#...#|#...#|.#.#.|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#", "X": "#..#|#..#|.##.|.##.|.##.|#..#|#..#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..", "Z": "####|...#|..#.|..#.|.#..|#...|####",
    "£": "..##|.#..|.#..|###.|.#..|.#..|####", "°": "##|##|..|..|..|..|..", "Ä": "#..#|....|.##.|#..#|####|#..#|#..#",
    "Ö": "#..#|....|.##.|#..#|#..#|#..#|.##.", "Ü": "#..#|....|#..#|#..#|#..#|#..#|.##.",
    "€": "..###|.#...|####.|.#...|####.|.#...|..###",
}        # 7 high

SMALL = {
    " ": "..|..|..|..|..", "!": "#|#|#|.|#", "%": "#.#|..#|.#.|#..|#.#", "-": "..|..|##|..|..", ".": ".|.|.|.|#",
    "/": "..#|..#|.#.|#..|#..", "0": "###|#.#|#.#|#.#|###", "1": ".#.|##.|.#.|.#.|###", "2": "###|..#|###|#..|###",
    "3": "###|..#|.##|..#|###", "4": "#.#|#.#|###|..#|..#", "5": "###|#..|###|..#|###", "6": "###|#..|###|#.#|###",
    "7": "###|..#|.#.|.#.|.#.", "8": "###|#.#|###|#.#|###", "9": "###|#.#|###|..#|###", ":": ".|#|.|#|.",
    "?": "###|..#|.#.|...|.#.", "A": ".#.|#.#|###|#.#|#.#", "B": "##.|#.#|##.|#.#|##.", "C": ".##|#..|#..|#..|.##",
    "D": "##.|#.#|#.#|#.#|##.", "E": "###|#..|##.|#..|###", "F": "###|#..|##.|#..|#..", "G": ".##|#..|#.#|#.#|.##",
    "H": "#.#|#.#|###|#.#|#.#", "I": "#|#|#|#|#", "J": "..#|..#|..#|#.#|.#.", "K": "#.#|#.#|##.|#.#|#.#",
    "L": "#..|#..|#..|#..|###", "M": "#...#|##.##|#.#.#|#...#|#...#", "N": "#..#|##.#|#.##|#..#|#..#",
    "O": ".#.|#.#|#.#|#.#|.#.", "P": "##.|#.#|##.|#..|#..", "Q": ".#.|#.#|#.#|.#.|..#", "R": "##.|#.#|##.|#.#|#.#",
    "S": ".##|#..|.#.|..#|##.", "T": "###|.#.|.#.|.#.|.#.", "U": "#.#|#.#|#.#|#.#|###", "V": "#.#|#.#|#.#|#.#|.#.",
    "W": "#...#|#...#|#.#.#|##.##|#...#", "X": "#.#|#.#|.#.|#.#|#.#", "Y": "#.#|#.#|.#.|.#.|.#.",
    "Z": "###|..#|.#.|#..|###", "g": ".##|#.#|.##|..#|##.", "h": "#..|#..|##.|#.#|#.#",
    "m": ".....|.....|####.|#.#.#|#.#.#", "Ä": "#.#|.#.|#.#|###|#.#", "Ö": "#.#|...|###|#.#|###",
    "Ü": "#.#|...|#.#|#.#|###", "€": ".##|#..|###|#..|.##",
}      # 5 high

TICK = (".......", "......#", ".....##", "#...##.", "##.##..", ".###...", "..#....")
CROSS = ("##...##", ".##.##.", "..###..", "...#...", "..###..", ".##.##.", "##...##")
DROP = ("...#...", "..###..", "..###..", ".#####.", "#######", "#######", ".#####.")
THERMO = ("..#..", ".#.#.", ".#.#.", ".###.", ".###.", "#####", "#####", ".###.")
NOZZLE = ("#####", "#####", "#####", ".###.", "..#..")
CHEVRON = ("#..", ".#.", "..#", ".#.", "#..")
ASK = (".###.", "#...#", "....#", "..##.", "..#..", ".....", "..#..")
GLASS = ("#######", ".#...#.", "..#.#..", "...#...", "..#.#..", ".#...#.", "#######")
PRINTER = ("#######", "#.....#", "#.###.#", "#..#..#", "#.....#", "#######", ".......")
FOLDER = (".......", "###....", "#######", "#.....#", "#.....#", "#######", ".......")


def _rgb(c) -> tuple:
    s = str(c or "").lstrip("#")
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return QUIET


def dim(c: tuple, f: float) -> tuple:
    return tuple(max(0, min(255, int(v * f))) for v in c)


def _glyph(font: dict, ch: str) -> list:
    return (font.get(ch) or font.get(ch.upper()) or font.get(" ") or font["?"]).split("|")       # a sign it lacks: a gap


def width(font: dict, s: str) -> int:
    return max(0, sum(len(_glyph(font, ch)[0]) + 1 for ch in s) - 1)


def plain(s: str) -> str:
    """Only what the fonts have: capitals, digits and a few signs; ä ö ü stay (both fonts have them)."""
    s = str(s or "").upper().replace("ß", "SS")
    return "".join(ch if (ch in BIG or ch in SMALL) else " " for ch in s).strip()


class Screen:
    def __init__(self, w: int = W, h: int = H) -> None:
        self.w, self.h = w, h
        self.px = [[(0, 0, 0)] * w for _ in range(h)]

    def set(self, x: int, y: int, c: tuple) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def rows(self, x: int, y: int, rows, c: tuple, k: int = 1) -> None:
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch == "#":
                    for a in range(k):
                        for b in range(k):
                            self.set(x + i * k + a, y + j * k + b, c)

    def text(self, font: dict, x: int, y: int, s: str, c: tuple, upto: int = W) -> int:
        for ch in s:
            g = _glyph(font, ch)
            if x + len(g[0]) > upto:            # what does not fit is left out
                break
            self.rows(x, y, g, c)
            x += len(g[0]) + 1
        return x

    def line(self, x: int, y: int, s: str, c: tuple, upto: int = W) -> int:
        """In the big font if it fits, else in the small one (a line lower)."""
        s = plain(s)
        if width(BIG, s) <= upto - x:
            return self.text(BIG, x, y, s, c, upto)
        return self.text(SMALL, x, y + 1, s, c, upto)

    def bar(self, x: int, y: int, w: int, pct: float, c: tuple) -> None:
        n = round(w * max(0.0, min(100.0, pct)) / 100)
        for i in range(w):
            self.set(x + i, y, c if i < n else TRACK)

    def runner(self, x: int, y: int, w: int, at: float, c: tuple, n: int = 7) -> None:
        """A light that runs to and fro on a line (at 0..1: once there and back): something is going on."""
        p = (w - n) * (0.5 - 0.5 * math.cos(2 * math.pi * at))
        for i in range(w):
            self.set(x + i, y, c if p - 0.5 <= i < p + n - 0.5 else TRACK)

    def spool(self, x0: int, y0: int, size: int, colors: list, turn: float, f: float = 1.0) -> None:
        """A spool from the front in the square x0, y0, size: its colors go round, one color gets a glint that runs around."""
        cols = [_rgb(c) for c in colors] or [QUIET]
        r = size / 2
        cx, cy = x0 + r, y0 + r
        for y in range(max(0, y0), min(H, y0 + size)):
            for x in range(max(0, x0), min(W, x0 + size)):
                dx, dy = x + 0.5 - cx, y + 0.5 - cy
                d = math.hypot(dx, dy)
                if d > r or r * 0.3 <= d < r * 0.45 or d < r * 0.15:
                    continue
                if d < r * 0.3:
                    c = QUIET
                else:
                    a = math.atan2(dy, dx) - turn
                    u = a / (2 * math.pi) - math.floor(a / (2 * math.pi))
                    c = cols[min(int(u * len(cols)), len(cols) - 1)]
                    if sum(c) < 90:         # black filament: a grey edge
                        c = (88, 88, 92) if d > r * 0.85 else (30, 30, 34)
                    elif len(cols) == 1 and u > 0.9 and d > r * 0.7:
                        c = tuple(int(v + (255 - v) * 0.7) for v in c)
                self.set(x, y, dim(c, f))

    def arc(self, colors: list, turn: float, f: float = 1.0) -> None:
        """The spool beyond the left edge."""
        self.spool(-15, -3, 22, colors, turn, f)       # its hub stays beyond the edge, only the filament shows

    def warn(self, x0: int, y0: int, c: tuple, mark: tuple) -> None:
        """A warning triangle, 15 wide and 14 high, with an exclamation mark."""
        for y in range(14):
            h = round(y * 0.55)
            lo, hi = 7 - h, 7 + h
            for x in range(lo, hi + 1):
                if y == 13 or x - lo < 2 or hi - x < 2:
                    self.set(x0 + x, y0 + y, c)
        for y in (4, 5, 6, 7, 8, 10, 11):
            self.set(x0 + 7, y0 + y, mark)


def _frames(draw, n: int = FRAMES) -> list:
    out = []
    for k in range(n):
        s = Screen()
        draw(s, k)
        out.append(s.px)
    return out


TURN = lambda k: k * 2 * math.pi / FRAMES       # noqa: E731


def frames(view: dict) -> Optional[list]:
    """The pictures (52 x 16, rows of (r, g, b)) of a view of clocks.py; one picture when nothing moves, None: not drawn here."""
    k, c, t, sub = view.get("k"), view.get("c") or [], str(view.get("t") or ""), plain(view.get("n") or "")
    pulse = lambda i: 0.3 + 0.7 * (0.5 + 0.5 * math.cos(2 * math.pi * i / FRAMES))       # noqa: E731
    if k in ("spool", "new", "unknown", "dried"):
        def draw(s, i):
            s.arc(c, TURN(i))
            if k == "new":
                s.line(X, 0, view.get("t2") or t, WHITE)
                s.text(SMALL, X, 10, plain(t if view.get("t2") else sub), AMBER)
            elif k == "unknown":
                s.rows(X, 0, ASK, AMBER)
                s.text(SMALL, X, 10, plain(t), AMBER)
                s.text(SMALL, X, 10, sub, SUB)
            else:
                main = t
                s.line(X, 0, main, RED if view.get("p") is not None and view["p"] <= 10 else GREEN if k == "dried" else WHITE)
                s.text(SMALL, X, 10, sub, SUB)
                if isinstance(view.get("p"), (int, float)):
                    s.bar(X, 15, W - X, view["p"], RED if view["p"] <= 10 else _rgb(c[0]) if c else WHITE)
        return _frames(draw)
    if k == "weighing":         # its slot, and that it is being weighed
        def draw(s, i):
            s.arc(c, TURN(i))
            s.line(X, 0, t, WHITE)
            s.text(SMALL, X, 9, plain(view.get("w") or ""), AMBER)
            s.runner(X, 15, W - X, i / WEIGHING, AMBER, 9)
        return _frames(draw, WEIGHING)
    if k == "back":
        def draw(s, i):
            s.arc(c, TURN(i), pulse(i))
            s.rows(X, 1, CHEVRON, AMBER)
            s.line(X + 5, 0, t, WHITE)
            many = str(view.get("i") or "")         # "1/3": one of several
            if many:
                s.text(SMALL, W - width(SMALL, many), 10, many, SUB)
            s.text(SMALL, X, 10, sub, SUB, W - width(SMALL, many) - 2 if many else W)
        return _frames(draw)
    if k == "empty":
        s = Screen()
        s.arc([], 0, 0.6)
        s.line(X, 0, t, RED)
        s.text(SMALL, X, 10, sub, SUB)
        return [s.px]
    if k == "weight":
        g = view.get("g")
        def draw(s, i):
            s.arc(c, TURN(i))
            x = s.text(BIG, X, 0, str(g if g is not None else "-"), WHITE)
            unit = plain(view.get("t") or "")
            if unit:
                s.text(SMALL, x + 1, 2, unit, SUB)
            if isinstance(view.get("p"), (int, float)):
                s.text(SMALL, W - width(SMALL, f"{round(view['p'])}%"), 2, f"{round(view['p'])}%", SUB)
                s.bar(X, 15, W - X, view["p"], _rgb(c[0]) if c and sum(_rgb(c[0])) >= 90 else WHITE)       # black filament: a white one
            s.text(SMALL, X, 9, sub, SUB)
        return _frames(draw)
    if k in ("done", "error", "warn", "drop", "time", "printer", "project", "note"):
        sign = {"done": TICK, "error": CROSS, "drop": DROP, "time": GLASS, "printer": PRINTER, "project": FOLDER}.get(k)
        color = {"done": GREEN, "error": RED, "warn": AMBER, "drop": BLUE}.get(k, QUIET)
        top, below = (t, sub) if sub else (t, "")
        bare = str(view.get("bare") or "")
        if k == "drop" and bare and t.endswith(bare) and t != bare:       # "AMS 1 55%": the value big, the place below
            top, below = bare, plain(t[:-len(bare)])
        if k in ("error", "warn") and t:            # the text of an error is long: the sign word on top, the text below
            top, below = ("", t)
        def draw(s, i):
            if k in ("error", "warn"):
                s.warn(0, 1, color if i % 2 == 0 or k == "warn" else dim(color, 0.35), WHITE)
            elif sign:
                s.rows(1, 1, sign, color, 2)
            if below:
                s.line(17, 0, top, color if k != "done" else WHITE) if top else None
                words = plain(below)
                if not top:             # two lines of the small font
                    first, rest = _wrap(words, W - 17)
                    s.text(SMALL, 17, 2, first, WHITE)
                    s.text(SMALL, 17, 9, rest, WHITE)
                else:
                    s.text(SMALL, 17, 10, words, SUB)
            else:
                s.line(17, 4, top, WHITE if k in ("done", "time", "printer", "project", "note") else color)
        return _frames(draw, 2 if k == "error" else 1)
    if k == "print":
        def draw(s, i):
            s.rows(1, 0, NOZZLE, QUIET, 2)
            s.set(5, 10 + i % 3, PINK)
            s.set(6, 10 + i % 3, PINK)
            s.text(BIG, 17, 0, f"{int(view.get('p') or 0)}%", WHITE)
            if t:
                s.text(SMALL, W - width(SMALL, t), 9, t, SUB)
            s.bar(0, 15, W, float(view.get("p") or 0), PINK)
        return _frames(draw, 3)
    return None


def _wrap(s: str, room: int) -> tuple:
    """Two lines of the small font: as many words as fit on the first, the rest on the second (cut where it ends)."""
    words, first = s.split(), ""
    while words and width(SMALL, (first + " " + words[0]).strip()) <= room:
        first = (first + " " + words.pop(0)).strip()
    if not first and words:             # one long word
        return words[0], " ".join(words[1:])
    return first, " ".join(words)


def pages(view: dict) -> tuple:
    """All pictures of a view and how long each stays (ms): a finished print shows its tick, then what it tells ("more"),
    one after the other, each page for PAGE_MS."""
    first = frames(view) or []
    if view.get("k") == "weight" and view.get("s") and view.get("st"):       # the weight is there: in turn with the slot
        both = first + (frames({**view, "k": "spool", "t": view["s"], "p": None}) or [])
        return both, [TURN_MS // FRAMES] * len(both)
    if view.get("k") == "back" and view.get("more"):        # several spools to put back: they take turns
        out, every = [], [{**view, "more": None}] + view["more"]
        step = turn_step(len(every))
        for i, v in enumerate(every):
            out += (frames({**v, "i": f"{i + 1}/{len(every)}"}) or [])[::step]
        return out, [TURN_MS // FRAMES * step] * len(out)
    if view.get("k") == "error":
        return first, [BLINK_MS] * len(first)
    if view.get("k") != "done" or not view.get("more"):
        return first, [MS] * len(first)
    out, ms = list(first), [TICK_MS] + [MS] * (len(first) - 1)
    for item in view["more"]:
        f = frames({**item, "k": "weight", "t": "", "n": ""} if item.get("k") == "spool" else item) or []
        if f:
            out.append(f[0])
            ms.append(PAGE_MS)
    return out, ms


def turn_step(n: int) -> int:
    """More spools, fewer pictures of each: the GIF stays small enough for the clock."""
    return 1 if n <= 2 else 2 if n <= 4 else 3 if n <= 6 else 6


WEIGHING = 24           # pictures of "it is being weighed": two turns of the spool, the light once there and back
TURN_MS = 2040          # weight and slot take turns, each so long (12 pictures of 170 ms)
BLINK_MS = 500          # an error blinks
TICK_MS = 2000          # the tick of a finished print
PAGE_MS = 2500          # then each thing it tells


def climate(temp: str, hum: str) -> list:
    """The climate of the room, both values side by side (already written as they are shown: "21,5°", "45%")."""
    s = Screen()
    font = BIG
    if 7 + width(BIG, temp) + 3 + 8 + width(BIG, hum) > W:     # both in the big font do not fit (1 after the text, 2 gap): the small one
        font = SMALL
    y = 4 if font is BIG else 5
    x = 0
    if temp:
        s.rows(0, 4, THERMO, AMBER)
        s.set(2, 5, TRACK)
        s.set(2, 6, TRACK)
        x = s.text(font, 7, y, temp, WHITE) + 2
    if hum:
        s.rows(x, 4, DROP, BLUE)
        s.text(font, x + 8, y, hum, WHITE)
    return [s.px]
