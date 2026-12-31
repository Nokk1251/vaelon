"""Dates, times and repeats as they are said (#170): none is saved as another moment than the one meant.
All offline: fixed "now" where the function takes one, days counted from today where it does not."""
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import agenda, bills, budget, config, given, intents, reminders  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.tools import planner, registry  # noqa: E402

registry.load_builtin()
NOW = time.mktime((2027, 1, 3, 14, 37, 0, 0, 0, -1))  # Sunday 3 January 2027, 14:37
TODAY = date(2027, 1, 3)


def at(text, repeating=False):
    ts, _ = reminders.parse_when(text, NOW, repeating=repeating)
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts)) if ts else None


def clear():
    for name in (reminders.FILE, agenda.FILE, bills.FILE, budget.FILE):
        (config.HOME / name).unlink(missing_ok=True)


def run(name, args):
    return registry.execute(registry.Ctx(Config(), approver=lambda r: True), name, args)


def ago(days):
    return date.today() - timedelta(days=days)


class TimeOfDay(unittest.TestCase):
    def test_a_time_without_at(self):
        for text in ("tomorrow 3 pm", "tomorrow 3pm", "tomorrow 15:00", "утре 15:00", "утре 15 часа", "утре 15 ч.",
                     "morgen 15 Uhr", "morgen um 15 Uhr", "tomorrow 3 p.m."):
            self.assertEqual(at(text), "04.01.2027 15:00", text)

    def test_the_part_of_the_day(self):
        for text in ("tomorrow at 3 in the afternoon", "утре в 3 следобед", "утре следобед в 3", "morgen um 3 nachmittags"):
            self.assertEqual(at(text), "04.01.2027 15:00", text)
        for text in ("tonight at 8", "довечера в 8", "heute abend um 8", "this evening at 8", "тази вечер в 8"):
            self.assertEqual(at(text), "03.01.2027 20:00", text)
        self.assertEqual(at("утре в 8 вечерта"), "04.01.2027 20:00")
        self.assertEqual(at("утре в 8 сутринта"), "04.01.2027 08:00")
        self.assertEqual(at("tomorrow evening"), "04.01.2027 20:00")
        self.assertEqual(at("at noon tomorrow"), "04.01.2027 12:00")
        self.assertEqual(at("утре на обяд"), "04.01.2027 12:00")

    def test_a_part_of_the_day_in_what_is_to_be_remembered(self):
        self.assertEqual(at("tomorrow at 9 to write the evening report"), "04.01.2027 09:00")
        self.assertEqual(at("утре в 9 да купя закуска за сутринта"), "04.01.2027 09:00")

    def test_a_time_that_is_not_read_is_not_replaced_by_another(self):
        for text in ("on Friday 14.30", "tomorrow half past 3", "утре в 3 и половина", "tomorrow 15h", "tonight at 1 in the morning",
                     "on the 15th at 9", "на 15-ти в 9"):
            self.assertIsNone(at(text), text)

    def test_in_days_keeps_the_hour(self):
        for text in ("in 3 days at 10", "след 3 дни в 10", "in 3 Tagen um 10"):
            self.assertEqual(at(text), "06.01.2027 10:00", text)
        self.assertEqual(at("in a week at 8 pm"), "10.01.2027 20:00")
        self.assertEqual(at("in 3 days"), "06.01.2027 09:00")
        self.assertEqual(at("in 2 hours"), "03.01.2027 16:37")
        self.assertFalse(planner.has_time("in 3 days"))
        self.assertTrue(planner.has_time("in 3 days at 10"))
        self.assertTrue(planner.has_time("in 2 hours"))


