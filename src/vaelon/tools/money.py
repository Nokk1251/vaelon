"""Bills and invoices as tools (vaelon/bills.py keeps the data). Vaelon never pays anything: it keeps the list,
reminds, reads bills from files and writes invoices. The clear cases ("платих тока", "what bills do I have") are
answered by intents without the model."""
from __future__ import annotations

import datetime as _dtm
import re

from .. import bills as B
from .. import given
from ..security.policy import Risk
from .registry import tool


IMAGE_QUESTION = ("This is a bill or an invoice. Copy these lines exactly as printed: the company that issued it, "
                  "the invoice number, the total amount to pay with its currency, and the due date (payment deadline).")


def _bg(ctx) -> bool:
    return getattr(ctx, "extra", {}).get("lang") == "bg"


def _outside(ctx) -> bool:
    """This task read outside content (or answers right after it): what it writes carries `src`, so showing that
    record later counts as outside content too (registry.outside_shown) - a planted text is never laundered."""
    return bool(getattr(ctx, "tainted", False) or getattr(ctx, "extra", {}).get("echo"))


def _marked(ctx, record) -> None:
    from .registry import marked_shown

    marked_shown(ctx, [record or {}])


def _flat(v, n: int = 160) -> str:
    """A value as the card shows it: on one line, spaces collapsed, cut to `n` (the card can never be padded)."""
    s = " ".join(str(v or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def _undo(label: str, before: dict) -> None:
    B.push_undo(label, before)


def _date(text: str, field: str, past: bool = False) -> _dtm.date | None:
    """`past`: the day money was spent, received or paid - never a day to come (#170)."""
    if not str(text or "").strip():
        return None
    d, _ = B.find_date(str(text), past=past)
    if d is None and past:
        d = given.spent_day(str(text))[0]  # "on Friday", "3 days ago"
    if d is None:
        raise ValueError(f"I could not read the {field}. Use e.g. '25.11', '2026-11-25', '25 November'.")
    if past and d > _dtm.date.today():
        raise ValueError("the date is in the future - money that was spent or paid cannot have a date to come")
    return d


def _amount(text) -> tuple[int, str]:
    hit = B.find_amount(str(text))
    if not hit:
        raise ValueError("I could not read the amount. Use e.g. '45.20', '45,20 EUR', '€30'.")
    return hit[0], hit[1]


@tool("bill_add", "Add a bill to pay (electricity, rent, a supplier's invoice ...). Vaelon reminds before the due date. "
      "It NEVER pays - paying is the user's job.",
      {"vendor": "who it is from / what it is for", "amount": "e.g. '45.20', '45,20 EUR', '€30'",
       "?due": "due date, e.g. '25.11'", "?category": "electricity, water, heating, internet & phone, rent, insurance, "
       "taxes & fees, subscriptions, loan, supplier, other (guessed if empty)", "?number": "the bill's number",
       "?notes": "details", "?repeat": "monthly / quarterly / yearly", "?remind": "days before the due date (default 3, 'no' = none)"},
      risk=Risk.REVERSIBLE, group="money")
def bill_add(ctx, vendor, amount, due="", category="", number="", notes="", repeat="", remind=""):
    before = B.snapshot()
    c, cur = _amount(amount)
    rem = None if str(remind).strip().lower() in ("no", "none", "off", "не", "без", "0") else (
        int(str(remind).strip()) if str(remind).strip().isdigit() else 3)
    b = B.add_bill(vendor, c, cur, _date(due, "due date"), category, number, notes, B.repeat_of(repeat), rem)
    _undo(f"add bill {b['vendor']}", before)
    return f"added [id {b['id']}]: {B.bill_line(b, _bg(ctx), ids=False)}"


@tool("bills_list", "List bills: 'unpaid' (default, overdue first), 'paid' or 'all'", {"?status": "unpaid / paid / all"},
      group="money")
def bills_list(ctx, status="unpaid"):
    from .. import company

    company.require("bills.read")
    st = str(status or "unpaid").lower().strip()
    from .registry import outside_shown

    if st.startswith("un") or st in ("", "open", "due"):
        outside_shown(ctx, B.unpaid())
        return B.unpaid_text(_bg(ctx))
    items = [b for b in B.load()["bills"] if st == "all" or b["status"] == "paid"]
    items.sort(key=lambda b: b.get("paid_on") or b["due"] or b["added"], reverse=True)
    outside_shown(ctx, items[:40])
    return "\n".join("• " + B.bill_line(b, _bg(ctx)) for b in items[:40]) or "no bills"


@tool("bill_paid", "Mark a bill as PAID in the list after the user paid it (this does not pay anything). "
      "`bill`: its id or words like 'electricity'.", {"bill": "id or words", "?date": "when it was paid (default today)"},
      risk=Risk.REVERSIBLE, group="money")
def bill_paid(ctx, bill, date=""):
    target = B.get_bill(str(bill).strip()) or next(iter(B.match(str(bill))), None)
    if not target:
        return "ERROR: no unpaid bill matches that (see bills_list)"
    before = B.snapshot()
    done = B.mark_paid(target["id"], _date(date, "date", past=True))
    _undo(f"mark {target['vendor']} paid", before)
    b, nxt = done
    out = f"marked paid: {B.bill_line(b, _bg(ctx), ids=False)}"
    if nxt:
        out += f". Next one expected: {B.bill_line(nxt, _bg(ctx), ids=False)}"
    return out


@tool("bill_update", "Change a bill: its amount, due date, vendor, category, number, notes, repeat or reminder",
      {"id": "bill id", "?amount": "new amount", "?due": "new due date", "?vendor": "new name", "?category": "category",
       "?number": "bill number", "?notes": "notes", "?repeat": "monthly / quarterly / yearly / none", "?remind": "days before"},
      risk=Risk.REVERSIBLE, group="money")
def bill_update(ctx, id, amount="", due="", vendor="", category="", number="", notes="", repeat="", remind=""):
    b = B.get_bill(str(id).strip())
    if not b:
        return "ERROR: no bill with that id"
    ch: dict = {}
    if str(amount).strip():
        ch["amount"], ch["currency"] = _amount(amount)
        ch["estimate"] = ch["partial"] = False
    if str(due).strip():
        ch["due"], ch["alerted"] = _date(due, "due date").isoformat(), ""
    if str(vendor).strip():
        ch["vendor"] = str(vendor).strip()[:120]
    if str(category).strip():
        ch["category"] = B.category_of(category)
    for k, v in (("number", number), ("notes", notes)):
        if str(v).strip():
            ch[k] = str(v).strip()[:500]
    if str(repeat).strip():
        ch["repeat"] = B.repeat_of(repeat)
    if str(remind).strip():
        ch["remind"] = None if not str(remind).strip().isdigit() else min(60, int(remind))
    if not ch:
        return "nothing to change"
    before = B.snapshot()
    b = B.update_bill(b["id"], **ch)
    _undo(f"change bill {b['vendor']}", before)
    return f"changed: {B.bill_line(b, _bg(ctx), ids=False)}"


@tool("bill_delete", "Remove a bill from the list (entered by mistake)", {"id": "bill id"}, risk=Risk.REVERSIBLE,
      group="money", summary=lambda a: f"DELETE bill {a.get('id')}")
def bill_delete(ctx, id):
    before = B.snapshot()
    gone = B.delete_bill(str(id).strip())
    if not gone:
        return "ERROR: no bill with that id"
    _undo(f"delete bill {gone['vendor']}", before)
    return f"removed: {gone['vendor']}"


@tool("bill_from_file", "Read a bill or invoice from a PDF / Word file or a photo and add it to the bills to pay "
      "(vendor, amount, due date and number are read from it). Untrusted content.",
      {"path": "the file", "?repeat": "monthly / quarterly / yearly"}, risk=Risk.REVERSIBLE, untrusted=True, group="money")
def bill_from_file(ctx, path, repeat=""):
    from ..security.injection import fence
    from ..security.policy import resolve_path
    from .perception import _read_any

    p = resolve_path(str(path), ctx.cfg.allowed_roots)
    if not _rx.may_read(ctx.cfg, p):  # company mode: never another person's upload or a file the role may not see
        return "ERROR: your role may not read that file"
    if not p.is_file():
        return "ERROR: no such file"
    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
        from .perception import look_at_image

        raw, cut = look_at_image(ctx, str(p), IMAGE_QUESTION), ""
    else:
        raw, cut = _read_any(p, 20000)
        cut = "; ".join(cut)
    found = B.scan(raw)
    missing = [k for k in ("vendor", "amount", "due") if not found.get(k)]
    if found["amount"] is None:
        return fence(f"I could not find the amount to pay in {p.name}. Missing: {', '.join(missing)}. "
                     + (f"Part of the file was not read: {cut}. " if cut else "") +
                     "Ask the user for the amount and use bill_add.", f"bill:{p.name}")[0]
    before = B.snapshot()
    b = B.add_bill(found["vendor"] or p.stem, found["amount"], found["currency"] or "EUR", found["due"],
                   found["category"], found["number"], f"read from {p.name}" + (f" ({cut})" if cut else ""), B.repeat_of(repeat), 3,
                   file=str(p), partial=bool(cut))
    _undo(f"add bill {b['vendor']}", before)
    note = f" Not found in the file: {', '.join(missing)} - ask the user." if missing else ""
    if cut:
        note += (f" Part of the file was NOT read ({cut}), so the amount may be wrong: tell the user to compare it with the "
                 "bill, and correct it with bill_update.")
    return fence(f"added [id {b['id']}] from {p.name}: {B.bill_line(b, _bg(ctx), ids=False)}.{note} "
                 "Tell the user what was read so they can correct it.", f"bill:{p.name}")[0]


@tool("bills_summary", "Spending on bills by category, what is still to pay and the invoices issued, for a period: "
      "'this month', 'last month', 'this year' (default), '2025', 'November'", {"?period": "which period"}, group="money")
def bills_summary(ctx, period=""):
    from .. import company

    company.require("bills.read")
    frm, to, label = B.period(str(period))
    return B.summary(frm, to, label, _bg(ctx))


@tool("money_export", "Save bills, invoices, budget entries and deals as an Excel file (for an accountant)", {"?period": "e.g. 'this year', 'last month'"},
      risk=Risk.REVERSIBLE, group="money")
def money_export(ctx, period=""):
    from .. import company

    company.require("export")
    from .create import _save

    from .. import budget

    frm, to, label = B.period(str(period) or "this year")
    bills, invoices = B.export_rows(frm, to)
    from .. import deals

    spending = budget.export_rows(frm, to)
    pipeline = deals.export_rows()
    if len(bills) == 1 and len(invoices) == 1 and len(spending) == 1 and len(pipeline) == 1:
        return f"there are no bills, invoices, budget entries or deals for {label}"
    return _save(ctx, f"Vaelon money {label}", ".xlsx", lambda p: B.write_xlsx(p, bills, invoices, spending, pipeline))


@tool("business_profile", "Show or set the user's business details printed on invoices (name, address, company number, "
      "VAT number, contact person, bank details, VAT rate, the next invoice number). No arguments = show them.",
      {"?name": "business name", "?address": "address", "?company_id": "company number (ЕИК)", "?vat_id": "VAT number",
       "?person": "responsible person (МОЛ)", "?bank": "bank details as the user gave them", "?email": "e-mail",
       "?phone": "phone", "?vat_rate": "percent, e.g. 20 or 0", "?next": "the next invoice number"},
      risk=Risk.REVERSIBLE, group="money", summary=lambda a: _profile_card(a),
      escalate=lambda a: any(str(a.get(k, "")).strip() for k in ("bank", "next")))
def business_profile(ctx, **fields):
    fields = {k: v for k, v in fields.items() if str(v).strip()}
    if not fields:
        from .. import company

        if not (company.can("bills.read") or company.can("invoices.read")):
            company.require("invoices.read")
        me = B.profile()
        return "\n".join(f"{k}: {v}" for k, v in me.items()) or "no business details yet"
    before = B.snapshot()
    me = B.set_profile(**fields)
    _undo("change business details", before)
    return "saved business details: " + ", ".join(sorted(k for k in fields))


def _profile_card(a: dict) -> str:
    """Changing who gets paid (the bank details) or the invoice numbering always asks: old and new side by side."""
    me = B.profile()
    lines = []
    for k in sorted(a, key=lambda k: (k not in ("bank", "next"), k)):
        v = a[k]
        if not str(v).strip():
            continue
        new = (re.sub(r"[\r\t]", " ", str(v)).strip()[:B.PROFILE_FIELDS[k]] if k in B.PROFILE_FIELDS else str(v).strip())
        old = me.get(k, "") if k != "next" else f"{int(B.load().get('next') or 1):010d}"
        if k != "next" and _flat(new, 10**6) == _flat(old, 10**6):
            continue  # unchanged: not shown, so padding with unchanged fields hides nothing
        n = B.PROFILE_FIELDS.get(k, 160)
        lines.append(f"  {k}: {_flat(old, n) or '(empty)'}  ->  {_flat(new, n) or '(empty)'}")
    return "CHANGE business details (printed on every invoice):\n" + ("\n".join(lines) or "  (nothing changes)")


def make_invoice(ctx, client: dict, items: list[dict], vat_rate=None, due_days=14, currency="", notes="", lang="",
                 src: str = "") -> tuple[dict, str]:
    """Number + store + PDF. Returns (invoice, the _save message). `src`: its words came from outside content."""
    from .create import _save

    before = B.snapshot()
    inv = B.new_invoice(client, items, vat_rate, due_days, currency, notes, lang or ("bg" if _bg(ctx) else "en"))
    try:
        holder = {}

        def write(p):
            B.invoice_pdf(inv, p)
            holder["path"] = str(p)

        msg = _save(ctx, f"Invoice {inv['number']} {client.get('name', '')}", ".pdf", write)
    except Exception:
        B.restore_all(before)  # the bills go back; the invoice itself stays (a number is never taken back) - void it
        raise
    src = src or ("chat-outside" if _outside(ctx) else "")
    B.update_invoice(inv["id"], file=holder.get("path", ""), **({"src": src} if src else {}))
    inv["file"] = holder.get("path", "")
    _undo(f"invoice {inv['number']}", before)
    return inv, msg


@tool("invoice_create", "Issue an invoice to a client as a PDF (numbered automatically). Items: one per line, "
      "'description | quantity | unit price' (or 'Design 500', '3 x Consulting 150').",
      {"client": "client's name", "items": "the items", "?client_address": "client's address",
       "?client_company_id": "client's company number (ЕИК)", "?client_vat_id": "client's VAT number",
       "?vat_rate": "percent (default from business details)", "?due_days": "days to pay (default 14)",
       "?currency": "EUR (default), USD, GBP, CHF", "?notes": "a note printed on it", "?language": "bg or en"},
      risk=Risk.REVERSIBLE, group="money")
def invoice_create(ctx, client, items, client_address="", client_company_id="", client_vat_id="", vat_rate="",
                   due_days="14", currency="", notes="", language=""):
    parsed = B.parse_items(str(items))
    days = int(str(due_days).strip()) if str(due_days).strip().isdigit() else 14
    inv, msg = make_invoice(ctx, {"name": client, "address": client_address, "company_id": client_company_id,
                                  "vat_id": client_vat_id}, parsed, vat_rate or None, days, currency, notes,
                            "en" if str(language).lower().startswith("en") else "bg" if str(language).lower().startswith("bg") else "")
    net, vat, total = B.invoice_totals(inv)
    return (f"invoice no. {inv['number']} for {inv['client']['name']}: {B.money(total, inv['currency'])} "
            f"(net {B.money(net, inv['currency'])}, VAT {inv['vat_rate']} %), due {inv['due']}. {msg}")


@tool("invoices_list", "List the invoices the user issued: 'unpaid' (default - who owes money), 'paid', 'all'",
      {"?status": "unpaid / paid / all"}, group="money")
def invoices_list(ctx, status="unpaid"):
    from .. import company

    company.require("invoices.read")
    from .registry import marked_shown

    st = str(status or "unpaid").lower()
    marked_shown(ctx, B.load()["invoices"])
    if st.startswith("un") or st in ("", "open"):
        return B.owed_text(_bg(ctx))
    items = [i for i in B.load()["invoices"] if st == "all" or i["status"] == st]
    return "\n".join("• " + B.invoice_line(i, _bg(ctx)) for i in sorted(items, key=lambda i: i["number"], reverse=True)[:40]) or "no invoices"


@tool("invoice_paid", "Mark an issued invoice as paid by the client", {"invoice": "its number or id", "?date": "when (default today)"},
      risk=Risk.REVERSIBLE, group="money")
def invoice_paid(ctx, invoice, date=""):
    inv = B.find_invoice(str(invoice))
    if not inv or inv["status"] == "void":
        return "ERROR: no such invoice (see invoices_list)"
    before = B.snapshot()
    paid = _date(date, "date", past=True) or _dtm.date.today()
    inv = B.update_invoice(inv["id"], status="paid", paid_on=paid.isoformat())
    _undo(f"invoice {inv['number']} paid", before)
    return f"marked paid: {B.invoice_line(inv, _bg(ctx), ids=False)}{B.on_day(paid, _bg(ctx))}"


@tool("invoice_void", "Void (cancel) an issued invoice. It is not deleted: the number stays used and a VOID copy is made.",
      {"invoice": "its number or id"}, risk=Risk.REVERSIBLE, group="money",
      summary=lambda a: f"VOID invoice {a.get('invoice')}")
def invoice_void(ctx, invoice):
    from .create import _save

    inv = B.find_invoice(str(invoice))
    if not inv:
        return "ERROR: no such invoice"
    if inv["status"] == "void":
        return "it is already void"
    before = B.snapshot()
    inv = B.update_invoice(inv["id"], status="void")
    _undo(f"void invoice {inv['number']}", before)
    msg = _save(ctx, f"Invoice {inv['number']} VOID", ".pdf", lambda p: B.invoice_pdf(inv, p))
    return f"invoice no. {inv['number']} is void. {msg}"


# ---------------------------------------------------------------- the budget (vaelon/budget.py)
from .. import budget as _bu


def _undo_budget(label: str, before: dict) -> None:
    from ..security import undo

    undo.push(label, lambda: _bu.restore_all(before), _bu.snapshot)


@tool("expense_add", "Record money the user spent (groceries, fuel, a coffee ...) in the budget. A bill marked paid is "
      "counted already - do not add it twice.",
      {"amount": "e.g. '30 EUR', '12.50 EUR'", "?category": "groceries, eating out, transport, car, shopping, health, "
       "entertainment, education, gifts, travel, home, kids, pets, personal care or a bill category (guessed if empty)",
       "?note": "what it was", "?date": "when (default today)"}, risk=Risk.REVERSIBLE, group="money")
def expense_add(ctx, amount, category="", note="", date=""):
    c, cur = _amount(amount)
    before = _bu.snapshot()
    e = _bu.add("expense", c, cur, str(category), str(note), _date(date, "date", past=True))
    _undo_budget("add expense", before)
    return f"recorded [id {e['id']}]: {_bu.entry_line(e, _bg(ctx))}.{_bu.warning(e['category'], _bg(ctx), on=e.get('date'))}"


@tool("income_add", "Record money the user received (salary, a payment, a refund) in the budget",
      {"amount": "e.g. '2000 EUR'", "?note": "what it was", "?date": "when (default today)"}, risk=Risk.REVERSIBLE, group="money")
def income_add(ctx, amount, note="", date=""):
    c, cur = _amount(amount)
    before = _bu.snapshot()
    e = _bu.add("income", c, cur, "", str(note), _date(date, "date", past=True))
    _undo_budget("add income", before)
    return f"recorded [id {e['id']}]: {_bu.entry_line(e, _bg(ctx))}"


@tool("budget_set", "Set a monthly limit for a spending category ('total' = all spending). amount 'none' removes it.",
      {"category": "e.g. groceries, eating out, total", "amount": "e.g. '400 EUR' or 'none'"}, risk=Risk.REVERSIBLE, group="money")
def budget_set(ctx, category, amount):
    before = _bu.snapshot()
    if str(amount).strip().lower() in ("none", "no", "remove", "off", "без", "махни"):
        r = _bu.set_limit(str(category), None)
        _undo_budget("remove limit", before)
        return f"removed the limit for {r['category']}"
    c, cur = _amount(amount)
    v = _bu.convert(c, cur, _bu.load()["currency"])
    if v is None:
        return f"ERROR: the budget is kept in {_bu.load()['currency']}; give the limit in that currency"
    r = _bu.set_limit(str(category), v)
    _undo_budget("set limit", before)
    return f"monthly limit for {r['category']}: {B.money(v, _bu.load()['currency'])}"


@tool("budget_report", "The budget for a month: income, spending by category against the limits, what is left. "
      "With a category: only that one.", {"?month": "'this month' (default), 'last month', 'October', '2026-10'",
                                          "?category": "one category"}, group="money")
def budget_report(ctx, month="", category=""):
    from .. import company

    company.require("budget.read")
    cat = _bu.category_of(str(category)) if str(category).strip() else ""
    return _bu.report(_bu.month_of(str(month)), _bg(ctx), "" if cat == "other" else cat)


@tool("cashflow_forecast", "Cash flow: money in and out over the next days, week by week (unpaid invoices and bills, "
      "repeating bills, usual income and spending), the balance and a warning when money may run short. With an "
      "amount: can the user afford it", {"?days": "30, 60 or 90 (default 90; 30 when checking an amount)",
                                          "?afford": "an amount to check, e.g. '2000 EUR'"},
      group="money")
def cashflow_forecast(ctx, days=None, afford=""):
    from .. import cashflow

    try:
        n = int(days) if str(days or "").strip() else None
    except (TypeError, ValueError):
        n = None
    if str(afford).strip():
        import re

        cur_rx = r"(?i)(?<![\w])(" + B._CUR_ALT + r")(?![\w])|[\u20ac$\u00a3]"  # every currency word Vaelon knows
        word = re.search(cur_rx, str(afford))
        num = re.sub(cur_rx, "", str(afford)).strip()
        hit = B.find_amount(str(afford), _bu.load()["currency"])  # also converts leva to euro
        if hit and re.search(r"(?<!\d)[.,]\d", hit[2]):  # "\u20ac2" read out of "a TV for \u20ac2,000": not the amount
            hit = None
        if hit is None:  # "2,000 EUR", "\u20ac2,000", "EUR 1 200,50": the first number, thousands kept
            chunk = re.search(r"\d[\d\s.,]*\d|\d", num)
            try:
                hit = (*B.euro_first(B.cents(chunk.group(0).strip()), B.currency_of(word.group(0)) if word
                                     else _bu.load()["currency"]), "") if chunk else None
            except ValueError:
                hit = None
        if not hit:
            raise ValueError("say the amount, e.g. '2000 EUR'")
        v = _bu.convert(hit[0], hit[1], _bu.load()["currency"])
        if v is None:
            return (f"I can only check amounts in {_bu.load()['currency']} (the budget's currency): there is no exact "
                    f"rate for {hit[1]}.")
        a = cashflow.afford(v, n or 30)
        f = a["forecast"]
        if not a["known"]:
            return ("I need the current balance first (\"my balance is 2000 EUR\") to tell whether that is affordable.\n"
                    + cashflow.text(f))
        verdict = ("Yes" if a["ok"] else "Not safely") + f": after spending it, the lowest balance in the next " \
                  f"{f['days']} days would be {B.money(a['lowest_after'], f['currency'], False)}."
        return verdict + "\n" + cashflow.text(f)
    return cashflow.text(cashflow.forecast(n or 90))


@tool("cashflow_balance", "Set the money the user has on hand now (for the cash-flow forecast)",
      {"amount": "e.g. 2000 or -150 (overdrawn)"}, risk=Risk.REVERSIBLE, group="money")
def cashflow_balance(ctx, amount):
    from .. import cashflow

    before = _bu.snapshot()
    bal = _bu.set_balance(cashflow.signed_cents(str(amount)))
    _undo_budget("set balance", before)
    return f"Balance set: {B.money(bal['cents'], _bu.load()['currency'], False)} (as of {bal['on']})."


@tool("budget_entries", "List the expenses and income recorded for a month (with ids)", {"?month": "which month"}, group="money")
def budget_entries(ctx, month=""):
    from .. import company

    company.require("budget.read")
    m = _bu.month(_bu.month_of(str(month)))
    from .registry import outside_shown

    outside_shown(ctx, m["entries"][:60])
    return "\n".join(f"{_bu.entry_line(e, _bg(ctx))}  [id {e['id']}]" for e in m["entries"][:60]) or "nothing recorded"


@tool("budget_entry_delete", "Remove an expense or income entry recorded by mistake", {"id": "entry id"},
      risk=Risk.REVERSIBLE, group="money", summary=lambda a: f"DELETE budget entry {a.get('id')}")
def budget_entry_delete(ctx, id):
    before = _bu.snapshot()
    gone = _bu.remove(str(id).strip())
    if not gone:
        return "ERROR: no entry with that id"
    _undo_budget("delete entry", before)
    return f"removed: {_bu.entry_line(gone, _bg(ctx))}"


# ---------------------------------------------------------------- deals (vaelon/deals.py)
from .. import deals as _dl


def _deal(key: str) -> dict:
    d = _dl.get(str(key).strip()) or next(iter(_dl.match(str(key))), None)
    if not d:
        raise ValueError("no deal matches that (see deals_list)")
    return d


def _undo_deals(label: str, before: list) -> None:
    from ..security import undo

    undo.push(label, lambda: _dl.restore_all(before), _dl.snapshot)


@tool("deal_add", "Record a sales deal / opportunity: who the client is, what it is about, its value and stage "
      "(lead, contacted, proposal, negotiation, won, lost).",
      {"client": "the client (company or person)", "?title": "what is sold, e.g. 'website'", "?value": "e.g. '5000 EUR'",
       "?stage": "lead (default), contacted, proposal, negotiation, won, lost", "?close": "expected close date",
       "?next_step": "what to do next", "?next_date": "when (Vaelon reminds you that day)", "?contact": "contact person",
       "?note": "a note"}, risk=Risk.REVERSIBLE, group="money")
def deal_add(ctx, client, title="", value="", stage="", close="", next_step="", next_date="", contact="", note=""):
    c, cur = _amount(value) if str(value).strip() else (0, "EUR")
    st = _dl.stage_of(str(stage)) or "lead"
    before = _dl.snapshot()
    d = _dl.add(str(client), str(title), c, cur, st, _date(close, "close date"), str(next_step), _date(next_date, "date"),
                str(contact), str(note))
    if _outside(ctx):
        d = _dl.update(d["id"], src="chat-outside") or d
    _undo_deals(f"add deal {d['client']}", before)
    _marked(ctx, d)
    return f"added [id {d['id']}]: {_dl.deal_line(d, _bg(ctx), ids=False)}"


@tool("deals_list", "The sales pipeline: open deals by stage with values and next steps, late follow-ups, "
      "won / lost this year", {}, group="money")
def deals_list(ctx):
    from .. import company

    from .registry import marked_shown

    company.require("deals.read")
    marked_shown(ctx, _dl.load())
    return _dl.pipeline_text(_bg(ctx))


@tool("deal_update", "Change a deal: stage, value, title, expected close, next step and its date, contact, or add a note. "
      "`deal`: its id or the client's name.",
      {"deal": "id or client name", "?stage": "lead / contacted / proposal / negotiation / won / lost", "?value": "new value",
       "?title": "what it is about", "?close": "expected close date", "?next_step": "next step", "?next_date": "its date",
       "?contact": "contact person", "?note": "a note to add to its log"}, risk=Risk.REVERSIBLE, group="money")
def deal_update(ctx, deal, stage="", value="", title="", close="", next_step="", next_date="", contact="", note=""):
    d = _deal(deal)
    ch: dict = {}
    if str(stage).strip():
        st = _dl.stage_of(str(stage))
        if not st:
            return "ERROR: stage must be lead, contacted, proposal, negotiation, won or lost"
        ch["stage"] = st
    if str(value).strip():
        ch["value"], ch["currency"] = _amount(value)
    for k, v in (("title", title), ("next_step", next_step), ("contact", contact), ("note", note)):
        if str(v).strip():
            ch[k] = str(v).strip()
    if _outside(ctx):
        ch["src"] = "chat-outside"
    if str(close).strip():
        ch["close"] = _date(close, "close date").isoformat()
    if str(next_date).strip():
        ch["next_date"] = _date(next_date, "date").isoformat()
    if not ch:
        return "nothing to change"
    before = _dl.snapshot()
    d = _dl.update(d["id"], **ch)
    _undo_deals(f"change deal {d['client']}", before)
    _marked(ctx, d)
    return f"changed: {_dl.deal_line(d, _bg(ctx), ids=False)}"


@tool("deal_won", "Mark a deal as WON. With invoice='yes' also issue its invoice (the deal's title and value as one line).",
      {"deal": "id or client name", "?invoice": "yes to make the invoice now"}, risk=Risk.REVERSIBLE, group="money")
def deal_won(ctx, deal, invoice=""):
    d = _deal(deal)
    before = _dl.snapshot()
    d = _dl.update(d["id"], stage="won")
    _undo_deals(f"won {d['client']}", before)
    _marked(ctx, d)
    out = f"won: {_dl.deal_line(d, _bg(ctx), ids=False)}"
    if str(invoice).strip().lower() in ("yes", "y", "true", "да", "1"):
        out += ". " + deal_invoice(ctx, d["id"])
    return out


@tool("deal_lost", "Mark a deal as LOST, with the reason if known", {"deal": "id or client name", "?reason": "why"},
      risk=Risk.REVERSIBLE, group="money")
def deal_lost(ctx, deal, reason=""):
    d = _deal(deal)
    before = _dl.snapshot()
    d = _dl.update(d["id"], stage="lost", lost_reason=str(reason).strip()[:200])
    _undo_deals(f"lost {d['client']}", before)
    _marked(ctx, d)
    return f"lost: {_dl.deal_line(d, _bg(ctx), ids=False)}"


import threading as _threading  # noqa: E402

_invoice_lock = _threading.RLock()  # invoices made from deals and quotes: one at a time (RLock: safe if one ever calls the other)


@tool("deal_invoice", "Issue the invoice for a won deal (needs the business details and the deal's value)",
      {"deal": "id or client name"}, risk=Risk.REVERSIBLE, group="money")
def deal_invoice(ctx, deal):
    from .. import company

    company.require("invoices.write")
    company.require("deals.write")  # the invoice number is written on the deal: both rights, checked first
    with _invoice_lock:  # check + issue + link as ONE step: a double click must never issue two invoices
        d = _deal(deal)  # read again under the lock - another request may have invoiced it a moment ago
        if d["stage"] != "won":
            return "ERROR: only a won deal is invoiced - mark it won first"
        if d.get("invoice"):
            return f"ERROR: it already has invoice no. {d['invoice']}"
        inv, msg = make_invoice(ctx, {"name": d["client"]}, _dl.invoice_items(d), None, 14, d["currency"],
                                src=d.get("src", ""))
        _dl.update(d["id"], invoice=inv["number"], note=f"invoice {inv['number']}")
    return f"invoice no. {inv['number']} for {d['client']}: {B.money(B.invoice_totals(inv)[2], inv['currency'])}. {msg}"


# ---------------------------------------------------------------- quotes (issue #43)
from .. import quotes as _q  # noqa: E402


_accept_lock = _invoice_lock  # one accept at a time: a double click or two tasks never make two invoices


def _quote(key: str) -> dict:
    return _q.find(str(key).strip())


def _accept_card(a: dict) -> str:
    """The approval card names the quote, its client, total and lines - not only the words the model used."""
    try:
        q = _quote(a.get("quote", ""))
        made = _q.invoice_of(q)
        then = (f"links invoice no. {made['number']}, made by an earlier try" if made
                else f"this issues INVOICE no. {int(B.load().get('next') or 1):010d}")
        note = f"\n  note printed on the invoice: {_flat(q['notes'], 500)}" if q.get("notes") else ""
        return (f"ACCEPT {q['number']} {_flat(q['client']['name'], 120)} - {B.money(_q.totals(q)[2], q['currency'])}, "
                f"{len(q['items'])} line(s): {then}{note}")
    except Exception as e:
        return f"ACCEPT quote {a.get('quote')} ({e})"


def _undo_quotes(label: str, before: dict) -> None:
    from ..security import undo

    undo.push(label, lambda: _q.restore_all(before), _q.snapshot)


def make_quote(ctx, client: dict, items: list[dict], vat_rate=None, valid_days=30, currency="", notes="", lang="",
               deal: str = "") -> tuple[dict, str]:
    """Number + store + PDF (+ link the deal). Returns (quote, the _save message)."""
    from .. import company
    from .create import _save

    d = None
    if str(deal or "").strip():
        d = _deal(deal)
        if not client.get("name"):
            client = {**client, "name": d["client"]}
    before = _q.snapshot()
    q = _q.new_quote(client, items, vat_rate, valid_days, currency or (d["currency"] if d else ""), notes,
                     lang or ("bg" if _bg(ctx) else "en"), d["id"] if d else "")
    try:
        holder = {}

        def write(path):
            _q.quote_pdf(q, path)
            holder["path"] = str(path)

        msg = _save(ctx, f"Quote {q['number']} {q['client']['name']}", ".pdf", write)
        if _outside(ctx):
            _q._change(lambda data: [x.update(src="chat-outside") for x in data["quotes"] if x["id"] == q["id"]])
    except Exception:
        _q.restore_all(before)
        raise
    _q.set_file(q["id"], holder.get("path", ""))
    q["file"] = holder.get("path", "")
    _undo_quotes(f"quote {q['number']}", before)
    if d and company.can("deals.write"):  # the deal shows the quote; a deal still early moves to "proposal"
        try:
            dbefore = _dl.snapshot()
            ch = {"quote": q["number"], "note": f"quote {q['number']}"}
            if d["stage"] in ("lead", "contacted"):
                ch["stage"] = "proposal"
            _dl.update(d["id"], **ch)
            _undo_deals(f"deal {d['client']}: quote", dbefore)
        except Exception as e:  # the quote exists: say so instead of an error that invites making it again
            msg += f" (The quote is made, but the deal could not be updated: {e}.)"
    return q, msg


def accept_quote(ctx, key: str) -> tuple[dict, dict, str]:
    """Accepted: an invoice with the same lines (the next number of the unbroken series), the quote points to it, and
    a linked deal moves to won with both numbers. Every check runs BEFORE the invoice number is used."""
    with _accept_lock:
        q = _quote(key)  # read again under the lock
        made = _q.invoice_of(q)  # an earlier accept that stopped half way: finish it, never a second invoice
        _q.check_accept(q, made)
        if made:
            inv, msg = made, f"invoice no. {made['number']} was already made from this quote - now linked."
            if not made.get("file"):  # its PDF failed then: make it now
                from .create import _save

                holder = {}

                def write(p):
                    B.invoice_pdf(made, p)
                    holder["path"] = str(p)

                msg = _save(ctx, f"Invoice {made['number']} {made['client'].get('name', '')}", ".pdf", write)
                B.update_invoice(made["id"], file=holder.get("path", ""))
                inv = {**made, "file": holder.get("path", "")}
        else:
            inv, msg = make_invoice(ctx, q["client"], q["items"], q["vat_rate"], 14, q["currency"],
                                    (f"Quote {q['number']}. " + q.get("notes", "")).strip(), q["lang"],
                                    src=q.get("src", ""))
        try:
            B.update_invoice(inv["id"], quote=q["id"])
            _q.mark_accepted(q["id"], inv["number"])
            if q.get("deal") and _dl.get(q["deal"]):
                d = _dl.get(q["deal"])
                _dl.update(d["id"], stage="won", invoice=inv["number"], quote=q["number"],
                           note=f"quote {q['number']} accepted - invoice {inv['number']}")
        except Exception as e:
            raise RuntimeError(f"invoice no. {inv['number']} was made, but linking it to quote {q['number']} failed ({e}). "
                               "Accept the quote again to finish - no second invoice is made.")
    return _q.get(q["id"]), inv, msg


@tool("quote_create", "Make a quote (offer) for a client as a PDF, numbered Q-000001... (never touches the invoice "
      "numbers). Items: one per line or separated by ';', e.g. '10 hours of design at 60', 'Design | 10 | 60', "
      "'Hosting 120'. It can be linked to a deal.",
      {"client": "client's name (empty = the deal's client)", "items": "the lines", "?client_address": "address",
       "?client_company_id": "company number", "?client_vat_id": "VAT number", "?vat_rate": "percent",
       "?valid_days": "how long it is valid (default 30)", "?currency": "EUR (default), USD, GBP, CHF",
       "?notes": "a note printed on it", "?language": "en or bg", "?deal": "a deal's id or client"},
      risk=Risk.REVERSIBLE, group="money")
def quote_create(ctx, client="", items="", client_address="", client_company_id="", client_vat_id="", vat_rate="",
                 valid_days="30", currency="", notes="", language="", deal=""):
    rows, cur = _q.items_from(str(items))
    if currency and cur and str(currency).upper().strip() != cur:  # "100 лв" became euro; "1,200 USD" is dollars
        raise ValueError(f"the lines are in {cur}, not {str(currency).upper()} - say one currency")
    days = int(str(valid_days).strip()) if str(valid_days).strip().isdigit() else 30
    q, msg = make_quote(ctx, {"name": client, "address": client_address, "company_id": client_company_id,
                              "vat_id": client_vat_id}, rows, vat_rate or None, days, currency or cur, notes,
                        "en" if str(language).lower().startswith("en") else "bg" if str(language).lower().startswith("bg") else "",
                        deal)
    net, vat, total = _q.totals(q)
    return (f"quote {q['number']} for {q['client']['name']}: {B.money(total, q['currency'])} (net "
            f"{B.money(net, q['currency'])}, VAT {q['vat_rate']} %), valid until {q['valid_until']}. It is a draft: "
            f"mark it sent when it goes to the client. {msg}")


@tool("quotes_list", "List the quotes: open ones (draft / sent) first, with their state and validity",
      {"?status": "draft / sent / accepted / declined / expired (empty = all)"}, group="money")
def quotes_list(ctx, status=""):
    from .. import company

    from .registry import marked_shown

    company.require("quotes.read")
    marked_shown(ctx, _q.load()["quotes"])
    st = str(status or "").lower().strip()
    return _q.list_text(status=st if st in _q.STATES else "")


@tool("quote_status", "Mark a quote sent, declined or back to draft (accepting it is quote_accept)",
      {"quote": "the quote's number, id or client", "status": "sent / declined / draft"}, risk=Risk.REVERSIBLE,
      group="money")
def quote_status(ctx, quote, status):
    q = _quote(quote)
    before = _q.snapshot()
    out = _q.set_status(q["id"], str(status).lower().strip())
    _undo_quotes(f"quote {q['number']} {out['status']}", before)
    return f"quote {out['number']} is now {out['status']}"


@tool("quote_accept", "The client accepted a quote: make the invoice with the same lines (numbered in the invoice "
      "series) and move a linked deal to won", {"quote": "the quote's number, id or client"}, risk=Risk.DANGEROUS,
      group="money", summary=_accept_card)
def quote_accept(ctx, quote):
    q, inv, msg = accept_quote(ctx, quote)
    return (f"quote {q['number']} accepted: invoice no. {inv['number']} for {inv['client']['name']}, "
            f"{B.money(B.invoice_totals(inv)[2], inv['currency'])}, due {inv['due']}. {msg}")


@tool("quote_delete", "Delete a quote made by mistake (an accepted one stays)", {"quote": "the quote's number or id"},
      risk=Risk.REVERSIBLE, group="money", summary=lambda a: f"DELETE quote {a.get('quote')}")
def quote_delete(ctx, quote):
    q = _quote(quote)
    before = _q.snapshot()
    _q.remove(q["id"])
    _undo_quotes(f"delete quote {q['number']}", before)
    return f"deleted quote {q['number']}"


@tool("deal_delete", "Remove a deal entered by mistake (a lost deal should be marked lost instead)", {"deal": "id"},
      risk=Risk.REVERSIBLE, group="money", summary=lambda a: f"DELETE deal {a.get('deal')}")
def deal_delete(ctx, deal):
    before = _dl.snapshot()
    gone = _dl.remove(str(deal).strip())
    if not gone:
        return "ERROR: no deal with that id"
    _undo_deals(f"delete deal {gone['client']}", before)
    return f"removed: {gone['client']}"


@tool("bank_import", "Import a bank statement CSV (from online banking, Revolut, Wise) into the budget: payments that "
      "match an unpaid bill mark it paid, incoming payments that match an invoice mark it paid, the rest become "
      "expenses / income. Already imported lines are skipped. preview='yes' only shows what it would do.",
      {"path": "the .csv file", "?preview": "yes = only show"}, risk=Risk.REVERSIBLE, untrusted=True, group="money")
def bank_import(ctx, path, preview=""):
    from .. import bankcsv
    from ..security.injection import fence
    from ..security.policy import resolve_path

    p = resolve_path(str(path), ctx.cfg.allowed_roots)
    if not _rx.may_read(ctx.cfg, p):  # company mode: never another person's upload or a file the role may not see
        return "ERROR: your role may not read that file"
    if p.suffix.lower() not in (".csv", ".txt") or not p.is_file():
        return "ERROR: give the statement as a .csv file"
    _s, text = bankcsv.import_file(p, apply=str(preview).strip().lower() not in ("yes", "y", "true", "да", "1"), bg=_bg(ctx))
    return fence(text, f"statement:{p.name}")[0]


# ---------------------------------------------------------------- recurring invoices + payment reminders (issue #44)
from .. import payreminders as _pr  # noqa: E402
from .. import recurring as _rc  # noqa: E402


_PLAN_LINES = 10


def _recurring_card(a: dict) -> str:
    """The card for a plan: Vaelon will ISSUE these invoices by itself, in the real numbering - so say exactly what."""
    try:
        rows, cur = _q.items_from(str(a.get("items", "")))
        me = B.profile()
        rate = str(a.get("vat_rate") or me.get("vat_rate") or ("20" if me.get("vat_id") else "0"))
        total = B.money(B.invoice_totals({"items": rows, "vat_rate": rate.strip(" %").replace(",", ".")})[2],
                        cur or str(a.get("currency") or me.get("currency") or "EUR").upper())
        cur_ = cur or str(a.get("currency") or me.get("currency") or "EUR").upper()
        what = f"{total} ({len(rows)} line(s), VAT {rate} %)" + "".join(
            f"\n  - {_flat(r['desc'], 200)} x {r['qty']} @ {B.money(r['price'], cur_)}" for r in rows[:_PLAN_LINES])
    except Exception as e:
        what = f"lines that cannot be read ({e})"
    day = _flat(a.get("day") or "today's day", 12)
    shown = dict(a)
    if str(a.get("due_days", "")).strip():  # as it will be stored
        dd = str(a["due_days"]).strip()
        shown["due_days"] = str(max(0, min(365, int(dd)))) if dd.isdigit() else "14"
    extra = "".join(f"\n  {label}: {_flat(shown[k], 400 if k == 'notes' else 200)}"
                    for k, label in (("notes", "note printed on every invoice"), ("client_address", "client address"),
                                     ("client_company_id", "client company no."), ("client_vat_id", "client VAT no."),
                                     ("client_email", "client email (reminders go there)"), ("first", "first invoice"),
                                     ("due_days", "days to pay"), ("language", "language"))
                    if str(shown.get(k, "")).strip())
    return (f"SET UP a recurring invoice: {what}, {_flat(a.get('every') or 'monthly', 12)} on day {day}\n"
            f"  client: {_flat(a.get('client'), 120)}{extra}\n"
            "Vaelon will ISSUE these invoices by itself in your numbering (it never sends them).")


def _undo_recurring(label: str, before: dict) -> None:
    from ..security import undo

    undo.push(label, lambda: _rc.restore_all(before), _rc.snapshot)


def _undo_reminders(label: str, before: dict) -> None:
    from ..security import undo

    undo.push(label, lambda: _pr.restore_all(before), _pr.snapshot)


@tool("recurring_add", "Set up a recurring invoice (a retainer, rent): on its day every month / quarter / year Vaelon "
      "issues the invoice in the normal numbering and makes its PDF - it NEVER sends it. Lines like "
      "'10 hours of support at 60 EUR, hosting 20 EUR'.",
      {"client": "client's name", "items": "the lines", "?every": "monthly (default), quarterly or yearly",
       "?day": "day of the month 1-31 (default today's)", "?client_email": "client's email (for payment reminders)",
       "?client_address": "client's address", "?client_company_id": "client's company number",
       "?client_vat_id": "client's VAT number", "?first": "date of the first invoice (default: the next such day)",
       "?vat_rate": "percent (default from business details)", "?due_days": "days to pay (default 14)",
       "?currency": "EUR (default), USD, GBP, CHF", "?notes": "a note printed on every invoice", "?language": "en or bg"},
      risk=Risk.DANGEROUS, group="money", summary=lambda a: _recurring_card(a))
def recurring_add(ctx, client, items, every="monthly", day="", client_email="", client_address="", client_company_id="",
                  client_vat_id="", first="", vat_rate="", due_days="14", currency="", notes="", language=""):
    rows, cur = _q.items_from(str(items))
    if len(rows) > _PLAN_LINES:  # the card shows every line: more than it can show are set up in the app
        return f"ERROR: a plan made in the chat has at most {_PLAN_LINES} lines - use Getting paid > Recurring for more"
    from ..security.confirm import CAP

    card = ctx.extra.pop("card", None)  # THIS call's approval card: it must have been shown whole
    if card is not None and len(card) > CAP:
        return "ERROR: this plan is too long to show in full on the card - set it up in Getting paid > Recurring"
    if cur and currency and cur != str(currency).upper():
        return f"ERROR: the lines are in {cur} but the currency given is {str(currency).upper()} - say one currency"
    d = str(day).strip()
    if d and not d.isdigit():
        return "ERROR: the day must be a number 1-31"
    start = _date(first, "first") if str(first or "").strip() else None
    before = _rc.snapshot()
    p = _rc.new_plan({"name": client, "email": client_email, "address": client_address, "company_id": client_company_id,
                      "vat_id": client_vat_id}, rows, str(every or "monthly").lower(), int(d) if d else None,
                     vat_rate or None, due_days, cur or currency,
                     notes, "bg" if str(language).lower().startswith("bg") else "en", start)
    if _outside(ctx):
        _rc.mark_outside(p["id"])
    _undo_recurring(f"recurring invoice {p['client']['name']}", before)
    return f"set up: {_rc.plan_line(p, ids=False)}. The invoice is made on that day and NOT sent; Vaelon tells you."


@tool("recurring_list", "List the recurring invoices: client, amount, how often, the next date", {}, group="money")
def recurring_list(ctx):
    from .. import company

    from .registry import marked_shown

    company.require("invoices.read")
    marked_shown(ctx, _rc.load()["plans"])
    return _rc.list_text()


@tool("recurring_change", "Pause, resume or delete a recurring invoice (invoices it already made stay)",
      {"plan": "its id or the client's name", "action": "pause / resume / delete"}, risk=Risk.REVERSIBLE, group="money",
      summary=lambda a: f"{str(a.get('action', '')).upper()} recurring invoice {a.get('plan')}")
def recurring_change(ctx, plan, action):
    p = _rc.find(str(plan))
    act = str(action).lower().strip()
    before = _rc.snapshot()
    if act in ("pause", "stop", "off"):
        out = _rc.set_active(p["id"], False)
    elif act in ("resume", "start", "on"):
        out = _rc.set_active(p["id"], True)
    elif act in ("delete", "remove"):
        out = _rc.remove(p["id"])
        _undo_recurring(f"delete recurring invoice {p['client']['name']}", before)
        return f"deleted the recurring invoice for {out['client']['name']} (the invoices it made stay)"
    else:
        return "ERROR: action must be pause, resume or delete"
    _undo_recurring(f"recurring invoice {p['client']['name']} {act}", before)
    _marked(ctx, out)
    return _rc.plan_line(out, ids=False)


@tool("payment_reminders", "Show the payment reminder DRAFTS for clients with overdue invoices (Vaelon writes them; the "
      "user checks and sends them)", {}, group="money")
def payment_reminders(ctx):
    from .. import company

    from .registry import marked_shown

    company.require("invoices.read")
    drafts = _pr.open_drafts()
    invoices = {i["id"]: i for i in B.load()["invoices"]}
    marked_shown(ctx, [invoices.get(d["invoice"]) for d in drafts] + drafts)
    if not drafts:
        return "no payment reminders are waiting"
    return "\n\n".join(f"{_pr.draft_line(d)}\nSubject: {d['subject']}\n{d['body']}" for d in drafts[:10])


@tool("payment_reminder_draft", "Write a payment reminder draft now for one overdue invoice (it is NOT sent)",
      {"invoice": "the invoice's number or id"}, risk=Risk.REVERSIBLE, group="money")
def payment_reminder_draft(ctx, invoice):
    before = _pr.snapshot()
    d = _pr.draft_now(str(invoice))
    _undo_reminders(f"payment reminder for invoice {d['number']}", before)
    return f"drafted: {_pr.draft_line(d)}\nSubject: {d['subject']}\n{d['body']}\nIt was NOT sent."


def _send_card(a: dict) -> str:
    d = _pr.get(a.get("reminder", ""))
    if not d:
        return f"EMAIL payment reminder {a.get('reminder')} (no such draft)"
    return _pr.card(d)


@tool("payment_reminder_send", "Send one payment reminder draft to the client by email (always asks first)",
      {"reminder": "the draft's id (or the invoice number)"}, risk=Risk.DANGEROUS, group="money", summary=_send_card)
def payment_reminder_send(ctx, reminder):
    d = _pr.get(str(reminder))
    if not d:
        return "ERROR: no such draft (see payment_reminders)"
    from ..security.confirm import CAP

    shown = ctx.extra.pop("card", None)  # the text of THIS call's approval card (registry.execute puts it there)
    # what goes out must be exactly what the card showed: a draft changed while the card was open is never sent unseen,
    # and one too long to show whole on a card is sent from Getting paid > Reminders, where the whole text is on screen
    if shown is not None and len(shown) > CAP:
        return "ERROR: this reminder is too long to show in full on the card - send it from Getting paid > Reminders"
    out = _pr.send(ctx.cfg, d["id"], expect=shown)
    return f"payment reminder for invoice no. {out['number']} sent to {out['to']}"


@tool("payment_reminder_dismiss", "Throw away a payment reminder draft (nothing is sent)",
      {"reminder": "the draft's id (or the invoice number)"}, risk=Risk.REVERSIBLE, group="money")
def payment_reminder_dismiss(ctx, reminder):
    d = _pr.get(str(reminder))
    if not d:
        return "ERROR: no such draft"
    before = _pr.snapshot()
    _pr.dismiss(d["id"])
    _undo_reminders(f"dismiss payment reminder {d['number']}", before)
    return f"dismissed the reminder for invoice no. {d['number']}"


# ---------------------------------------------------------------- receipts + the accountant pack (issue #45)
from .. import receipts as _rx  # noqa: E402


def _receipt_text(r: dict) -> str:
    f = r["fields"]
    amount = B.money(f["amount"], f["currency"]) if f.get("amount") is not None else "NOT FOUND"
    vat = B.money(f["vat"], f["currency"] or "EUR") if f.get("vat") is not None else "not shown"
    dup = {"same_file": "this very file is already saved", "same_receipt": "the same receipt is already saved",
           "bank": "a bank statement already brought this payment in - keep the receipt with it (link=its id)",
           "paid_bill": "a bill marked paid has this amount"}
    lines = [f"{r['name']}: shop {f.get('shop') or 'NOT FOUND'}, amount {amount}, date {f.get('date') or 'NOT FOUND'}, "
             f"VAT {vat}, category {f.get('category')}" + (f", receipt no. {f['number']}" if f.get("number") else "")]
    if f.get("refund"):
        lines.append("  it looks like a REFUND (money back), not a purchase - ask the user before saving it as an expense")
    lines += [f"  maybe a duplicate: {dup[d['why']]} - {d['date']} {B.money(d['amount'], d['currency'])} {d['note']} "
              f"[id {d['id']}]" for d in r["duplicates"]]
    if r["partial"]:
        lines.append(f"  part of the file was NOT read ({'; '.join(r['partial'])}): the amount may be wrong - tell the user "
                     "to compare it with the receipt")
    return "\n".join(lines)


@tool("receipt_read", "Read a receipt (photo, PDF, Word or text file): shop, amount, date, VAT and category, and whether "
      "it may be a duplicate. Saves NOTHING - show the user what was read, then receipt_add with what they confirm. "
      "Untrusted content.", {"path": "the receipt file"}, untrusted=True, group="money")
def receipt_read(ctx, path):
    from .. import company
    from ..security.injection import fence
    from ..security.policy import resolve_path

    company.require("budget.read")
    r = _rx.preview(ctx, resolve_path(str(path), ctx.cfg.allowed_roots))  # preview refuses another person's upload
    ctx.extra.setdefault("receipts_read", set()).add(r["path"])
    return fence(_receipt_text(r) + "\nNothing was saved yet: ask the user to check it.", f"receipt:{r['name']}")[0]


@tool("receipts_from_folder", "Read every receipt in a folder (photos and PDFs, at most 20) and say what each one "
      "says and which may be duplicates. Saves NOTHING. Untrusted content.", {"folder": "the folder"},
      untrusted=True, group="money")
def receipts_from_folder(ctx, folder):
    from .. import company
    from ..security.injection import fence
    from ..security.policy import resolve_path

    company.require("budget.read")
    d = resolve_path(str(folder), ctx.cfg.allowed_roots)
    if not d.is_dir():
        return "ERROR: no such folder"
    if not _rx.may_touch(ctx.cfg, d / "x"):
        return "ERROR: that folder holds what someone else attached"
    found = sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() in _rx.KINDS)
    files = [p for p in found if _rx.may_read(ctx.cfg, p)][:20]  # a colleague: never an invoice PDF they may not see
    hidden = len(found) - len(files) if len(files) < 20 else 0
    if not files:
        return "no receipt files (photos, PDFs) in that folder" + (
            f" you may read ({hidden} other files are not for your role)" if hidden else "")
    out = []
    for p in files:
        try:
            r = _rx.preview(ctx, resolve_path(str(p), ctx.cfg.allowed_roots))
            ctx.extra.setdefault("receipts_read", set()).add(r["path"])
            out.append(_receipt_text(r))
        except Exception as e:
            out.append(f"{p.name}: could not be read ({e})")
    if hidden:
        out.append(f"({hidden} other files in that folder are not for your role - skipped)")
    return fence("\n".join(out) + "\nNothing was saved yet: ask the user which to save, with any corrections.",
                 f"receipts:{d.name}")[0]


def _short_path(p: str) -> str:
    """A path as the card shows it: where it REALLY is (".." resolved), the folder and the name apart, each with its
    start and end."""
    import os

    try:
        real = os.path.realpath(str(p))
    except (OSError, ValueError):
        real = str(p)
    folder, name = os.path.split(" ".join(real.split()))

    def cut(x: str, n: int) -> str:
        return x if len(x) <= n else x[:n // 3] + " … " + x[-(2 * n // 3):]

    return f"{cut(name, 90)}\n    in {cut(folder, 120)}"


def _receipt_args(a: dict) -> dict:
    """The fields of a receipt_add call, read ONE way for its card and for the save (a JSON number is text too)."""
    def text(k):
        v = a.get(k)
        return "" if v is None else str(v).strip()

    return {"amount": text("amount"), "currency": text("currency"), "date": text("date") or None, "shop": text("shop"),
            "vat": text("vat") or None, "category": text("category"), "number": text("number")}


def _receipt_card(a: dict) -> str:
    """The card names exactly what will be saved: the checked values (as stored), the resolved file, a link's
    payment and a "save anyway" - never the model's raw words."""
    try:
        from ..config import Config  # noqa: F401  (the card has no ctx: the file is resolved like the tool does)

        f = _rx.clean_fields(_receipt_args(a))
    except Exception as e:
        return f"SAVE receipt {_short_path(a.get('path', ''))} - it cannot be saved as given ({_flat(e, 160)})"
    head = "SAVE receipt"
    link = str(a.get("link", "")).strip()
    if link:
        e = next((x for x in _bu.load()["entries"] if x["id"] == link), None)
        head += (f" - KEEP IT WITH the expense of {e['date']} {B.money(e['amount'], e['currency'])} "
                 f"{_flat(e.get('note'), 60)}" if e else f" - keep it with expense [id {_flat(link, 12)}] (not found)")
    elif str(a.get("anyway", "")).strip().lower() in ("yes", "y", "true", "да", "1"):
        found = _rx.duplicates(f)
        head += " ANYWAY - " + ("it looks like: " + "; ".join(
            f"{x['why']} {x['date']} {B.money(x['amount'], x['currency'])} {_flat(x['note'], 40)}" for x in found[:3])
            if found else "no duplicate is known")
    else:
        head += " as a new expense"
    vat = B.money(f["vat"], f["currency"]) if f["vat"] is not None else "(none)"
    return (f"{head}\n  file: {_short_path(a.get('path', ''))}\n  shop: {f['shop'] or '(empty)'}\n"
            f"  amount: {B.money(f['amount'], f['currency'])}\n  date: {f['date'].isoformat()}\n  VAT: {vat}\n"
            f"  category: {f['category']}" + (f"\n  receipt no.: {f['number']}" if f["number"] else ""))


@tool("receipt_add", "Save a receipt the user checked as a budget expense (the file is kept with it). Use the values "
      "the user confirmed. link = the id of an expense a bank statement already brought in, to keep the receipt with "
      "it instead of a second expense.",
      {"path": "the receipt file", "amount": "the total, e.g. 12.50", "?currency": "EUR (default), USD, GBP, CHF",
       "?date": "YYYY-MM-DD (default today)", "?shop": "the shop", "?vat": "the VAT on it", "?category": "budget category",
       "?link": "id of an existing expense", "?number": "the receipt's number",
       "?anyway": "yes = save although it looks like a receipt already saved"},
      risk=Risk.REVERSIBLE, group="money", summary=_receipt_card)
def receipt_add(ctx, path, amount, currency="", date="", shop="", vat="", category="", link="", number="", anyway=""):
    from ..security import undo
    from ..security.policy import resolve_path

    p = resolve_path(str(path), ctx.cfg.allowed_roots)
    if not _rx.may_touch(ctx.cfg, p) or not (_rx._attachment(ctx.cfg, p) or str(p) in ctx.extra.get("receipts_read", set())):
        return ("ERROR: save only a receipt the user attached, or one read with receipt_read / receipts_from_folder "
                "in this conversation")
    before = _bu.snapshot()
    try:
        e = _rx.save(ctx.cfg, p, _receipt_args({"amount": amount, "currency": currency, "date": date, "shop": shop,
                                                "vat": vat, "category": category, "number": number}),
                     str(link or "").strip(), force=str(anyway).strip().lower() in ("yes", "y", "true", "да", "1"))
    except _rx.Duplicate as d:
        return "NOT SAVED: " + str(d) + "\n" + "\n".join(
            f"  {x['why']}: {x['date']} {B.money(x['amount'], x['currency'])} {x['note']} [id {x['id']}]" for x in d.found)
    undo.push(f"receipt {e.get('shop') or e['note']}", lambda: _rx.undo_save(ctx.cfg, before, e), _bu.snapshot)
    vat_txt = f", VAT {B.money(e['vat'], e['currency'])}" if e.get("vat") else ""
    return (f"saved: {e['date']} {e.get('shop') or e['note']} {B.money(e['amount'], e['currency'])}{vat_txt} "
            f"({e['category']}); the receipt is kept at {e['file']}")


@tool("accountant_pack", "Make the month's pack for the accountant: one Excel (income, expenses with VAT, invoices, "
      "bills paid) and every invoice PDF, receipt and bill file of that month in one folder (optionally a .zip). "
      "Nothing is sent.", {"?month": "e.g. 'last month' (default), 'November', '2026-11'", "?zip": "yes for a .zip too",
                           "?everything": "yes = every expense of the month (in the personal space only those with "
                                          "a receipt or a bill file go in by default)"},
      risk=Risk.REVERSIBLE, group="money")
def accountant_pack(ctx, month="", zip="", everything=""):
    from ..security import undo

    yes = ("yes", "y", "true", "да", "1")
    first = _bu.month_of(str(month) or "last month")
    out = _rx.pack(ctx.cfg, first, str(zip).strip().lower() in yes,
                   False if str(everything).strip().lower() in yes else None)
    undo.push(f"pack for {out['label']}", lambda: _rx.unpack(ctx.cfg, out))
    emit = ctx.extra.get("emit")
    if emit:
        emit("file", out["workbook"])  # the workbook opens in Excel; the folder and .zip are next to it
    return _rx.pack_text(out, "en")  # a tool answer: the model replies in the user's own language
