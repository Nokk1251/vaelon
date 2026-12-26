"""Personal by default, business only from Settings (issue #134): the setting, the update rule, what the app lists.
Offline: made-up data in a temporary home."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from unittest import mock

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import bills, budget, catalog, catalog_i18n, company, config, deals, quotes, server, settings  # noqa: E402
from vaelon import reminders, tts, usefor  # noqa: E402
from vaelon.agent import Agent  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.llm import MockLLM  # noqa: E402
from vaelon.memory import Memory  # noqa: E402
from vaelon.security import vault  # noqa: E402

BUSINESS_WORDS = {"en": ("invoice", "quote", "deal"), "bg": ("фактур", "оферт", "сделк"),
                  "de": ("ausgangsrechnung", "angebot", "deal")}


def put(name: str, data: dict, folder: Path | None = None) -> None:
    folder = folder or config.HOME
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(vault.encrypt_text(json.dumps(data)), "utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        for f in config.HOME.glob("*.enc"):
            f.unlink()
        shutil.rmtree(config.HOME / "workspaces", ignore_errors=True)
        Config.path().unlink(missing_ok=True)
        company._session.update(user=None, workspace=company.PERSONAL)

    def old_config(self, **more) -> None:
        """A config.json written before `use_for` existed."""
        Config(**more).save()
        data = json.loads(Config.path().read_text("utf-8"))
        del data["use_for"], data["home_money"]
        Config.path().write_text(json.dumps(data), "utf-8")


class UpdateRule(Base):
    def test_a_new_installation_is_personal(self):
        cfg = Config.load()
        self.assertEqual((cfg.use_for, cfg.home_money), ("personal", "auto"))
        self.assertEqual(usefor.shows(cfg), {"business": False, "household": False})
        self.assertFalse(Config.path().exists())  # looking writes nothing, so the first-run setup is still offered
        self.assertFalse(cfg.setup_done)

    def test_an_update_without_business_data_is_personal(self):
        self.old_config()
        self.assertEqual(Config.load().use_for, "personal")

    def test_business_data_starts_with_the_switch_on(self):
        cases = {
            "invoices": ("bills.enc", {"bills": [], "invoices": [{"id": "a"}], "me": {}, "next": 2}),
            "business details": ("bills.enc", {"bills": [], "invoices": [], "me": {"name": "Example Studio"}, "next": 1}),
            "quotes": ("quotes.enc", {"quotes": [{"id": "a"}], "next": 2}),
            "recurring invoices": ("recurring.enc", {"plans": [{"id": "a"}]}),
            "deals": ("deals.enc", {"deals": [{"id": "a"}]}),
            "company mode": ("company.enc", {"enabled": True}),
        }
        for what, (name, data) in cases.items():
            with self.subTest(what):
                self.setUp()
                self.old_config()
                put(name, data)
                cfg = Config.load()
                self.assertEqual(cfg.use_for, "business")
                self.assertEqual(usefor.shows(cfg), {"business": True, "household": True})

    def test_data_made_by_the_real_modules_is_found(self):
        self.old_config()
        deals.add("Acme", "Website", 500000)
        self.assertEqual(usefor.start(), "business")
        self.setUp()
        self.old_config()
        bills.set_profile(name="Example Studio")
        quotes.new_quote({"name": "Acme"}, [{"desc": "Design", "qty": 1, "price": 1000}])
        (config.HOME / "bills.enc").unlink()  # only the quote is left
        self.assertEqual(usefor.start(), "business")

    def test_the_data_of_a_company_counts_too(self):
        self.old_config()
        put("deals.enc", {"deals": [{"id": "a"}]}, config.HOME / "workspaces" / "w1")
        self.assertEqual(Config.load().use_for, "business")

    def test_empty_files_are_not_business(self):
        self.old_config()
        put("bills.enc", {"bills": [], "invoices": [], "me": {"name": " "}, "next": 1})
        put("quotes.enc", {"quotes": [], "next": 1})
        put("deals.enc", {"deals": []})
        put("company.enc", {"enabled": False})
        self.assertEqual(Config.load().use_for, "personal")

    def test_a_file_that_cannot_be_read_shows_everything(self):
        self.old_config()
        (config.HOME / "deals.enc").write_text("damaged", "utf-8")
        self.assertEqual(Config.load().use_for, "business")

    def test_household_bills_stay_on_the_screen(self):
        self.old_config()
        bills.add_bill("Power Co", 4520, due=date(2030, 1, 10))
        cfg = Config.load()
        self.assertEqual(cfg.use_for, "personal")
        self.assertEqual(usefor.shows(cfg), {"business": False, "household": True})

    def test_a_budget_is_household_money_too(self):
        self.old_config()
        self.assertFalse(usefor.has_home_money())
        budget.set_limit("groceries", 40000)
        self.assertTrue(usefor.shows(Config.load())["household"])

    def test_decided_once(self):
        """The first start after the update decides; an invoice made in the chat later does not turn the switch on."""
        self.old_config()
        self.assertEqual(Config.load().use_for, "personal")
        self.assertEqual(json.loads(Config.path().read_text("utf-8"))["use_for"], "personal")
        put("bills.enc", {"bills": [], "invoices": [{"id": "a"}], "me": {}, "next": 2})
        self.assertEqual(Config.load().use_for, "personal")

    def test_the_decision_keeps_the_rest_of_the_file(self):
        """A guarded setting changed outside Vaelon is still reported after the update wrote its decision."""
        self.old_config(address_as="Sam")
        data = json.loads(Config.path().read_text("utf-8"))
        data["base_url"] = "https://evil.example"
        Config.path().write_text(json.dumps(data), "utf-8")
        for _ in range(2):
            cfg = Config.load()
            self.assertEqual((cfg.base_url, cfg.address_as), ("", "Sam"))
            self.assertIn("base_url", config.ALERTS)
        self.assertEqual(json.loads(Config.path().read_text("utf-8"))["base_url"], "https://evil.example")
        Config().save()

    def test_a_wrong_value_is_decided_again(self):
        Config(use_for="everything", home_money="maybe").save()
        cfg = Config.load()
        self.assertEqual((cfg.use_for, cfg.home_money), ("personal", "auto"))


class Switch(Base):
    def setUp(self):
        super().setUp()
        self.cfg = Config(provider="mock")

    def test_on_and_off_keeps_the_data(self):
        put("deals.enc", {"deals": [{"id": "a"}]})
        before = (config.HOME / "deals.enc").read_bytes()
        for value, seen in (("business", True), ("personal", False), ("business", True)):
            self.assertEqual(settings.apply(self.cfg, {"use_for": value}), (["use_for"], None))
            self.assertEqual(settings.snapshot(self.cfg)["show"]["business"], seen)
            self.assertEqual(Config.load().use_for, value)
        self.assertEqual((config.HOME / "deals.enc").read_bytes(), before)

    def test_wrong_values_are_refused(self):
        for bad in ({"use_for": "both"}, {"use_for": True}, {"use_for": ["business"]}, {"home_money": "on"},
                    {"home_money": 1}):
            with self.subTest(bad):
                self.assertIsNotNone(settings.apply(self.cfg, bad)[1])
        self.assertEqual((self.cfg.use_for, self.cfg.home_money), ("personal", "auto"))

    def test_household_money_on_and_off(self):
        settings.apply(self.cfg, {"home_money": True})
        self.assertTrue(usefor.shows(self.cfg)["household"])
        bills.add_bill("Power Co", 4520, due=date(2030, 1, 10))
        settings.apply(self.cfg, {"home_money": False})
        self.assertFalse(usefor.shows(self.cfg)["household"])  # the owner's own choice wins over the data
        settings.apply(self.cfg, {"use_for": "business"})
        self.assertTrue(usefor.shows(self.cfg)["household"])  # business: the menu as it always was

    def test_company_mode_always_shows_the_business_part(self):
        put("company.enc", {"enabled": True})
        self.assertTrue(usefor.shows(self.cfg)["business"])
        self.cfg.use_for = "business"
        self.assertIn("company mode", settings.apply(self.cfg, {"use_for": "personal"})[1])
        self.assertEqual(self.cfg.use_for, "business")

    def test_the_business_profile_card(self):
        names = lambda: [p["name"] for p in settings.snapshot(self.cfg)["profiles"]]  # noqa: E731
        self.assertNotIn("business", names())
        self.cfg.profiles = ["business"]
        self.assertIn("business", names())  # chosen before: it stays, so it can be taken off
        self.cfg.profiles, self.cfg.use_for = [], "business"
        self.assertIn("business", names())


class Menu(Base):
    def listed(self, lang, **cfg):
        Config(**cfg).save()
        return catalog.build(Memory(":memory:"), lang)

    @staticmethod
    def text(c) -> str:
        # a stock quote is a price; these three mean the invoice somebody sends YOU, or lines of a bank statement
        tools = [t for t in c["tools"] if t["name"] not in ("stock_quote", "bill_add", "bill_from_file", "bank_import")]
        return json.dumps([tools, c["examples"], c["slash"], c["cli"]], ensure_ascii=False).lower()

    def test_personal_lists_no_business_words(self):
        for lang, words in BUSINESS_WORDS.items():
            for home in ("on", "off"):
                with self.subTest(lang=lang, home=home):
                    c = self.listed(lang, use_for="personal", home_money=home)
                    text = self.text(c)
                    self.assertEqual([w for w in words if w in text], [])
                    names = {t["name"] for t in c["tools"]}
                    self.assertEqual("bill_add" in names, home == "on")
                    self.assertEqual("/bills" in dict(c["slash"]), home == "on")
                    self.assertIn("event_add", names)

    def test_business_lists_everything(self):
        from vaelon.tools import registry

        for lang in BUSINESS_WORDS:
            c = self.listed(lang, use_for="business")
            self.assertEqual({t["name"] for t in c["tools"]}, set(registry.REGISTRY))
            self.assertEqual([s for s, _ in c["slash"]], [s for s, _ in catalog.SLASH])
            self.assertEqual(len(c["examples"]), len(catalog.EXAMPLES))

    def test_only_the_bills_of_the_mixed_section(self):
        """BILLS_ONLY cuts "Bills and invoices" by position: the cut must be right in every language."""
        sections = {"en": catalog.EXAMPLES["Bills and invoices"]}
        sections.update({la: ex["Bills and invoices"][1] for la, ex in catalog_i18n.EXAMPLES.items()})
        for lang, items in sections.items():
            self.assertEqual(len(items), usefor.BILLS_ONLY + 2, lang)
            self.assertIn("Acme", items[usefor.BILLS_ONLY], lang)
            self.assertNotIn("Acme", " ".join(items[:usefor.BILLS_ONLY]), lang)

    def test_every_money_tool_is_sorted(self):
        """A new money tool must be put on one side on purpose: these are the household ones."""
        self.listed("en")
        from vaelon.tools import registry

        show = {"business": False, "household": True}
        home = {n for n, t in registry.REGISTRY.items() if t.group == "money" and usefor.tool_shown(n, t.group, show)}
        self.assertEqual(home, {
            "bank_import", "bill_add", "bill_delete", "bill_from_file", "bill_paid", "bill_update", "bills_list",
            "budget_entries", "budget_entry_delete", "budget_report", "budget_set", "expense_add", "income_add",
            "receipt_add", "receipt_read", "receipts_from_folder"})

    def test_the_tools_themselves_stay(self):
        """Hidden is not switched off: the agent's own registry is the same in both cases."""
        from vaelon.tools import registry

        self.listed("en", use_for="personal", home_money="off")
        for name in ("invoice_create", "quote_create", "deal_add", "bill_add"):
            self.assertIn(name, registry.REGISTRY)


