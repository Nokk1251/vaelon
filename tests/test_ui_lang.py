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
        mine = lambda said: [s for s in said if "Lang Test Power" in s]  # noqa: E731 - other tests add bills too
        texts.set_lang("bg")
        before = mine(B.fire_due(at(17), toast=False))
        self.assertEqual(len(before), 1)
        self.assertIn("с падеж", before[0])
        self.assertIn("45,20 евро", before[0])
        texts.set_lang("de")
        self.assertIn("HEUTE fällig", mine(B.fire_due(at(20), toast=False))[0])
        texts.set_lang("en")
        self.assertIn("OVERDUE", mine(B.fire_due(at(21), toast=False))[0])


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


class LastTexts(unittest.TestCase):
    """The last English bits of #69: German money, the "(N more documents)" label, integrity details, Live errors."""

    def tearDown(self):
        texts.set_lang("en")

    def test_money_in_german(self):
        self.assertEqual(B.money(123456, "EUR", de=True), "1.234,56 €")
        self.assertEqual(B.money(-500, "EUR", de=True), "-5,00 €")
        self.assertEqual(B.money(4520, "USD", de=True), "45,20 USD")
        self.assertEqual(B.money(123456), "1,234.56 EUR")  # English and Bulgarian unchanged
        self.assertEqual(B.money(123456, "EUR", True), "1 234,56 евро")
        self.assertEqual(B.totals_text({"EUR": 4520}, False, True), "45,20 €")
        for lang, said in (("en", "45.20 EUR"), ("bg", "45,20 евро"), ("de", "45,20 €")):
            texts.set_lang(lang)
            self.assertEqual(B.money_ui(4520), said)

    def test_german_money_in_the_bank_preview_and_a_bill_reminder(self):
        from vaelon import bankcsv

        s = {"from": "2026-11-01", "to": "2026-11-30", "found": 1, "expenses": 1, "spent": {"EUR": 4520}, "income": 0,
             "received": {}, "bills": [{"vendor": "Test Power", "amount": 1000, "currency": "EUR"}], "invoices": [],
             "skipped": 0, "other": {}, "unread": 0}
        text = bankcsv.summary_text(s, False, False, de=True)
        self.assertIn("• Ausgaben: 1 (45,20 €)", text)
        self.assertIn("Test Power 10,00 €", text)
        self.assertIn("• money out: 1 (45.20 EUR)", bankcsv.summary_text(s, False, False))  # English: as before
        bill = B.add_bill("Lang Money Power", 4520, "EUR", date(2026, 10, 20), remind=3)  # not the month Notifications uses
        try:
            texts.set_lang("de")
            said = [s for s in B.fire_due(datetime(2026, 10, 17, 10, 0), toast=False) if "Lang Money Power" in s]
            self.assertEqual(len(said), 1)
            self.assertIn("45,20 €", said[0])
        finally:
            B.delete_bill(bill["id"])

    def test_a_budget_warning_in_german(self):
        from vaelon import budget as BU

        BU.set_limit("groceries", 100000)
        BU.add("expense", 123456, "EUR", "groceries", "lang test", date(2026, 9, 3))
        said = BU.warning("groceries", False, on="2026-09-03", de=True)
        self.assertIn("(1.234,56 € von 1.000,00 €)", said)
        self.assertIn("(1,234.56 EUR of 1,000.00 EUR)", BU.warning("groceries", False, on="2026-09-03"))

    def test_the_more_documents_label(self):
        from vaelon import library

        line = "(7 more documents): not read - at most 200 documents per folder"
        texts.set_lang("bg")
        self.assertEqual(library._said(line), "(още документи: 7): не са прочетени - най-много 200 документа в папка")
        texts.set_lang("de")
        self.assertEqual(library._said(line), "(weitere Dokumente: 7): nicht gelesen - höchstens 200 Dokumente pro Ordner")
        self.assertEqual(library._said("(7 more documents).txt: too big"), "(7 more documents).txt: zu groß")  # a name
        self.assertEqual(library._said("(3 more documents): x.pdf: too big"),  # a name on macOS / Linux, too
                         "(3 more documents): x.pdf: zu groß")
        texts.set_lang("en")
        self.assertEqual(library._said(line), line)

    def test_integrity_details_in_the_settings_banner(self):
        from vaelon import server

        before = dict(server.INTEGRITY)
        server.INTEGRITY.update(ok=False, problems=["modified: src/vaelon/agent.py", "new file: src/vaelon/x.py"])
        try:
            texts.set_lang("de")
            self.assertIn("geändert: src/vaelon/agent.py; neue Datei: src/vaelon/x.py", settings.warnings()[0])
            texts.set_lang("en")
            self.assertIn("modified: src/vaelon/agent.py; new file: src/vaelon/x.py", settings.warnings()[0])
            texts.set_lang("bg")
            server.INTEGRITY["problems"] = ["missing: src/vaelon/y.py",
                                            "the integrity manifest itself was modified (signature invalid)"]
            self.assertIn("липсва: src/vaelon/y.py; самият списък за цялост е променен (подписът не е валиден)",
                          settings.warnings()[0])
        finally:
            server.INTEGRITY.clear()
            server.INTEGRITY.update(before)

    def test_live_errors(self):
        import json

        from vaelon import live

        texts.set_lang("bg")
        self.assertEqual(json.loads(live._error("Vaelon was locked - Live stopped.")),
                         {"type": "error", "text": "Vaelon беше заключен - гласът на живо спря."})
        texts.set_lang("de")
        self.assertEqual(json.loads(live._error("Live stopped: boom"))["text"], "Live wurde beendet: boom")
        key = "made-up-test-key-1234"
        said = live._error("Live stopped: " + f"401 for {key}".replace(key, "<key>"))  # as live.py sends it
        self.assertNotIn(key, said)
        self.assertEqual(json.loads(said)["text"], "Live wurde beendet: 401 for <key>")
        texts.set_lang("en")
        self.assertEqual(json.loads(live._error("Live stopped: boom"))["text"], "Live stopped: boom")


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
