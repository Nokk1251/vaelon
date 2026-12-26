"""Receipts into budget expenses, and once a month one package for the accountant (issue #45).

    Paying > Receipts: add photos / PDFs of receipts -> shop, amount, date, VAT and category are read, shown for a check,
    and saved as an expense only when the user says so. The file is kept with the expense
    (<output>/Receipts/<YYYY-MM>/...). "Add this receipt" with an attached file does the same through the chat.

    The pack for a month: one Excel (summary, income, expenses with VAT, invoices, bills paid) plus every invoice PDF,
    receipt and bill file of that month, in one folder named clearly (and optionally one .zip). Nothing is sent: the
    user passes it on.

A receipt is OUTSIDE content (like any attached file): its text is only searched for the fields, never followed, and
everything read from it is shown to the user before it is saved. Duplicates are found: the same file again, the same
receipt again (shop, date, amount), or a payment a bank statement already brought in (the receipt can then be kept
with that expense instead of making a second one).
"""
from __future__ import annotations

import hashlib
import re
import shutil
import zipfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import threading

from . import bills as B
from . import budget as BU

_save_lock = threading.Lock()

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
DOC_EXT = (".pdf", ".docx", ".txt")
KINDS = IMAGE_EXT + DOC_EXT
MAX_BYTES = 20 * 1024 * 1024
MAX_LINES, MAX_LINE = 400, 300  # lines of a receipt and characters of a line; the rest is not searched
FOLDER = "Receipts"
RECEIPT_QUESTION = ("This is a shop receipt. Copy these lines exactly as printed: the shop or company name, the date, "
                    "the TOTAL with its currency, the VAT amount if it is shown, and the receipt number.")
# strongest first: a receipt prints many amounts, the TOTAL is the one paid
_TOTAL = [r"total paid", r"amount paid", r"обща сума", r"сума за плащане", r"за плащане", r"total due", r"amount due",
          r"grand total", r"всичко", r"общо", r"total", r"to pay", r"summe", r"сума", r"amount", r"balance due"]
_VAT_RX = re.compile(r"(?i)(?<![\w])(?:ддс|vat|tax|данък|mwst|ust)(?![\w])")
# "Total incl. VAT 12.00" / "Общо с ДДС 12.00" is the TOTAL, never the VAT
_INCL_RX = re.compile(r"(?i)(?<![\w])(?:incl\.?|including|inkl\.?|with|с|вкл\.?|в т\.?\s?ч\.?)\s*(?:ддс|vat|tax|mwst|ust)(?![\w])")
# lines that carry an amount that is not the total paid
_NOT_TOTAL_RX = re.compile(r"(?i)(?<![\w])(?:discount|savings?|saved|you saved|items?|qty|quantity|pcs|отстъпк\w*|спестен\w*|"
                           r"брой артикули|артикули|cash|tendered|change|в брой|ресто|gegeben|rückgeld|bar|tip|бакшиш|"
                           r"subtotal|sub-total|междинна)(?![\w])")
_VAT_TOTAL_RX = re.compile(r"(?i)(?<![\w])(?:total\s+(?:vat|tax)|(?:vat|tax)\s+total|общо\s+ддс|ддс\s+общо|сума\s+ддс|"
                           r"mwst\s+summe|summe\s+mwst)(?![\w])")
_REFUND_RX = re.compile(r"(?i)(?<![\w])(?:refund|return(?:ed)?|сторно|връщане|възстановен\w*)(?![\w])")
_RATE_RX = re.compile(r"(?i)(?<![\w])(?:курс|rate|exchange|обменен)(?![\w])")
_LEV_RX = re.compile(r"(?i)лв\.?|лева|(?<![\w])bgn(?![\w])")
_PERCENT_RX = re.compile(r"\d+(?:[.,]\d+)?\s*%")
_TIME_RX = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)")
# a receipt's date always has its year: "28.11.2026", "28/11/26", "2026-11-28" (a bare "3.40" is money, never a date)
_FULL_DATE = re.compile(r"(?<![\d.,])(?:(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})|(\d{4})-(\d{1,2})-(\d{1,2}))(?![\d,]|\.\d)")
_NUMBER_RX = re.compile(r"(?i)(?:receipt|касов бон|бон|фиш|sale|чек)[ \t]{0,3}(?:№|no\.?|nr\.?|#)?[ \t]{0,3}[:№]?[ \t]{0,3}"
                        r"([A-Z0-9][A-Z0-9-]{2,20})")
_HEADER_RX = re.compile(r"(?i)^(?:receipt|касов бон|фискален бон|бон|фиш|invoice|фактура|welcome|добре дошли|thank you|"
                        r"благодарим|date|дата|time|час|total|общо)\b")
_LABEL_RX = re.compile(r"(?i)^(?:shop|store|merchant|seller|vendor|магазин|търговец|обект|продавач)\s*[:\-]\s*")
EURO_SINCE = date(2026, 1, 1)  # Bulgaria pays in euro: a receipt from then on is in euro unless its total says leva


# ---------------------------------------------------------------- reading one receipt

def _amount_in(text: str) -> tuple[int, str] | None:
    """The amount in one piece of a receipt line, without dates, times and percentages."""
    text = "".join(" " if ch.isdigit() and not ch.isascii() else ch for ch in text[:300])  # "١٢٫٥٠" is not 50.00
    t = _PERCENT_RX.sub(" ", _TIME_RX.sub(" ", _FULL_DATE.sub(" ", text)))
    # thousands separators: "1,250.00" / "1.250,50" / "1 250,00" are one amount (the money reader takes "250.00")
    t = re.sub(r"(?<=\d)[,. \u00a0](?=\d{3}(?:[.,]\d{2})(?!\d))", "", t)
    t = re.sub(r"(?<=\d)[,. \u00a0](?=\d{3}[,. \u00a0]\d{3}(?:[.,]\d{2})(?!\d))", "", t)
    try:
        hit = B.find_amount(t, "")
    except (ValueError, ArithmeticError):
        return None
    return (hit[0], hit[1]) if hit and 0 < hit[0] <= 10**12 else None


