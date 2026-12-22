"""Scheduler: recurring prompts ("every morning brief me"). Unattended runs can NEVER approve
dangerous actions - they are denied automatically; results land in the inbox (~/.vaelon/inbox.jsonl)."""
from __future__ import annotations

import errno
import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta

from . import config
from .security import audit
from .security.confirm import deny_all

LOCK_WAIT = 10.0  # seconds to wait for another program; a change itself takes milliseconds
_lock = threading.Lock()


def _file():
    return config.HOME / "schedule.enc"


def _os_lock(f) -> None:
    """Lock the open file against other programs. Raises OSError at once when it is taken."""
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def _changing():
    """Hold this for every load-change-save, and never while a task runs. The app and `vaelon schedule add` are two
    programs, so a lock between threads is not enough: schedule.lock is locked too (by the system, which frees it when
    the file is closed or the program dies). Not re-entrant."""
    with _lock:
        config.HOME.mkdir(parents=True, exist_ok=True)
        with (config.HOME / "schedule.lock").open("ab") as f:
            end = time.monotonic() + LOCK_WAIT
            while True:
                try:
                    _os_lock(f)
                    break
                except OSError as e:
                    if e.errno not in (errno.EACCES, errno.EAGAIN):
                        break  # a disk without file locks (some network drives): the thread lock still holds
                    if time.monotonic() >= end:
                        raise RuntimeError("another program is changing the schedule, so nothing was changed") from None
                time.sleep(0.02)
            yield


def load(strict: bool = False) -> list[dict]:
    """Scheduled tasks (encrypted - a prompt can be personal), to look at. To change them: _changing() + _read()."""
    if not _file().exists() and (config.HOME / "schedule.json").exists():
        try:
            with _changing():  # moving the old file in is a change too
                return _read(strict)
        except (RuntimeError, OSError):
            if strict:
                raise
            return []
    return _read(strict)


def _text(p) -> str:
    """The file's text. On Windows a read fails for a moment while another program replaces the file: try again, or the
    list would look empty."""
    for _ in range(5):
        try:
            return p.read_text("utf-8")
        except PermissionError:
            time.sleep(0.02)
    return p.read_text("utf-8")


def _read(strict: bool = True) -> list[dict]:
    """The file as it is now. An old plain schedule.json is moved in once.
    `strict` (before writes): an unreadable file raises instead of being replaced by an empty schedule."""
    from .security import vault

    p, old = _file(), config.HOME / "schedule.json"
    try:
        if p.exists():
            return json.loads(vault.decrypt_text(_text(p)))
        if old.exists():
            jobs = json.loads(old.read_text("utf-8"))
            save(jobs)
            old.unlink(missing_ok=True)
            return jobs
    except Exception:
        if strict:
            raise RuntimeError("the schedule could not be read, so nothing was changed")
        return []
    return []


def save(jobs: list[dict]) -> None:
    """Write the whole list: only inside _changing(), and only a list that was read inside the same _changing()."""
    from .security import vault

    config.HOME.mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(vault.encrypt_text(json.dumps(jobs, ensure_ascii=False)), "utf-8")
    vault.replace(tmp, _file())


def inbox_add(entry: dict) -> None:
    """One result of a scheduled task, encrypted (a morning briefing holds bills, meetings, mail)."""
    from .security import vault

    with (config.HOME / "inbox.enc").open("a", encoding="utf-8") as f:
        f.write(vault.encrypt_text(json.dumps(entry, ensure_ascii=False)) + "\n")


def inbox() -> list[dict]:
    from .security import vault

    out = []
    for name, sealed in (("inbox.jsonl", False), ("inbox.enc", True)):  # the old plain file is still read
        p = config.HOME / name
        for line in (p.read_text("utf-8").splitlines() if p.exists() else []):
            try:
                out.append(json.loads(vault.decrypt_text(line) if sealed else line))
            except (ValueError, OSError):
                continue
    return out


