"""Company mode (#103): a colleague may open the files their own tasks made - also after the app restarts - and
nobody else may. Offline, temporary data and output folders, made-up names; nothing touches the network or the screen."""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
HOME = Path(os.environ["VAELON_HOME"])
OUT = Path(tempfile.mkdtemp())
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)

from vaelon import company  # noqa: E402
from vaelon import receipts as RX  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.tools import create, registry  # noqa: E402

registry.load_builtin()

# A second Python process on the same data folder = the app after a restart: nothing kept in memory survives.
RESTARTED = """
import sys
sys.path.insert(0, sys.argv[1])
from vaelon import company, receipts
from vaelon.config import Config
cfg = Config(provider="mock", output_dir=sys.argv[2], allowed_roots=[sys.argv[2]])
for uid, pin in (sys.argv[5], "4444"), (sys.argv[6], "4444"), (sys.argv[7], "1234"):
    company.sign_out()
    company.sign_in(uid, pin)
    company.switch(sys.argv[4])
    print(uid, receipts.may_read(cfg, sys.argv[3]))
"""


class MadeFiles(unittest.TestCase):
    made = None

    def setUp(self):
        self.cfg = Config(provider="mock", output_dir=str(OUT), allowed_roots=[str(OUT)])
        company.enable("Owner One", "1234")
        self.owner = company.owner_id()
        self.addCleanup(self.off)  # runs even when setUp or the test fails: company mode never stays on
        if MadeFiles.made is None:  # people and companies outlive "disable": made once for every test
            ws = company.add_workspace("Acme Test")
            other = company.add_workspace("Beta Test")
            MadeFiles.made = (ws["id"], other["id"], {
                "a": company.add_user("Alex Test", "sales", "4444", [ws["id"], other["id"]])["id"],
                "b": company.add_user("Bo Test", "member", "4444", [ws["id"]])["id"]})
        self.ws, self.other, self.ids = MadeFiles.made
        company.switch(self.ws)

    def off(self):  # company mode OFF again, or later tests in this process are "locked"
        company.unbind()
        company.sign_out()
        try:
            company.sign_in(self.owner, "1234")
        finally:
            if company.enabled():
                company.disable("1234")

    def as_(self, who, ws=None):
        company.sign_out()
        company.sign_in(self.owner if who == "owner" else self.ids[who], "1234" if who == "owner" else "4444")
        company.switch(ws or self.ws)

    def make(self, title="Notes"):
        ctx = registry.Ctx(self.cfg, approver=lambda r: True)
        ctx.extra["emit"] = lambda k, v: None
        out = create.create_document(ctx, title, "hello", "md")
        return out.split("created ")[1].split(" (")[0]

    def kept(self, who):
        return company._load_made().get(self.ids.get(who, who), {}).get(self.ws, [])

    def test_still_theirs_after_a_restart_and_nobody_elses(self):
        self.as_("a")
        doc = self.make("Offer draft")
        self.assertTrue(RX.may_read(self.cfg, doc))
        run = subprocess.run([sys.executable, "-I", "-c", RESTARTED, SRC, str(OUT), doc, self.ws,
                              self.ids["a"], self.ids["b"], self.owner],
                             capture_output=True, text=True, timeout=120, env={**os.environ})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.split(), [self.ids["a"], "True", self.ids["b"], "False", self.owner, "True"])

    def test_kept_encrypted_per_person_and_company(self):
        self.as_("a")
        doc = self.make("Plan")
        for f in (company.MADE_FILE, company.FILE):
            self.assertNotIn(Path(doc).stem.encode(), (HOME / f).read_bytes())
        self.assertTrue(company.made_by(self.ids["a"], self.ws, doc))
        self.assertFalse(company.made_by(self.ids["a"], self.other, doc))  # another company of the same person
        self.assertFalse(company.made_by(self.ids["b"], self.ws, doc))
        self.as_("b")
        self.assertFalse(RX.may_read(self.cfg, doc))
        self.as_("owner")
        self.assertTrue(RX.may_read(self.cfg, doc))
        self.assertTrue(company.made_by(self.ids["a"], self.ws, doc))  # the owner's reading changes nothing

    def test_the_newest_are_kept(self):
        self.as_("a")
        with mock.patch.object(company, "MADE_MAX", 3):
            docs = [self.make(f"Batch {n}") for n in range(4)]
        self.assertEqual(len(self.kept("a")), 3)
        self.assertFalse(RX.may_read(self.cfg, docs[0]))  # the oldest made way
        self.assertTrue(all(RX.may_read(self.cfg, d) for d in docs[1:]))

    def test_a_name_used_again_is_not_theirs(self):
        self.as_("a")
        doc = self.make("Shared name")
        Path(doc).unlink()  # deleted (by undo, or by hand)
        self.as_("owner")
        again = self.make("Shared name")  # Vaelon's own document tool picks the free name again
        self.assertEqual(Path(again).resolve(), Path(doc).resolve())
        self.as_("a")
        self.assertFalse(RX.may_read(self.cfg, again))
        Path(again).unlink()
        self.as_("owner")  # another tool (fs_write) writes there
        ctx = registry.Ctx(self.cfg, approver=lambda r: True)
        self.assertNotIn("ERROR", registry.execute(ctx, "fs_write", {"path": doc, "content": "private"}))
        self.as_("a")
        self.assertFalse(RX.may_read(self.cfg, doc))
        Path(doc).unlink()
        mine = self.make("Shared name")  # A's own again; then someone writes INTO it: no longer what A's task made
        self.assertTrue(RX.may_read(self.cfg, mine))
        self.as_("owner")
        self.assertNotIn("ERROR", registry.execute(ctx, "fs_write", {"path": mine, "content": "owner's text now"}))
        self.as_("a")
        self.assertFalse(RX.may_read(self.cfg, mine))
        Path(mine).unlink()
        Path(doc).write_text("put there by hand", "utf-8")
        self.assertFalse(RX.may_read(self.cfg, doc))
        Path(doc).unlink()
        self.as_("b")
        third = self.make("Shared name")
        self.assertTrue(RX.may_read(self.cfg, third))
        self.as_("a")
        self.assertFalse(RX.may_read(self.cfg, third))

    def test_damaged_or_unreadable_data_grants_nothing(self):
        self.as_("a")
        doc = self.make("Fragile")
        good = company._file_id(doc)
        a, ws = self.ids["a"], self.ws
        path, ino, changed = good
        company._store_made({a: {ws: [good]}})
        self.assertTrue(RX.may_read(self.cfg, doc))  # the right shape grants; every wrong one below does not
        for junk in ("x", [good], {a: good}, {a: {ws: good}}, {a: {ws: path}}, {a: {ws: [path]}},
                     {a: {ws: [[path, ino]]}}, {a: {ws: [[path, True, changed]]}}, {a: {ws: [[path, str(ino), changed]]}},
                     {a: {ws: [[path, 0, changed]]}}, {a: {ws: [[path, ino, float(changed)]]}},
                     {a: {ws: [[path, ino + 1, changed]]}},  # another file at that path
                     {a: {ws: [[path, ino, changed + 1]]}}):  # the same id given again (ext4, FAT), another file
            company._store_made(junk)
            self.assertFalse(RX.may_read(self.cfg, doc), junk)
        again = self.make("Fragile again")  # a list with wrong entries is cleaned, not a crash
        self.assertTrue(RX.may_read(self.cfg, again))
        self.assertFalse(RX.may_read(self.cfg, doc))
        made = HOME / company.MADE_FILE
        made.write_text("not encrypted data", "utf-8")
        self.assertFalse(RX.may_read(self.cfg, again))  # damaged: nothing granted, and only reading moves nothing
        self.assertEqual(made.read_text("utf-8"), "not encrypted data")
        third = self.make("Fragile third")  # the next write moves the damaged list aside and starts a new one
        self.assertEqual(made.with_suffix(".bad").read_text("utf-8"), "not encrypted data")
        self.assertTrue(RX.may_read(self.cfg, third))
        self.assertFalse(RX.may_read(self.cfg, again))
        made.with_suffix(".bad").unlink()
        with mock.patch.object(company, "_read_made", side_effect=PermissionError("locked")):
            RX.note_made(self.make("Fragile fourth"))  # locked (not damaged): nothing kept, nothing moved, no error
        self.assertFalse(made.with_suffix(".bad").exists())
        with mock.patch.object(company.vault, "decrypt_text", side_effect=RuntimeError("no crypto library")):
            RX.note_made(self.make("Fragile fifth"))  # an error that is not damage: the list is kept as it is
        self.assertFalse(made.with_suffix(".bad").exists())
        self.assertTrue(RX.may_read(self.cfg, third))
        enc = HOME / company.FILE
        saved = enc.read_bytes()
        try:
            enc.write_text("not encrypted data", "utf-8")  # the company data itself: company mode locks shut
            RX.note_made(again)
            self.assertFalse(RX.may_read(self.cfg, again))
        finally:
            enc.write_bytes(saved)

    def test_two_tasks_at_once_keep_both(self):
        self.as_("a")
        docs = [OUT / f"parallel {n}.md" for n in range(2)]
        for d in docs:
            d.write_text("x", "utf-8")

        def task(path):
            company.bind(self.ids["a"], self.ws)
            try:
                for _ in range(10):
                    company.remember_made(path)
            finally:
                company.unbind()
        threads = [threading.Thread(target=task, args=(d,)) for d in docs]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertTrue(all(company.made_by(self.ids["a"], self.ws, d) for d in docs))
        self.assertEqual(len([f for f in self.kept("a") if "parallel" in f[0]]), 2)  # each once, newest last

    def test_nobody_signed_in_reads_nothing(self):
        self.as_("a")
        doc = self.make("Locked")
        company.sign_out()
        self.assertFalse(RX.may_read(self.cfg, doc))

    def test_a_removed_person_loses_the_list(self):
        uid = company.add_user("Cy Test", "viewer", "4444", [self.ws])["id"]
        company.sign_out()
        company.sign_in(uid, "4444")
        company.switch(self.ws)
        self.make("Leaving")
        self.assertIn(uid, company._load_made())
        self.as_("owner")
        company.remove_user(uid)
        self.assertNotIn(uid, company._load_made())

    def test_the_owner_and_company_mode_off_keep_nothing(self):
        before = company._load_made()
        self.as_("owner")
        self.make("Owner note")
        company.disable("1234")
        self.make("Personal note")
        self.assertEqual(company._load_made(), before)


if __name__ == "__main__":
    unittest.main()