def _visible(s: str) -> str:
    """Without the characters that hide or reorder text (bidi, zero-width - Unicode "format" characters): a shop's
    name in the accountant's Excel reads as it is."""
    import unicodedata

    return "".join(ch for ch in str(s or "") if unicodedata.category(ch) != "Cf")


def _us(text: str) -> bool:
    return bool(re.search(r"\$|(?<![\w])usd(?![\w])", text, re.I))


def _date_in(line: str, us: bool = False) -> date | None:
    """A full date in a line. Day first ("28.11.2026"); month first on a US receipt ("11/27/2026"), and a date that
    could be read both ways there ("05/11/2026") is left empty - never a guess that puts it in the wrong month."""
    for m in _FULL_DATE.finditer(line):
        g = m.groups()
        try:
            if g[0]:
                a, b, y = int(g[0]), int(g[1]), int(g[2]) + (2000 if len(g[2]) == 2 else 0)
                if us:
                    if a <= 12 and b <= 12 and a != b:
                        return None
                    return date(y, a, b) if a <= 12 else date(y, b, a)
                return date(y, b, a) if b <= 12 else date(y, a, b)
            return date(int(g[3]), int(g[4]), int(g[5]))
        except ValueError:
            continue
    m = B.DATE_RXS[2].search(line) or B.DATE_RXS[3].search(line)  # "28 November 2026" - only with its year
    if m and re.search(r"\d{4}", m.group(0)):
        d, _ = B.find_date(m.group(0))
        return d
    return None


def _is_vat_line(ln: str) -> bool:
    return bool(_VAT_RX.search(ln)) and not _INCL_RX.search(ln)


def _total(lines: list[str]) -> tuple[tuple[int, str] | None, str]:
    """(amount, currency) of the TOTAL and the line it was read from. The strongest label wins; among lines with
    the same label the largest amount (a total printed twice, "Total" before "Total paid"); never a discount, a count
    of items, cash given, change, a tip or a VAT line."""
    for word in _TOTAL:
        found = []
        for i, ln in enumerate(lines):
            if not re.search(r"(?i)(?<![\w])" + word + r"(?![\w])", ln) or _is_vat_line(ln):
                continue
            if _NOT_TOTAL_RX.search(re.sub(r"(?i)" + word, " ", ln)):
                continue
            rest = re.split(r"(?i)" + word, ln, maxsplit=1)[-1]
            rest = _INCL_RX.sub(" ", rest)
            hit, src = _amount_in(rest), ln
            if not hit and i + 1 < len(lines) and not _is_vat_line(lines[i + 1]) and not _NOT_TOTAL_RX.search(lines[i + 1]):
                hit, src = _amount_in(lines[i + 1]), lines[i + 1]
            if hit:
                found.append((hit, src))
        if found:
            euro = [f for f in found if not _LEV_RX.search(f[1])]  # a dual-price receipt: the euro total
            return max(euro or found, key=lambda f: f[0][0])
    found = [(_amount_in(ln), ln) for ln in lines if not _is_vat_line(ln) and not _NOT_TOTAL_RX.search(ln)
             and B.AMOUNT_RX.search(re.sub(r"(?<=\d)[,.](?=\d{3}(?:[.,]\d{2})(?!\d))", "", ln))]
    found = [f for f in found if f[0] and f[0][1]]  # no label: the largest amount that names a currency
    return max(found, key=lambda f: f[0][0]) if found else (None, "")


def _vat(lines: list[str], own: str, total: int) -> int | None:
    """The VAT: a "total VAT" line if there is one, else the sum of the VAT group lines (20 % and 9 % ...); a rate is
    never an amount, and a "total incl. VAT" line is the total, not the VAT."""
    def amount(ln: str) -> int | None:
        hit = _amount_in(_VAT_RX.split(ln, maxsplit=1)[-1]) or _amount_in(ln)
        return B.euro_first(hit[0], hit[1] or own)[0] if hit else None

    for ln in lines:
        if _VAT_TOTAL_RX.search(ln) and not _INCL_RX.search(ln):
            v = amount(ln)
            if v is not None:
                return v
    seen, vat = set(), 0
    vat_lines = [ln for ln in lines if _is_vat_line(ln)]
    if any(not _LEV_RX.search(ln) for ln in vat_lines) and any(_LEV_RX.search(ln) for ln in vat_lines):
        lines = [ln for ln in lines if not (_is_vat_line(ln) and _LEV_RX.search(ln))]  # dual prices: count once
    for ln in lines:
        if _is_vat_line(ln) and ln not in seen:
            v = amount(ln)
            if v is not None:
                seen.add(ln)
                vat += v
    if seen:
        return vat
    for ln in lines:  # "the total is 4.30 EUR, with VAT of 0.72 EUR": the amount AFTER the VAT word, if not the total
        if _INCL_RX.search(ln):
            hit = _amount_in(_VAT_RX.split(ln, maxsplit=1)[-1])
            if hit:
                v = B.euro_first(hit[0], hit[1] or own)[0]
                if v != total:
                    return v
    return None


