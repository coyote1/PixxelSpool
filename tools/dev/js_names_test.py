"""Names the scripts of the interface use but nobody declares, e.g. a constant that was removed while one line still
needs it. The syntax is fine then, the page only breaks when that line runs.

    python3 tools/dev/js_names_test.py [another folder like filament_tool/static]

Known to a script: what it declares itself (scopes are not told apart), the top level of the scripts in its bundle, and
what the browser brings along (GLOBALS). Needs neither node nor a browser. A new name of the browser: add it to GLOBALS.
"""
import json
import re
import sys
from pathlib import Path

STATIC = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "filament_tool" / "static"
WORDS = set("""break case catch class const continue debugger default delete do else export extends false finally for function if import in
 instanceof let new null return super switch this throw true try typeof var void while with yield async await of static get set""".split())
GLOBALS = set("""AbortController AbortSignal Array ArrayBuffer Audio AudioContext BigInt Blob Boolean BroadcastChannel CSS CanvasRenderingContext2D
 ClipboardItem CustomEvent DOMException DOMMatrix DOMParser DOMRect DataTransfer DataView Date DecompressionStream Document Element Error Event
 EventSource File FileReader Float32Array Float64Array FormData Function HTMLElement HTMLInputElement Image ImageData Infinity Int16Array Int32Array
 Int8Array IntersectionObserver Intl JSON KeyboardEvent Map Math MediaSource MessageChannel MouseEvent MutationObserver NDEFReader NaN Node NodeFilter
 Notification Number Object OffscreenCanvas Option Path2D PerformanceObserver PointerEvent Promise Proxy RangeError Reflect RegExp Request ResizeObserver
 Response Set String Symbol SyntaxError TextDecoder TextEncoder TouchEvent TypeError URL URLSearchParams Uint16Array Uint32Array Uint8Array
 Uint8ClampedArray WeakMap WeakRef WeakSet WebGL2RenderingContext WebGLRenderingContext WebSocket Worker XMLHttpRequest addEventListener alert arguments atob
 btoa caches cancelAnimationFrame clearInterval clearTimeout clients confirm console createImageBitmap crypto customElements
 decodeURIComponent devicePixelRatio dispatchEvent document encodeURIComponent fetch getComputedStyle getSelection globalThis history importScripts indexedDB innerHeight
 innerWidth isFinite isNaN isSecureContext localStorage location matchMedia module navigator open outerHeight outerWidth parent parseFloat parseInt
 performance postMessage prompt queueMicrotask registration removeEventListener requestAnimationFrame requestIdleCallback screen scrollBy
 scrollTo scrollX scrollY self sessionStorage setInterval setTimeout skipWaiting structuredClone top undefined visualViewport window""".split())
NAME = re.compile(r"[A-Za-z_$][\w$]*")
NUMBER = re.compile(r"\d[\w.]*|\.\d[\w]*")
PAIRS = {"(": ")", "[": "]", "{": "}"}


def tokens(s: str) -> list:
    """[kind, text, line] with kind n(ame), v(alue) or p(unctuation). A template is "`", its ${...} in brackets, "`"."""
    out, i, line, n, stack = [], 0, 1, len(s), []      # stack: "{" or "$" (back into the template at its end)

    def template(i):
        nonlocal line
        while s[i] != "`":
            if s[i] == "\\":
                i += 1
            elif s.startswith("${", i):
                stack.append("$")
                out.append(("p", "(", line))
                return i + 2
            line += s[i] == "\n"
            i += 1
        out.append(("v", "`", line))
        return i + 1

    def regex_here():
        if not out:
            return True
        kind, t, _ = out[-1]
        if kind == "p" and t == ")":      # if (…) /x/ and the like; else it is a division
            depth = 0
            for k in range(len(out) - 1, -1, -1):
                if out[k][0] == "p":
                    depth += (out[k][1] == ")") - (out[k][1] == "(")
                if not depth:
                    return k > 0 and out[k - 1][1] in ("if", "while", "for")
        return t not in ("]", "}") if kind == "p" else kind == "n" and t in WORDS - {"this", "super", "null", "true", "false"}

    while i < n:
        c = s[i]
        if c in " \t\r\n":
            line += c == "\n"
            i += 1
        elif s.startswith("//", i):
            i = s.find("\n", i) if "\n" in s[i:] else n
        elif s.startswith("/*", i):
            e = s.index("*/", i) + 2
            line += s.count("\n", i, e)
            i = e
        elif c in "\"'":
            e = i + 1
            while s[e] != c:
                e += 2 if s[e] == "\\" else 1
            line += s.count("\n", i, e)
            out.append(("v", '"', line))
            i = e + 1
        elif c == "`":
            out.append(("v", "`", line))
            i = template(i + 1)
        elif c == "/" and regex_here():
            e, group = i + 1, False
            while s[e] != "/" or group:
                group = s[e] == "[" or group and s[e] != "]"
                e += 2 if s[e] == "\\" else 1
            e += 1
            while e < n and s[e].isalpha():
                e += 1
            out.append(("v", "/", line))
            i = e
        elif m := NAME.match(s, i):
            out.append(("n", m[0], line))
            i = m.end()
        elif m := NUMBER.match(s, i):
            out.append(("v", "0", line))
            i = m.end()
        elif c == "}" and stack and stack.pop() == "$":
            out.append(("p", ")", line))
            i = template(i + 1)
        else:
            if c == "{":
                stack.append("{")
            t = next((t for t in ("...", "=>", "?.", "===", "!==", "==", "!=", "<=", ">=", "++", "--") if s.startswith(t, i)), c)
            if t == "?." and s[i + 2:i + 3].isdigit():
                t = "?"
            out.append(("p", t, line))
            i += len(t)
    return out


