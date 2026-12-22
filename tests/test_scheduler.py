"""#139: a change of the schedule never loses or brings back another task - also when a task is running or a second
program (the command line) writes at the same moment - and a new daily task waits for its next hour."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

SRC = str(Path(__file__).parent.parent / "src")
sys.path.insert(0, SRC)
os.environ["VAELON_HOME"] = tempfile.mkdtemp()

from vaelon import config, reminders, scheduler

reminders.notify = lambda title, text, kind="reminder", toast=True: {}  # never a real toast


def at(hour: int, minute: int = 0, days: int = 0) -> float:
    """A fixed winter day (no clock change near it), so the tests do not depend on the hour they run at."""
    return (datetime(2026, 1, 14, hour, minute) + timedelta(days=days)).timestamp()


class FakeAgent:
    """Stands in for the agent: notes what ran, and can do something WHILE a task runs."""

    def __init__(self, during=None):
        self.ran, self.during = [], during or {}

    def __call__(self):
        return self

    def for_schedule(self):
        return self

    def run(self, prompt):
        self.ran.append(prompt)
        self.during.get(prompt, lambda: None)()
        return "done"


class Base(unittest.TestCase):
    def setUp(self):
        for name in ("schedule.enc", "schedule.json", "schedule.tmp"):
            (config.HOME / name).unlink(missing_ok=True)

    def prompts(self):
        return [j["prompt"] for j in scheduler.load()]

    def add_at(self, now: float, prompt: str = "brief me", **when) -> dict:
        with mock.patch.object(scheduler.time, "time", return_value=now):
            return scheduler.add(prompt, **when)


class WhileATaskRuns(Base):
    def test_a_task_added_meanwhile_is_kept(self):
        scheduler.add("first", every_minutes=60)
        scheduler.add("second", every_minutes=60)
        agent = FakeAgent({"first": lambda: scheduler.add("new", every_minutes=60)})
        self.assertEqual(scheduler.run_due(agent), 2)
        self.assertEqual(self.prompts(), ["first", "second", "new"])
        self.assertEqual(scheduler.run_due(agent), 1)  # only the new one is left to run, nothing runs twice
        self.assertEqual(agent.ran, ["first", "second", "new"])

    def test_a_task_removed_meanwhile_neither_runs_nor_comes_back(self):
        scheduler.add("first", every_minutes=60)
        gone = scheduler.add("gone", every_minutes=60)
        scheduler.add("last", every_minutes=60)
        agent = FakeAgent({"first": lambda: scheduler.remove(gone["id"])})
        self.assertEqual(scheduler.run_due(agent), 2)
        self.assertEqual(agent.ran, ["first", "last"])
        self.assertEqual(self.prompts(), ["first", "last"])

    def test_a_task_that_removes_itself_stays_removed(self):
        job = scheduler.add("once", every_minutes=60)
        scheduler.add("other", every_minutes=60)
        scheduler.run_due(FakeAgent({"once": lambda: scheduler.remove(job["id"])}))
        self.assertEqual(self.prompts(), ["other"])

    def test_two_schedulers_do_not_run_a_task_twice(self):
        scheduler.add("first", every_minutes=60)
        scheduler.add("second", every_minutes=60)
        other = FakeAgent()
        agent = FakeAgent({"first": lambda: scheduler.run_due(other)})  # the second one comes while "first" runs
        scheduler.run_due(agent)
        self.assertEqual((agent.ran, other.ran), (["first"], ["second"]))

    def test_a_file_damaged_meanwhile_is_left_alone(self):
        scheduler.add("first", every_minutes=60)
        scheduler.add("second", every_minutes=60)
        f = config.HOME / "schedule.enc"
        agent = FakeAgent({"first": lambda: f.write_text("damaged", "utf-8")})
        self.assertEqual(scheduler.run_due(agent), 1)  # it stops, without an error that would end the daemon
        self.assertEqual(f.read_text("utf-8"), "damaged")


class ManyWriters(Base):
    def test_threads(self):
        ts = [threading.Thread(target=scheduler.add, args=(f"t{i}", 60)) for i in range(12)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(self.prompts()), sorted(f"t{i}" for i in range(12)))

    def test_two_programs(self):
        # the app and `vaelon schedule add` are two processes: a lock inside one of them is not enough
        scheduler.add("start", every_minutes=60)
        code = ("import sys; sys.path.insert(0, sys.argv[1])\n"
                "from vaelon import scheduler\n"
                "print('ready', flush=True); sys.stdin.readline()\n"
                "for i in range(15): scheduler.add(sys.argv[2] + str(i), every_minutes=60)\n")
        ps = [subprocess.Popen([sys.executable, "-c", code, SRC, name], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               text=True, env={**os.environ, "VAELON_HOME": str(config.HOME)}) for name in "ab"]
        for p in ps:
            self.assertEqual(p.stdout.readline().strip(), "ready")
        for p in ps:
            p.stdin.write("go\n")
            p.stdin.flush()
        for p in ps:
            p.communicate(timeout=60)
        self.assertEqual([p.returncode for p in ps], [0, 0])
        self.assertEqual(sorted(self.prompts()), sorted(["start"] + [n + str(i) for n in "ab" for i in range(15)]))


    def test_two_programs_never_take_the_same_task(self):
        ids = {scheduler.add(f"t{i}", every_minutes=60)["id"] for i in range(15)}
        code = ("import sys; sys.path.insert(0, sys.argv[1])\n"
                "from vaelon import scheduler\n"
                "ids = [j['id'] for j in scheduler.load()]\n"
                "print('ready', flush=True); sys.stdin.readline()\n"
                "print(' '.join(i for i in ids if scheduler._claim(i)))\n")
        ps = [subprocess.Popen([sys.executable, "-c", code, SRC], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               text=True, env={**os.environ, "VAELON_HOME": str(config.HOME)}) for _ in range(2)]
        for p in ps:
            self.assertEqual(p.stdout.readline().strip(), "ready")
        for p in ps:
            p.stdin.write("go\n")
            p.stdin.flush()
        taken = [i for p in ps for i in p.communicate(timeout=60)[0].split()]
        self.assertEqual([p.returncode for p in ps], [0, 0])
        self.assertEqual(sorted(taken), sorted(ids))  # every task once


class DailyHour(Base):
    def test_added_after_its_hour_starts_tomorrow(self):
        self.add_at(at(10), daily="08:00")
        agent = FakeAgent()
        for now in (at(10), at(23, 59), at(0, 1, days=1), at(7, 59, days=1)):
            self.assertEqual(scheduler.run_due(agent, now), 0)
        self.assertEqual(scheduler.run_due(agent, at(8, 0, days=1)), 1)
        self.assertEqual(scheduler.run_due(agent, at(8, 1, days=1)), 0)
        self.assertEqual(scheduler.run_due(agent, at(8, 0, days=2)), 1)

    def test_added_before_its_hour_starts_today(self):
        self.add_at(at(7), daily="08:00")
        agent = FakeAgent()
        self.assertEqual(scheduler.run_due(agent, at(7, 59)), 0)
        self.assertEqual(scheduler.run_due(agent, at(8)), 1)
        self.assertEqual(scheduler.run_due(agent, at(20)), 0)

    def test_missed_while_the_computer_was_off(self):
        self.add_at(at(7), daily="08:00")
        agent = FakeAgent()
        self.assertEqual(scheduler.run_due(agent, at(11)), 1)  # a new task, the computer was off at its first hour
        self.assertEqual(scheduler.run_due(agent, at(12, 0, days=3)), 1)  # off for days: one run, not three
        self.assertEqual(scheduler.run_due(agent, at(12, 1, days=3)), 0)

    def test_first_run_in_words(self):
        for now, daily, words in ((at(10), "08:00", "tomorrow at 08:00"), (at(7), "08:00", "today at 08:00"),
                                  (at(8), "08:00", "tomorrow at 08:00"), (at(23, 59), "00:00", "tomorrow at 00:00")):
            self.assertEqual(scheduler.first_run(self.add_at(now, daily=daily), now), words)
        self.assertEqual(scheduler.first_run(scheduler.add("x", every_minutes=5)), "within a minute")

    def test_the_tool_and_the_command_line_say_it(self):
        import contextlib
        import io
        from types import SimpleNamespace

        from vaelon import cli
        from vaelon.tools import planner

        self.assertIn("first run within a minute", planner.schedule_task(None, "x", every_minutes="30"))
        self.assertRegex(planner.schedule_task(None, "x", daily="08:00"), r"first run (today|tomorrow) at 08:00")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.cmd_schedule(SimpleNamespace(action="add", text=["x"], every=None, daily="08:00"), None)
        self.assertRegex(out.getvalue(), r"first run (today|tomorrow) at 08:00")

    @unittest.skipUnless(hasattr(time, "tzset"), "the time zone cannot be changed inside a program on Windows")
    def test_clock_change(self):
        old = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/Berlin"
        time.tzset()
        try:
            for start, end in ((datetime(2026, 10, 24, 12), datetime(2026, 10, 27, 12)),  # 02:30 comes twice on the 25th
                               (datetime(2026, 3, 28, 12), datetime(2026, 3, 31, 12))):  # no 02:30 on the 29th
                self.setUp()
                self.add_at(start.timestamp(), daily="02:30")
                agent, days, now = FakeAgent(), [], start.timestamp()
                while now < end.timestamp():
                    if scheduler.run_due(agent, now):
                        days.append(datetime.fromtimestamp(now).day)
                    now += 600
                self.assertEqual(days, [start.day + 1, start.day + 2, start.day + 3])  # once a day, every day
        finally:
            os.environ.pop("TZ") if old is None else os.environ.update(TZ=old)
            time.tzset()


class Files(Base):
    OLD = [{"id": "aaaa1111", "prompt": "old one", "every_minutes": None, "daily": "08:00", "last_run": 0}]

    def test_a_damaged_file_is_never_overwritten(self):
        f = config.HOME / "schedule.enc"
        f.write_text("damaged", "utf-8")
        self.assertEqual(scheduler.load(), [])
        self.assertEqual(scheduler.run_due(FakeAgent()), 0)
        with self.assertRaises(RuntimeError):
            scheduler.add("x", every_minutes=60)
        with self.assertRaises(RuntimeError):
            scheduler.remove("x")
        self.assertEqual(f.read_text("utf-8"), "damaged")

    def test_an_existing_task_keeps_working(self):
        scheduler.save(self.OLD)  # written by an older version: never ran, last_run 0
        agent = FakeAgent()
        self.assertEqual(scheduler.run_due(agent, at(7)), 0)
        self.assertEqual(scheduler.run_due(agent, at(9)), 1)

    def test_the_old_plain_file_is_moved_in(self):
        for change in (scheduler.load, lambda: scheduler.add("new", every_minutes=60)):
            self.setUp()
            old = config.HOME / "schedule.json"
            old.write_text(json.dumps(self.OLD), "utf-8")
            change()
            self.assertFalse(old.exists())
            self.assertEqual(self.prompts()[0], "old one")

    def test_a_failed_save_does_not_stop_the_scheduler(self):
        scheduler.add("x", every_minutes=60)
        agent = FakeAgent()
        with mock.patch.object(scheduler, "save", side_effect=PermissionError("held by another program")):
            self.assertEqual(scheduler.run_due(agent), 0)  # not marked as run, so not run either
        self.assertEqual(scheduler.run_due(agent), 1)

    def test_a_read_during_a_replace_is_tried_again(self):
        scheduler.add("x", every_minutes=60)
        real, failed = Path.read_text, []

        def read(p, *a, **k):
            if p.name == "schedule.enc" and not failed:
                failed.append(1)
                raise PermissionError("being replaced")
            return real(p, *a, **k)

        with mock.patch.object(Path, "read_text", read):
            self.assertEqual(self.prompts(), ["x"])
        self.assertTrue(failed)

    def test_busy_file_changes_nothing(self):
        scheduler.add("x", every_minutes=60)
        code = ("import sys; sys.path.insert(0, sys.argv[1])\n"
                "from vaelon import scheduler\n"
                "with scheduler._changing():\n    print('held', flush=True); sys.stdin.readline()\n")
        p = subprocess.Popen([sys.executable, "-c", code, SRC], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                             env={**os.environ, "VAELON_HOME": str(config.HOME)})
        try:
            self.assertEqual(p.stdout.readline().strip(), "held")
            with mock.patch.object(scheduler, "LOCK_WAIT", 0.3):
                with self.assertRaises(RuntimeError):
                    scheduler.add("y", every_minutes=60)
                self.assertEqual(scheduler.run_due(FakeAgent()), 0)  # tried again at the next check
        finally:
            p.kill()  # a program that dies while it holds the lock must not block the others
            p.communicate()
        scheduler.add("z", every_minutes=60)
        self.assertEqual(self.prompts(), ["x", "z"])


if __name__ == "__main__":
    unittest.main()