class NotTheTime(unittest.TestCase):
    """Numbers and words that only look like a time, a day or a repeat."""

    def read(self, text, when=NOW):
        repeat, words = reminders.read_repeat(text)
        if repeat is None:
            return None
        ts, _ = reminders.parse_when(words, when, repeating=repeat)
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts)) if ts else None

    def test_an_hour_that_is_not_read_is_not_nine(self):
        for text in ("утре в три следобед", "tomorrow at three", "tomorrow around 3", "tomorrow at about 5", "утре към 15",
                     "tonight 9 to call", "10 tonight", "тази вечер 9", "next week at 9", "следващата седмица в 9",
                     "nächste Woche um 9", "tomorrow 3 o'clock", "in 2 months at 9", "in a year at 9", "след няколко дни в 9"):
            self.assertIsNone(self.read(text), text)
        for text in ("утре 15ч да звънна", "tomorrow 15 ч", "tomorrow 3 in the afternoon", "утре 3 следобед"):
            self.assertEqual(self.read(text), "04.01.2027 15:00", text)
        self.assertEqual(self.read("tomorrow night at 10"), "04.01.2027 22:00")
        self.assertEqual(self.read("the day after tomorrow at 9"), "05.01.2027 09:00")

    def test_a_number_in_what_is_to_be_remembered(self):
        for text in ("read John 3:16", "tomorrow to ask about the 15:00 meeting", "buy a 3 pm ticket", "утре да уча 8 часа",
                     "between 3 and 4 pm", "today to get ready for tomorrow at 9"):
            self.assertIsNone(self.read(text), text)
        self.assertEqual(self.read("tomorrow to buy 2 books"), "04.01.2027 09:00")
        self.assertEqual(self.read("to finish this evening's report tomorrow"), "04.01.2027 09:00")
        self.assertEqual(reminders.parse_when("да звънна на Иван на обяд утре", NOW)[1], "да звънна на Иван")
        self.assertEqual(reminders.parse_when("from 15:00 to 16:00 tomorrow meeting", NOW)[1], "meeting")

    def test_german_weekday_repeats(self):
        self.assertEqual(self.read("montags um 9"), "04.01.2027 09:00")
        self.assertEqual(self.read("sonntags um 20"), "03.01.2027 20:00")

    def test_a_monthly_repeat_that_began_starts_at_the_next_one(self):
        self.assertEqual(self.read("every month on 1.01 at 9"), "01.02.2027 09:00")
        self.assertEqual(self.read("every month on 1.12 at 9"), "01.02.2027 09:00")
        self.assertEqual(self.read("every year on 20.03 at 9"), "20.03.2027 09:00")

    def test_a_repeat_that_stops_or_is_only_named(self):
        for text in ("every day at 9 until 15.01", "every day at 9 до 15.01", "every day at 9 for 5 days",
                     "every day at 9 except Sunday", "about the daily at 10 tomorrow", "join the weekly on Zoom at 10",
                     "on Mondays at 9", "Sundays at 18", "в понеделниците в 9", "quarterly at 9 tomorrow"):
            self.assertIsNone(self.read(text), text)


