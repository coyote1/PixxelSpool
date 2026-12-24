"""Colors of a print in the statistics: a gradient spool shows both of its colors."""
from helper import done
from filament_tool import stats

g = {"grams": 10, "hex": "#6FCAEF", "line": "PLA Basic Gradient", "colors": '["#6FCAEF","#8573DD"]', "fils": [[1, "#6FCAEF"]]}
assert stats.recolor([g]) == [[1, "#6FCAEF", "#6FCAEF", ["#6FCAEF", "#8573DD"]]]
assert stats.recolor([{**g, "line": "PLA Basic"}]) == []
assert stats.recolor([{**g, "line": "PLA Silk Multi-Color", "fils": [[1, "#000000"]]}]) == [[1, "#000000", "#6FCAEF"]]
for bad in (None, "", "x", '["#6FCAEF"]', '["<b>","#8573DD"]'):
    assert stats.recolor([{**g, "colors": bad}]) == [], bad
h = {k: v for k, v in g.items() if k != "fils"}
assert stats.recolor([h], [{"id": 2, "color": "#000000", "grams": 10}]) == [[2, "#000000", "#6FCAEF", ["#6FCAEF", "#8573DD"]]]

done()
