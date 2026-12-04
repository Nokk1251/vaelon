"""Shared undo stack: act now, reverse on request.

Company mode (found by the code review): an entry remembers WHO did it, in WHICH company and that company's folder.
`undo()` takes back only the caller's own last action in the company that is open, and restores it into the folder
where it was done - never one company's snapshot into another, never the owner's action by someone else.

Whole-file snapshots (money files): an entry may carry `state`, a function that reads the file as it is now. Its
value right after the action is kept; `undo()` restores the snapshot only while the file still looks like that.
If anyone changed it since - a colleague, another task, the bank import - the undo is refused instead of silently
throwing their change away (audit 2026-12-03). Marks the reminder thread writes (`alerted`) do not count.
"""
from __future__ import annotations

import json
import threading
from typing import Callable

_MAX = 40
_stack: list[tuple] = []  # (label, fn, key, folder, state, seen)
_lock = threading.Lock()
VOLATILE = {"alerted"}  # written by the reminder thread on its own: not a change of the user's data


class Stale(Exception):
    """The data changed after the action: undoing it would also take back someone else's change."""


def calm(data):
    """The data without the fields Vaelon itself updates in the background, in a comparable form."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in VOLATILE}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x

    return json.dumps(strip(data), sort_keys=True, ensure_ascii=False)


def _where():
    try:
        from .. import company

        return company.key(), company.data_dir()
    except Exception:
        return ("", ""), None


def push(label: str, fn: Callable[[], object], state: Callable[[], object] | None = None) -> None:
    key, folder = _where()
    seen = None
    if state is not None:
        try:
            seen = calm(state())
        except Exception:
            state = None  # cannot read it now: no check later either (the restore itself still loads strictly)
    with _lock:
        _stack.append((label, fn, key, folder, state, seen))
        del _stack[:-_MAX]


def undo() -> str:
    key, _ = _where()
    with _lock:
        n = next((i for i in range(len(_stack) - 1, -1, -1) if _stack[i][2] == key), None)
        if n is None:
            return "Nothing to undo."
        entry = _stack.pop(n)
    label, fn, _key, folder, state, seen = entry
    try:
        from .. import company

        def go():
            if state is not None and calm(state()) != seen:
                raise Stale(f"the data changed after '{label}' - undoing it now would also take back that change. "
                            "Change it back by hand.")
            fn()

        if folder is not None:
            with company.use_dir(folder):
                go()
        else:
            go()
        return f"Undone: {label}"
    except Stale as e:
        return f"Could not undo: {e}"  # dropped: it can never apply cleanly again
    except Exception as e:
        with _lock:
            _stack.insert(min(n, len(_stack)), entry)  # not lost: it can be tried again
        return f"Could not undo '{label}': {e}"


def pending() -> list[str]:
    key, _ = _where()
    with _lock:
        return [e[0] for e in reversed(_stack) if e[2] == key]
