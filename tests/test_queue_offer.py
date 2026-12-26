"""A spool is assigned to an AMS slot: the print of the queue that waits for it is offered, and nothing starts by itself."""
import threading
import time

import plans
from helper import clear, done, new_spool, ok, print_file, put_in, unit
from filament_tool import archive, bambu, db, printqueue
from filament_tool.api import queue, signin


def product(hex_: str, material: str = "PLA") -> int:
    """A product of another brand in this color"""
    with db.session(write=True) as c:
        line = c.execute("INSERT INTO lines (name) VALUES (?)", (f"Geeetech {material} {hex_}",)).lastrowid
        return c.execute("INSERT INTO products (line_id, color_name, hex) VALUES (?, 'x', ?)", (line, "#" + hex_)).lastrowid


def file(name: str, *fils) -> str:
    return archive.keep(print_file(fils).getvalue(), f"{name}.gcode.3mf")


def add(sha: str, **k) -> int:
    with db.session(write=True) as c:
        return printqueue.add(c, sha, 1, k.get("printer"), 1, k.get("prefer"))


def machine(*trays, **k):
    plans.fresh()
    clear()
    return plans.machine(ams={**unit(*trays, bits="f"), "ams_exist_bits": "1"}, **k)


def tray(i, color):
    return plans.helper.tray(i, color=color + "FF")


def offer(i: int):
    return queue.queue_for_spool(i)["entry"]


GOLD, GREEN, PETG = product("D4AF37"), product("00AE42"), product("D4AF37", "PETG")
gold, white, two = file("Blade", (1, "PLA", "D4AF37", 5)), file("Vase", (1, "PLA", "FFFFFF", 5)), file("Two", (1, "PLA", "D4AF37", 5), (2, "PLA", "FFFFFF", 5))
SLOT = "AMS 1 · Slot 1"


def loaded(p=GOLD) -> int:
    s = new_spool(p)
    put_in(SLOT, s)
    return s


t = machine(tray(0, "D4AF37"))
s = loaded()
ok("nothing in the queue", offer(s) is None)
q = add(gold)
e = offer(s)
ok("the print in its color", e and (e["id"], e["printer"], e["other"], e["prefer"]) == (q, "p2", False, {"1": GOLD}), e)
ok("nothing was sent", not t.sent)

t = machine(tray(0, "D4AF37"))
s, a, b = loaded(), add(white), add(gold)
ok("its color goes before an earlier print in another one", (offer(s) or {}).get("id") == b, offer(s))

t = machine(tray(0, "D4AF37"))
s, a = loaded(), add(white)
e = offer(s)
ok("another color, when that one is not loaded", e and e["id"] == a and e["other"] and e["prefer"] == {"1": GOLD}, e)

t = machine(tray(0, "D4AF37"), tray(1, "FFFFFF"))
s, a = loaded(), add(white)
ok("not when the color of the file is loaded", offer(s) is None, offer(s))

t = machine(tray(0, "D4AF37"))
s, a = loaded(), add(two)
ok("not a print with several filaments", offer(s) is None)
b = add(gold, prefer={"1": GREEN})
ok("not when another filament was chosen for it", offer(s) is None)
c = add(white, prefer={"1": GOLD})
ok("the one this filament was chosen for", (offer(s) or {}).get("id") == c, offer(s))

t = machine(tray(0, "D4AF37"))
s, a = loaded(PETG), add(gold)
ok("not another material", offer(s) is None)

t = machine(tray(0, "D4AF37"))
s, a = loaded(), add(gold)
queue.queue_change(a, {"start_at": plans.time.time() + 3600, "on": "p2", "clear": True})
ok("not a planned print", offer(s) is None)

t = machine(tray(0, "D4AF37"), gcode_state="RUNNING")
s, a = loaded(), add(gold)
ok("not while it prints", offer(s) is None)

t = machine(tray(0, "D4AF37"))
s, a = loaded(), add(gold)
ok("a spool in the storage", offer(new_spool(GOLD)) is None)

# a spool without a Bambu tag: the slot is empty for the printer until it was told what is in there, or it still names the one before
def later(name: str, first: dict, then, want: bool):
    t = machine(first)
    s = loaded()
    add(white)
    if then:
        threading.Timer(0.5, lambda: (t.raw["print"]["ams"]["ams"][0].update(tray=[then]), t.state.update(trays=bambu.ha_trays(t.raw)))).start()
    at = time.monotonic()
    e = offer(s)
    ok(name, bool(e) == want and time.monotonic() - at >= 0.4, (e, time.monotonic() - at))


queue.TOLD_S = 3
BLANK = {**tray(0, "000000"), "tray_type": "", "tray_color": "00000000", "tray_info_idx": ""}
later("the printer names it a moment later", BLANK, tray(0, "D4AF37"), True)
later("another material was in there before", plans.helper.tray(0, material="PETG", color="00AE42FF"), tray(0, "D4AF37"), True)
queue.TOLD_S = 0.6
later("the printer never names it: no offer that could not be started", BLANK, None, False)
t = machine(BLANK)
s, at = loaded(), time.monotonic()
ok("nothing waits for it: no waiting for the printer either", offer(s) is None and time.monotonic() - at < 0.4)

t = machine(tray(0, "D4AF37"))
s, a = loaded(), add(gold)
was, signin.adv_allowed = signin.adv_allowed, lambda: False
ok("not without the advanced control", offer(s) is None)
signin.adv_allowed = was
done()
