"""A saved record holds what the person said, not what a model made up (#168): days, amounts, repeats, places; the time
after a date; the name of a bill; a long answer that opens with a false "added". A stand-in model, no network."""
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("VAELON_HOME", tempfile.mkdtemp(prefix="vaelon-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vaelon import agenda, bills, budget, claims, evolution, given, intents, reminders  # noqa: E402
from vaelon.agent import CALL_NOW, Agent  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.tools import registry  # noqa: E402

registry.load_builtin()
SUNDAY = date(2026, 12, 27)
TODAY, YESTERDAY = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()


def call(tool, **args):
    return json.dumps({"action": tool, "args": args}, ensure_ascii=False)


def say(text):
    return json.dumps({"action": "none", "answer": text}, ensure_ascii=False)


class Local:
    """A stand-in for a local model: replies from a list and notes what it was sent."""
    supports_schema = True

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def chat(self, messages, **kw):
        self.seen.append([dict(m) for m in messages])
        return self.replies.pop(0) if self.replies else say("Nothing more.")

    def chat_stream(self, messages, **kw):
        text = self.chat(messages, **kw)
        for i in range(0, len(text), 7):
            yield text[i:i + 7]


class Base(unittest.TestCase):
    def setUp(self):
        for store in (bills, budget):
            store.restore_all({**store.snapshot(), **{k: [] for k, v in store.snapshot().items() if isinstance(v, list)}})
        self.cards = []

    def go(self, request, *replies, history=()):
        self.llm, self.shown = Local(*replies), []
        cfg = Config()
        cfg.auto_learn = False

        def event(kind, data=""):
            if kind == "token":
                self.shown.append(data)
            elif kind == "reset":
                self.shown.clear()

        a = Agent(cfg, self.llm, approver=lambda r: self.cards.append(r) or True, load_extensions=False)
        a.history += [{"role": r, "content": t} for r, t in history]
        out = a.run(request, on_event=event)
        self.assertEqual("".join(self.shown).strip(), out.strip())  # what was read on the way is the answer
        return out

    def expense(self):
        self.assertEqual(len(budget.load()["entries"]), 1)
        return budget.load()["entries"][0]

    def bill(self):
        self.assertEqual(len(bills.load()["bills"]), 1)
        return bills.load()["bills"][0]


class Saved(Base):
    """Through the whole agent: the model invents, the record does not."""

    def test_no_date_means_today(self):
        for request, note, clean in (("Add an expense of 12.50 EUR for lunch", "Lunch at a café", "Lunch"),
                                     ("Добави разход 12.50 EUR за обяд", "Обяд в офиса", "Обяд"),
                                     ("Trage eine Ausgabe von 12.50 EUR für das Mittagessen ein", "Midday meal", "Mittagessen")):
            with self.subTest(request):
                self.setUp()
                self.go(request, call("expense_add", amount="12.50 EUR", note=note, date="2023-10-05"), say("Added."))
                e = self.expense()
                self.assertEqual((e["date"], e["amount"], e["note"]), (TODAY, 1250, clean))

    def test_yesterday_is_worked_out_by_code(self):
        for request in ("Add an expense of 8.40 EUR for coffee yesterday", "Добави разход 8.40 EUR за кафе от вчера",
                        "Trage eine Ausgabe von 8.40 EUR für Kaffee gestern ein"):
            for wrong in ("yesterday", "2023-10-05", ""):
                with self.subTest(request, wrong=wrong):
                    self.setUp()
                    self.go(request, call("expense_add", amount="8.40", date=wrong), say("Added."))
                    self.assertEqual(self.expense()["date"], YESTERDAY)

    def test_without_an_amount_the_person_is_asked(self):
        for request, start in (("Add an expense for lunch", "What is the amount?"), ("Добави разход за обяд", "Каква е сумата?"),
                               ("Trage eine Ausgabe für das Mittagessen ein", "Wie hoch ist der Betrag?")):
            with self.subTest(request):
                out = self.go(request, call("expense_add", amount="12.50 EUR", date="2023-10-05"), say("Added 12.50 EUR."))
                self.assertTrue(out.startswith(start), out)
                self.assertEqual(budget.load()["entries"], [])
                self.assertEqual(len(self.llm.seen), 1)  # asked by code: no second round with the model

    def test_the_answer_to_the_question_is_enough(self):
        self.go("12.50 EUR", call("expense_add", amount="12.50 EUR", note="lunch"), say("Added."),
                history=[("user", "Add an expense for lunch"), ("assistant", "What is the amount?")])
        self.assertEqual((self.expense()["amount"], self.expense()["note"]), (1250, "lunch"))

    def test_a_bill_gets_no_made_up_details(self):
        for request in ("Add a water bill of 22.22 EUR", "Моля те, въведи ми 22.22 EUR за вода като сметка",
                        "Füge eine Wasserrechnung über 22.22 EUR hinzu"):
            with self.subTest(request):
                self.setUp()
                self.go(request, call("bill_add", vendor="Water", amount="22.22 EUR", due="25.11", number="W20231015",
                                      notes="Apartment 4B", repeat="monthly", remind="no"), say("Added."))
                b = self.bill()
                self.assertEqual((b["amount"], b["due"], b["number"], b["notes"], b["repeat"], b["remind"]), (2222, "", "", "", "", 3))

    def test_what_was_said_stays(self):
        for request in ("Add an internet bill of 33.33 EUR, number A-77, due on 22 February 2030, every month",
                        "Моля, въведи 33.33 EUR за интернет като сметка номер A-77 с падеж 22 февруари 2030, всеки месец",
                        "Füge eine Internetrechnung über 33.33 EUR hinzu, Nummer A-77, fällig am 22. Februar 2030, jeden Monat"):
            with self.subTest(request):
                self.setUp()
                self.go(request, call("bill_add", vendor="Internet", amount="33.33 EUR", due="2030-02-22", number="A-77",
                                      repeat="monthly"), say("Added."))
                b = self.bill()
                self.assertEqual((b["due"], b["number"], b["repeat"]), ("2030-02-22", "A-77", "monthly"))

    def test_the_model_reads_what_was_left_out(self):
        self.go("Add a water bill of 22.22 EUR", call("bill_add", vendor="Water", amount="22.22", repeat="monthly", due="2023-10-05"),
                say("Added."))
        mine, result = (m["content"] for m in self.llm.seen[1][-2:])
        self.assertIn("Not saved as you wrote it: due; repeat.", result)
        self.assertIn("22.22", mine)
        for made_up in ("monthly", "2023"):  # it would tell the person that this was saved
            self.assertNotIn(made_up, mine + result)

    def test_the_model_reads_the_day_that_was_used(self):
        self.go("Add an expense of 8.40 EUR for coffee yesterday", call("expense_add", amount="8.40", date="2023-10-05"), say("Added."))
        mine, result = (m["content"] for m in self.llm.seen[1][-2:])
        self.assertIn(f"date (used: {YESTERDAY})", result)
        self.assertIn(YESTERDAY, mine)
        self.assertNotIn("2023", mine + result)

    def test_an_appointment_without_a_time_is_asked_for(self):
        n = len(agenda.load())
        for request, start in (("Add a dentist appointment to my calendar", "When"), ("Добави в календара ми час при зъболекар", "Кога"),
                               ("Trage einen Zahnarzttermin in meinen Kalender ein", "Wann")):
            out = self.go(request, call("event_add", title="Dentist", when="Friday at 10"), say("Added."))
            self.assertTrue(out.startswith(start), out)
        self.assertEqual(len(agenda.load()), n)

    def test_the_approval_card_shows_the_final_values(self):
        self.go("Set up a recurring invoice for Anna: hosting 50 EUR every month",
                call("recurring_add", client="Anna", items="Hosting | 1 | 50 EUR", first="2023-10-05"), say("Done."))
        self.assertEqual(len(self.cards), 1)
        self.assertNotIn("2023", self.cards[0].summary)

    def test_a_refusal_stays_a_refusal(self):
        self.llm = Local(call("recurring_add", client="Anna", items="Hosting | 1 | 50 EUR"), say("It is not set up."))
        cfg = Config()
        cfg.auto_learn = False
        Agent(cfg, self.llm, approver=lambda r: self.cards.append(r) or False, load_extensions=False).run(
            "Set up a recurring invoice for Anna: hosting 50 EUR every month")
        self.assertEqual((len(self.cards), len(self.llm.seen)), (1, 2))


class Settle(unittest.TestCase):
    """The check alone, on a fixed day."""

    def one(self, name, request, args, window=(), read=()):
        said = given.Said(request, list(window))
        for r in read:
            said.found(r)
        return given.settle(name, args, said, SUNDAY)

    def day(self, request, value="2023-10-05", amount="20 EUR"):
        out, ask, _ = self.one("expense_add", request, {"amount": amount, "date": value})
        return ask or out["date"]

    def test_days(self):
        for request, want in (("20 EUR for a taxi last Friday", "2026-12-25"), ("20 EUR за такси миналия петък", "2026-12-25"),
                              ("20 EUR für ein Taxi letzten Freitag", "2026-12-25"), ("20 EUR for a taxi 3 days ago", "2026-12-24"),
                              ("20 EUR за такси преди 3 дни", "2026-12-24"), ("20 EUR für ein Taxi vor 3 Tagen", "2026-12-24"),
                              ("20 EUR for a taxi on 3 December", "2026-12-03"), ("20 EUR für ein Taxi am 3. Dezember", "2026-12-03"),
                              ("20 EUR за такси на 3 декември", "2026-12-03"), ("20 EUR for a taxi last week", "day"),
                              ("20 EUR за такси миналата седмица", "day"), ("20 EUR für ein Taxi letzte Woche", "day"),
                              ("20 EUR for a taxi", "")):
            with self.subTest(request):
                self.assertEqual(self.day(request), want)

    def test_which_day_is_meant(self):
        for name, arg, request, value, want in (
                ("bill_add", "due", "20 EUR for rent due 3 March", "2023-03-03", "2027-03-03"),
                ("bill_add", "due", "20 EUR for rent, due on 1 December", "2023-12-01", "2026-12-01"),  # overdue, but said
                ("bill_add", "due", "20 EUR, the invoice is from 1 December", "2023-10-15", ""),
                ("expense_add", "date", "20 EUR for the concert on 5 January", "2023-10-15", "day"),
                ("expense_add", "date", "20 EUR for tea yesterday and cake today", "", ""),
                ("bill_paid", "date", "Mark the bill due 1 December as paid", "", ""),
                ("bill_paid", "date", "Mark the bill due 1 December as paid", "2023-10-05", ""),
                ("bill_paid", "date", "I paid the rent bill yesterday", "2023-10-05", "2026-12-26"),
                ("bill_add", "due", "Add this bill of 20 EUR [Attached file: C:/a/scan 2026-12-30.pdf]", "2023-10-15", "")):
            with self.subTest(request, value=value):
                out, ask, _ = self.one(name, request, {"vendor": "rent", "amount": "20 EUR", "bill": "rent", arg: value})
                self.assertEqual(ask or out[arg], want)

    def test_remembered_numbers_are_no_time(self):
        said = given.Said("Add a dentist appointment", ["My phone is 0700 700700", "Noted."], ["The locker number is 700700"])
        self.assertEqual(given.settle("event_add", {"title": "Dentist", "when": "Friday at 10"}, said, SUNDAY)[1], "when")
        said = given.Said("yes", ["I need a dentist", "Shall I add it on Friday at 10?"])
        self.assertEqual(given.settle("event_add", {"title": "Dentist", "when": "Friday at 10"}, said, SUNDAY)[1], "")

    def one_of(self, name, request, args, **kw):
        out, ask, left = self.one(name, request, args, **kw)
        return ask or out

    def test_a_due_date_in_words(self):
        for words, want in (("in 2 weeks", "2027-01-10"), ("in three days", "2026-12-30"), ("in a month", "2027-01-27"),
                            ("on the 5th of January", "2027-01-05"), ("on the 5th", "2027-01-05"), ("at the end of the month", "2026-12-31"),
                            ("след 2 седмици", "2027-01-10"), ("след две седмици", "2027-01-10"), ("до 5-ти", "2027-01-05"), ("на 5-то число", "2027-01-05"),
                            ("до 5-и януари", "2027-01-05"), ("до 5 ян.", "2027-01-05"), ("in 2 Wochen", "2027-01-10"),
                            ("am 5. Jänner", "2027-01-05"), ("am 3. Januar", "2027-01-03"), ("am 5.", "2027-01-05")):
            for wrong in ("2023-10-05", want):
                with self.subTest(words, value=wrong):
                    self.assertEqual(self.one_of("bill_add", f"rent bill 500 EUR {words}", {"amount": "500 EUR", "due": wrong})["due"], want)

    def test_a_day_that_only_the_model_understands_stays(self):
        for words, value in (("due on New Year's Eve", "2026-12-31"), ("due Fri", "2027-01-01"), ("до пети януари", "2027-01-05"),
                             ("fällig an Silvester", "2026-12-31"), ("due next Friday", "2027-01-08")):
            with self.subTest(words):
                self.assertEqual(self.one_of("bill_add", f"rent 500 EUR {words}", {"amount": "500 EUR", "due": value})["due"], value)
                self.assertEqual(self.one_of("bill_add", f"rent 500 EUR {words}", {"amount": "500 EUR", "due": "2023-10-05"}), "day")

    def test_a_day_that_was_spent(self):
        for words, want in (("two days ago", "2026-12-25"), ("преди два дни", "2026-12-25"), ("vor zwei Tagen", "2026-12-25"),
                            ("на 24-ти", "2026-12-24"), ("am 24.", "2026-12-24"), ("a week ago", "2026-12-20"), ("преди седмица", "2026-12-20")):
            with self.subTest(words):
                self.assertEqual(self.day(f"30 EUR for fuel {words}"), want)

    def test_the_day_of_something_else(self):
        for name, request in (("invoice_paid", "Mark the invoice of 1 December as paid"), ("invoice_paid", "Фактурата от 1 декември е платена"),
                              ("expense_add", "expense of 30 EUR for the electricity bill due 20 December"),
                              ("expense_add", "expense of 30 EUR, a gift for Monday"), ("expense_add", "40 EUR in the Black Friday sale"),
                              ("expense_add", "40 EUR for tickets for the concert on 5 January")):
            with self.subTest(request):
                self.assertEqual(self.one_of(name, request, {"amount": "30 EUR", "date": "2026-12-27"})["date"], "2026-12-27")

    def test_the_question_is_asked_once(self):
        asked = [given.question("day", "en")]
        for answer in ("the 5th of January", "5th", "5", "5 January"):
            with self.subTest(answer):
                out = self.one_of("bill_add", answer, {"amount": "500 EUR", "due": "2027-01-05"}, window=["rent 500 EUR due soon", *asked])
                self.assertEqual(out["due"], "2027-01-05")

    def test_per_month_is_a_repeat(self):
        for words in ("per month", "a month", "/month", "на месец", "pro Monat", "im Monat"):
            with self.subTest(words):
                out = self.one_of("bill_add", f"Netflix 12 EUR {words}", {"amount": "12 EUR", "repeat": "monthly", "due": "2023-10-05"})
                self.assertEqual((out["repeat"], out["due"]), ("monthly", ""))

    def test_an_amount_from_two_questions_ago(self):
        talk = ["I want to log 45 EUR as an expense", "What was it for?", "fuel", "On which date?"]
        self.assertEqual(self.one_of("expense_add", "yesterday", {"amount": "45 EUR", "note": "fuel"}, window=talk),
                         {"amount": "45 EUR", "note": "fuel", "date": "2026-12-26"})

    def test_an_amount_that_was_only_read(self):
        self.assertEqual(self.one_of("expense_add", "half of 90 EUR for dinner", {"amount": "45 EUR"})["amount"], "45 EUR")
        self.assertEqual(self.one_of("expense_add", "an expense for lunch", {"amount": "12.50"}, read=["Power 80.00 EUR"]), "amount")

    def test_the_day_and_hour_of_an_appointment(self):
        for request, value, want in (("dentist on Friday at 10", "2026-12-30 at 10:00", "2027-01-01 10:00"),
                                     ("dentist on 3 March at 15:00", "2027-03-05 at 15:00", "2027-03-03 15:00"),
                                     ("dentist on 3 March at 15:00", "2027-03-03 at 15:00", "2027-03-03 at 15:00"),
                                     ("зъболекар на 3 март в 15:00", "2027-03-04 15:00", "2027-03-03 15:00"),
                                     ("meeting on 5.10 at 12", "2027-10-05 12:00", "2027-10-05 12:00")):
            with self.subTest(request, value=value):
                self.assertEqual(self.one_of("event_add", request, {"title": "Dentist", "when": value})["when"], want)
        self.assertEqual(self.one_of("event_add", "Meeting with 3 clients", {"title": "Meeting", "when": "Friday at 10"}), "when")

    def test_said_in_other_words(self):
        for request, key, value in (("add a dentist on Friday at 10 for four hours", "duration", "4 hours"),
                                    ("среща в петък в 10 за два часа", "duration", "2 hours"),
                                    ("Termin am Freitag um 10, zwei Stunden", "duration", "2 hours"),
                                    ("call on Friday at 10, https://zoom.us/j/12345", "place", "https://zoom.us/j/12345"),
                                    ("lunch on Friday at 12 at cafe central", "place", "Café Central"),
                                    ("work on Friday at 10 in the co-working space", "place", "Coworking space"),
                                    ("dentist on Friday at 10, warn me 5 days before", "remind", "5"),
                                    ("зъболекар в петък в 10, предупреди ме 5 дни преди", "remind", "5")):
            with self.subTest(request):
                self.assertEqual(self.one_of("event_add", request, {"title": "x", "when": "2027-01-01 10:00", key: value})[key], value)
        for request, amount in (("шейсет евро за бензин", "60 EUR"), ("четирийсет евро за бензин", "40 EUR"), ("a euro for a coffee", "1 EUR")):
            self.assertEqual(self.one_of("expense_add", request, {"amount": amount})["amount"], amount, request)
        for request in ("dentist at nine", "зъболекар в девет", "обяд с Анна на обяд"):
            self.assertIsInstance(self.one_of("event_add", request, {"title": "x", "when": "tomorrow at 9:00"}), dict, request)

    def test_the_hour_of_the_model_is_never_replaced(self):
        for request, value in (("meeting tomorrow from 10 to 11:30", "2026-12-28 at 10:00"), ("среща утре от 10 до 11:30", "2026-12-28 10:00"),
                               ("Termin morgen von 10 bis 11:30", "2026-12-28 10:00"),
                               ("dentist tomorrow at 10 and lunch with Ana at 12:30", "2026-12-28 10:00"),
                               ("call tomorrow at 10, remind me at 9:30", "2026-12-28 10:00")):
            with self.subTest(request):
                self.assertEqual(self.one_of("event_add", request, {"title": "x", "when": value})["when"], value)

    def test_a_day_to_count_from(self):
        for request, value in (("review on the first Monday of February", "2027-02-01"), ("преглед на първия понеделник на февруари", "2027-02-01"),
                               ("review a week from Monday", "2027-01-04"), ("study the day before my exam on 10 January", "2027-01-09"),
                               ("учене в деня преди изпита на 10 януари", "2027-01-09"), ("review 2 weeks after 5 January", "2027-01-19"),
                               ("dinner on Friday and gym the day after", "2027-01-02"), ("lernen am Tag vor der Prüfung am 10. Januar", "2027-01-09")):
            with self.subTest(request):
                self.assertEqual(self.one_of("event_add", request, {"title": "x", "when": value})["when"], value)
                self.assertEqual(self.one_of("bill_add", "rent 500 EUR due " + request, {"amount": "500 EUR", "due": value})["due"], value)
        early = date(2026, 12, 3)
        for words in ("due next month on the 5th", "до 5-ти следващия месец", "am 5. des nächsten Monats"):
            out, ask, _ = given.settle("bill_add", {"amount": "500 EUR", "due": "2027-01-05"}, given.Said("rent 500 EUR " + words), early)
            self.assertEqual((out["due"], ask), ("2027-01-05", ""), words)
        self.assertEqual(self.day("30 EUR for coffee yesterday after work"), "2026-12-26")

    def test_a_worked_out_amount_stays(self):
        for name, request, amount, talk in (("budget_set", "Please raise it by 50 EUR", "450", ["groceries?", "Your groceries limit is 400 EUR"]),
                                            ("budget_set", "Увеличи го с 50 EUR", "450", ["храна?", "Лимитът за храна е 400 EUR"]),
                                            ("budget_set", "a limit of 50 EUR weekly for food", "200 EUR", [])):
            with self.subTest(request):
                self.assertEqual(self.one_of(name, request, {"category": "food", "amount": amount}, window=talk)["amount"], amount)

    def test_a_due_date_the_model_forgot(self):
        for request in ("rent 500 EUR due in 2 weeks", "наем 500 EUR до 10 януари", "Miete 500 EUR fällig am 10. Januar"):
            with self.subTest(request):
                out, ask, left = self.one("bill_add", request, {"vendor": "Rent", "amount": "500 EUR"})
                self.assertEqual((out.get("due"), ask), ("2027-01-10", ""))
                self.assertIn("2027-01-10", left[0])
        self.assertEqual(self.one_of("bill_update", "bill due 10 January: note it is for the flat", {"bill": "rent"}), {"bill": "rent"})
        self.assertEqual(self.one_of("bill_add", "20 EUR for the concert on 5 January", {"amount": "20 EUR"}), {"amount": "20 EUR"})

    def test_last_week_is_not_today(self):
        for request in ("40 EUR for fuel last week", "40 EUR за гориво от миналата седмица", "40 EUR für Benzin letzte Woche"):
            for value in ("", "2026-12-27", "2023-10-05"):
                self.assertEqual(self.day(request, value), "day", (request, value))
            self.assertEqual(self.day(request, "2026-12-20"), "2026-12-20")
        self.assertEqual(self.day("40 EUR for last month's electricity", ""), "")

    def test_an_old_talk_is_no_proof(self):
        for talk in (["when do I pay VAT?", "VAT is paid monthly, after each sale."], ["кога се плаща ДДС?", "Плаща се месечно след всяка продажба."]):
            out = self.one_of("bill_add", "Add a new water bill of 22 EUR", {"amount": "22 EUR", "due": "2027-01-15", "repeat": "monthly"}, window=talk)
            self.assertEqual((out["due"], out["repeat"]), ("", ""))
        self.assertEqual(self.one_of("event_add", "Add a new dentist appointment", {"title": "x", "when": "Friday at 10"},
                                     window=["weather?", "Rain at 15:00."]), "when")

    def test_long_odd_text_is_fast(self):
        import time
        for text in ("5 EUR for x" + "." * 19000, "111 " * 4700, "5 EUR for " + ". " * 9000):
            start = time.perf_counter()
            self.one("expense_add", text, {"amount": "5 EUR", "date": "2023-10-05", "note": "nothing like it"})
            self.assertLess(time.perf_counter() - start, 3, text[:20])

    def test_words_are_no_dates_in_the_fast_answers(self):
        from vaelon import bills
        for text in ("I spent 20 EUR on 2 mai tais", "I spent 20 EUR on lunch 3. May was there too"):
            self.assertIsNone(bills.find_date(text, SUNDAY)[0], text)

    def test_an_amount_is_not_a_date(self):
        self.assertEqual(self.day("Add an expense of 5.10 for lunch", amount="5.10"), "")
        self.assertEqual(self.day("Add an expense of 5.10 for lunch on 3.12", amount="5.10"), "2026-12-03")

    def test_amounts(self):
        for request, amount, ok in (("an expense for lunch", "12.50 EUR", False), ("an expense for lunch for 2 people", "12.50", False),
                                    ("an expense for lunch on 2026-12-05", "12.50", False), ("3 coffees at 2.50", "7.50", True),
                                    ("twenty euros for a taxi", "20", True), ("1,200.50 for a laptop", "1200.50", True),
                                    ("двайсет евро за такси", "20", True), ("2 хиляди за ремонт", "2000", True),
                                    ("zwanzig Euro für ein Taxi", "20", True), ("half of 90 EUR for dinner", "45", True)):
            with self.subTest(request):
                _, ask, _ = self.one("expense_add", request, {"amount": amount})
                self.assertEqual(ask, "" if ok else "amount")

    def test_a_document_that_was_read_counts(self):
        args = {"vendor": "Alfa Ltd", "amount": "75.00", "due": "2027-01-15", "number": "A-1007"}
        out, ask, left = self.one("bill_add", "Add the bill from this invoice", args,
                                  read=["Alfa Ltd, invoice A-1007, total 75.00 EUR, due 15.01.2027"])
        self.assertEqual((out, ask, left), (args, "", []))

    def test_the_conversation_counts(self):
        args = {"amount": "12.50", "date": "2026-12-05"}
        out, ask, _ = self.one("expense_add", "yes", args, window=["lunch on 5 December, 12.50", "Shall I add 12.50 EUR?"])
        self.assertEqual((out, ask), (args, ""))

    def test_an_invoice_needs_a_price(self):
        for name in ("invoice_create", "quote_create"):
            args = {"client": "Anna", "items": "Consulting | 3 | 150"}
            self.assertEqual(self.one(name, "An invoice for Anna for consulting", args)[1], "amount")
            self.assertEqual(self.one(name, "An invoice for Anna: 3 x consulting 150", args)[1], "")

    def test_other_tools_and_odd_arguments_are_not_touched(self):
        self.assertEqual(self.one("fs_write", "x", {"path": "a"}), ({"path": "a"}, "", []))
        self.assertEqual(self.one("expense_add", "x", ["a"]), (["a"], "", []))
        for amount in ("9" * 40, "x", None, 5, ["a"]):
            self.one("expense_add", "20 EUR and 999999999999999 for tea", {"amount": amount, "date": None, "note": 7})
        self.assertEqual(self.one("budget_set", "Remove the limit for food", {"category": "food", "amount": "none"})[1], "")

    def test_a_long_text_costs_no_seconds(self):
        import time

        for text in ("1 " * 100_000, "за " * 60_000, "last " * 40_000, "a" * 200_000, "дни " * 50_000, "9" * 100_000):
            t = time.perf_counter()
            self.one("bill_add", text, {"vendor": "x y", "amount": "5", "due": "2023-01-01", "notes": "b c dddd", "repeat": "monthly"})
            self.one("expense_add", text, {"amount": "5", "note": "zzzz"})
            self.assertLess(time.perf_counter() - t, 3, text[:10])

    def test_protected(self):
        self.assertTrue(evolution.is_protected(Path("given.py")))


class TimeAndName(Base):
    def test_a_time_in_words_after_a_date(self):
        want = datetime(2030, 3, 3, 15, 0)
        for text in ("2030-03-03 at 15:00", "2030-03-03 в 15:00", "2030-03-03 um 15:00", "2030-03-03 at 3 pm", "2030-03-03, 15:00",
                     "2030-03-03 15:00", "2030-03-03T15:00:00", "2030-03-03T15:00:00Z", "2030-03-03T15:00:00+02:00"):
            with self.subTest(text):
                self.assertEqual(datetime.fromtimestamp(reminders.parse_when(text)[0]), want)
        self.assertEqual(datetime.fromtimestamp(reminders.parse_when("2030-03-03")[0]).hour, 9)
        self.assertIsNone(reminders.parse_when("2030-02-31 at 15:00")[0])

    def test_the_fast_answers_keep_the_time(self):
        a = intents.detect("Add a dentist visit to my calendar on 2030-03-03 at 15:00").answer
        self.assertIn("Dentist visit - ", a)
        self.assertIn("2030, 15:00-16:00", a)  # and the year is there
        self.assertIn("15:00", intents.detect("Напомни ми на 2030-04-04 в 15:00 да полея цветята").answer)

    def test_the_name_of_a_bill(self):
        for request, name in (("Добави сметка за ток 111.11 EUR с падеж 2030-02-22", "Ток"), ("Добави сметка за вода 20 EUR със срок 22.02.2030", "Вода"),
                              ("Добави сметка за ток 50 EUR с краен срок 2030-02-22", "Ток"), ("Добави сметка за ток от 50 EUR платима на 2030-02-22", "Ток"),
                              ("Добави сметка от Кафе с котки 12 EUR с падеж 2030-02-22", "Кафе с котки"),
                              ("Add a bill for electricity 111.11 EUR with due date 2030-02-22", "Electricity"),
                              ("Add a bill for electricity of 50 EUR due on 2030-02-22", "Electricity")):
            with self.subTest(request):
                self.setUp()
                intents.detect(request)
                self.assertEqual((self.bill()["vendor"], self.bill()["due"]), (name, "2030-02-22"))

    def test_an_old_year_is_shown(self):
        e = {"kind": "expense", "amount": 1250, "currency": "EUR", "category": "other", "note": "", "date": "2023-10-05"}
        self.assertTrue(budget.entry_line(e, False).startswith("05.10.2023 "))
        self.assertNotIn(str(date.today().year), budget.entry_line({**e, "date": TODAY}, False))


LONG_FALSE = {
    "en": ("Add a water bill of 22.22 EUR, due on 2030-02-23",
           "Added water bill: 22.22 EUR, due on 2030-02-23. The bill is recorded under the category water. ", "I have not done this"),
    "bg": ("Добави водна сметка от 22.22 EUR",
           "Добавена е сметка за вода: 22.22 EUR. Сметката е записана в категория вода. ", "Не го направих"),
    "de": ("Füge eine Wasserrechnung über 22.22 EUR hinzu",
           "Hinzugefügt: Wasserrechnung über 22.22 EUR. Die Rechnung ist unter Wasser gespeichert. ", "Das habe ich nicht getan")}
FILLER = {
    "en": "The euro amount equals 43.46 leva at the fixed rate, which is the same every day. Water costs more in summer, when "
          "gardens need it. A meter reading at the end of the month helps to see a leak early. Many suppliers offer a paper "
          "invoice or one by post, and the price per cubic metre differs from town to town.",
    "bg": "Сумата е 43.46 лева по фиксирания курс, който е еднакъв всеки ден. През лятото водата излиза по-скъпо, защото "
          "градините имат нужда от нея. Отчитането на водомера в края на месеца помага да се види теч навреме. Цената за "
          "кубик е различна във всеки град, а някои хора пестят с по-къс душ и пълна пералня.",
    "de": "Der Betrag sind 43.46 Lewa zum festen Kurs, der jeden Tag gleich ist. Im Sommer kostet Wasser mehr, weil die Gärten "
          "es brauchen. Wer den Zähler am Ende des Monats abliest, sieht ein Leck früh. Der Preis pro Kubikmeter ist in jeder "
          "Stadt anders, und eine volle Waschmaschine spart mehr als eine halbe."}


class LongClaim(Base):
    def test_a_long_report_gets_the_second_try(self):
        for lang, (request, text, _) in LONG_FALSE.items():
            with self.subTest(lang):
                self.setUp()
                text += FILLER[lang]
                self.assertGreater(len(text), claims.LONG)
                self.go(request, say(text), call("bill_add", vendor="Water", amount="22.22 EUR"), say("OK."))
                self.assertEqual(self.llm.seen[1][-1]["content"], CALL_NOW)
                self.assertEqual(self.bill()["amount"], 2222)

    def test_the_false_text_never_stays(self):
        for lang, (request, text, start) in LONG_FALSE.items():
            with self.subTest(lang):
                text += FILLER[lang]
                out = self.go(request, say(text), say(text))
                self.assertTrue(out.startswith(start), out)
                for false in text.split(FILLER[lang])[0].split(". ")[:2]:
                    self.assertNotIn(false, out)
                self.assertEqual(bills.load()["bills"], [])

    def test_an_income_is_an_order_too(self):
        for request, text in (("Record an income of 900 EUR from Anna", "The income has been recorded."),
                              ("Запиши приход от 900 EUR от Анна", "Приход от 900 EUR от Анна е записан."),
                              ("Trage eine Einnahme von 900 EUR von Anna ein", "Die Einnahme wurde eingetragen.")):
            with self.subTest(request):
                self.setUp()
                self.go(request, say(text), call("income_add", amount="900 EUR", note="Anna"), say("OK."))
                self.assertEqual(self.expense()["amount"], 90000)

    def test_a_reminder_that_was_set_is_true(self):
        saved = [("bill_add", True), (claims.REMINDER, True)]
        for text in ("A reminder will be sent 3 days before the due date.", "Ще бъде изпратено напомняне 3 дни преди срока.",
                     "Eine Erinnerung wird 3 Tage vorher gesendet."):
            self.assertEqual(claims.found(text, claims.ACT, saved), [], text)
            if not text.startswith("Eine"):
                self.assertTrue(claims.found(text, claims.ACT, []), text)
                self.assertTrue(claims.found(text, claims.ACT, [("bill_add", True)]), text)  # saved, but it does not remind
        for text in ("I have sent the reminder to the client.", "The reminder will be sent to the client by email.",
                     "I will send the reminder to a@example.com.", "A reminder will be sent to Anna tomorrow.",
                     "I will send Anna a reminder about the payment.", "Напомнянето ще бъде изпратено на Мария.",
                     "I will send you a reminder and text Anna."):
            self.assertTrue(claims.found(text, claims.ACT, saved), text)

    def test_which_records_remind(self):
        for name, args, result, yes in (("bill_add", {"due": "2027-01-05"}, "", True), ("bill_add", {"due": ""}, "", False),
                                        ("bill_add", {"due": "2027-01-05", "remind": "no"}, "", False),
                                        ("event_add", {}, "added: Dentist, reminder 15 min before", True),
                                        ("event_add", {}, "added: Holiday", False), ("expense_add", {}, "", False)):
            self.assertEqual(given.will_remind(name, args, result), yes, (name, args, result))
        self.assertFalse(claims.changes(claims.REMINDER))


if __name__ == "__main__":
    unittest.main()
