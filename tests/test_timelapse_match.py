"""Which print a timelapse shows (timelapse.match): the one its recording lies in, also when the next print starts right after the
last one."""
from helper import done, ok
from filament_tool import timelapse

DAY = "2026-01-05 "


def of(videos: dict, prints: dict, **k) -> dict:
    """videos: {name: start}, prints: {id: (end, minutes)}"""
    return timelapse.match([{"id": i, "ts": DAY + t} for i, t in videos.items()],
                           [{"id": i, "ts": DAY + t, "minutes": m} for i, (t, m) in prints.items()], **k)


two = {"first": "09:05:00", "second": "10:01:30"}
got = of(two, {1: ("10:00:00", 60), 2: ("11:00:00", 60)})
ok("two prints in a row: each has its own video", got == {"first": 1, "second": 2}, got)
got = of(two, {1: ("10:00:00", 60)})
ok("while the second one is still running, the first keeps its own", got == {"first": 1}, got)
got = of({"a": "09:55:00", "b": "10:02:30"}, {1: ("10:00:00", 6), 2: ("11:00:00", 60)})
ok("cancelled and started again: not the other way round", got == {"a": 1, "b": 2}, got)
got = of({"a": "10:02:00", "b": "10:22:00", "c": "10:42:00"}, {1: ("10:20:00", 20), 2: ("10:40:00", 20), 3: ("11:00:00", 20)})
ok("three short ones", got == {"a": 1, "b": 2, "c": 3}, got)
got = of({"a": "10:20:00"}, {1: ("10:05:00", 6), 2: ("11:00:00", 50)})
ok("cancelled before its recording began: the video belongs to the next one", got == {"a": 2}, got)
got = of({"a": "10:01:00"}, {1: ("10:00:00", 3)})
ok("a printer whose clock is a little ahead: still found", got == {"a": 1}, got)
got = of({"a": "09:50:00", "b": "10:01:00", "c": "10:11:00"}, {1: ("10:00:00", 60), 2: ("11:00:00", 59)}, many=True)
ok("parts of a print recording: each to the print it lies in", got == {"a": 1, "b": 2, "c": 2}, got)
done()
