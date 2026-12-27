"""Home Assistant's key may only move the build plate, in the steps its card offers."""
from types import SimpleNamespace as N
from helper import begin, done, ok
from filament_tool.api import control, hass

begin()

calls = []


class Printer:
    def move_axis(self, a, s):
        calls.append((a, s))
        return {"ok": True}


control.ctl_printer = lambda p, **k: Printer()
for key, ax, mm, want in ((1, "Z", 10, 0), (1, "Z", -10, 0), (1, "X", 10, 403), (1, "Z", 1, 403), (0, "X", 1, 0), (0, "Z", -1, 0)):
    r = control.printer_move(N(state=N(ha_key=bool(key))), {"printer": "p1", "axis": ax, "step": mm})
    ok(f"{'key' if key else 'page'}: {ax} {mm}", getattr(r, "status_code", 0) == want, r)
ok("only the allowed ones reach the printer", len(calls) == 4, calls)
r = hass.ha_state(N(headers={}, cookies={}, state=N(ha_key=True)))
ok("state with the key", isinstance(r, dict) and r["queue"] == [], r)

done()
