"""A print file that was checked stays on disk for a while (up to 150 MB). After a restart no page can ask for it any more: it goes at the
start, not only when somebody checks the next one."""
import asyncio

from helper import begin, done, ok, print_file, refused
from filament_tool import db, main
from filament_tool.api import check3mf

begin()
folder = db.DATA_DIR / "3mf-check"
tok = check3mf._tmf_keep(print_file().getvalue())
(folder / f"{tok}.p1.v4.bin").write_bytes(b"its 3D preview")
ok("kept for the page that checked it", check3mf.kept_file(tok).exists())
check3mf.forget_kept()
ok("not while a page can still ask for it", check3mf.kept_file(tok).exists() and len(list(folder.iterdir())) == 2)

check3mf._tmf_kept.clear()      # a restart: only the disk remembers


async def start() -> None:
    async with main.app.router.lifespan_context(main.app):
        pass
asyncio.run(start())
ok("gone after a restart, its preview too", not list(folder.iterdir()), list(folder.iterdir()))
ok("the page is told to load it again", refused(check3mf.kept_file, tok))
again = check3mf._tmf_keep(print_file().getvalue())
ok("the next one is kept as usual", check3mf.kept_file(again).exists())
done()
