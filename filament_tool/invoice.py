"""Shop invoices (PDF): read the lines of a Bambu Lab store invoice, so an order gets the prices really paid.

Only the order data is taken: numbers, dates, lines and totals. Name, address, phone and e-mail on the invoice are
never read into PixxelSpool's data; the PDF itself is kept beside the order (data/invoices) when the user applies it.
"""
import hashlib
import io
import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from pypdf import PdfReader

from . import db

log = logging.getLogger("invoice")
FOLDER = db.DATA_DIR / "invoices"
MAX_BYTES = 20 * 1024 * 1024        # a shop invoice is a few hundred KB
MAX_PAGES = 40
_TOKEN = re.compile(r"^[0-9a-f]{64}$")
_OID = re.compile(r"^[0-9A-Za-z_-]{1,40}$")
IN_ZIP = re.compile(r"^invoices/[0-9A-Za-z_-]{1,40}\.pdf$")     # their place in a backup ZIP
_MONEY = re.compile(r"(-?)([€$£]|CHF\s?)(\d[\d,]*(?:\.\d+)?)")
# a filament line: A00-K0-1.75-1000-SPL (material-color-diameter-grams-spool); SPLFREE = refill without a spool
_FILAMENT = re.compile(r"^([A-Z]\d{2}-[A-Z0-9]{2,4})-1\.75-(\d{3,4})-?([A-Z]*)$")
_HEAD = re.compile(r"^Items\s+Qty\s+Price", re.I)
_STOP = re.compile(r"^(INVOICE|Thank you|Items Subtotal|Bambulab GmbH|Registered Office|Managing Director)", re.I)


class InvoiceError(ValueError):
    pass


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _field(text: str, label: str) -> str:
    m = re.search(rf"{label}\s*:\s*([^\n]+)", text, re.I)
    return m.group(1).strip() if m else ""


def _day(s: str) -> str:
    m = re.search(r"\d{4}-\d{2}-\d{2}", s or "")
    return m.group(0) if m else ""


# A Bambu Lab store order number (EN800000000000000000) holds the moment the order was placed: the number without its
# two letters, shifted by 22 bits, is milliseconds since this point (found on real orders: it is a few minutes before
# the time the store shows). The invoice has only the payment day, often the next day for an order late in the evening.
_ID_EPOCH_MS = 1604374254000
ORDER_DAYS = 7                      # the order day found this way is trusted when it is at most this long before payment


def _ordered(order_no: str, paid: str) -> str:
    """The day an order was placed (YYYY-MM-DD, local time), from its order number; empty when not known."""
    m = re.fullmatch(r"[A-Z]{2}(\d{15,20})", order_no or "")
    if not m or not paid:
        return ""
    try:
        d = datetime.fromtimestamp(((int(m.group(1)) >> 22) + _ID_EPOCH_MS) / 1000).date()
        return d.isoformat() if 0 <= (date.fromisoformat(paid) - d).days <= ORDER_DAYS else ""
    except (OverflowError, OSError, ValueError):
        return ""


def _total(text: str, label: str) -> Optional[float]:
    m = re.search(rf"^{label}\s+(-?)(?:[€$£]|CHF\s?)(\d[\d,]*(?:\.\d+)?)", text, re.I | re.M)
    return (-1 if m.group(1) else 1) * _num(m.group(2)) if m else None


