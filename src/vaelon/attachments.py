"""Files you attach in the app: see them, delete them, and (if you want) let Vaelon clean up old ones (issue #58).

Every attached file is an ordinary, unencrypted copy in <output>/Attachments (server.save_upload): in company mode
a colleague's copies are in their own subfolder, and an open company has its own <output>/Companies/<name>/Attachments.
This module is how the owner removes them (the app's list, deleting a conversation, `vaelon memory wipe`, the
automatic cleanup). Two older paths also reach the folder: a skipped receipt's copy (receipts.discard), and the
model's general file tools (fs_delete into Vaelon's trash with undo, fs_delete_permanent only with approval). Here:
- a path is refused before it is resolved when it is a network share, a stream or a device (resolving a network
  path already makes Windows send the login hash to that server), and when it is relative;
- only a regular file (never a link or a junction, never a folder) whose real location is inside one of those
  Attachments folders;
- an Attachments folder counts only where Vaelon puts it (a link or junction in its place is refused - it would make
  a folder elsewhere look like Vaelon's) and only when it is Vaelon's: it holds the MARK file that save_upload writes,
  or it is in Vaelon's own default folder (Documents/Vaelon; a company's folder there must belong to a real company);
- a file that a bill, an expense, an invoice or a quote points to is never deleted (a bill added from an attached
  PDF keeps that very copy - the accountant's pack needs it); when those records cannot be read, nothing is deleted;
- only when the owner asks (the app, `vaelon memory wipe`) or turned on the automatic cleanup (`attachments_days`).
The model has no tool that starts this.
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

FOLDER = "Attachments"
KEEP_DAYS = (0, 7, 30, 90, 365)  # the automatic cleanup: 0 = off (the default), else delete files older than that
LIST_MAX = 2000                  # rows the app gets (the newest); the count and size always cover every file
AUTO_EVERY = 3600.0              # the automatic cleanup runs at start and then at most once an hour
MARK = ".vaelon-attachments"     # written by save_upload: "this Attachments folder is Vaelon's"
MARK_TEXT = "Vaelon keeps copies of the files you attach in the app here. Settings > Memory and folders lists them.\n"
_lock = threading.Lock()
_last_auto = 0.0
_last_days = 0
busy = lambda: False  # noqa: E731 - server.serve sets it: True while tasks run (they may be reading a file)


def _link(p: Path) -> bool:
    """A symbolic link or a Windows junction (Path.is_symlink() is False for a junction)."""
    try:
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())
    except OSError:
        return True


def fresh(folder: Path) -> bool:
    """May save_upload mark this folder as Vaelon's? Only when it is new, empty or already marked - an Attachments
    folder that was already there with other files (e.g. the owner's own, in an output folder they chose) is not
    taken over silently: Settings shows it and the owner says whether it is Vaelon's (adopt)."""
    try:
        return not folder.exists() or (folder / MARK).is_file() or not any(folder.iterdir())
    except OSError:
        return False


def mark(folder: Path) -> None:
    """Vaelon made this Attachments folder (save_upload, or the owner said so): it may list and delete inside."""
    try:
        m = Path(folder) / MARK
        if not m.exists():
            m.write_text(MARK_TEXT, "utf-8")
    except OSError:
        pass


def base(cfg) -> Path:
    """The output folder itself - not the open company's subfolder (create.out_dir), so the owner sees them all."""
    raw = getattr(cfg, "output_dir", "") or str(Path.home() / "Documents" / "Vaelon")
    return Path(raw).expanduser()


def _company_folders() -> set[str]:
    """The folder names of the companies that exist now (as create.out_dir names them)."""
    try:
        from . import company
        from .tools.create import _safe_name

        return {_safe_name(w["name"], "company") + "-" + w["id"][:4] for w in company.workspaces()
                if w.get("id") != company.PERSONAL}
    except Exception:
        return set()


def roots(cfg) -> list[Path]:
    """Every Attachments folder that is Vaelon's: the personal one and each company's (resolved). A folder is left out
    when it, or a folder above it inside the output folder, is a link / junction, when its real place is not exactly
    where Vaelon puts it, or when nothing says it is Vaelon's (see the module text)."""
    return [r for r, ours in _places(cfg) if ours]


def unmarked(cfg) -> list[Path]:
    """Attachments folders in the right place that nothing marks as Vaelon's (e.g. made before the mark existed, in an
    output folder the owner chose): shown, never touched, until the owner adopts them."""
    return [r for r, ours in _places(cfg) if not ours and any(True for _ in _walk(r))]


def _unmarked_rows(cfg, days: int, now: float) -> list[dict]:
    """For the app: each unmarked folder, how many files it holds, and how many the automatic cleanup would delete
    once it is adopted (the owner is told before saying "it is Vaelon's")."""
    rows = []
    for r in unmarked(cfg):
        n = old = 0
        for f in _walk(r):
            try:
                st = f.stat()
            except OSError:
                continue
            n += 1
            old += bool(days) and st.st_mtime < now - days * 86400
        rows.append({"path": str(r), "count": n, "auto": old})
    return rows


def adopt(cfg, path: str) -> bool:
    """The owner says this unmarked Attachments folder is Vaelon's."""
    for r in unmarked(cfg):
        if isinstance(path, str) and path == str(r):
            mark(r)
            return True
    return False


def _places(cfg) -> list[tuple[Path, bool]]:
    """(real path, is it Vaelon's) of every Attachments folder that is exactly where Vaelon puts it."""
    b = base(cfg)
    default = not getattr(cfg, "output_dir", "")  # Documents/Vaelon: a folder that only Vaelon makes
    try:
        rb = b.resolve()
    except OSError:
        return []
    found = [(b / FOLDER, rb / FOLDER, default)]
    companies = b / "Companies"
    try:
        if companies.is_dir() and not _link(companies):
            known = _company_folders() if default else set()
            found += [(d / FOLDER, rb / "Companies" / d.name / FOLDER, d.name in known)
                      for d in sorted(companies.iterdir()) if d.is_dir() and not _link(d)]
    except OSError:
        pass
    out = []
    for r, expected, trusted in found:
        try:
            if not r.is_dir() or _link(r) or r.resolve() != expected:
                continue
            out.append((expected, trusted or (r / MARK).is_file()))
        except OSError:
            continue
    return out


def _in_use() -> set[Path] | None:
    """The real paths of the files that money records point to (bills, budget entries, invoices, quotes), in every
    company - every workspace folder that EXISTS, also when company mode is off now or company.enc cannot be read
    (turning it off keeps the companies' data for later). None = some records could not be read: then nothing may be
    deleted (we cannot tell what is in use)."""
    from . import bills as B, budget as BU, company, config, quotes as Q
    from .security.policy import odd_path

    out: set[Path] = set()
    dirs = [config.HOME]
    try:
        ws = config.HOME / "workspaces"
        if ws.is_dir():
            dirs += [d for d in sorted(ws.iterdir()) if d.is_dir() and not _link(d)]
    except OSError:
        return None
    for d in dirs:
        try:
            with company.use_dir(d):
                data = B.load(strict=True)
                recs = data.get("bills", []) + data.get("invoices", []) + BU.load(strict=True).get("entries", []) + \
                    Q.load(strict=True).get("quotes", [])
        except Exception:
            return None
        for r in recs:
            f = r.get("file") if isinstance(r, dict) else None
            if isinstance(f, str) and f.strip() and not odd_path(f):  # a network path is never resolved (login hash)
                try:
                    out.add(Path(f).resolve())
                except (OSError, ValueError):
                    continue
    return out


def _walk(r: Path):
    for folder, dirs, names in os.walk(r, followlinks=False):
        dirs[:] = [d for d in dirs if not _link(Path(folder, d))]  # os.walk goes INTO a junction even so
        for n in names:
            if n != MARK:
                yield Path(folder, n)


def _inside(cfg, p, rts: list[Path] | None = None) -> Path | None:
    """The real path of `p` when it is a regular file inside an Attachments folder, else None."""
    from .security.policy import odd_path

    if not isinstance(p, (str, Path)) or not str(p).strip() or odd_path(str(p)):
        return None  # refused BEFORE resolve(): a network path would already authenticate to its server
    try:
        path = Path(p)
        if not path.is_absolute() or _link(path):
            return None  # a relative path would depend on the current folder
        rp = path.resolve()
        if not rp.is_file() or _link(rp) or rp.name == MARK:
            return None
    except (OSError, ValueError):
        return None
    rts = roots(cfg) if rts is None else rts
    return rp if any(r in rp.parents for r in rts) else None


def _files(cfg):
    """(real path, os.stat) of every attached file. Links are not followed: a file whose real place is elsewhere is
    left out (and so can never be deleted from here)."""
    rts = roots(cfg)
    for r in rts:
        for f in _walk(r):
            rp = _inside(cfg, f, rts)
            if rp is None:
                continue
            try:
                yield rp, rp.stat()
            except OSError:
                continue


def listing(cfg, now: float | None = None) -> dict:
    """What the app shows: the newest files first (name, where, size, date, whether the app can open it here) + how
    many and how big in all, and how many are older than each cleanup choice (`older`, for "turn it on?")."""
    from .tools.create import OPENABLE, out_dir

    b = base(cfg)
    try:
        rb = b.resolve()
        here = out_dir(cfg).resolve()  # the open company's folder: /open opens only files inside it
    except OSError:
        rb = here = b
    t = now or time.time()
    used = _in_use()
    rows, total, older = [], 0, {d: 0 for d in KEEP_DAYS[1:]}
    for rp, st in _files(cfg):
        total += st.st_size
        kept = used is None or rp in used
        for d in older:
            older[d] += not kept and st.st_mtime < t - d * 86400
        try:
            where = str(rp.parent.relative_to(rb)).replace("\\", "/")
        except ValueError:
            where = FOLDER
        rows.append({"path": str(rp), "name": rp.name, "where": where, "kb": max(1, -(-st.st_size // 1024)),
                     "modified": st.st_mtime, "openable": rp.suffix.lower() in OPENABLE and here in rp.parents,
                     "in_use": kept})  # a bill / expense / invoice / quote keeps it: never deleted from here
    rows.sort(key=lambda r: r["modified"], reverse=True)
    return {"files": rows[:LIST_MAX], "count": len(rows), "kb": -(-total // 1024), "folders": [str(r) for r in roots(cfg)],
            "days": days_of(cfg), "older": {str(d): n for d, n in older.items()}, "records_unread": used is None,
            "unmarked": _unmarked_rows(cfg, days_of(cfg), t),
            "kept": sum(1 for r in rows if r["in_use"])}


def _remove(rp: Path) -> bool:
    try:
        rp.unlink()
        return True
    except OSError:
        return False


def delete(cfg, paths, how: str = "app") -> dict:
    """Delete the listed files - each one only if it is an attached file (see _inside). The rest is counted as
    refused, never touched."""
    if not isinstance(paths, list):
        raise ValueError("paths must be a list")
    done = refused = 0
    rts = roots(cfg)
    with _lock:
        used = _in_use()
        for p in paths[:LIST_MAX]:
            rp = _inside(cfg, p, rts)
            if rp is not None and used is not None and rp not in used and _remove(rp):
                done += 1
            else:
                refused += 1
        refused += max(0, len(paths) - LIST_MAX)  # beyond the limit: not looked at, so counted as not deleted
    _log(done, how)
    return {"deleted": done, "refused": refused}


def clean(cfg, days: int = 0, how: str = "app", now: float | None = None) -> int:
    """Delete every attached file (days 0) or those not changed for more than `days` days. Returns how many."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 0:
        raise ValueError("days is a whole number, 0 or more")
    cut = (now or time.time()) - days * 86400
    done = 0
    with _lock:
        used = _in_use()
        if used is None:
            raise ValueError("your bills or budget could not be read, so no attached file was deleted")
        for rp, st in list(_files(cfg)):
            if rp not in used and (not days or st.st_mtime < cut) and _remove(rp):
                done += 1
    _log(done, how)
    return done


def days_of(cfg) -> int:
    """The automatic cleanup setting; anything that is not one of KEEP_DAYS (a hand-edited config) means off."""
    v = getattr(cfg, "attachments_days", 0)
    return v if type(v) is int and v in KEEP_DAYS else 0


def auto_clean(cfg, now: float | None = None) -> int:
    """The automatic cleanup (reminders thread): only when the owner turned it on. It runs right after the setting is
    turned on or changed (the app asked first, naming how many files go), then at most once an hour - and never while
    a task runs (it may be reading one of the files)."""
    global _last_auto, _last_days
    days = days_of(cfg)
    t = now or time.time()
    if days != _last_days:
        _last_days, _last_auto = days, 0.0  # a new choice applies at once, whatever it was before
    if not days or t - _last_auto < AUTO_EVERY:
        return 0
    try:
        if busy():
            return 0  # tried again on the next round of the thread
    except Exception:
        return 0
    _last_auto = t
    try:
        return clean(cfg, days, how="auto", now=t)
    except Exception:
        return 0


def of_chat(cfg, messages: list[dict]) -> list[Path]:
    """The attached files a conversation names ("[Attached file: <path>]" lines the app adds), that still exist."""
    from .agent import ATTACH_RX

    rts, out = roots(cfg), []
    for m in messages or []:
        if m.get("role") != "user":
            continue
        for raw in ATTACH_RX.findall(str(m.get("content", ""))):
            rp = _inside(cfg, raw.strip(), rts)
            if rp is not None and rp not in out:
                out.append(rp)
    return out


def of_conversation(cfg, chat: str) -> list[Path]:
    """The attached files of one conversation that no OTHER conversation names (those are kept when it is deleted)."""
    from . import conversation

    mine = of_chat(cfg, conversation.messages(chat) or [])
    used = _in_use() if mine else set()
    if not mine or used is None:
        return []
    mine = [p for p in mine if p not in used]  # a bill added from it keeps it
    shared: set[Path] = set()
    for c in conversation.chats():
        if c["id"] != chat:
            shared.update(of_chat(cfg, conversation.messages(c["id"]) or []))
    return [p for p in mine if p not in shared]


def brief(paths: list[Path]) -> list[dict]:
    """Name and size of each file (for the question "delete its attached files too?")."""
    out = []
    for p in paths:
        try:
            out.append({"name": p.name, "kb": max(1, -(-p.stat().st_size // 1024))})
        except OSError:
            continue
    return out


def _log(n: int, how: str) -> None:
    if n:
        from .security import audit

        audit.log("attachments_deleted", count=n, how=re.sub(r"[^a-z]", "", how)[:10])
