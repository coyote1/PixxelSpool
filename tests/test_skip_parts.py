"""Skipping objects of a running print: which printers can, what is offered, and what is refused."""
import io
from helper import done, ok, print_file
from filament_tool import bambu, printerfiles, skipparts

FILE = print_file(plate_extra='<metadata key="label_object_enabled" value="true"/><object identify_id="8" name="Cube" skipped="false"/><object identify_id="12" name="Cylinder" skipped="false"/>').getvalue()


class Printer:
    pid = "p2"
    archived = None
    print_no = 1
    total_min = None
    extra = {"s_obj": []}
    sent = []
    def snapshot(self):
        return {"print": {"gcode_state": "PAUSE", "subtask_name": "Test", "gcode_file": "/data/Metadata/plate_1.gcode",
                          "task_id": "0", "mc_percent": 51, **self.extra}}
    def request(self, p, wait=4):
        self.sent.append(p)
        return {"ok": True}
    def _sent_plate(self, jb):
        return 1

    def _sent_path(self, jb):
        return ""


bambu.get = lambda pid: {"ip": "x"}
printerfiles.download_print_file = lambda cfg, name, exact=False: io.BytesIO(FILE)
bit = lambda n: hex(1 << n)[2:]
ok("printers that can", bambu.can_skip({"s_obj": []}) and bambu.can_skip({"fun": bit(49)})
   and bambu.can_skip({"fun": bit(49), "s_obj": []}))
ok("printers that cannot", not bambu.can_skip({}) and not bambu.can_skip({"fun": bit(3), "s_obj": []})
   and not bambu.can_skip({"s_obj": None}))


def turned_down(call, *a):
    try:
        call(*a)
        return False
    except skipparts.SkipError:
        return True


t = Printer()
d = skipparts.objects(t)
a, b = [o["id"] for o in d["objects"]]
ok("offered", [o["name"] for o in d["objects"]] == ["Cube", "Cylinder"] and not any(o["skipped"] for o in d["objects"]), d)
skipparts.skip(t, [b], d["print"])
ok("sent", t.sent == [{"print": {"command": "skip_objects", "obj_list": [b]}}], t.sent)
t.extra = {"s_obj": [b]}
ok("the printer says it is skipped", [o["skipped"] for o in skipparts.objects(t)["objects"]] == [False, True])
for what, ids in (("the last one", [a]), ("skipped already", [b]), ("all", [a, b]), ("none", []), ("unknown", [99]),
                  ("no number", [True])):
    ok("refused: " + what, turned_down(skipparts.skip, t, ids, d["print"]))
t.extra = {"s_obj": []}
ok("refused: chosen for another print", turned_down(skipparts.skip, t, [b], d["print"] + "x"))
ok("nothing more was sent", len(t.sent) == 1, t.sent)
t.extra = {"fun": bit(3), "s_obj": []}
ok("not offered by a printer that cannot", turned_down(skipparts.objects, t))

done()
