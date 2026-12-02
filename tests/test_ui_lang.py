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