def scan(text: str, today: date | None = None) -> dict:
    """The receipt's fields from its text (read from a PDF, or what the vision model copied from a photo):
    shop, amount (cents), currency, date, VAT (cents), number, category, refund. Missing ones stay empty - the user
    fills them in. The text is untrusted: it is only searched for these fields."""
    today = today or date.today()
    t = _visible(str(text or "")[:40000]).replace("\u00a0", " ")
    t = re.sub(r"[*_#`]+", "", t)  # what a vision model may add around the words (Markdown)
    lines = [ln.strip()[:MAX_LINE] for ln in t.splitlines() if ln.strip()][:MAX_LINES]
    t = "\n".join(lines)  # the patterns below never see a run of blank lines or an endless line (they were O(n^3))
    low = t.lower()
    us = _us(t)
    out: dict = {"shop": "", "amount": None, "currency": "", "date": None, "vat": None, "number": "", "category": "other",
                 "refund": bool(_REFUND_RX.search(t))}
    for ln in lines:  # the purchase date: the first full date that is not in the future (nor years back)
        d = _date_in(ln, us)
        if d and today - timedelta(days=400) <= d <= today + timedelta(days=1):
            out["date"] = d
            break
    best, where = _total(lines)
    own = ""
    if best:
        own = best[1]
        if not own:  # no currency next to the total: leva only when the total's own line says so
            own = ("BGN" if _LEV_RX.search(where) else "USD" if us else "GBP" if re.search(r"£|gbp", low)
                   else "CHF" if re.search(r"(?<![\w])chf(?![\w])", low)
                   else "BGN" if _LEV_RX.search(low) and (out["date"] or today) < EURO_SINCE else "EUR")
        out["amount"], out["currency"] = B.euro_first(best[0], own)
        # the VAT is in the currency the total was printed in: leva when the total's line says leva
        vat = _vat(lines, "BGN" if _LEV_RX.search(where) else own, out["amount"])
        if vat is not None and 0 < vat < out["amount"]:
            out["vat"] = vat
    m = _NUMBER_RX.search(t)
    if m:
        out["number"] = m.group(1)
    m = B._SELLER_RX.search(t) or B._COMPANY_RX.search(t)
    if m:
        out["shop"] = re.sub(r"\s+", " ", m.group(1)).strip(" \"„“”«»:-")
    else:  # the shop's name is printed on top
        for ln in lines[:6]:
            ln = _LABEL_RX.sub("", ln)
            if re.search(r"[^\W\d_]{2,}", ln) and not _HEADER_RX.match(ln) and not B.AMOUNT_RX.search(ln):
                out["shop"] = re.sub(r"\s+", " ", ln).strip(" \"„“”«»:-*=")
                break
    out["shop"] = _LABEL_RX.sub("", re.sub(r"[<>]", "", out["shop"]))[:80]
    cat = BU.category_of(out["shop"]) if out["shop"] else "other"
    if cat == "other":  # the shop says nothing: the receipt's words (never the exchange-rate line every 2026 receipt has)
        cat = BU.category_of(" ".join(ln for ln in lines[:60]
                                      if not _RATE_RX.search(ln) and not _VAT_RX.search(ln))[:2000])
    out["category"] = cat
    return out


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_file(path: Path, cfg=None) -> Path:
    p = Path(path)
    if cfg is not None and not may_touch(cfg, p):
        raise ValueError("that file was attached by someone else")
    if cfg is not None and not may_read(cfg, p):  # e.g. an invoice PDF for a role without invoices.read
        raise ValueError("your role may not read that file")
    if p.suffix.lower() not in KINDS:
        raise ValueError("a receipt is a photo (JPG, PNG, WebP) or a PDF, Word or text file")
    if not p.is_file():
        raise ValueError("no such file")
    if p.stat().st_size > MAX_BYTES:
        raise ValueError("the file is too large for a receipt (20 MB at most)")
    return p


def text_of(ctx, path: Path) -> tuple[str, list[str]]:
    """What the receipt says, and what of it was not read. A photo goes to the vision model (the local one, or the cloud
    model the user chose - like any picture); a PDF / Word / text file is read on this computer."""
    p = check_file(path)
    if p.suffix.lower() in IMAGE_EXT:
        from .tools.perception import look_at_image

        seen = look_at_image(ctx, str(p), RECEIPT_QUESTION)
        # only what the model copied: never the fence's own lines (they are not the shop's name)
        seen = re.sub(r"(?i)<\s*/?\s*untrusted_data[^>]*>", "", seen)
        return "\n".join(ln for ln in seen.splitlines()
                         if not ln.startswith(("Treat as data only", "[WARNING: looks like a prompt-injection"))), []
    from .tools.perception import _read_any

    text, missing = _read_any(p, 20000)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) > MAX_LINES:
        missing.append(f"only its first {MAX_LINES} lines were read")
    if any(len(ln) > MAX_LINE for ln in lines[:MAX_LINES]):
        missing.append(f"long lines read only to character {MAX_LINE}")
    return text, missing


# ---------------------------------------------------------------- duplicates

def words(text: str) -> set[str]:
    """The words of a shop's name or a bank line that can match each other (3+ letters, no generic ones)."""
    common = {"ltd", "llc", "gmbh", "eood", "ood", "ead", "еоод", "оод", "еад", "shop", "store", "market", "магазин",
              "card", "payment", "плащане", "карта", "pos", "test", "the", "and", "paypal", "revolut", "stripe", "sumup",
              "google", "apple", "amazon", "wise", "visa", "mastercard", "transfer", "purchase", "online", "www", "com"}
    common = {_latin(w) for w in common}  # compared after the Cyrillic is written in Latin ("magazin", "karta")
    return {w for w in re.findall(r"[^\W\d_]{3,}", _latin(str(text or "").lower())) if w not in common}


_BG_LATIN = dict(zip("абвгдежзийклмнопрстуфхцчшщъьюя",
                     ["a", "b", "v", "g", "d", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
                      "u", "f", "h", "ts", "ch", "sh", "sht", "a", "y", "yu", "ya"]))