def text_of(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise InvoiceError("The file is too large for an invoice")
    if not data.startswith(b"%PDF"):
        raise InvoiceError("This is not a PDF file")
    try:
        r = PdfReader(io.BytesIO(data))
        if r.is_encrypted:
            raise InvoiceError("The PDF is protected with a password")
        if len(r.pages) > MAX_PAGES:
            raise InvoiceError("The file is too large for an invoice")
        return "\n".join(p.extract_text() or "" for p in r.pages)
    except InvoiceError:
        raise
    except Exception as e:          # a broken or crafted PDF
        log.info("Invoice not readable: %s", e)
        raise InvoiceError("PixxelSpool cannot read this PDF")


# who issued it: the store's address (eu.store.bambulab.com …) or Bambu Lab's company as the seller. A shop that
# sells Bambu Lab filament names "Bambu Lab" too, but never with these.
_STORE = re.compile(r"\b(?:[a-z]{2,3}\.)?store\.bambulab\.com\b", re.I)
_SELLER = re.compile(r"^\s*(?:Bambulab GmbH|Bambu Lab (?:EU|Inc\.?|Limited|Ltd\.?|Pte\.? Ltd\.?|Co\.,? Ltd\.?))\s*$", re.I | re.M)


def from_bambu(text: str) -> bool:
    """True for an invoice of the Bambu Lab store, False for one of another shop (or no invoice at all)."""
    return bool(_STORE.search(text or "") or _SELLER.search(text or ""))


def parse(text: str) -> dict:
    """The order on a Bambu Lab store invoice: {shop, order_no, invoice_no, date (of the order), paid, invoice_date,
    currency, lines, subtotal, discount, credit, shipping, total}. lines: [{name, sku, variant, color, code, refill, gift,
    grams, qty, list, total}]; variant (A00-K0) is set for filament only, gift: given away by the store. Raises InvoiceError when it is no invoice PixxelSpool can read."""
    if not from_bambu(text):
        raise InvoiceError("This invoice is not from the Bambu Lab store. PixxelSpool can only read invoices of the Bambu Lab store so far.")
    order_no = _field(text, "Order Number")
    if not order_no or "SKU:" not in text:
        raise InvoiceError("PixxelSpool cannot read this invoice of the Bambu Lab store")
    lines, name, cur = [], [], None
    raw = [x.lstrip() for x in text.splitlines()]   # a name the PDF wraps keeps a space at the end of its first row
    rows = [x.strip() for x in raw]
    i = 0
    while i < len(rows):
        row = rows[i]
        if _HEAD.match(row) or _STOP.match(row) or not row:
            name, cur = [], None
            i += 1
            continue
        if row.startswith("SKU:"):
            sku = row[4:].strip()
            while sku.endswith("-") and i + 1 < len(rows) and rows[i + 1] and not rows[i + 1].startswith("Variant"):
                i += 1
                sku += rows[i].strip()
            # the name is the line above the SKU (two when the first ends with "-"); before it there may be the end
            # of the previous line's variant ("Nachfüllung / 1 kg") or a "Gift" mark
            title = name[-1].strip() if name else ""
            k = len(name) - 2               # rows before it that end in "-" or a space are the start of the same name
            while k >= 0 and name[k].strip().lower() != "gift" and (name[k].endswith(" ") or name[k].rstrip().endswith("-")):
                title = name[k].strip() + " " + title
                k -= 1
            # a spool the store gave away is marked "Gift" above its name
            gift = any(x.strip().lower() == "gift" for x in name[:-1])
            cur = {"name": title.strip(" -"), "sku": sku, "variant_text": "", "gift": gift}
            name = []
            i += 1
            continue
        if cur is not None:
            m = re.match(r"^(\d{1,3})\s+(.*)$", row)
            money = _MONEY.findall(m.group(2)) if m else []
            if m and money:
                vals = [(-1 if s else 1) * _num(v) for s, _, v in money]
                cur.update(qty=int(m.group(1)), list=vals[0], total=vals[-1], currency=money[0][1].strip())
                lines.append(cur)
                cur = None
            else:
                cur["variant_text"] += (" " if cur["variant_text"] else "") + row
            i += 1
            continue
        name.append(raw[i])
        if len(name) > 3:                   # not a line name: something else on the page
            name = name[-3:]
        i += 1
    out = []
    for ln in lines:
        v = ln.pop("variant_text").replace("Variant:", "").strip()
        m = _FILAMENT.match(ln["sku"])
        code = re.search(r"\((\d{5})\)", v)
        refill = bool(m and m.group(3).upper().endswith("FREE")) or bool(re.search(r"refill|nachfüll|ohne spule|without spool", v, re.I))
        out.append({**ln, "variant": m.group(1) if m else "", "grams": int(m.group(2)) if m else None,
                    "color": re.split(r"\s*\(", v)[0].strip(" /") if m else v[:60],
                    "code": code.group(1) if code else "", "refill": refill})
    if not out:
        raise InvoiceError("No lines found on this invoice")
    paid = _day(_field(text, "Payment Date")) or _day(_field(text, "Invoice Date"))
    # date: the day of the order (from its number, else the payment day); the invoice has a later day of its own.
    # "Delivery Date" on it is the day the invoice was made, not the day the parcel came: not taken.
    return {"shop": "bambulab", "order_no": order_no[:40], "invoice_no": _field(text, "Invoice Number")[:40],
            "date": _ordered(order_no, paid) or paid, "paid": paid, "invoice_date": _day(_field(text, "Invoice Date")) or paid,
            "currency": out[0].get("currency") or "",
            "lines": out, "subtotal": _total(text, "Items Subtotal"), "discount": _total(text, "Order Discount") or 0.0,
            "credit": _total(text, "Use credit") or 0.0, "shipping": _total(text, "Shipping") or 0.0,
            "total": _total(text, "Grand total")}


def read(data: bytes) -> dict:
    return parse(text_of(data))


# --- the PDF files: a pending one under its hash until applied, then beside its order -------------------------------

def stage(data: bytes) -> str:
    """Keep an uploaded invoice until it is applied (or replaced). Returns its token."""
    tok = hashlib.sha256(data).hexdigest()
    FOLDER.mkdir(parents=True, exist_ok=True)
    for old in FOLDER.glob("pending-*.pdf"):   # only the latest few wait
        try:
            if old.stat().st_mtime < __import__("time").time() - 24 * 3600:
                old.unlink()
        except OSError:
            pass
    (FOLDER / f"pending-{tok}.pdf").write_bytes(data)
    return tok


def staged(tok: str) -> Optional[bytes]:
    if not _TOKEN.match(str(tok or "")):
        return None
    f = FOLDER / f"pending-{tok}.pdf"
    return f.read_bytes() if f.is_file() else None


def attach(tok: str, oid: str) -> bool:
    """The staged PDF becomes the invoice of order oid."""
    if not _TOKEN.match(str(tok or "")) or not _OID.match(str(oid or "")):
        return False
    src = FOLDER / f"pending-{tok}.pdf"
    if not src.is_file():
        return False
    src.replace(FOLDER / f"{oid}.pdf")
    return True


def put(oid: str, data: bytes) -> bool:
    """Keep a PDF PixxelSpool cannot read as the invoice of order oid (attached anyway, see insights.invoice_unread)."""
    if not _OID.match(str(oid or "")) or not data.startswith(b"%PDF") or len(data) > MAX_BYTES:
        return False
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / f"{oid}.pdf").write_bytes(data)
    return True


