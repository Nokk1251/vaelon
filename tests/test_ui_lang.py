"""The interface language (#69): notifications follow Config.ui_lang, the examples menu is translated, and a few German
quick answers (the time, the date, demo data). Offline, a temporary data folder."""
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import bills as B, catalog_i18n, config, demo, fastpath, intents, settings, texts  # noqa: E402


class Texts(unittest.TestCase):
    def tearDown(self):
        texts.set_lang("en")

    def test_every_key_has_english_and_unknown_languages_fall_back(self):
        for key, row in texts.T.items():
            self.assertIn("en", row, key)
        texts.set_lang("xx")
        self.assertEqual(texts.lang(), "en")
        texts.set_lang("bg")
        self.assertEqual(texts.tr("day.today"), "днес")

    def test_the_fields_of_every_translation_match_english(self):
        import string

        def fields(s):
            return {f for _, f, _, _ in string.Formatter().parse(s) if f}

        for key, row in texts.T.items():
            for lang, text in row.items():
                self.assertEqual(fields(text), fields(row["en"]), f"{key} {lang}")

    def test_days(self):
        today = date(2026, 12, 2)
        texts.set_lang("de")
        self.assertEqual(texts.day(date(2026, 12, 3), today), "morgen")
        self.assertEqual(texts.day(date(2026, 12, 25), today), "25. Dezember")
        self.assertEqual(texts.day(date(2026, 12, 25), today, on=True), "am 25. Dezember")
        self.assertEqual(texts.day(date(2026, 12, 3), today, on=True), "morgen")
        self.assertEqual(texts.stage("proposal"), "Angebot")
        texts.set_lang("bg")
        self.assertEqual(texts.day(date(2027, 1, 5), today), "5 януари 2027")
        texts.set_lang("en")
        self.assertEqual(texts.day(date(2026, 12, 25), today), "25 December")


class Notifications(unittest.TestCase):
    def tearDown(self):
        texts.set_lang("en")

    def test_a_bill_reminder_in_the_interface_language(self):
        B.add_bill("Lang Test Power", 4520, "EUR", date(2026, 11, 20), remind=3)
        at = lambda d, h=10: datetime(2026, 11, d, h, 0)  # noqa: E731
        texts.set_lang("bg")
        before = B.fire_due(at(17), toast=False)
        self.assertEqual(len(before), 1)
        self.assertIn("с падеж", before[0])
        self.assertIn("45,20 евро", before[0])
        texts.set_lang("de")
        self.assertIn("HEUTE fällig", B.fire_due(at(20), toast=False)[0])
        texts.set_lang("en")
        self.assertIn("OVERDUE", B.fire_due(at(21), toast=False)[0])


class Setting(unittest.TestCase):
    def tearDown(self):
        texts.set_lang("en")

    def test_the_app_sets_the_language_and_nothing_else_is_accepted(self):
        cfg = config.Config.load()
        changed, problem = settings.apply(cfg, {"ui_lang": "bg"})
        self.assertEqual((changed, problem), (["ui_lang"], None))
        self.assertEqual(texts.lang(), "bg")
        self.assertEqual(config.Config.load().ui_lang, "bg")
        path = config.HOME / "config.json"
        before = path.stat().st_mtime_ns
        time.sleep(0.02)
        self.assertEqual(settings.apply(cfg, {"ui_lang": "bg"}), ([], None))  # the same again: no save, no journal line
        self.assertEqual(path.stat().st_mtime_ns, before)
        self.assertEqual(settings.apply(cfg, {"ui_lang": "ru"})[1], "unknown interface language")
        self.assertEqual(config.Config.load().ui_lang, "bg")


class Menu(unittest.TestCase):
    def test_examples_and_commands_follow_the_language(self):
        from vaelon import catalog

        ex, slash, groups = catalog_i18n.localize(catalog.EXAMPLES, catalog.SLASH, catalog.GROUP_TITLES, "de")
        self.assertIn("Wissen", ex)
        self.assertEqual(len(ex), len(catalog.EXAMPLES))
        self.assertEqual(dict(slash)["/menu"], "dieses Menü")
        self.assertEqual(groups["files"], "Dateien")
        ex, _, _ = catalog_i18n.localize(catalog.EXAMPLES, catalog.SLASH, catalog.GROUP_TITLES, "fr")
        self.assertIn("Knowledge", ex)  # no table: English

    def test_every_translated_section_has_as_many_examples_as_english(self):
        from vaelon import catalog

        for lang, table in catalog_i18n.EXAMPLES.items():
            for name, items in catalog.EXAMPLES.items():
                self.assertIn(name, table, f"{lang}: {name}")
                self.assertEqual(len(table[name][1]), len(items), f"{lang}: {name}")