class Reminding(unittest.TestCase):
    def setUp(self):
        clear()

    def ask(self, text, bg=False):
        return reminders.from_request(text, bg, NOW)

    def test_a_passed_time_is_never_saved(self):
        for text in ("remind me today to pay the bill", "напомни ми днес да платя тока", "remind me today at 9 to call"):
            self.assertIsNone(self.ask(text), text)
        self.assertEqual(reminders.load(), [])

    def test_tonight_is_in_the_evening_and_tomorrow_carries_its_date(self):
        self.assertIn("днес в 20:00", self.ask("напомни ми довечера в 8 да се обадя на мама", True))
        self.assertIn("today at 20:00", self.ask("remind me tonight at 8 to call mum"))
        self.assertIn("tomorrow (04.01) at 15:00", self.ask("remind me tomorrow 3 pm to call"))

    def test_every_day_repeats(self):
        for text, bg, words in (("remind me every day at 9 to take a pill", False, "every day, next tomorrow (04.01) at 09:00"),
                                ("напомняй ми всеки ден в 9 да пия хапче", True, "всеки ден, следващият път утре (04.01) в 09:00"),
                                ("remind me daily at 9 to take a pill", False, "every day"),
                                ("remind me every morning at 8 to take a pill", False, "every day, next tomorrow (04.01) at 08:00")):
            clear()
            self.assertIn(words, self.ask(text, bg), text)
            self.assertEqual(reminders.load()[0]["repeat"], "daily", text)

    def test_every_monday_and_every_month(self):
        self.assertIn("every week", self.ask("remind me every Monday at 10 to send the report"))
        self.assertIn("всяка седмица", self.ask("напомни ми всеки понеделник в 10 да пратя отчета", True))
        self.assertEqual([i["text"] for i in reminders.load()], ["send the report", "пратя отчета"])
        self.assertIn("every month", self.ask("remind me every month on 15.01 at 9 to pay the rent"))
        self.assertIsNone(self.ask("remind me every month at 9 to pay the rent"))  # which day of the month?

    def test_a_repeat_that_does_not_exist_is_not_saved_as_once(self):
        for text in ("remind me every other day at 9 to water", "remind me every Monday and Thursday at 9 to train",
                     "напомняй ми на всеки 2 дни в 9 да поливам", "remind me every weekday at 9", "remind me to water every plant tomorrow",
                     "remind me to send the weekly report tomorrow at 9"):
            self.assertIsNone(self.ask(text), text)
        self.assertEqual(reminders.load(), [])
        for args in ({"when": "tomorrow at 9", "text": "x", "repeat": "every other day"},
                     {"when": "every 2 days at 9", "text": "x"}):
            self.assertTrue(run("remind", args).startswith("ERROR"), args)
        self.assertEqual(reminders.load(), [])

    def test_the_tool_repeats(self):
        self.assertIn("then every day", run("remind", {"when": "tomorrow at 9", "text": "pill", "repeat": "daily"}))
        self.assertIn("then every week", run("remind", {"when": "every Friday at 9", "text": "report"}))
        self.assertEqual([i.get("repeat") for i in reminders.load()], ["daily", "weekly"])

    def test_a_repeating_reminder_rings_once_and_moves_on(self):
        first = datetime(2027, 1, 31, 9, 0)
        reminders.add(first.timestamp(), "rent", "monthly")
        once = reminders.add(first.timestamp(), "once")
        fired = reminders.fire_due(datetime(2027, 2, 1, 9).timestamp(), toast=False)
        self.assertEqual(sorted(i["text"] for i in fired), ["once", "rent"])
        left = reminders.load()
        self.assertEqual([i["text"] for i in left], ["rent"])
        self.assertEqual(datetime.fromtimestamp(left[0]["when"]), datetime(2027, 2, 28, 9, 0))
        reminders.fire_due(datetime(2027, 2, 28, 10).timestamp(), toast=False)
        self.assertEqual(datetime.fromtimestamp(reminders.load()[0]["when"]), datetime(2027, 3, 31, 9, 0))
        self.assertNotEqual(once["id"], reminders.load()[0]["id"])

    def test_a_pc_that_was_off_gets_one_notice(self):
        reminders.add(datetime(2027, 1, 1, 9).timestamp(), "pill", "daily")
        self.assertEqual(len(reminders.fire_due(datetime(2027, 1, 10, 12).timestamp(), toast=False)), 1)
        self.assertEqual(datetime.fromtimestamp(reminders.load()[0]["when"]), datetime(2027, 1, 11, 9))
        self.assertTrue(reminders.cancel(reminders.load()[0]["id"]))
        self.assertEqual(reminders.load(), [])


class Calendar(unittest.TestCase):
    def setUp(self):
        clear()

    def test_every_monday_is_a_weekly_event(self):
        for text, title in (("add a meeting every Monday at 10", "Meeting"), ("запиши среща всеки понеделник в 10", "Среща")):
            clear()
            h = intents.detect(text)
            ev = agenda.load()[0]
            self.assertEqual((ev["repeat"], ev["title"], ev["start"][-5:]), ("weekly", title, "10:00"), text)
            self.assertEqual(datetime.fromisoformat(ev["start"]).weekday(), 0)
            self.assertRegex(h.answer, "every week|всяка седмица")

    def test_the_time_in_the_quick_calendar(self):
        intents.detect("запиши среща с Иван утре в 3 следобед")
        self.assertEqual(agenda.load()[0]["start"][-5:], "15:00")
        clear()
        intents.detect("add a meeting tomorrow 3 pm")
        ev = agenda.load()[0]
        self.assertEqual((ev["all_day"], ev["start"][-5:]), (False, "15:00"))

    def test_in_days_without_an_hour_is_all_day(self):
        intents.detect("add dentist appointment in 3 days")
        ev = agenda.load()[0]
        self.assertTrue(ev["all_day"])
        self.assertEqual(datetime.fromisoformat(ev["start"]).date(), date.today() + timedelta(days=3))

    def test_a_whole_day_today_is_not_in_the_past(self):
        ev, _ = planner.schedule("Holiday", "today")
        self.assertTrue(ev["all_day"])

    def test_a_repeat_that_does_not_exist_goes_to_the_model(self):
        self.assertIsNone(intents.detect("add a meeting every other Monday at 10"))
        with self.assertRaises(ValueError):
            planner.schedule("x", "tomorrow at 9", repeat="every 2 weeks")
        self.assertEqual(agenda.load(), [])


