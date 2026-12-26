"""What the app's Receipts tab may read and do (issue #45). The model's tools are in tools/money.py; both use
receipts.py. A receipt is read and SHOWN first (preview); it is saved only when the user presses Save."""
from __future__ import annotations

import os
import re
from datetime import date

from . import bills as B
from . import budget as BU
from . import receipts as RX
from .errors_i18n import translate
from . import texts
from .security.policy import PolicyError


def _vision(cfg) -> str:
    """Who reads a photo: "local", or the cloud provider's name (the tab says so: the picture leaves the computer)."""
    try:
        from .tools.perception import vision_target

        where, _ = vision_target(cfg)
        if where == "cloud":
            from urllib.parse import urlparse

            return urlparse(cfg.base_url or "https://api.openai.com").hostname or "your cloud model"
    except Exception:
        pass
    return "local"


def overview(month: str = "", cfg=None) -> dict:
    from . import company

    company.require("budget.read")
    try:
        first = date.fromisoformat(month + "-01") if re.fullmatch(r"\d{4}-\d{2}", month or "") else date.today().replace(day=1)
    except ValueError:
        first = date.today().replace(day=1)
    frm, to = RX._month(first)
    rows = [{"id": e["id"], "date": e["date"], "shop": e.get("shop") or e["note"], "amount": e["amount"],
             "currency": e["currency"], "vat": e.get("vat"), "category": e["category"], "file": e.get("file", ""),
             "number": e.get("number", "")}
            for e in BU.load()["entries"] if e["kind"] == "expense" and e.get("file") and RX._in(e["date"], frm, to)]
    return {"month": f"{first:%Y-%m}", "label": f"{first:%B %Y}", "receipts": sorted(rows, key=lambda r: r["date"]),
            "categories": list(BU.CATEGORY_NAMES), "currencies": list(B.CURRENCIES),
            "currency": BU.load()["currency"], "may_write": company.can("budget.write"),
            "may_export": company.can("export"), "vision": _vision(cfg) if cfg is not None else "local",
            "documents_only": RX.documents_only_default()}


def _attached(cfg, path: str):
    """Only a file the app attached (inside Vaelon's output folder) can be read or kept from the tab."""
    from .security.policy import resolve_path

    try:
        return resolve_path(str(path), [str(RX.uploads(cfg))])  # this person's own uploads only
    except PolicyError:
        raise ValueError("only a file you attached in the app can be read here")


def act(cfg, data: dict) -> tuple[bool, dict]:
    """preview (read a receipt the app uploaded - nothing saved) / save (what the user checked) / discard (a skipped
    upload) / pack."""
    from . import company
    from .registry_ctx import ctx_for
    from .security import undo

    action = data.get("action")
    try:
        if action == "preview":
            company.require("budget.write")
            r = RX.preview(ctx_for(cfg), _attached(cfg, data.get("path", "")))
            r.pop("hash", None)
            r["partial"] = "; ".join(translate(x) for x in r["partial"])
            return True, {"ok": True, **r}
        if action == "save":
            fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
            before = BU.snapshot()
            try:
                e = RX.save(cfg, _attached(cfg, data.get("path", "")), fields, str(data.get("link", "") or ""),
                            force=bool(data.get("force")))
            except RX.Duplicate as d:
                return False, {"ok": False, "error": str(d), "duplicates": d.found}
            undo.push(f"receipt {e.get('shop') or e['note']}", lambda: RX.undo_save(cfg, before, e), BU.snapshot)
            return True, {"ok": True, "entry": {k: e.get(k) for k in ("id", "date", "amount", "currency", "category", "file")},
                          "warning": BU.warning(e["category"], texts.lang() == "bg", on=e["date"], de=texts.lang() == "de").strip()}
        if action == "discard":
            company.require("budget.write")
            return True, {"ok": True, "removed": RX.discard(cfg, _attached(cfg, data.get("path", "")))}
        if action == "pack":
            month = str(data.get("month", "")).strip()
            if not re.fullmatch(r"\d{4}-\d{2}", month):
                return False, {"ok": False, "error": "choose a month"}
            docs = data.get("documents_only")
            out = RX.pack(cfg, date.fromisoformat(month + "-01"), bool(data.get("zip")),
                          None if docs is None else bool(docs))
            undo.push(f"pack for {out['label']}", lambda: RX.unpack(cfg, out))
            book = out["workbook"]
            kb = max(1, os.path.getsize(book) // 1024) if os.path.isfile(book) else 1
            return True, {"ok": True, "text": RX.pack_text(out), "folder": out["folder"], "zip": out["zip"], "kb": kb,
                          "workbook": book, "missing": out["missing"], "counts": out["counts"]}
        return False, {"ok": False, "error": "unknown action"}
    except Exception as e:
        if isinstance(e, company.Denied):
            raise  # the server answers 403
        if isinstance(e, PolicyError):
            return False, {"ok": False, "error": f"not allowed: {e}"[:300]}
        if not isinstance(e, (ValueError, TypeError, RuntimeError, OSError)):
            raise
        return False, {"ok": False, "error": str(e)[:300] or "that did not work"}
