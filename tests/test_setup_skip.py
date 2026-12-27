"""The setup: a step that is left out ("Skip") must not check or save what stands in it, or nobody without Home Assistant gets past it."""
import re
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
s = (Path(ROOT) / "filament_tool" / "static" / "js" / "wizard.js").read_text(encoding="utf-8")
ok("the button says that the step is left out", "wizGo(1, skip)" in s)
ok("it is passed on", re.search(r"function wizGo\(d, skip\)", s) and "wizStep(d, skip)" in s and re.search(r"function wizStep\(d, skip\)", s))
ok("a step left out is not checked", re.search(r"d > 0 && !skip && st\.check", s))
n = (Path(ROOT) / "filament_tool" / "static" / "js" / "news.js").read_text(encoding="utf-8")
ok("the step kept for a page loaded again stays while the setup is open", 'if (!wiz.open) try { resume = sessionStorage.getItem("wizStep"); sessionStorage.removeItem("wizStep")' in n)
ok("also loaded again twice at the step for the phone, where the setup counts as done already", "if (wiz.open && (!wiz.again || wiz.tour)) wizKeep(wiz.i);" in s)

# a wrong access code: the printer answers "not authorized", which paho reports as 135. No word of developer mode, reading does without
from paho.mqtt import client as mqtt
from paho.mqtt.enums import ConnackCode as Code
from filament_tool import bambu
for c in (Code.CONNACK_REFUSED_BAD_USERNAME_PASSWORD, Code.CONNACK_REFUSED_NOT_AUTHORIZED):
    t = bambu._rc_text(mqtt.convert_connack_rc_to_reason_code(c))
    ok(f"{c.name}: the message names the access code", "access code" in t.lower(), t)
done()
