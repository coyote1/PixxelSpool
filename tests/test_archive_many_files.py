"""Making room in the print archive reads its folder once, not once per file: with 1000 files every new print file held up the archive
for 1.4 s on a Mac, longer on a small computer. The 3D previews still count and go with their file."""
import os

from helper import begin, done, ok, print_file
from filament_tool import archive

begin(archive=True)


def file(i: int) -> str:
    return archive.keep(print_file(files={"Metadata/no.txt": str(i)}).getvalue(), f"Part {i}.gcode.3mf")


real, looks = os.scandir, []
os.scandir = lambda *a: looks.append(1) or real(*a)


def effort() -> int:
    looks.clear()
    archive._prune()
    return len(looks)


shas = [file(i) for i in range(3)]
few = effort()
shas += [file(i) for i in range(3, 40)]
ok("as many looks at the folder with 40 files as with 3", effort() <= few, (few, effort()))
os.scandir = real

size = {f.stem: m["size"] for f, m in archive._files()}
(archive.folder() / f"{shas[5]}.p1.v4.bin").write_bytes(b"x" * 1000)
(archive.folder() / f"{shas[5]}.p2.max.v4.bin").write_bytes(b"x" * 500)
plan = {f.stem: n for f, _, n in archive.prune_plan(0)}
ok("the room of a file is with its previews", plan == {**size, shas[5]: size[shas[5]] + 1500}, plan.get(shas[5]))
ok("the sum too", archive.usage()["bytes"] == sum(size.values()) + 1500 and archive.usage()["file_bytes"] == sum(size.values()))
archive.limit = lambda: sum(size.values()) - 1
archive._prune(keep_sha=shas[-1])
left = {f.stem for f, _ in archive._files()}
ok("past the limit as many go as needed, not the one that came in", archive.usage()["bytes"] <= archive.limit() and 0 < len(shas) - len(left) <= 7 and shas[-1] in left, len(left))
done()
