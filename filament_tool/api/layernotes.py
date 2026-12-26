"""The message at a layer of the running print (layernote.py)."""
from __future__ import annotations

from .. import layernote, logic
from ..live import broadcast, printers
from ..web import Body, Router

router = Router()


def _answer(pid: str) -> dict:
    broadcast({"type": "changed"})
    return {"layer": layernote.of(pid)}


@router.put("/api/printer/{pid}/layer_note")
def layer_note_put(pid: str, payload: dict = Body()):
    """{"layer": 120, "task": the print the page shows}: set or changed, one for each print."""
    if pid not in printers:
        raise logic.InventoryError("Unknown printer")
    layernote.choose(pid, payload.get("layer"), payload.get("task"))
    return _answer(pid)


@router.delete("/api/printer/{pid}/layer_note")
def layer_note_delete(pid: str):
    if pid not in printers:
        raise logic.InventoryError("Unknown printer")
    layernote.drop(pid)
    return _answer(pid)
