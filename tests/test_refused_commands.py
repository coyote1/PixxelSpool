"""What the user reads when the printer refuses a command."""
from helper import begin, done, ok
from filament_tool import bambu, hms, settings

begin()
settings.lang = lambda accept="": "de"
hms._texts = lambda dev, lang: {"hms": {}, "err": {"0502C025": "Bitte „Alle lesen“ klicken."} if dev == "31B" and lang == "de"
                                else {}}
said = lambda answer: str(bambu.BambuThread.refusal(answer))
CODE = '{"err_code": 84066341, "is_from_mqtt": true, "option": 30}'
PLAIN = "The printer refused the command"
for name, answer, want in (("Bambu's text for this model", {"reason": CODE, "serial": "31Bxxxxxxxxxxxx"},
                            PLAIN + ": Bitte „Alle lesen“ klicken."), ("model unknown: the code", {"reason": CODE},
                                                                       PLAIN + ": 0502-C025"),
                           ("no text for this model: the code", {"reason": CODE, "serial": "039xxxxxxxxxxxx"},
                            PLAIN + ": 0502-C025"), ("code 0", {"reason": '{"err_code": 0}'}, PLAIN),
                           ("no reason", {"reason": ""}, PLAIN), ("fail", {"reason": "fail"}, PLAIN)):
    ok(name, said(answer) == want, said(answer))
ok("a message is open on the printer", said({"reason": "ERROR STATE"}).startswith("A message is still open on the printer"),
   said({"reason": "ERROR STATE"}))
ok("developer mode is off",
   said({"reason": "verify", "locked": True}) == "The printer allows this only in LAN-only mode with developer mode",
   said({"reason": "verify", "locked": True}))

done()