class LongTexts(unittest.TestCase):
    """The longer texts the app shows from the core: the accountant's pack, the bank import, recurring invoices, the
    Settings banner, the library's skip reasons."""

    def tearDown(self):
        texts.set_lang("en")

    def test_the_accountants_pack(self):
        from vaelon import receipts as RX

        out = {"label": "November 2026", "counts": {"invoices": 2, "expenses": 5, "income": 1, "bills": 3, "files": 9},
               "folder": "C:/out/pack", "zip": "C:/out/pack.zip", "documents_only": True, "missing": ["a"]}
        english = RX.pack_text(out)
        self.assertTrue(english.startswith("The pack for November 2026 is ready: 2 invoice(s)"))
        self.assertIn(" (and C:/out/pack.zip). Nothing was sent", english)
        texts.set_lang("bg")
        self.assertTrue(RX.pack_text(out).startswith("Пакетът за ноември 2026 е готов: фактури 2"))
        texts.set_lang("de")
        said = RX.pack_text(out)
        self.assertIn("Das Paket für November 2026 ist fertig", said)
        self.assertIn("Dateien, die nicht hinzugefügt werden konnten: 1 - siehe", said)
        self.assertEqual(RX.pack_text(out, "en"), english)  # the chat tool: English for the model, whatever the app shows

    def test_the_bank_import_preview_in_german(self):
        from vaelon import bankcsv

        s = {"from": "2026-11-01", "to": "2026-11-30", "found": 4, "expenses": 3, "spent": {"EUR": 4520}, "income": 1,
             "received": {"EUR": 100000}, "bills": [], "invoices": [{"number": "0000000007", "client": "Test Client"}],
             "skipped": 2, "other": {}, "unread": 0}
        text = bankcsv.summary_text(s, False, False, de=True)
        self.assertTrue(text.startswith("Kontoauszug 2026-11-01 - 2026-11-30: 4 Buchungen."))
        self.assertIn("• bezahlte Ausgangsrechnungen: Nr. 0000000007 Test Client", text)
        self.assertTrue(text.endswith("Importieren?"))
        self.assertTrue(bankcsv.summary_text(s, False, False).startswith("Statement 2026-11-01"))  # English unchanged

    def test_recurring_and_the_settings_banner(self):
        from vaelon import recurring as R

        self.assertEqual(texts.tr("rec.busy"), R.BUSY)
        texts.set_lang("bg")
        self.assertTrue(texts.tr("rec.skipped", n=1, client="X", since="2026-10-01").startswith(
            "Нефактурирани по-стари периоди от плана за X: 1 (от 2026-10-01"))  # no "1 периода"
        self.assertEqual(texts.tr("day.today", "de"), "heute")  # a given language wins over the interface one
        texts.set_lang("de")
        self.assertTrue(texts.tr("rec.made", number="1", client="X", total="5.00 EUR",
                                 late=texts.tr("rec.late", period="2026-11-01")).startswith(
            "Ausgangsrechnung Nr. 1 für X: 5.00 EUR wurde vom wiederkehrenden Plan erstellt (sie hätte am"))
        before = list(config.ALERTS)
        config.ALERTS[:] = ["allowed_roots"]
        try:
            self.assertTrue(settings.warnings()[-1].startswith("Diese Sicherheitseinstellungen wurden in config.json"))
            texts.set_lang("en")
            self.assertIn("so the last trusted values are used: allowed_roots.", settings.warnings()[-1])
        finally:
            config.ALERTS[:] = before

    def test_why_a_library_file_was_skipped(self):
        from vaelon import library

        texts.set_lang("de")
        self.assertEqual(library._said("docs/a.pdf: too big"), "docs/a.pdf: zu groß")
        texts.set_lang("bg")
        self.assertEqual(library._said("b.txt: could not be read (OSError: boom)"),
                         "b.txt: не може да се прочете (OSError: boom)")
        self.assertEqual(library._said("c.txt: something new"), "c.txt: something new")
        self.assertEqual(library._said("Notes: May.pdf: too big"), "Notes: May.pdf: твърде голям")  # ": " in a name
        self.assertEqual(library._said("d.txt: could not be read (OSError: a network file)"),
                         "d.txt: не може да се прочете (OSError: файл в мрежата)")  # the reason inside, too
        texts.set_lang("en")
        self.assertEqual(library._said("docs/a.pdf: too big"), "docs/a.pdf: too big")


class German(unittest.TestCase):
    def test_time_and_date(self):
        t = time.strptime("2026-12-02 13:22", "%Y-%m-%d %H:%M")
        self.assertEqual(fastpath.try_answer("Wie spät ist es?", t), "Es ist 13:22 Uhr.")
        self.assertEqual(fastpath.try_answer("Welcher Tag ist heute?", t), "Heute ist Mittwoch, der 2. Dezember 2026.")
        self.assertIsNone(fastpath.try_answer("Wie spät ist mein Termin?", t))
        self.assertIsNone(fastpath.try_answer("Welcher Tag passt dir?", t))
        self.assertIsNone(fastpath.try_answer("Wie spät ist es in Tokio?", t))
        self.assertEqual(fastpath.try_answer("what time is it", t), "It is 13:22.")

    def test_demo_data_in_german(self):
        self.assertTrue(intents.DEMO_DE_RX.match("Lade Demodaten"))
        self.assertFalse(intents.DEMO_DE_RX.match("Lade die Demodaten meiner Firma"))
        self.assertTrue(intents.detect("Lade Demodaten").answer.startswith("Demodaten geladen"))
        self.assertTrue(intents.detect("Entferne die Demodaten").answer.startswith("Demodaten entfernt"))
        self.assertFalse(demo.present())


if __name__ == "__main__":
    unittest.main()