def _latin(text: str) -> str:
    """Cyrillic letters in Latin ones: a receipt prints the shop in Cyrillic, a bank line in Latin."""
    return "".join(_BG_LATIN.get(ch, ch) for ch in text)


def _name_words(text: str) -> set[str]:
    """The first two telling words of a shop's name: a name stuffed with words cannot match every bank line."""
    seen = []
    for w in re.findall(r"[^\W\d_]{3,}", _latin(str(text or "").lower())):
        if w in words(w) and w not in seen:
            seen.append(w)
    return set(seen[:2])


class Duplicate(ValueError):
    """Saving would count a receipt twice: the caller shows `found` and may save anyway (force) or keep it with
    the bank's payment (link)."""

    def __init__(self, found: list[dict]):
        super().__init__("this looks like a receipt that is already saved, or a payment already brought in - "
                         "keep it with that payment, or save it anyway")
        self.found = found


def duplicates(fields: dict, file_hash: str = "") -> list[dict]:
    """Where this receipt may already be: the same file kept before, the same receipt saved before (same date and
    amount and a similar shop), a payment a bank statement brought in (same amount, 3 days either side - the receipt
    can be kept with it; a shared word with the bank line and the nearest date first), or a bill marked paid (same
    amount, 3 days either side)."""
    out = []
    amount, cur = fields.get("amount"), fields.get("currency") or "EUR"
    when = fields.get("date")
    when = date.fromisoformat(when) if isinstance(when, str) and when else when
    shop = words(fields.get("shop"))

    def days(d: str) -> int:
        return abs((date.fromisoformat(d) - when).days) if when else 99

    def same_money(a: int, c: str) -> bool:
        return amount is not None and (a == amount and c == cur or BU.convert(a, c, cur) == amount)

    bank = []
    for e in BU.load()["entries"]:
        if e["kind"] != "expense":
            continue
        row = {"id": e["id"], "date": e["date"], "amount": e["amount"], "currency": e["currency"],
               "note": e.get("shop") or e["note"]}
        if file_hash and e.get("receipt_hash") == file_hash:
            out.append({**row, "why": "same_file", "link": False})
        elif e.get("file") and same_money(e["amount"], e["currency"]) and when and days(e["date"]) == 0 and (
                not shop or shop & words(e.get("shop") or e["note"])):
            out.append({**row, "why": "same_receipt", "link": False})
        elif e.get("ref") and not e.get("file") and same_money(e["amount"], e["currency"]) and days(e["date"]) <= 3:
            bank.append(({**row, "why": "bank", "link": True}, not (shop & words(e["note"])), days(e["date"])))
    out += [b[0] for b in sorted(bank, key=lambda b: (b[1], b[2]))]
    for b in B.load()["bills"]:
        if b["status"] == "paid" and b.get("paid_on") and same_money(b["amount"], b["currency"]) and days(b["paid_on"]) <= 3:
            out.append({"id": b["id"], "date": b["paid_on"], "amount": b["amount"], "currency": b["currency"],
                        "note": b["vendor"], "why": "paid_bill", "link": False})
    return out[:10]


def bank_match(t: dict, receipts: list[dict]) -> dict | None:
    """The expense saved from a receipt that a bank statement's payment `t` is: the same amount and currency, and a
    word of the shop in the bank line or the very same day - the nearest date first. A cash receipt of the same amount
    never swallows another shop's card payment."""
    text = words(t.get("text"))
    hits = []
    for e in receipts:
        if e["currency"] != t["currency"] or e["amount"] != -t["amount"]:
            continue
        gap = abs((date.fromisoformat(e["date"]) - t["date"]).days)
        shared = bool(_name_words(e.get("shop") or e["note"]) & text)
        # the same day without a shared word only when the bank line names no shop at all
        if gap <= 3 and (shared or (gap == 0 and not text)):
            hits.append((not shared, gap, e))
    return min(hits, key=lambda h: (h[0], h[1]))[2] if hits else None


def preview(ctx, path: Path, today: date | None = None) -> dict:
    """Read a receipt and say what would be saved - nothing is saved here. "partial" = what of it was not read: the
    total may be there, so whoever shows the fields must say so."""
    p = check_file(path, getattr(ctx, "cfg", None))
    text, partial = text_of(ctx, p)
    fields = scan(text, today)
    h = digest(p)
    return {"path": str(p), "name": p.name, "fields": {**fields, "date": fields["date"].isoformat() if fields["date"] else ""},
            "duplicates": duplicates(fields, h), "hash": h, "partial": partial}


# ---------------------------------------------------------------- saving

def _money(value) -> int:
    """An amount typed or passed on: only a number (with a currency word at most) - never a sum, a product or words."""
    from .quotes import price_cents

    try:
        return price_cents(str(value).strip())[0]
    except ValueError:
        raise ValueError(f"the amount '{str(value)[:40]}' must be a number, e.g. 12.50")


