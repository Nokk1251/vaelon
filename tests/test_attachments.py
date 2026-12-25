"""Attached files (issue #58): list them, delete them (only inside the Attachments folders), clean up old ones, and
delete a conversation's files with it. Everything runs in throw-away folders with made-up files."""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import attachments as A, bills as B, budget as BU, cli, company, config, conversation as C, journal  # noqa: E402
from vaelon import server, settings  # noqa: E402
from vaelon.agent import Agent  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.llm import MockLLM  # noqa: E402
from vaelon.memory import Memory  # noqa: E402

DAY = 86400


def put(p: Path, text="test only", age_days=0):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if age_days:
        t = time.time() - age_days * DAY
        os.utime(p, (t, t))
    return p


def reset_company():
    for name in (B.FILE, BU.FILE):
        (config.HOME / name).unlink(missing_ok=True)
    (config.HOME / company.FILE).unlink(missing_ok=True)
    (config.HOME / journal.FILE).unlink(missing_ok=True)
    shutil.rmtree(config.HOME / "workspaces", ignore_errors=True)
    company._session.update({"user": None, "workspace": company.PERSONAL})
    company._fails.clear()
    company.system(False)


class Base(unittest.TestCase):
    def setUp(self):
        reset_company()
        C.wipe()
        self.top = Path(tempfile.mkdtemp())
        self.out = self.top / "Vaelon"
        self.cfg = Config(provider="mock", allowed_roots=[str(self.top)], output_dir=str(self.out))
        self.mine = put(self.out / "Attachments" / "report.pdf")
        self.company = put(self.out / "Companies" / "Acme Ltd-ab12" / "Attachments" / "offer.docx")
        self.colleague = put(self.out / "Attachments" / "u1234" / "photo.png")
        self.receipt = put(self.out / "Receipts" / "2026-12" / "receipt.pdf")
        self.made = put(self.out / "summary.docx")
        self.outside = put(self.top / "private.txt")
        for folder in (self.out / "Attachments", self.out / "Companies" / "Acme Ltd-ab12" / "Attachments"):
            A.mark(folder)  # what save_upload writes: these folders are Vaelon's (a custom output folder needs it)
        A._last_auto, A._last_days, A.busy = 0.0, 0, (lambda: False)

    def tearDown(self):
        reset_company()
        shutil.rmtree(self.top, ignore_errors=True)