def add(prompt: str, every_minutes: int | None = None, daily: str | None = None) -> dict:
    if bool(every_minutes) == bool(daily):
        raise ValueError("give exactly one of every_minutes or daily (HH:MM)")
    if daily:
        time.strptime(daily, "%H:%M")
    # a daily task counts from now: an hour that has already passed today is not a missed run (#139).
    # every_minutes counts from 0 on purpose: its first run is right away.
    job = {"id": uuid.uuid4().hex[:8], "prompt": prompt, "every_minutes": every_minutes, "daily": daily,
           "last_run": time.time() if daily else 0}
    with _changing():
        save(_read() + [job])
    return job


def remove(job_id: str) -> bool:
    with _changing():
        jobs = _read()
        kept = [j for j in jobs if j["id"] != job_id]
        if len(kept) != len(jobs):
            save(kept)
        return len(kept) != len(jobs)


def _daily_at(job: dict, now: float, days: int = 0) -> float:
    """The task's hour on the local day of `now` (+ `days`). datetime, not time.mktime: when the clocks go back an hour
    comes twice, and datetime always means the first one - so the task cannot become due a second time."""
    hh, mm = map(int, job["daily"].split(":"))
    day = datetime.fromtimestamp(now) + timedelta(days=days)
    return datetime(day.year, day.month, day.day, hh, mm).timestamp()


def first_run(job: dict, now: float | None = None) -> str:
    """When a task that was just added runs for the first time, in words for the user."""
    from . import reminders

    if job.get("every_minutes"):
        return "within a minute"
    now = now or job["last_run"] or time.time()  # last_run = the moment it was added: what is_due will count from
    at = _daily_at(job, now)
    return reminders.describe(at if at > now else _daily_at(job, now, 1), now=now)


def is_due(job: dict, now: float | None = None) -> bool:
    now = now or time.time()
    if job.get("every_minutes"):
        return now - job["last_run"] >= job["every_minutes"] * 60
    today_due = _daily_at(job, now)
    return now >= today_due and job["last_run"] < today_due


def run_due(agent_factory, now: float | None = None) -> int:
    """Run every due job once, as the OWNER in the personal space (never as whoever happens to be signed in to a
    company at that moment). Returns how many ran."""
    from . import company

    if company.enabled():
        owner = company.owner_id()
        if not owner:
            return 0
        company.bind(owner, company.PERSONAL)
    try:
        return _run_due(agent_factory, now)
    finally:
        if company.enabled():
            company.unbind()


def _claim(job_id: str, now: float | None = None) -> dict | None:
    """Mark one task as run just before it runs (so a crash cannot cause a re-run storm) and return it. None when it
    was removed meanwhile or is not due any more (another program has taken it)."""
    with _changing():
        jobs = _read()
        job = next((j for j in jobs if j["id"] == job_id), None)
        if job is None or not is_due(job, now):
            return None
        job["last_run"] = now or time.time()
        save(jobs)
        return job


def _run_due(agent_factory, now: float | None = None) -> int:
    ran = 0
    for listed in load():  # only says what to look at: a task can take minutes, so each one is read again
        if not is_due(listed, now):
            continue
        try:
            job = _claim(listed["id"], now)
        except (RuntimeError, OSError):  # unreadable or busy: the task does not run, the next check tries again
            break
        if job is None:
            continue
        try:
            # for_schedule: the result goes to the inbox and a notification only - never into the open chat (#94)
            answer = agent_factory().for_schedule().run(job["prompt"])
        except Exception as e:
            answer = f"scheduled job failed: {e}"
        audit.log("scheduled_run", job=job["id"])
        inbox_add({"ts": time.time(), "job": job["id"], "prompt": job["prompt"], "answer": answer})
        try:
            from . import reminders

            from . import texts

            reminders.notify(texts.tr("title.task"), f"{job['prompt']}\n\n{answer}"[:600], "task")
        except Exception:
            pass
        ran += 1
    return ran


def daemon(cfg, poll_seconds: int = 30) -> None:
    from .agent import Agent

    print("Vaelon scheduler running (unattended: dangerous actions are auto-denied). Ctrl+C to stop.")
    while True:
        run_due(lambda: Agent(cfg, approver=deny_all))
        time.sleep(poll_seconds)