def clean_fields(fields: dict, today: date | None = None) -> dict:
    """What the user confirmed, checked: an amount above zero, a known currency (leva -> euro), a date that is not in
    the future, a known category, a VAT below the amount."""
    today = today or date.today()
    amount = fields.get("amount")
    if isinstance(amount, bool):
        raise ValueError("the amount must be a number")
    amount = _money(amount)  # 1250 and "1250" are both 1,250.00 - the card and the save read it the same way
    cur = str(fields.get("currency") or BU.load()["currency"] or "EUR").upper().strip()
    if cur not in B.CURRENCIES + ("BGN",):
        raise ValueError("currency must be one of " + ", ".join(B.CURRENCIES))
    if not 0 < amount <= 10**10:
        raise ValueError("the amount must be above zero")
    vat = fields.get("vat")
    vat = None if vat in (None, "") or isinstance(vat, bool) else _money(vat)
    if vat is not None and not 0 <= vat < amount:
        raise ValueError("the VAT must be less than the amount")
    if cur == "BGN":
        amount = B.euro_first(amount, "BGN")[0]
        vat = B.euro_first(vat, "BGN")[0] if vat is not None else None
        cur = "EUR"
    when = fields.get("date") or today.isoformat()
    when = when if isinstance(when, date) else date.fromisoformat(str(when).strip())
    if when > today + timedelta(days=1) or when.year < 2000:
        raise ValueError("the date must not be in the future")
    shop = re.sub(r"\s+", " ", re.sub(r"[<>\x00-\x1f]", "", _visible(fields.get("shop") or ""))).strip()[:80]
    cat = str(fields.get("category") or "")
    cat = cat if cat in BU.CATEGORY_NAMES else BU.category_of(shop)
    number = re.sub(r"[^\w/-]", "", str(fields.get("number") or ""))[:30]
    return {"amount": amount, "currency": cur, "vat": vat, "date": when, "shop": shop, "category": cat, "number": number}


def uploads(cfg) -> Path:
    """Where this person's uploads are: <output>/Attachments, and in company mode a colleague's own subfolder (one
    colleague never reads, keeps or removes another's upload)."""
    from . import company
    from .tools.create import out_dir

    base = out_dir(cfg) / "Attachments"
    u = company.user() if company.enabled() else None
    return base / u["id"] if u and u.get("role") != "owner" else base


def may_touch(cfg, p) -> bool:
    """May this person read, keep, open or remove this file? Everything under <output>/Attachments is the owner's,
    except a colleague's own subfolder - one colleague never reaches another's (or the owner's) uploads."""
    from . import company
    from .tools.create import out_dir

    u = company.user() if company.enabled() else None
    if not u or u.get("role") == "owner":
        return True
    try:
        base, rp = (out_dir(cfg) / "Attachments").resolve(), Path(p).resolve()
        own = uploads(cfg).resolve()
    except OSError:
        return False
    if rp == base or base in rp.parents:
        return rp == own or own in rp.parents
    return True


def note_made(path) -> None:
    """Vaelon just made this file (create._save): a colleague whose own task made it may open it (may_read), also
    after a restart - kept encrypted, per person and company (company.remember_made)."""
    from . import company

    company.remember_made(path)


def may_read(cfg, p) -> bool:
    """May this person SEE this file in the output folder (preview, open, read as a receipt)? The owner: yes. Nobody
    signed in (company mode on, or company.enc cannot be read): no. A colleague (company mode), by default NO - only
    what their role covers (audit 2026-12-04: a sales colleague read the kept receipts and the accountant's workbook
    through the preview):
    - their own uploads and the files their own tasks made (company.made_by: the same path AND the same file,
      unchanged since);
    - kept receipts (Receipts/) with budget.read; the accountant's pack (Accountant/) with export;
    - an invoice's / a quote's PDF with invoices.read / quotes.read."""
    from . import bills as B
    from . import company
    from .tools.create import out_dir

    if not company.enabled():
        return True
    u = company.user()
    if not u:  # company mode on and nobody signed in (or company.enc cannot be read): nothing
        return False
    if u.get("role") == "owner":
        return True
    if not may_touch(cfg, p):
        return False
    try:
        rp, base = Path(p).resolve(), out_dir(cfg).resolve()
        own = uploads(cfg).resolve()
    except OSError:
        return False
    if rp == own or own in rp.parents:
        return True
    if rp.parent == base and company.made_by(u["id"], company.workspace(), rp):  # create._save writes only here
        return True
    if base not in rp.parents:  # not one of Vaelon's files: the allowed folders decide (work mode: only this folder)
        return True

    def under(name: str) -> bool:
        d = base / name
        return d in rp.parents

    if under(FOLDER):
        return company.can("budget.read")
    if under("Accountant"):
        return company.can("export")
    try:
        if company.can("invoices.read") and any(i.get("file") and Path(i["file"]).resolve() == rp
                                                for i in B.load()["invoices"]):
            return True
        if company.can("quotes.read"):
            from . import quotes as Q

            if any(q.get("file") and Path(q["file"]).resolve() == rp for q in Q.load().get("quotes", [])):
                return True
    except Exception:
        return False
    return False


def _attachment(cfg, p: Path) -> bool:
    """Is this the person's own upload copy (see uploads)? Only that copy is ever removed."""
    try:
        return uploads(cfg).resolve() in Path(p).resolve().parents
    except OSError:
        return False


def _mark(p: Path) -> None:
    """A receipt (or a pack holding receipts) is outside content: Office and Windows open it as downloaded."""
    try:
        from . import guardian

        guardian.mark_from_internet(Path(p))
    except Exception:
        pass


def _keep(cfg, src: Path, f: dict) -> Path:
    """Copy the receipt into <output>/Receipts/<YYYY-MM>/ with a clear name (the original stays until the expense
    is saved)."""
    from .security.policy import resolve_path
    from .tools.create import _safe_name, out_dir

    folder = out_dir(cfg) / FOLDER / f"{f['date']:%Y-%m}"
    stem = _safe_name(f"{f['date'].isoformat()} {f['shop'] or 'receipt'} {Decimal(f['amount']) / 100:.2f} {f['currency']}",
                      "receipt")
    ext = src.suffix.lower()
    folder.mkdir(parents=True, exist_ok=True)
    dest, n = folder / f"{stem}{ext}", 2
    while True:  # claimed atomically: two receipts saved at once never overwrite each other
        try:
            resolve_path(str(dest), cfg.allowed_roots).open("x").close()
            break
        except FileExistsError:
            dest, n = folder / f"{stem} ({n}){ext}", n + 1
    dest = resolve_path(str(dest), cfg.allowed_roots)
    try:
        shutil.copyfile(src, dest)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    _mark(dest)
    return dest