class Files(Base):
    def test_the_list_has_every_attachments_folder_and_nothing_else(self):
        seen = A.listing(self.cfg)
        self.assertEqual({r["name"] for r in seen["files"]}, {"report.pdf", "offer.docx", "photo.png"})
        self.assertEqual(seen["count"], 3)
        where = {r["name"]: r["where"] for r in seen["files"]}
        self.assertEqual(where["offer.docx"], "Companies/Acme Ltd-ab12/Attachments")
        self.assertEqual(where["photo.png"], "Attachments/u1234")
        self.assertEqual(seen["days"], 0)  # the automatic cleanup is off by default

    def test_delete_touches_only_attached_files(self):
        sneaky = str(self.out / "Attachments" / ".." / "Receipts" / "2026-12" / "receipt.pdf")
        r = A.delete(self.cfg, [str(self.outside), str(self.receipt), str(self.made), sneaky,
                                str(self.out / "Attachments"), r"\\server\share\report.pdf", "", 42,
                                str(self.mine), str(self.mine)])
        self.assertEqual(r, {"deleted": 1, "refused": 9})
        self.assertFalse(self.mine.exists())
        for p in (self.outside, self.receipt, self.made, self.company, self.colleague):
            self.assertTrue(p.exists(), p)
        self.assertTrue((self.out / "Attachments").is_dir())  # folders are never removed
        with self.assertRaises(ValueError):
            A.delete(self.cfg, str(self.company))  # a list, not a single string

    def test_a_link_to_a_file_elsewhere_is_never_followed(self):
        link = self.out / "Attachments" / "link.txt"
        try:
            os.symlink(self.outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("this system does not let a normal user make links")
        self.assertNotIn("link.txt", {r["name"] for r in A.listing(self.cfg)["files"]})
        self.assertEqual(A.delete(self.cfg, [str(link)])["deleted"], 0)
        A.clean(self.cfg, 0)
        self.assertTrue(self.outside.exists())

    def test_an_attachments_folder_counts_only_when_it_is_vaelons(self):
        (self.out / "Attachments" / A.MARK).unlink()
        self.assertEqual({r["name"] for r in A.listing(self.cfg)["files"]}, {"offer.docx"})  # custom folder: no mark
        self.assertEqual(A.delete(self.cfg, [str(self.mine)])["deleted"], 0)
        self.assertEqual(A.clean(self.cfg, 0), 1)
        self.assertTrue(self.mine.exists() and self.colleague.exists())
        # a folder that only looks like Vaelon's: next to it, or a company folder made by hand without the mark
        stray = put(self.out / "Attachments old" / "keep.pdf")
        made_by_hand = put(self.out / "Companies" / "Old stuff" / "Attachments" / "keep.pdf")
        A.mark(self.out / "Attachments")
        self.assertNotIn("keep.pdf", {r["name"] for r in A.listing(self.cfg)["files"]})
        self.assertEqual(A.delete(self.cfg, [str(stray), str(made_by_hand)])["deleted"], 0)
        A.clean(self.cfg, 0)
        self.assertTrue(stray.exists() and made_by_hand.exists())
        self.assertNotIn(A.MARK, {r["name"] for r in A.listing(self.cfg)["files"]})
        self.assertTrue((self.out / "Attachments" / A.MARK).exists())  # the mark itself is never deleted

    def test_in_the_default_folder_a_company_folder_must_belong_to_a_company(self):
        real_home = Path.home
        home = self.top / "home"
        Path.home = classmethod(lambda cls: home)  # Documents/Vaelon of a made-up user, inside the temp folder
        try:
            cfg = Config(provider="mock", allowed_roots=[str(self.top)])
            out = home / "Documents" / "Vaelon"
            mine = put(out / "Attachments" / "a.pdf")  # no mark needed in Vaelon's own default folder
            stray = put(out / "Companies" / "Old stuff" / "Attachments" / "b.pdf")
            self.assertEqual({r["name"] for r in A.listing(cfg)["files"]}, {"a.pdf"})
            company.enable("Owner One", "1234")
            w = company.add_workspace("Old stuff")
            folder = out / "Companies" / f"Old stuff-{w['id'][:4]}" / "Attachments"
            theirs = put(folder / "c.pdf")
            self.assertEqual({r["name"] for r in A.listing(cfg)["files"]}, {"a.pdf", "c.pdf"})
            self.assertEqual(A.clean(cfg, 0), 2)
            self.assertTrue(stray.exists())
            self.assertFalse(mine.exists() or theirs.exists())
        finally:
            Path.home = real_home

    def test_a_junction_in_place_of_an_attachments_folder_is_refused(self):
        if sys.platform != "win32":
            self.skipTest("junctions are a Windows thing")
        import _winapi

        elsewhere = self.top / "MyDocs"
        taxes = put(elsewhere / "taxes.pdf")
        deep = put(elsewhere / "sub" / "deep.txt")
        inner = put(elsewhere / "Attachments" / "inner.pdf")
        A.mark(elsewhere)  # even with the mark inside, the folder is not where Vaelon puts it
        A.mark(elsewhere / "Attachments")
        cases = [self.out / "Attachments",
                 self.out / "Companies" / "Acme Ltd-ab12",
                 self.out / "Companies" / "Acme Ltd-ab12" / "Attachments",
                 self.out / "Companies"]
        for place in cases:
            shutil.rmtree(self.out, ignore_errors=True)
            place.parent.mkdir(parents=True, exist_ok=True)
            try:
                _winapi.CreateJunction(str(elsewhere), str(place))
            except OSError:
                self.skipTest("could not make a junction here")
            try:
                self.assertEqual(A.roots(self.cfg), [], place)
                self.assertEqual(A.listing(self.cfg)["count"], 0, place)
                self.assertEqual(A.clean(self.cfg, 0), 0, place)
                self.assertEqual(A.delete(self.cfg, [str(place / "taxes.pdf")])["deleted"], 0, place)
                self.assertTrue(taxes.exists() and deep.exists() and inner.exists(), place)
            finally:
                os.rmdir(place)  # the junction only, never what it points to

    def test_relative_and_network_paths_are_refused_before_anything_is_resolved(self):
        cwd = os.getcwd()
        try:
            os.chdir(self.out / "Attachments")
            self.assertEqual(A.delete(self.cfg, ["report.pdf"])["deleted"], 0)  # relative: depends on the folder
        finally:
            os.chdir(cwd)
        self.assertTrue(self.mine.exists())
        real_resolve, real_link = Path.resolve, Path.is_symlink
        touched = []

        def spy_resolve(self, *a, **k):
            if str(self).replace("/", "\\").startswith("\\\\"):
                touched.append(str(self))
            return real_resolve(self, *a, **k)

        def spy_link(self):
            if str(self).replace("/", "\\").startswith("\\\\"):
                touched.append(str(self))
            return real_link(self)

        Path.resolve, Path.is_symlink = spy_resolve, spy_link
        try:
            r = A.delete(self.cfg, ["\\\\server\\share\\report.pdf", "//server/share/report.pdf", "\\/server/share/x"])
        finally:
            Path.resolve, Path.is_symlink = real_resolve, real_link
        self.assertEqual((r["deleted"], touched), (0, []))  # a network path never reaches resolve() (login hash)

    def test_only_vaelon_itself_may_change_this_module(self):
        from vaelon import evolution

        self.assertTrue(evolution.is_protected(Path("attachments.py")))

    def test_a_junction_to_a_folder_elsewhere_is_never_followed(self):
        if sys.platform != "win32":
            self.skipTest("junctions are a Windows thing")
        import _winapi

        try:
            _winapi.CreateJunction(str(self.top), str(self.out / "Attachments" / "jump"))
        except OSError:
            self.skipTest("could not make a junction here")
        self.assertNotIn("private.txt", {r["name"] for r in A.listing(self.cfg)["files"]})
        r = A.delete(self.cfg, [str(self.out / "Attachments" / "jump" / "private.txt")])
        self.assertEqual(r["deleted"], 0)
        A.clean(self.cfg, 0)
        self.assertTrue(self.outside.exists() and self.made.exists())
        os.rmdir(self.out / "Attachments" / "jump")  # the junction only, never what it points to

    def test_clean_all_or_only_old_ones(self):
        old = put(self.out / "Attachments" / "old.csv", age_days=40)
        self.assertEqual(A.clean(self.cfg, 30), 1)
        self.assertFalse(old.exists())
        self.assertTrue(self.mine.exists())
        self.assertEqual(A.clean(self.cfg, 0), 3)
        self.assertEqual(A.listing(self.cfg)["count"], 0)
        self.assertTrue(self.receipt.exists() and self.made.exists() and self.outside.exists())
        for bad in (-1, "30", True, 1.5):
            with self.assertRaises(ValueError):
                A.clean(self.cfg, bad)

    def test_automatic_cleanup_only_when_turned_on_and_once_an_hour(self):
        # the reminders thread of an earlier API test (same process) calls A.auto_clean with ITS settings every few
        # seconds and would reset the shared "last run" between the steps below: it gets a stand-in meanwhile
        real = A.auto_clean
        A.auto_clean = lambda *a, **k: 0
        try:
            self._automatic(real)
        finally:
            A.auto_clean = real

    def _automatic(self, auto_clean):
        old = put(self.out / "Attachments" / "old.png", age_days=10)
        self.assertEqual(auto_clean(self.cfg), 0)  # off
        for bad in ("7", True, 3, None):
            self.cfg.attachments_days = bad
            self.assertEqual(A.days_of(self.cfg), 0)
            self.assertEqual(auto_clean(self.cfg), 0)
        self.assertTrue(old.exists())
        self.cfg.attachments_days = 7
        now = time.time()
        A.busy = lambda: True
        self.assertEqual(auto_clean(self.cfg, now=now), 0)  # a task is running: not now
        A.busy = lambda: False
        self.assertEqual(auto_clean(self.cfg, now=now), 1)
        self.assertFalse(old.exists())
        put(old, age_days=10)
        self.assertEqual(auto_clean(self.cfg, now=now + 60), 0)  # not again within the hour
        self.assertEqual(auto_clean(self.cfg, now=now + A.AUTO_EVERY + 1), 1)
        self.assertTrue(self.mine.exists())
        put(old, age_days=10)
        self.cfg.attachments_days = 30
        self.assertEqual(auto_clean(self.cfg, now=now + A.AUTO_EVERY + 2), 0)  # a new choice runs at once
        self.assertTrue(old.exists())  # (10 days is not older than 30)
        self.cfg.attachments_days = 7
        self.assertEqual(auto_clean(self.cfg, now=now + A.AUTO_EVERY + 3), 1)  # changed again: at once again

    def test_the_list_says_how_many_each_choice_would_delete_and_what_can_be_opened(self):
        put(self.out / "Attachments" / "old.png", age_days=40)
        put(self.out / "Attachments" / "notes.yaml", age_days=100)
        seen = A.listing(self.cfg)
        self.assertEqual(seen["older"], {"7": 2, "30": 2, "90": 1, "365": 0})
        can = {r["name"]: r["openable"] for r in seen["files"]}
        self.assertTrue(can["report.pdf"])
        self.assertFalse(can["notes.yaml"])  # the app does not open that type
        self.assertTrue(can["offer.docx"])  # the personal output folder holds Companies/ too: /open reaches it
        company.enable("Owner One", "1234")
        acme = company.add_workspace("Acme Ltd")
        company.switch(acme["id"])  # an open company: /open reaches only its own folder
        can = {r["name"]: r["openable"] for r in A.listing(self.cfg)["files"]}
        self.assertFalse(can["report.pdf"])

    def test_the_setting_takes_only_the_offered_values(self):
        cfg = Config.load()
        for bad in (3, "30", True, -7, None):
            self.assertIsNotNone(settings.apply(cfg, {"attachments_days": bad})[1], bad)
        self.assertEqual(settings.apply(cfg, {"attachments_days": 30}), (["attachments_days"], None))
        self.assertEqual(Config.load().attachments_days, 30)
        self.assertEqual(settings.snapshot(cfg)["attachments_days"], 30)
        settings.apply(cfg, {"attachments_days": 0})

    def test_a_conversation_names_its_files(self):
        msgs = [{"role": "user", "content": f"Read this\n[Attached file: {self.mine}]\n[Attached file: {self.outside}]"},
                {"role": "assistant", "content": f"[Attached file: {self.company}]"},  # only what the user attached
                {"role": "user", "content": f"[Attached file: {self.out / 'Attachments' / 'gone.pdf'}]"}]
        self.assertEqual(A.of_chat(self.cfg, msgs), [self.mine.resolve()])

    def test_memory_wipe_names_the_files_and_asks(self):
        out = io.StringIO()
        real = sys.stdout, sys.stdin
        try:
            sys.stdout, sys.stdin = out, io.StringIO("")  # not a terminal: only named
            self.assertEqual(cli._wipe_attachments(self.cfg), 0)
            self.assertEqual(cli._wipe_attachments(self.cfg, ask=lambda q: "n"), 0)
            self.assertTrue(self.mine.exists())
            self.assertEqual(cli._wipe_attachments(self.cfg, ask=lambda q: "y"), 3)
        finally:
            sys.stdout, sys.stdin = real
        self.assertIn("3 attached file(s)", out.getvalue())
        self.assertIn(str((self.out / "Attachments").resolve()), out.getvalue())
        self.assertFalse(self.mine.exists())
        self.assertTrue(self.receipt.exists())


class Api(Base):
    def setUp(self):
        super().setUp()
        self.llm = MockLLM([])

        def make(c, approver):
            a = Agent(c, llm=self.llm, approver=approver, memory=Memory(":memory:"), load_extensions=False)
            a.persist, a.use_intents = True, False
            return a

        self.svc = server.Service(self.cfg, make)
        self.token = server.get_token()
        self.srv = server.serve(self.cfg, port=0, service=self.svc)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def call(self, method, path, body=None, origin=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Authorization", f"Bearer {self.token}")
        if origin:
            req.add_header("Origin", origin)
        try:
            return 200, json.load(urllib.request.urlopen(req, timeout=10))
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            return e.code, json.loads(raw) if raw.startswith("{") else {}

    def test_list_delete_and_clear(self):
        code, body = self.call("GET", "/attachments")
        self.assertEqual((code, body["count"]), (200, 3))
        code, body = self.call("POST", "/attachments", {"action": "delete", "paths": [str(self.mine), str(self.receipt)]})
        self.assertEqual((code, body["deleted"], body["refused"], body["count"]), (200, 1, 1, 2))
        self.assertTrue(self.receipt.exists())
        self.assertEqual(self.call("POST", "/attachments", {"action": "clear", "days": "all"})[0], 400)
        self.assertEqual(self.call("POST", "/attachments", {"action": "burn"})[0], 400)
        code, body = self.call("POST", "/attachments", {"action": "clear", "days": 0})
        self.assertEqual((code, body["deleted"], body["count"]), (200, 2, 0))

    def test_refused_from_another_page_and_while_a_task_runs(self):
        self.assertEqual(self.call("GET", "/attachments", origin="https://evil.example")[0], 403)
        self.assertEqual(self.call("POST", "/attachments", {"action": "clear", "days": 0},
                                   origin="https://evil.example")[0], 403)
        self.svc.open_jobs = lambda: 1
        self.assertEqual(self.call("POST", "/attachments", {"action": "clear", "days": 0})[0], 409)
        self.assertEqual(A.listing(self.cfg)["count"], 3)

    def test_deleting_a_conversation_can_delete_its_files(self):
        shared = put(self.out / "Attachments" / "shared.txt")
        C.append([{"role": "user", "content": f"Look\n[Attached file: {self.mine}]\n[Attached file: {shared}]"},
                  {"role": "assistant", "content": "Done."}])
        first = C.current()
        C.new()
        C.append([{"role": "user", "content": f"Again\n[Attached file: {shared}]"}, {"role": "assistant", "content": "Ok."}])
        code, body = self.call("POST", "/chats", {"action": "files", "id": first})
        self.assertEqual((code, [f["name"] for f in body["files"]]), (200, ["report.pdf"]))  # shared one is kept
        self.assertEqual([c["id"] for c in C.chats()].count(first), 1)  # asking changed nothing
        code, body = self.call("POST", "/chats", {"action": "delete", "id": first, "files": True})
        self.assertEqual(code, 200)
        self.assertFalse(self.mine.exists())
        self.assertTrue(shared.exists())
        second = C.current()
        C.new()
        code, body = self.call("POST", "/chats", {"action": "delete", "id": second})  # no "files": nothing else goes
        self.assertEqual(code, 200)
        self.assertTrue(shared.exists())

    def test_a_conversation_files_are_safe_in_the_odd_cases(self):
        C.append([{"role": "user", "content": f"See\n[Attached file: {self.outside}]\n[Attached file: {self.mine}]"},
                  {"role": "assistant", "content": "Ok."}])
        chat = C.current()
        C.new()
        code, body = self.call("POST", "/chats", {"action": "delete", "id": "ffffffffffff", "files": True})
        self.assertEqual(code, 404)  # no such chat: nothing deleted
        self.svc.open_jobs = lambda: 1
        code, body = self.call("POST", "/chats", {"action": "delete", "id": chat, "files": True})
        self.assertEqual(code, 409)  # even for a chat that is not open: a task may be reading the file
        self.assertTrue(self.mine.exists())
        self.svc.open_jobs = lambda: 0
        code, body = self.call("POST", "/chats", {"action": "delete", "id": chat, "files": True})
        self.assertEqual((code, body["files_deleted"], body["files_kept"]), (200, 1, 0))
        self.assertFalse(self.mine.exists())
        self.assertTrue(self.outside.exists())  # named in the chat, but not an attached file

    def test_an_upload_marks_only_a_new_or_empty_folder(self):
        shutil.rmtree(self.out / "Attachments")
        server.save_upload(self.cfg, "scan.pdf", b"test only")  # a new folder: Vaelon's
        self.assertTrue((self.out / "Attachments" / A.MARK).is_file())
        self.assertIn("scan.pdf", {r["name"] for r in A.listing(self.cfg)["files"]})

    def test_an_existing_folder_of_other_files_is_not_taken_over_until_the_owner_says_so(self):
        (self.out / "Attachments" / A.MARK).unlink()  # e.g. the owner's own folder in the output folder they chose
        server.save_upload(self.cfg, "scan.pdf", b"test only")
        self.assertFalse((self.out / "Attachments" / A.MARK).exists())
        code, body = self.call("GET", "/attachments")
        self.assertEqual(body["unmarked"], [{"path": str((self.out / "Attachments").resolve()), "count": 3, "auto": 0}])
        self.assertNotIn("report.pdf", {r["name"] for r in body["files"]})
        self.assertEqual(self.call("POST", "/attachments", {"action": "clear", "days": 0})[1]["deleted"], 1)  # company
        self.assertTrue(self.mine.exists())
        self.assertEqual(self.call("POST", "/attachments", {"action": "adopt", "path": str(self.top)})[0], 400)
        code, body = self.call("POST", "/attachments", {"action": "adopt", "path": body["unmarked"][0]["path"]})
        self.assertEqual((code, body["unmarked"]), (200, []))
        self.assertIn("report.pdf", {r["name"] for r in body["files"]})

    def test_a_file_named_after_a_long_text_still_belongs_to_its_conversation(self):
        C.wipe()
        named = lambda text: [{"role": "user", "content": f"{text}\n[Attached file: {self.mine}]"},  # noqa: E731
                              {"role": "assistant", "content": "ok"}]
        C.append(named("short"))
        first = C.current()
        for text in ("x" * 6000, "x" * (C.MAX_CHARS + 1)):  # whole, and over the limit of one message
            second = C.new()
            C.append(named(text))
            self.assertEqual(A.of_conversation(self.cfg, first), [])  # the other conversation still uses it
            C.delete(second)
        self.assertEqual([p.name for p in A.of_conversation(self.cfg, first)], ["report.pdf"])
        C.clear()
        C.append(named("x" * (C.MAX_CHARS + 1)))
        self.assertEqual([p.name for p in A.of_conversation(self.cfg, C.current())], ["report.pdf"])

    def test_a_file_a_bill_uses_is_never_deleted(self):
        B.add_bill("Test Power Co", 4520, "EUR", file=str(self.mine))  # "add this bill" with the PDF attached
        seen = A.listing(self.cfg)
        self.assertTrue(next(r for r in seen["files"] if r["name"] == "report.pdf")["in_use"])
        self.assertEqual(A.delete(self.cfg, [str(self.mine)]), {"deleted": 0, "refused": 1})
        self.assertEqual(A.clean(self.cfg, 0), 2)
        self.assertTrue(self.mine.exists())
        C.append([{"role": "user", "content": f"Add this bill\n[Attached file: {self.mine}]"},
                  {"role": "assistant", "content": "Added."}])
        self.assertEqual(A.of_conversation(self.cfg, C.current()), [])  # deleting the chat keeps the bill's file
        self.cfg.attachments_days = 7
        put(self.mine, age_days=30)
        self.assertEqual(A.auto_clean(self.cfg), 0)
        self.assertTrue(self.mine.exists())

    def test_a_company_bill_keeps_its_file_also_when_company_mode_is_off(self):
        company.enable("Owner One", "1234")
        acme = company.add_workspace("Acme Ltd")
        company.switch(acme["id"])
        B.add_bill("Test Supplier", 1200, "EUR", file=str(self.company))  # a company's bill, from its attachment
        company.switch(company.PERSONAL)
        company.disable("1234")  # the companies' data is kept for later
        self.assertTrue(next(r for r in A.listing(self.cfg)["files"] if r["name"] == "offer.docx")["in_use"])
        A.clean(self.cfg, 0)
        self.assertTrue(self.company.exists())
        self.assertEqual(A.listing(self.cfg)["kept"], 1)

    def test_nothing_is_deleted_when_the_money_records_cannot_be_read(self):
        B.add_bill("Test Power Co", 4520, "EUR")
        (config.HOME / B.FILE).write_text("damaged", "utf-8")
        self.assertTrue(A.listing(self.cfg)["records_unread"])
        self.assertEqual(A.delete(self.cfg, [str(self.mine)])["deleted"], 0)
        code, body = self.call("POST", "/attachments", {"action": "clear", "days": 0})
        self.assertEqual(code, 400)
        self.assertTrue(self.mine.exists() and self.company.exists() and self.colleague.exists())

    def test_a_colleague_cannot_list_or_delete(self):
        company.enable("Owner One", "1234")
        acme = company.add_workspace("Acme Ltd")
        mia = company.add_user("Mia Member", "member", "5555", [acme["id"]])
        company.sign_in(mia["id"], "5555")
        self.assertEqual(self.call("GET", "/attachments")[0], 403)
        self.assertEqual(self.call("POST", "/attachments", {"action": "clear", "days": 0})[0], 403)
        self.assertEqual(A.listing(self.cfg)["count"], 3)


if __name__ == "__main__":
    unittest.main()