class MoneyDays(unittest.TestCase):
    def setUp(self):
        clear()

    def test_a_day_without_a_year_is_the_last_such_day(self):
        for text in ("30 евро на 28.12", "30 euro on 28 December", "30 Euro am 28. Dezember", "30 euro on December 28"):
            self.assertEqual(given.spent_day(text, TODAY)[0], date(2026, 12, 28), text)
        self.assertEqual(bills.find_date("28.12", TODAY, past=True)[0], date(2026, 12, 28))
        self.assertEqual(bills.find_date("28.12", TODAY)[0], date(2027, 12, 28))  # a day to pay by looks ahead

    def test_the_day_of_the_week_and_days_ago(self):
        for text, day in (("20 euro on Friday", date(2027, 1, 1)), ("20 евро в петък", date(2027, 1, 1)),
                          ("20 евро миналия петък", date(2027, 1, 1)), ("20 euro last Sunday", date(2026, 12, 27)),
                          ("20 euro on Sunday", TODAY), ("20 евро преди 3 дни", date(2026, 12, 31)),
                          ("20 euro 2 days ago", date(2027, 1, 1)), ("20 евро вчера", date(2027, 1, 2)),
                          ("20 euro for tickets for Friday", None), ("20 euro for tomorrow's tickets", None),
                          ("12.50 euro for lunch", None), ("€12.10 for lunch", None)):
            self.assertEqual(given.spent_day(text, TODAY)[0], day, text)
            self.assertEqual(given.spent_day(text, TODAY)[2], "", text)

    def test_a_day_that_is_coming_soon_is_not_moved_a_year_back(self):
        eve = date(2026, 12, 31)
        for text in ("20 EUR for the concert on 5 January", "20 евро на 5.01", "30 euro on 15 February"):
            self.assertEqual(given.spent_day(text, eve)[2], "ask", text)
        self.assertEqual(given.spent_day("20 euro on 13.06", eve)[0], date(2026, 6, 13))
        self.assertEqual(given.spent_day("20 euro on 31.12", eve)[0], eve)
        self.assertEqual(given.spent_day("20 euro on 28.12", date(2027, 1, 3))[0], date(2026, 12, 28))

    def test_due_dates_vague_times_and_names_are_not_the_day_paid(self):
        eve = date(2026, 12, 31)
        for text in ("платих тока до 15.01", "I paid the electricity by 15.01", "I paid the water bill until 30.11",
                     "100 евро за застраховка до 31.12.2027", "30 euro on a Friday night dinner", "30 euro black friday deals",
                     "платих 3 евро такса на 3-ти етаж", "такса на 5-ти клас 3 евро", "купих 2-ри учебник за 20 евро"):
            self.assertEqual(given.spent_day(text, eve), (None, text, ""), text)
        for text in ("преди няколко дена", "преди два-три дни", "през последните дни", "последната седмица",
                     "in the last two weeks", "several days ago", "some days ago", "two weeks back", "earlier this week",
                     "the other week", "2-3 days ago", "20 euro on 29.02",
                     "20 euro Friday for lunch"):
            self.assertEqual(given.spent_day(text, eve)[2], "ask", text)
        self.assertEqual(given.spent_day("20 евро на 5-ти за храна", eve), (date(2026, 12, 5), "20 евро за храна", ""))

    def test_a_bare_amount_does_not_pay_a_bill(self):
        bills.add_bill("Electricity", 4500)
        for text in ("платих тока 12.10", "I paid the electricity 12.10"):
            self.assertIsNone(intents.detect(text), text)
        self.assertEqual((bills.load()["bills"][0]["status"], budget.load()["entries"]), ("unpaid", []))

    def test_a_day_that_belongs_to_something_else(self):
        for text in ("500 евро наем за 1.01", "20 euro for the invoice of 5.12", "платих тока, падеж 28.12"):
            self.assertEqual(given.spent_day(text, TODAY), (None, text, ""), text)

    def test_german_every_morning(self):
        self.assertEqual(reminders.read_repeat("jeden Morgen um 8"), ("daily", "morgens um 8"))
        for text in ("jeden Tag um 9", "montags um 9"):
            self.assertIn(reminders.read_repeat(text)[0], ("daily", "weekly"), text)
        self.assertEqual(at("in 3 Stunden"), "03.01.2027 17:37")

    def test_no_single_day_is_asked(self):
        for text in ("20 euro last week", "20 евро миналата седмица", "300 евро миналия месец", "20 euro a few days ago",
                     "20 euro on the weekend", "20 euro Friday", "20 euro yesterday and on 28.12"):
            self.assertEqual(given.spent_day(text, TODAY)[2], "ask", text)
        self.assertEqual(given.spent_day("500 евро наем за миналия месец", TODAY)[2], "")
        self.assertEqual(given.spent_day("20 euro on 28.12.2027", TODAY)[2], "future")

    def test_the_quick_answer_saves_the_day_and_shows_it(self):
        soon = date.today() + timedelta(days=100)  # said without a year: the last such day, not this year's
        h = intents.detect(f"похарчих 30 евро за храна на {soon:%d.%m}")
        saved = date.fromisoformat(budget.load()["entries"][0]["date"])
        self.assertLess(saved, date.today())
        self.assertIn(str(saved.year), h.answer)  # far back: with its year
        h = intents.detect("I spent 20 euro on food yesterday")
        self.assertIn(f"yesterday ({ago(1):%d.%m})", h.answer)
        self.assertEqual(budget.load()["entries"][1]["date"], ago(1).isoformat())
        h = intents.detect("I spent 20 euro on food")
        self.assertNotIn(f"{date.today():%d.%m}", h.answer)

    def test_the_quick_answer_saves_nothing_without_a_day(self):
        for text in ("I spent 20 euro last week", "похарчих 20 евро миналата седмица"):
            self.assertRegex(intents.detect(text).answer, "Which day|Кой ден")
        self.assertRegex(intents.detect("I spent 20 euro on 1.01.2199").answer, "future")
        self.assertEqual(budget.load()["entries"], [])

    def test_a_bill_paid_on_a_day(self):
        bills.add_bill("Electricity", 4500, due=date.today() + timedelta(days=9))
        h = intents.detect(f"платих тока на {ago(3):%d.%m}")
        self.assertEqual(bills.load()["bills"][0]["paid_on"], ago(3).isoformat())
        self.assertIn("платена", h.answer)

    def test_the_tools_and_the_api_refuse_a_day_to_come(self):
        out = run("expense_add", {"amount": "20 EUR", "date": (date.today() + timedelta(days=30)).isoformat()})
        self.assertIn("future", out)
        out = run("expense_add", {"amount": "20 EUR", "date": "last week"})
        self.assertTrue(out.startswith("ERROR"), out)
        self.assertEqual(budget.load()["entries"], [])
        run("expense_add", {"amount": "20 EUR", "date": f"{date.today() + timedelta(days=100):%d.%m}"})
        self.assertLess(date.fromisoformat(budget.load()["entries"][0]["date"]), date.today())
        from vaelon import bills_api, budget_api

        later = (date.today() + timedelta(days=30)).isoformat()
        ok, res = budget_api.act({"action": "add", "kind": "expense", "amount": "5", "date": later})
        self.assertEqual((ok, res["error"]), (False, "the date must not be in the future"))
        b = bills.add_bill("Water", 1000)
        ok, res = bills_api.act(Config(), {"action": "paid", "id": b["id"], "date": later})
        self.assertFalse(ok)
        self.assertEqual(bills.get_bill(b["id"])["status"], "unpaid")


if __name__ == "__main__":
    unittest.main()