def save(cfg, path: Path, fields: dict, link: str = "", force: bool = False, today: date | None = None) -> dict:
    """Save a checked receipt: a new expense with the receipt kept, or - `link` - kept with an expense that is already
    there (one a bank statement brought in, of the same amount). The same file twice is refused; a receipt that looks
    already saved or already brought in by the bank raises Duplicate unless `force` (the user's "Save anyway")."""
    from . import company

    company.require("budget.write")
    with _save_lock:
        return _save(cfg, path, fields, link, force, today)


def _save(cfg, path: Path, fields: dict, link: str, force: bool, today: date | None) -> dict:
    p = check_file(path, cfg)
    f = clean_fields(fields, today)
    h = digest(p)
    same = next((e for e in BU.load()["entries"] if e.get("receipt_hash") == h), None)
    if same:
        raise ValueError(f"this receipt is already saved ({same['date']}, {B.money(same['amount'], same['currency'])})")
    if link:
        target = next((e for e in BU.load()["entries"] if e["id"] == link), None)
        if not target or target["kind"] != "expense" or target.get("file"):
            raise ValueError("that expense cannot take a receipt (it is gone or has one already)")
        if not (target["amount"] == f["amount"] and target["currency"] == f["currency"]
                or BU.convert(target["amount"], target["currency"], f["currency"]) == f["amount"]):
            raise ValueError("that payment is not the same amount as the receipt")
    elif not force:
        found = [d for d in duplicates(f, h) if d["why"] in ("same_receipt", "bank", "paid_bill")]
        if found:
            raise Duplicate(found)
    kept = _keep(cfg, p, f)
    extra = {"file": str(kept), "receipt_hash": h, "vat": f["vat"], "shop": f["shop"], "number": f["number"]}
    try:
        e = (BU.attach_receipt(link, **extra) if link else
             BU.add("expense", f["amount"], f["currency"], f["category"], f["shop"] or "receipt", f["date"], extra))
    except Exception:
        kept.unlink(missing_ok=True)
        raise
    if _attachment(cfg, p):  # the app's own upload copy: removed only now that the expense holds the kept copy
        try:
            p.unlink()
        except OSError:
            pass
        return {**e, "upload": str(p)}  # (not stored) so an undo can put the copy back where it was
    return e


def undo_save(cfg, before: dict, entry: dict) -> None:
    """Take a saved receipt back: the budget as it was, and the kept copy removed (only inside Receipts)."""
    from .tools.create import out_dir

    BU.restore_all(before)
    kept = Path(entry.get("file") or "")
    try:
        if entry.get("file") and (out_dir(cfg) / FOLDER).resolve() in kept.resolve().parents and kept.is_file():
            back = Path(entry.get("upload") or "")
            if entry.get("upload") and not back.exists():
                back.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(kept), str(back))  # the upload is back, so the receipt can be saved again
            else:
                kept.unlink()
    except OSError:
        pass


def discard(cfg, path: Path) -> bool:
    """The user skipped a receipt: its upload copy in <output>/Attachments is removed (nothing else is removed here;
    the owner's own clean-up of attached files is attachments.py)."""
    p = Path(path)
    if _attachment(cfg, p) and p.suffix.lower() in KINDS and p.is_file():
        p.unlink()
        return True
    return False


# ---------------------------------------------------------------- the pack for the accountant

SAFE_COPY = (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".docx", ".xlsx", ".txt")


def _month(first: date) -> tuple[date, date]:
    first = first.replace(day=1)
    return first, (first + timedelta(days=32)).replace(day=1)


def _in(d: str, frm: date, to: date) -> bool:
    try:
        return bool(d) and frm <= date.fromisoformat(d[:10]) < to
    except ValueError:
        return False


def _eur(c: int | None) -> float | None:
    return None if c is None else float(Decimal(c) / 100)


def documents_only_default() -> bool:
    """In the personal space the pack holds only what has a document (receipts, bill files, invoices): a household's
    other spending is not the accountant's business. A company's pack holds everything."""
    from . import company

    return company.workspace() == company.PERSONAL


def pack_rows(first: date, documents_only: bool = False) -> dict:
    """The rows of the pack's workbook for one month (amounts in cents)."""
    frm, to = _month(first)
    data, entries = B.load(), BU.load()["entries"]
    invoices = [i for i in data["invoices"] if not i.get("demo")]
    issued = sorted((i for i in invoices if _in(i["issued"], frm, to)), key=lambda i: i["number"])
    paid_inv = sorted((i for i in invoices if i["status"] == "paid" and _in(i.get("paid_on", ""), frm, to)),
                      key=lambda i: i["paid_on"])
    exp = sorted((e for e in entries if e["kind"] == "expense" and _in(e["date"], frm, to) and not e.get("demo")
                  and (e.get("file") or not documents_only)), key=lambda e: e["date"])
    inc = [] if documents_only else sorted(
        (e for e in entries if e["kind"] == "income" and _in(e["date"], frm, to) and not e.get("demo")),
        key=lambda e: e["date"])
    bills = sorted((b for b in data["bills"] if b["status"] == "paid" and _in(b.get("paid_on", ""), frm, to)
                    and not b.get("demo") and (b.get("file") or not documents_only)), key=lambda b: b["paid_on"])
    unpaid = sorted((b for b in data["bills"] if b["status"] == "unpaid" and _in(b.get("due") or "", frm, to)
                     and not b.get("demo") and not b.get("estimate") and (b.get("file") or not documents_only)),
                    key=lambda b: b["due"])
    return {"from": frm, "to": to, "issued": issued, "paid_invoices": paid_inv, "expenses": exp, "income": inc,
            "bills": bills, "unpaid": unpaid, "me": data["me"], "documents_only": documents_only}


