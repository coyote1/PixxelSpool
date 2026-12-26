"""A color of another brand is deleted and a new one added: the new one does not get the number of the old, which old prints, the
trash of prints and the print queue still name."""
import json
from helper import begin, done, new_spool, ok
from filament_tool import actions, brands, db, insights, printqueue, stats

begin(update_check=False)


def color(name: str) -> int:
    return brands.save_color(c, {"line_id": line, "name": name, "hex": "#FF0000"})["id"]


def gone(pid: int) -> None:
    brands.delete_color(c, pid)


with db.session(write=True) as c:
    line = brands.save_line(c, {"brand": "Sunlu", "material": "PLA"})["id"]
    red = color("Red")
i = new_spool(red)
with db.session(write=True) as c:
    stats.record_print(c, "t1", "Box", "finish", [{"spool_id": i, "slot": "A", "grams": 400}])
    actions.delete_spool(c, i)
    gone(red)
    blue = color("Blue")
    ok("a print names the old one: another number", blue > red, (red, blue))
    ok("its grams are not the new color's", str(blue) not in insights.consumption(c)["rate"] and "Blue" not in [f["color_name"] for f in stats.filaments(c)])
    r = c.execute("SELECT id, detail FROM prints").fetchone()
    detail = r["detail"].replace(f'"product_id": {red}', f'"product_id": {blue}')
    c.execute("DELETE FROM prints")
    c.execute("INSERT INTO prints_trash (id, row) VALUES (?, ?)", (r["id"], json.dumps({"id": r["id"], "detail": detail})))
    gone(blue)
    green = color("Green")
    ok("a print in the trash", green > blue, (blue, green))
    c.execute("DELETE FROM prints_trash")
    printqueue.ensure(c)
    c.execute("INSERT INTO queue (pos, sha, prefer) VALUES (1, 'x', ?)", (json.dumps({"1": green}),))
    gone(green)
    white = color("White")
    ok("the replacement color of a waiting print", white > green, (green, white))
    c.execute("DELETE FROM queue")
    gone(white)
    ok("named nowhere: the number is free again", color("Black") <= white)
done()