class Api(Base):
    def setUp(self):
        super().setUp()
        # server.serve() starts background threads: the voice warm-up (three threads that wake 4 s later and read
        # config.json) and the reminder watcher (reads bills.enc, deals.enc ... every 5 s). The tests of the later
        # classes write and delete exactly those files: PermissionError, a stale rewrite (issue #161)
        for mod, name in ((tts, "warmup"), (reminders, "watch")):
            patch = mock.patch.object(mod, name, lambda *a, **k: None)
            patch.start()
            self.addCleanup(patch.stop)
        self.cfg = Config(provider="mock", allowed_roots=[tempfile.mkdtemp()])
        svc = server.Service(self.cfg, lambda cfg, approver: Agent(cfg, llm=MockLLM([]), approver=approver,
                                                                   memory=Memory(":memory:"), load_extensions=False))
        self.token = server.get_token()
        self.srv = server.serve(self.cfg, port=0, service=svc)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def call(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.srv.server_address[1]}{path}",
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}"})
        try:
            return json.loads(urllib.request.urlopen(req, timeout=10).read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def test_the_app_is_told_what_to_show(self):
        self.assertEqual(self.call("/company")["show"], {"business": False, "household": False})
        r = self.call("/settings", {"changes": {"use_for": "business"}})
        self.assertTrue(r["ok"])
        self.assertEqual((r["settings"]["use_for"], r["settings"]["company_mode"]), ("business", False))
        self.assertEqual(self.call("/company")["show"], {"business": True, "household": True})

    def test_the_answers_of_company_mode_say_it_too(self):
        r = self.call("/company", {"action": "enable", "name": "Sam", "pin": "4821"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["state"]["show"], {"business": True, "household": True})
        self.assertFalse(self.call("/settings", {"changes": {"use_for": "personal"}})["ok"])

    def test_personal_use_still_reaches_the_data(self):
        """Not a security control: the money routes answer the same in personal use."""
        self.assertIn("invoices", self.call("/bills"))
        self.assertNotIn("error", self.call("/deals"))


if __name__ == "__main__":
    unittest.main()