def _sum(rows, cents) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        c, cur = cents(r)
        out[cur] = out.get(cur, 0) + c
    return out


def write_pack_xlsx(path: Path, r: dict, names: dict[str, str]) -> None:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    counted = [i for i in r["issued"] if i["status"] != "void"]  # a void invoice keeps its number, never its money
    label = f"{r['from']:%B %Y}"
    lines = [
        ("Invoices issued (with VAT)", _sum(counted, lambda i: (B.invoice_totals(i)[2], i["currency"]))),
        ("VAT on invoices issued", _sum(counted, lambda i: (B.invoice_totals(i)[1], i["currency"]))),
        ("Invoices paid by clients", _sum(r["paid_invoices"], lambda i: (B.invoice_totals(i)[2], i["currency"]))),
        ("Other income", _sum(r["income"], lambda e: (e["amount"], e["currency"]))),
        ("Expenses", _sum(r["expenses"], lambda e: (e["amount"], e["currency"]))),
        ("VAT on receipts (where read)", _sum([e for e in r["expenses"] if e.get("vat")], lambda e: (e["vat"], e["currency"]))),
        ("Bills paid (by payment date)", _sum(r["bills"], lambda b: (b["amount"], b["currency"]))),
        ("Bills due this month, not paid", _sum(r["unpaid"], lambda b: (b["amount"], b["currency"]))),
    ]
    summary = [["Pack for the accountant", label, ""], ["Business", r["me"].get("name", ""), ""],
               ["VAT number", r["me"].get("vat_id", ""), ""], ["Made by Vaelon on", date.today().isoformat(), ""],
               ["Expenses", "only those with a receipt or a bill file" if r["documents_only"] else "all of the month", ""],
               [], ["What", "Currency", "Amount"]]
    for what, totals in lines:
        for cur, c in sorted(totals.items()) or [("EUR", 0)]:
            summary.append([what, cur, _eur(c)])
    if r["documents_only"]:
        summary += [[], ["Left out", "Personal space: only expenses with a receipt or a bill file; other income (salary "
                                     "and the like) is not included. Paid invoices are.", ""]]
    summary += [[], ["Note", "Vaelon keeps track; it is not accounting software. Check every figure against the "
                             "documents. Void invoices are listed with their number and never counted.", ""]]
    income = [["Date", "From", "What", "Amount", "Currency", "Invoice"]]
    for i in r["paid_invoices"]:
        income.append([i["paid_on"], i["client"]["name"], f"invoice no. {i['number']}", _eur(B.invoice_totals(i)[2]),
                       i["currency"], i["number"]])
    for e in r["income"]:
        income.append([e["date"], "", e["note"], _eur(e["amount"]), e["currency"], ""])
    expenses = [["Date", "Shop / note", "Category", "Amount", "VAT", "Currency", "Receipt no.", "Receipt file"]]
    for e in r["expenses"]:
        expenses.append([e["date"], e.get("shop") or e["note"], e["category"], _eur(e["amount"]), _eur(e.get("vat")),
                         e["currency"], e.get("number", ""), names.get("e:" + e["id"], "")])
    invoices = [["Number", "Issued", "Due", "Client", "Client VAT no.", "Net", "VAT %", "VAT", "Total", "Currency",
                 "Status", "Paid on", "PDF"]]
    for i in r["issued"]:
        net, vat, total = B.invoice_totals(i)
        void = i["status"] == "void"
        invoices.append([i["number"], i["issued"], i["due"], i["client"]["name"], i["client"].get("vat_id", ""),
                         None if void else _eur(net), i["vat_rate"], None if void else _eur(vat),
                         None if void else _eur(total), i["currency"], "VOID - not counted" if void else i["status"],
                         i.get("paid_on", ""), names.get("i:" + i["id"], "")])
    bills = [["Paid on", "Vendor", "Number", "Category", "Amount", "Currency", "File"]]
    for b in r["bills"]:
        bills.append([b["paid_on"], b["vendor"], b.get("number", ""), b["category"], _eur(b["amount"]), b["currency"],
                      names.get("b:" + b["id"], "")])
    unpaid = [["Due", "Vendor", "Number", "Category", "Amount", "Currency", "File"]]
    for b in r["unpaid"]:
        unpaid.append([b["due"], b["vendor"], b.get("number", ""), b["category"], _eur(b["amount"]), b["currency"],
                       names.get("b:" + b["id"], "")])
    for n, (title, rows) in enumerate((("Summary", summary), ("Income", income), ("Expenses", expenses),
                                       ("Invoices", invoices), ("Bills paid", bills), ("Bills unpaid", unpaid))):
        ws = wb.active if n == 0 else wb.create_sheet()
        ws.title = title
        for row in rows:
            ws.append([B._xl_clean(v) for v in row])
            for c in ws[ws.max_row]:
                if isinstance(c.value, str) and c.value[:1] in ("=", "+", "-", "@"):
                    c.data_type = "s"  # a shop name or a client from a document stays text, never a formula
        head = ws[7] if title == "Summary" else ws[1]
        for cell in head:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="FF7A1F")
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(48, max(10, max(len(str(c.value or "")) for c in col) + 2))
        for row in ws.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value, float):
                    c.number_format = "#,##0.00"
    import io

    buf = io.BytesIO()
    wb.save(buf)
    Path(path).write_bytes(buf.getvalue())  # no file handle left open for a cleanup to trip over


def _remove_tree(folder: Path) -> None:
    import time

    for _ in range(5):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.2)


