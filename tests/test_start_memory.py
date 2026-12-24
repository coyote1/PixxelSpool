"""What is only needed now and then is loaded then: the PDF reader and the video decoder cost memory on a Pi."""
import importlib.util, sys
from helper import done, ok
from filament_tool import camera, invoice, main

ok("the app is there", main.app is not None)
ok("no PDF reader after the start", "pypdf" not in sys.modules)
ok("no video decoder after the start", "av" not in sys.modules)
invoice.tidy()
ok("tidying up needs none", "pypdf" not in sys.modules)
ok("whether the camera works is known without loading it", camera.available() == bool(importlib.util.find_spec("av"))
   and "av" not in sys.modules)
try:
    invoice.text_of(b"%PDF-1.4 nothing")
    why = ""
except invoice.InvoiceError as e:
    why = str(e)
ok("a broken PDF: says so", "cannot read this PDF" in why and "pypdf" in sys.modules, why)

done()
