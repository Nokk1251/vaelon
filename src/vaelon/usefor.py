"""Personal or business: which parts of the money tools the app SHOWS (issue #134).

`use_for` is "personal" (the default) or "business". Only Settings > You turns it on. It shows and hides, nothing more:
no data is deleted, the chat keeps doing everything in both cases, and it is not a security control - approvals, company
roles and folders do not look at it.

- business: everything, as before the setting existed. Company mode is part of it, so while company mode is on the
  business part is always shown (colleagues would lose their screens otherwise).
- personal: no invoices, quotes, recurring invoices, payment reminders, cash flow, deals or company. Household money
  (bills, paid, receipts, budget) is shown when `home_money` is "on", or "auto" (the default) and there is such data.

The update rule: settings saved before `use_for` existed get "business" when the installation already has business data
(`start`), so nothing disappears from its screen. config.Config.load asks once and writes the answer down.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import config

USES = ("personal", "business")
HOME_MONEY = ("auto", "on", "off")
_ME = ("name", "address", "company_id", "vat_id", "bank")  # the business details printed on invoices


def _read(path: Path) -> dict | None:
    """What a money file holds: {} when it does not exist, None when it exists but cannot be read."""
    if not path.exists():
        return {}
    try:
        from .security import vault

        data = json.loads(vault.decrypt_text(path.read_text("utf-8").strip()))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _business_in(folder: Path) -> bool:
    """Business data in one workspace folder. A file that cannot be read counts: showing too much is harmless, a part
    of the screen that vanished is not."""
    bills = _read(folder / "bills.enc")
    if bills is None or bills.get("invoices"):
        return True
    me = bills.get("me")
    if isinstance(me, dict) and any(str(me.get(k) or "").strip() for k in _ME):
        return True
    for name, key in (("quotes.enc", "quotes"), ("recurring.enc", "plans"), ("deals.enc", "deals")):
        data = _read(folder / name)
        if data is None or data.get(key):
            return True
    return False


def start(home: Path | None = None) -> str:
    """What `use_for` starts with when it was never chosen: "business" for an installation that already uses it."""
    home = home or config.HOME
    company = _read(home / "company.enc")
    if company is None or company.get("enabled"):
        return "business"
    folders = [home]
    try:
        folders += [d for d in (home / "workspaces").iterdir() if d.is_dir()]
    except OSError:
        pass  # no companies
    return "business" if any(_business_in(d) for d in folders) else "personal"


def has_home_money(home: Path | None = None) -> bool:
    """Household money already written down: a bill, an expense or income, a limit, the money on hand."""
    home = home or config.HOME
    bills, budget = _read(home / "bills.enc"), _read(home / "budget.enc")
    if bills is None or budget is None or bills.get("bills"):
        return True
    return bool(budget.get("entries") or budget.get("limits") or budget.get("balance") is not None)


def shows(cfg) -> dict:
    """The parts the app shows now: {"business": bool, "household": bool}."""
    from . import company

    if cfg.use_for == "business" or company.enabled():
        return {"business": True, "household": True}
    return {"business": False, "household": cfg.home_money == "on" or (cfg.home_money != "off" and has_home_money())}


# ---------------------------------------------------------------- the menu (catalog.py): what is listed

# listed only with the business part. The three about "everything" (export, pack, summary) speak of invoices too.
BUSINESS_TOOLS = {"accountant_pack", "bills_summary", "business_profile", "cashflow_balance", "cashflow_forecast",
                  "money_export"}
BUSINESS_PREFIXES = ("invoice", "quote", "deal", "recurring_", "payment_reminder")
BUSINESS_SLASH = {"/cashflow", "/quotes", "/recurring", "/overdue", "/deals", "/company",
                  "vaelon company status | enable | disable"}
HOUSEHOLD_SLASH = {"/bills", "/budget", "/receipts"}
HOUSEHOLD_EXAMPLES = {"Bills and invoices", "Budget", "Bank statement"}
BILLS_ONLY = 5  # the first five examples of "Bills and invoices" are bills, the rest invoices (a test checks it)
# the texts that name the business part, without it: (group title, tool group, what /bills opens)
PERSONAL_TEXT = {
    "en": ("Bills", "Money: bills and budget", "bills to pay and paid bills"),
    "bg": ("Сметки", "Пари: сметки и бюджет", "сметки за плащане и платени сметки"),
    "de": ("Rechnungen", "Finanzen: Rechnungen und Budget", "offene und bezahlte Rechnungen"),
}


def tool_shown(name: str, group: str, show: dict) -> bool:
    if group != "money" or show["business"]:
        return True
    return show["household"] and name not in BUSINESS_TOOLS and not name.startswith(BUSINESS_PREFIXES)


def examples_shown(examples: dict, show: dict) -> dict:
    """The sections of catalog.EXAMPLES (English names) that are listed."""
    if show["business"]:
        return examples
    return {k: v for k, v in examples.items()
            if k != "Deals" and (show["household"] or k not in HOUSEHOLD_EXAMPLES)}


def slash_shown(slash: list, show: dict) -> list:
    if show["business"]:
        return slash
    return [(c, d) for c, d in slash
            if c not in BUSINESS_SLASH and (show["household"] or c not in HOUSEHOLD_SLASH)]