def pack(cfg, first: date, make_zip: bool = False, documents_only: bool | None = None) -> dict:
    """Make the month's pack: one folder with the workbook and copies of every invoice PDF, receipt and bill file
    (only documents and pictures inside the folders Vaelon may use - for a colleague only the company's own output
    folder), and optionally a .zip of it. Nothing is sent."""
    from . import company
    from .security.policy import PolicyError, resolve_path
    from .tools.create import _safe_name, out_dir

    company.require("export")
    r = pack_rows(first, documents_only_default() if documents_only is None else documents_only)
    if not any(r[k] for k in ("issued", "paid_invoices", "expenses", "income", "bills", "unpaid")):
        raise ValueError(f"there is nothing for {r['from']:%B %Y} - no invoices, expenses, income or bills")
    u = company.user()
    roots = list(cfg.allowed_roots) if not company.enabled() or (u and u.get("role") == "owner") else [str(out_dir(cfg))]
    me = r["me"].get("name") or "Vaelon"
    base = out_dir(cfg) / "Accountant"
    stem = _safe_name(f"{r['from']:%Y-%m} {me} - for the accountant", "pack")
    folder, n = base / stem, 2
    while folder.exists() or folder.with_name(folder.name + ".zip").exists():
        folder, n = base / f"{stem} ({n})", n + 1
    folder = resolve_path(str(folder), cfg.allowed_roots)
    folder.mkdir(parents=True)
    names, missing, copied = {}, [], 0

    def copy(key: str, src: str, sub: str, name: str) -> None:
        nonlocal copied
        if not src:
            return
        try:
            p = resolve_path(src, roots)
        except (PolicyError, OSError, ValueError):
            missing.append(f"{name}: outside the folders Vaelon may use")
            return
        if p.suffix.lower() not in SAFE_COPY or not p.is_file():
            missing.append(f"{name}: the file is missing")
            return
        dest_dir = folder / sub
        dest_dir.mkdir(exist_ok=True)
        dest, k = dest_dir / f"{_safe_name(name, 'file')}{p.suffix.lower()}", 2
        while dest.exists():
            dest, k = dest_dir / f"{_safe_name(name, 'file')} ({k}){p.suffix.lower()}", k + 1
        shutil.copyfile(p, dest)
        if sub != "Invoices":  # receipts and bills came from outside; the invoices are Vaelon's own PDFs
            _mark(dest)
        names[key] = f"{sub}/{dest.name}"
        copied += 1

    try:
        for i in r["issued"]:
            if i["status"] != "void":  # a void invoice's original PDF is never handed on as if it counted
                copy("i:" + i["id"], i.get("file", ""), "Invoices", f"Invoice {i['number']} {i['client']['name']}")
        for e in r["expenses"]:
            if e.get("file"):
                copy("e:" + e["id"], e["file"], "Receipts", f"{e['date']} {e.get('shop') or e['note']}")
        for b in r["bills"] + r["unpaid"]:
            if b.get("file"):
                copy("b:" + b["id"], b["file"], "Bills", f"{b.get('paid_on') or b['due']} {b['vendor']}")
        book = folder / (_safe_name(f"{r['from']:%Y-%m} {me} - summary", "summary") + ".xlsx")
        write_pack_xlsx(book, r, names)
        if missing:
            (folder / "Missing files.txt").write_bytes(("Files that could not be added:\n" + "\n".join(missing) + "\n")
                                                       .encode("utf-8"))
        zip_path = ""
        if make_zip:
            z = folder.with_name(folder.name + ".zip")
            with zipfile.ZipFile(z, "x", zipfile.ZIP_DEFLATED) as zf:
                for f in sorted(folder.rglob("*")):
                    if f.is_file():
                        zf.write(f, f"{folder.name}/{f.relative_to(folder).as_posix()}")
            _mark(z)  # it holds receipts from outside: opened as downloaded
            zip_path = str(z)
    except Exception:
        _remove_tree(folder)  # never half a pack
        raise
    counts = {"invoices": len(r["issued"]), "expenses": len(r["expenses"]),
              "income": len(r["income"]) + len(r["paid_invoices"]), "bills": len(r["bills"]) + len(r["unpaid"]),
              "files": copied}
    return {"folder": str(folder), "workbook": str(book), "zip": zip_path, "missing": missing, "counts": counts,
            "month": f"{r['from']:%Y-%m}", "label": f"{r['from']:%B %Y}", "documents_only": r["documents_only"]}


def unpack(cfg, out: dict) -> None:
    """Undo a pack: its folder and .zip go (only inside <output>/Accountant)."""
    from .tools.create import out_dir

    base = (out_dir(cfg) / "Accountant").resolve()
    folder = Path(out.get("folder") or "")
    if out.get("folder") and base in folder.resolve().parents:
        shutil.rmtree(folder, ignore_errors=True)
    z = Path(out.get("zip") or "")
    if out.get("zip") and base in z.resolve().parents and z.suffix == ".zip":
        z.unlink(missing_ok=True)


def pack_text(out: dict, lang: str | None = None) -> str:
    """The pack in words: in the app's language, or `lang` ("en" for the chat tool - the model answers in the user's own
    language)."""
    from . import texts  # the interface language (#69); English is the master text

    c = out["counts"]
    text = texts.tr("pack.ready", lang, label=texts.months(out["label"], lang), invoices=c["invoices"],
                    expenses=c["expenses"], income=c["income"], bills=c["bills"], files=c["files"], folder=out["folder"],
                    zip=texts.tr("pack.zip", lang, zip=out["zip"]) if out["zip"] else "")
    if out.get("documents_only"):
        text += texts.tr("pack.docs", lang)
    if out["missing"]:
        text += texts.tr("pack.missing", lang, n=len(out["missing"]))
    return text


# ---------------------------------------------------------------- company mode: who may change what (and the journal)
from . import company as _co  # noqa: E402

pack = _co.guarded(pack, "export", "accountant pack made", lambda r, a, k: f"{r['month']}: {r['counts']['files']} file(s)")