def names(s: str) -> tuple:
    """(used: [(line, name)], declared, declared at the top level)"""
    tok = tokens(s)
    end, inside, opened = {}, [None] * len(tok), []      # bracket -> its other half; which bracket a token stands in
    for i, (kind, t, _) in enumerate(tok):
        if kind == "p" and t in ")]}":
            end[opened.pop()] = i
        inside[i] = opened[-1] if opened else None
        if kind == "p" and t in PAIRS:
            opened.append(i)
    is_ = lambda i, *t: 0 <= i < len(tok) and tok[i][0] != "v" and tok[i][1] in t
    key = lambda i: is_(i + 1, ":") and is_(i - 1, "{", ",") and inside[i] is not None and tok[inside[i]][1] == "{"
    member = lambda i: is_(i - 1, ".", "?.")
    have, top, methods = set(), set(), set()

    def bind(a, b, into):      # every name of a pattern; what stands behind a "=" counts as well, that only finds less
        into.update(tok[k][1] for k in range(a, b) if tok[k][0] == "n" and tok[k][1] not in WORDS and not member(k) and not key(k))

    for i, (kind, t, _) in enumerate(tok):
        if kind == "p" and t == "=>":
            if is_(i - 1, ")"):
                a = next(k for k, e in end.items() if e == i - 1)
                bind(a + 1, i - 1, have)
            else:
                have.add(tok[i - 1][1])
        if kind != "n" or member(i) or key(i):
            continue
        if t in ("const", "let", "var"):
            k, start = i + 1, True
            while k < len(tok) and not is_(k, ";", ")", "}", "]"):
                if start:
                    found = set()
                    bind(k, end.get(k, k) + 1, found)
                    have |= found
                    if inside[i] is None:
                        top |= found
                    start = False
                elif is_(k, ","):
                    start = True
                k = end.get(k, k) + 1
        elif t in ("function", "class"):
            k = i + 1 + is_(i + 1, "*")
            if tok[k][0] == "n" and tok[k][1] not in WORDS:
                have.add(tok[k][1])
                if inside[i] is None:
                    top.add(tok[k][1])
                k += 1
            if t == "function" and is_(k, "("):
                bind(k + 1, end[k], have)
        elif t == "catch" and is_(i + 1, "("):
            bind(i + 2, end[i + 1], have)
        elif is_(i + 1, "(") and is_(end[i + 1] + 1, "{") and (t not in WORDS or t in ("get", "set", "static", "of")) and not is_(i - 1, "function", "*"):
            methods.add(i)      # name(…) { in an object or a class
            bind(i + 2, end[i + 1], have)
    for m in re.finditer(r"\b(?:window|self|globalThis)\.([A-Za-z_$][\w$]*) *=(?!=)", s):
        top.add(m[1])
    used = [(line, t) for i, (kind, t, line) in enumerate(tok) if kind == "n" and t not in WORDS and not member(i) and not key(i)
            and i not in methods and not is_(i - 1, "typeof")]
    return used, have | top, top


def main() -> int:
    bundles = {k: v for k, v in json.loads((STATIC / "bundles.json").read_text(encoding="utf-8")).items() if k.endswith(".js")}
    files = {f.relative_to(STATIC).as_posix() for d in ("js", "film") for f in (STATIC / d).glob("*.js")} | {"sw.js"}
    seen = {f: names((STATIC / f).read_text(encoding="utf-8")) for f in sorted(files | {f for v in bundles.values() for f in v}) if (STATIC / f).is_file()}
    # both bundles are on the same page
    page = set().union(*(seen[f][2] for v in bundles.values() for f in v if f in seen))
    bad = 0
    for f, (used, have, _) in seen.items():
        for line, name in used:
            if name not in have and name not in page and name not in GLOBALS:
                print(f"{f}:{line}: {name} is not declared anywhere")
                bad += 1
    print("ok" if not bad else f"{bad} found")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
