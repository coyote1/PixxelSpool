"""A page that stops reading (a tab the browser froze) does not collect messages without end: past a limit they are dropped and the
connection ends, so the page loads everything anew when it wakes up. The other pages go on as usual."""
import asyncio

from helper import begin, done, ok
from filament_tool import live
from filament_tool.api import pages

begin()


class Request:
    scope, cookies, headers, query_params = {"server": ("127.0.0.1", 8000)}, {}, {}, {}
    url = type("Url", (), {"path": "/api/events"})
    client = type("Client", (), {"host": "127.0.0.1"})

    async def is_disconnected(self):
        return False


async def told() -> None:
    await asyncio.sleep(0)      # what broadcast() has put on its way arrives
    await asyncio.sleep(0)


async def main() -> None:
    live.loop = asyncio.get_running_loop()
    pages.access.still_allowed, pages.access.ha_key_ok = lambda r: True, lambda r: False
    asleep, awake = [(await pages.events(Request())).body_iterator for _ in range(2)]
    for page in (asleep, awake):
        ok("the reader comes first", '"reader"' in await anext(page))
    got = 0
    for i in range(5000):
        live.broadcast({"type": "changed", "no": i})
        await told()
        got += f'"no": {i}' in await anext(awake)
    ok("a page that reads gets every message, in order", got == 5000, got)
    ok("few wait for the one asleep", max((q.qsize() for q in live.subscribers), default=0) <= 1 and len(live.subscribers) == 1,
       [q.qsize() for q in live.subscribers])
    left = 0
    try:
        while left < 6000:
            await asyncio.wait_for(anext(asleep), 1)
            left += 1
    except StopAsyncIteration:
        pass
    ok("it wakes up: the connection ends at once, nothing old arrives", left == 0, left)
    await awake.aclose()
    nap = (await pages.events(Request())).body_iterator
    await anext(nap)
    for i in range(live.WAITING // 2):
        live.broadcast({"type": "changed", "no": i})
    await told()
    ok("after a short nap everything is still there", [f'"no": {i}' in await anext(nap) for i in range(live.WAITING // 2)] == [True] * (live.WAITING // 2))
    await nap.aclose()
    ok("gone: nobody is left", not live.subscribers, len(live.subscribers))


asyncio.run(main())
done()