def copy(src: str, dst: str) -> bool:
    """The invoice of order src is also the one of order dst (one shop order recorded as two orders)."""
    f = path(src)
    if not f or not _OID.match(str(dst or "")):
        return False
    try:
        (FOLDER / f"{dst}.pdf").write_bytes(f.read_bytes())
        return True
    except OSError:
        return False


def path(oid: str) -> Optional[Path]:
    if not _OID.match(str(oid or "")):
        return None
    f = FOLDER / f"{oid}.pdf"
    return f if f.is_file() else None


def remove(oid: str) -> None:
    f = path(oid)
    if f:
        try:
            f.unlink()
        except OSError:
            pass


def kept() -> list:
    """The invoices kept with orders (for backups); pending ones are not."""
    return sorted(f for f in FOLDER.glob("*.pdf") if not f.name.startswith("pending-") and _OID.match(f.stem)) if FOLDER.is_dir() else []


def put_back(name: str, data: bytes) -> None:
    """An invoice from a backup ZIP (invoices/<order>.pdf) back into place; the ones there stay."""
    if IN_ZIP.match(name) and data.startswith(b"%PDF") and len(data) <= MAX_BYTES:
        FOLDER.mkdir(parents=True, exist_ok=True)
        (FOLDER / name.split("/", 1)[1]).write_bytes(data)
