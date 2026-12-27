"""A crafted PDF taken for the receipt of another shop: lines of nothing but spaces for longer than any line that is looked at,
with one letter at their end, kept the whole app busy (16 lines: 6 s, 300 lines: hours)."""
import time
from helper import done, ok
from filament_tool import invoice

t = time.thread_time()
got = invoice.guess("\n".join([" " * 900 + "x"] * 16))
took = time.thread_time() - t
ok("read at once", took < 1.5, took)
ok("nothing found in it", got["total"] is None and not got["items"] and not got["shop"], got)
got = invoice.guess("Mein Laden | Weg 1 | 12345 Ort\n" + " " * 900 + "x\nRechnungsdatum: 03.02.2026\n\n1 AB12 Filament PLA Schwarz\nVersand 4,90 €\nGesamtbetrag 24,89 €")
ok("a real receipt as before", (got["shop"], got["date"], got["total"], got["shipping"], got["items"]) ==
   ("Mein Laden", "2026-02-03", 24.89, 4.9, [{"name": "Filament PLA Schwarz"}]), got)

done()
