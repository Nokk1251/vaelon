"""Reminders and notices: "remind me in 20 minutes to call mum", "напомни ми утре в 9 да платя тока".

Reminders are stored encrypted (~/.vaelon/reminders.enc). A background thread fires them: a Windows notification, and
a notice that the app shows (and reads aloud when the voice is on). Results of scheduled tasks arrive the same way.
The time is understood by code, not by the model - "in 10 minutes" is always exactly ten minutes.
"""
from __future__ import annotations

import json
import calendar as _cal
import datetime as _dt
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from . import config
from .security import vault

FILE = "reminders.enc"
_lock = threading.Lock()
NOTICES: list[dict] = []  # newest last; the app polls /notices?since=<id>
_seq = 0

UNITS = {
    "second": 1, "sec": 1, "секунд": 1, "сек": 1,
    "minute": 60, "min": 60, "минут": 60, "мин": 60,
    "hour": 3600, "hr": 3600, "час": 3600,
    "day": 86400, "ден": 86400, "дни": 86400, "дена": 86400,
    "week": 604800, "седмиц": 604800,
    "stunde": 3600, "tag": 86400, "woche": 604800,
}
_NUM_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "five": 5, "ten": 10, "half": 0.5, "един": 1, "една": 1,
              "едно": 1, "два": 2, "две": 2, "три": 3, "пет": 5, "десет": 10, "половин": 0.5,
              "einer halben": 0.5, "eine": 1, "einer": 1, "einem": 1, "einen": 1, "zwei": 2, "drei": 3, "fünf": 5, "zehn": 10}
IN_RX = re.compile(r"(?i)\b(?:in|after|след)\s+(\d+(?:[.,]\d+)?(?!\d)|(?:" + "|".join(_NUM_WORDS) + r")(?!\w))?\s*(?:an?\s+)?"
                   r"(second|sec|секунд|сек|minute|min|минут|мин|hour|hr|час|day|ден|дни|дена|week|седмиц|"
                   r"(?:stunden?|tag(?:en|e)?|wochen?)(?!\w))\w*")
# "3 pm", "15 ч.", "15 Uhr". "um 8 am Montag" is German "on", not "a.m."
_GERMAN_ON = r"(?!\s+(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag|abend|morgen|nachmittag|vormittag))"
_HOURS = r"(?:a\.?m\.?" + _GERMAN_ON + r"|p\.?m\.?|часа|ч\.|ч|uhr|o'clock)"
AT_RX = re.compile(r"(?i)\b(?:at|в|във|от|um)\s+(\d{1,2})(?:[:.](\d{2}))?(?!\d)(?:\s*(" + _HOURS + r")(?!\w))?")
_PARTS = {"morning": r"in the morning|morning|сутринта|сутрин|morgens|vormittags?|früh|(?<=heute )morgen",
          "afternoon": r"in the afternoon|afternoon|следобеда|следобед|nachmittags?",
          "evening": r"in the evening|evening|вечерта|вечер|abends|abend",
          "night": r"at night|(?<!last )night(?!\s+(?:shift|bus|train|class|school))|през нощта|нощес|nachts|in der nacht"}
_PART_ALT = "|".join(_PARTS.values())
PART_RX = re.compile(r"(?i)(?<![\w-])(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _PARTS.items()) + r")(?![\w-]|['’]s)")
_PART_HOUR = {"morning": 9, "afternoon": 15, "evening": 20, "night": 22}  # "tomorrow evening" with no hour
# a time that stands alone: "15:00", "3 pm", "15 часа", "15 Uhr", "3 in the afternoon" (#170)
CLOCK_RX = re.compile(r"(?i)(?<![\w.,:/-])(?:(\d{1,2}):(\d{2})(?![\d:])(?:\s*(" + _HOURS + r")(?!\w))?"
                      r"|(\d{1,2})\s*(a\.?m\.?" + _GERMAN_ON + r"|p\.?m\.?)(?!\w)"
                      r"|(\d{1,2})\s*(часа|ч\.|ч|uhr|o'clock)(?!\w)"
                      r"|(\d{1,2})(?=\s+(?:" + _PART_ALT + r")(?![\w-]|['’]s)))")
_FOR_HOURS = re.compile(r"(?i)(?<!\w)(?:за|for|in|within|по|für|след|преди)\s+$")  # "за 2 часа" is how long, not when
NOON_RX = re.compile(r"(?i)(?<!\w)(?:(?:at|um)\s+(?:noon|midday)|(?:на|по)\s+обяд|mittags|noon|midday)(?!\w)")
DAY_RX = re.compile(r"(?i)(?<![\w-])((?:the\s+)?day after tomorrow|today|tomorrow|tonight|"
                    r"this(?=\s+(?:morning|afternoon|evening)(?![\w]|['’]s))|днес|утре|довечера|вдругиден|"
                    r"тази(?=\s+(?:сутрин|вечер))|този(?=\s+следобед)|heute|übermorgen|"
                    r"(?<!heute )(?<!am )(?<!guten )(?<!jeden )morgen)(?![\w-])")
# what may stand before a lone time for it to be the time: the start or the day, then "tomorrow evening at ..."
_BEFORE_A_TIME = re.compile(r"(?i)(?:^|\x00)[\s,]*(?:(?:" + _PART_ALT + r")[\s,]+)?(?:(?:at|в|във|um|on|на|from|от|von|to|за)\s+)?$")
# forms of a time that are not read here: better no answer than a wrong time
_UNREAD_RX = re.compile(r"(?i)(?<!\w)(?:half past|quarter (?:past|to)|и половина|и четвърт|без четвърт|halb \d|viertel (?:vor|nach)|"
                        r"midnight(?!\s+\w)|полунощ|mitternacht|(?:between|между|zwischen) \d|"
                        r"(?:from|от|von) \d{1,2}\s*(?:to|till|until|-|–|до|bis)\s*\d{1,2}\s*[ap]\.?m)(?!\w)")
_UNREAD_DAY_RX = re.compile(r"(?i)(?<!\w)(?:on the \d{1,2}(?:st|nd|rd|th)|на \d{1,2}-?(?:ти|ви|ри|ми))(?!\w)")
_UNREAD_PERIOD_RX = re.compile(  # "next week", "in 2 months": a day that is not worked out here
    r"(?i)(?<!\w)(?:next (?:week|month|year)|следващ\w* (?:седмиц|месец|годин)\w*|(?:nächste|kommende)[nrs]? (?:woche|monat|jahr)\w*|"
    r"(?:in|след) (?:\d+|a|an|one|two|three|a few|few|several|един|една|два|две|няколко|малко|einem|einer|zwei|drei|ein paar) "
    r"(?:months?|years?|месец\w*|годин\w*|monat\w*|jahr\w*)|(?:in (?:a )?few|след (?:няколко|малко)|in ein paar|in einigen) "
    r"(?:days|weeks|дни|дена|седмиц\w*|tagen|wochen)|a few days|weekend|уикенд\w*|wochenende|end of the (?:week|month|year)|"
    r"края на)(?!\w)")
_UNREAD_CLOCK_RX = re.compile(r"(?i)(?<![\w.,:/$€£-])(?:(?:[01]?\d|2[0-3])\.[0-5]\d(?![\d.,])(?!\s*(?:лв|лева|lv|leva|eur|евро|€|\$|usd|"
                              r"кг|kg|г\b|л\b|ml|мл|%|км|km|м\b|см|cm|mm|мм))|\d{1,2}\s?h(?!\w))")
_A_NUMBER = (r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|един|два|три|четири|пет|шест|седем|"
             r"осем|девет|десет|единадесет|дванадесет|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf)")
# an hour said in a way not read here ("at three", "tonight 9"): 09:00 must not take its place
_LOOSE_HOUR_RX = re.compile(
    r"(?i)(?<!\w)(?:at about|around|about|at|um|gegen|към|около|в|във)\s+" + _A_NUMBER + r"(?![\w:/-]|[.,]\d)|"
    r"\x00[\s,]*" + _A_NUMBER + r"(?![\w:/-]|[.,]\d)|(?<![\w.,:/-])" + _A_NUMBER + r"[\s,]*\x00")
ISO_RX = re.compile(r"(?i)(?<![\w-])(?:(?:on|на|am)\s+)?(\d{4})-(\d{2})-(\d{2})(?:(?:T|,?\s+)(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?(?!\w)")
# full names only: "sun", "sat" or "wed" are ordinary words too ("the sun at 6", "I sat at 5")
_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
             "понеделник": 0, "вторник": 1, "сряда": 2, "четвъртък": 3, "петък": 4, "събота": 5, "неделя": 6,
             "montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5, "sonnabend": 5,
             "sonntag": 6}
_WD_ALT = "|".join(sorted(_WEEKDAYS, key=len, reverse=True))
WEEKDAY_RX = re.compile(r"(?i)(?<![\w-])(?:(?:on|this|next|в|във|този|тази|следващия|следващата|am|diesen|nächsten|kommenden)\s+)?(" +
                        _WD_ALT + r")(?:(?<=tag)s|(?<=woch)s|(?<=abend)s)?(?![\w-])")
_MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
           "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
           "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
           "януари": 1, "февруари": 2, "март": 3, "април": 4, "май": 5, "юни": 6, "юли": 7, "август": 8,
           "септември": 9, "октомври": 10, "ноември": 11, "декември": 12}
_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))
# "20 November", "20 ноември 2027", "November 20" and "on 20.11", "на 20.11.2026", "20/11/2026"
DAY_MONTH_RX = re.compile(r"(?i)(?<![\w.])(\d{1,2})(?:st|nd|rd|th|-?ти|-?ри|-?ви)?\s+(" + _MONTH_ALT + r")(?:\s+(\d{4}))?(?![\w])")
MONTH_DAY_RX = re.compile(r"(?i)(?<![\w])(" + _MONTH_ALT + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?(?![\w])")
NUM_DATE_RX = re.compile(r"(?i)(?:(?<![\w.])(?:on|на)\s+(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?(?![\d.])"
                         r"|(?<![\w.:])(\d{1,2})[./](\d{1,2})[./](\d{4})(?![\d])"
                         # a bare "20.11" (the tools' own examples: "20.11 at 15:00") - but not an amount or a measure
                         r"|(?<![\w.:,/])(?<!version )(?<!версия )(?<!python )(?<!at )(?<!в )(?<!във )(?<!от )(?<!около )(?<!around )(?<!by )(\d{1,2})[./](\d{1,2})(?![\d.,/])(?!\s*(?:лв|lv|eur|евро|€|\$|usd|кг|kg|г\b|g\b|л\b|l\b|ml|мл"
                         r"|%|км|km|м\b|m\b|см|cm|mm|мм|h\b|ч\b|часа|min|мин|x\b|х\b)))")
ASK_RX = re.compile(r"(?is)^\s*(?:please\s+|моля\s+)?(?:remind\s+me|set\s+(?:a\s+)?reminder|напомн(?:и|яй)\s+ми|сложи\s+(?:ми\s+)?напомняне"
                    r"|припомн(?:и|яй)\s+ми)\b[\s,:]*(.*)$")

# ---------------------------------------------------------------- repeats (#170)
_EVERY = r"(?:every|each|всеки|всяка|всяко|jede[nrs]?)"
_NOT_THE = r"(?<!the )(?<!a )(?<!our )(?<!my )"  # "call me about the daily at 10" names a meeting
_REPEAT_RXS = tuple((name, re.compile(r"(?i)(?<!\w)(?:" + rx + r")"), " ") for name, rx in (
    ("daily", _EVERY + r"\s+(?:day|ден|tag)(?!\w)|(?:ежедневно|täglich)(?!\w)|" + _NOT_THE + r"daily(?=\s+(?:at|in)\b)"),
    # "every morning": only "every" goes away, the part of the day still says which hour is meant
    ("daily", r"(?:every|each|всяка|всяко|jeden)\s+(?=(?:morning|evening|night|afternoon|сутрин|вечер|abend)(?!\w))"),
    ("weekly", _EVERY + r"\s+(?:week|седмица|woche)(?!\w)|(?:ежеседмично|wöchentlich)(?!\w)|" + _NOT_THE + r"weekly(?=\s+(?:on|at)\b)"),
    ("weekly", _EVERY + r"\s+(?=(?:" + _WD_ALT + r")(?!\w))"),
    ("monthly", _EVERY + r"\s+(?:month|месец|monat)(?!\w)|(?:ежемесечно|monatlich)(?!\w)|" + _NOT_THE + r"monthly(?=\s+(?:on|at)\b)"),
    ("yearly", _EVERY + r"\s+(?:year|година|jahr)(?!\w)|(?:ежегодно|jährlich|annually)(?!\w)|" + _NOT_THE + r"yearly(?=\s+(?:on|at)\b)")))
# "jeden Morgen" is every morning, not "tomorrow"
_REPEAT_RXS += (("daily", re.compile(r"(?i)(?<!\w)jeden\s+morgen(?!\w)"), "morgens"),)
# "montags" is every Monday: only the "s" goes away
_REPEAT_RXS += (("weekly", re.compile(r"(?i)(?<!\w)(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)s(?!\w)"),
                 r"\1"),)
_NOT_A_REPEAT_HERE = re.compile(  # repeats Vaelon does not have
    r"(?i)(?<!\w)(?:(?:every|each)\s+(?:other|second|few|couple|\d+|two|three|hour|minute|weekday|workday|weekend)|weekdays|"
    r"twice|\d+\s+times\s+(?:a|per)|на всеки|всеки (?:втори|трети|\d+|два|три|час|делничен|работен|уикенд)|делнични дни|"
    r"през (?:ден|седмица)|\d+ пъти|два пъти|три пъти|alle \d+|jede[nr]? (?:zweite\w*|\d+|stunde|werktag)|werktags|"
    r"(?:" + _WD_ALT + r")s?\s*(?:,|and|и|und|&|\+)\s*(?:(?:every|всеки|всяка|jeden)\s+)?(?:" + _WD_ALT + r"))(?!\w)")
_MAYBE_REPEAT = re.compile(  # "every plant", "on Mondays", "quarterly": perhaps a repeat Vaelon does not have - the model decides
    r"(?i)(?<!\w)(?:every|each|всеки|всяка|всяко|jede[nrs]?|daily|weekly|monthly|yearly|annual|quarterly|hourly|nightly|fortnightly|"
    r"bi-?weekly|once (?:a|per) \w+|(?:mon|tues|wednes|thurs|fri|satur|sun)days|понеделниците|вторниците|средите|четвъртъците|"
    r"петъците|съботите|неделите|веднъж (?:на|в) \w+|дневно|всекидневно|седмично|месечно|годишно|тримесечно|ежечасно|"
    r"ежедневн\w*|ежеседмичн\w*|ежемесечн\w*|ежегодн\w*)(?!\w)")
_REPEAT_END = re.compile(  # "until 15 January", "for 5 days", "except Sunday": a repeat that stops - not one of these
    r"(?i)(?<!\w)(?:except|excluding|освен|außer|ausser|"
    r"(?:until|till|до|bis(?: zum)?)\s+(?:(?:the|края|ende)(?!\w)|next|следващ\w*|\d{1,2}[./]\d{1,2}|\d{4}-\d|"
    r"\d{1,2}(?:st|nd|rd|th|-?ти|-?ри|-?ви|\.)?\s*(?:януари|февруари|март|април|май|юни|юли|август|септември|октомври|ноември|декември|"
    r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*|(?:януари|февруари|март|април|май|юни|юли|август|септември|октомври|ноември|"
    r"декември|january|february|march|april|may|june|july|august|september|october|november|december|monday|tuesday|wednesday|"
    r"thursday|friday|saturday|sunday|понеделник|вторник|сряда|четвъртък|петък|събота|неделя)(?!\w))|"
    r"(?:for|за|für|в продължение на)\s+(?:\d+|a|one|two|three|few|няколко|един|два|три)\s+"
    r"(?:days?|weeks?|months?|years?|дни|дена|седмиц\w*|месец\w*|години|tage|wochen|monate))")
REPEAT_WORDS = {"daily": ("every day", "всеки ден"), "weekly": ("every week", "всяка седмица"),
                "monthly": ("every month", "всеки месец"), "yearly": ("every year", "всяка година")}


def read_repeat(text: str) -> tuple[str | None, str]:
    """How often ("" = once, None = not clear or not a repeat Vaelon has) and the text without the repeat words."""
    if _NOT_A_REPEAT_HERE.search(text):
        return None, text
    found, rest = set(), text
    for name, rx, instead in _REPEAT_RXS:
        rest, n = rx.subn(instead, rest)
        if n:
            found.add(name)
    if not found:
        return (None if _MAYBE_REPEAT.search(text) else ""), text
    if len(found) > 1 or _REPEAT_END.search(rest) or re.search(r"(?i)(?<!\w)(?:every|each|всеки|всяка|всяко|jede[nrs]?)(?!\w)", rest):
        return None, text
    return found.pop(), rest.strip()


# ---------------------------------------------------------------- the time in a sentence


def _next_leap(y: int) -> int:
    while not _cal.isleap(y):
        y += 1
    return y


def _part_hour(hh: int, part: str) -> int | None:
    """The hour on a 24-hour clock when a part of the day was said with it; None = the two do not fit."""
    if part == "morning":
        return hh if hh < 12 else None
    if part == "afternoon":
        return hh + 12 if 1 <= hh <= 7 else hh if 12 <= hh <= 18 else None
    if part == "evening":
        return hh + 12 if 5 <= hh <= 11 else hh if 17 <= hh <= 23 else None
    return hh + 12 if 7 <= hh <= 11 else hh if 1 <= hh <= 5 or 21 <= hh <= 23 else None


_GAP = r"[\s,]*(?:(?:at|в|във|um|on|на)\s+)?"


def _day_part(work: str) -> re.Match | None:
    """A part of the day that belongs to the time: it stands next to the day or to the hour ("утре вечер в 8",
    "at 3 in the afternoon"), not somewhere in what is to be remembered ("the evening report"). `work` holds NULs where
    a day or an hour was read."""
    for m in PART_RX.finditer(work):
        if re.search("\0" + _GAP + "$", work[:m.start()], re.I) or re.match(_GAP + "\0", work[m.end():], re.I):
            return m
    return None


_UNSURE = object()  # there is a time, but it may belong to what is to be remembered


def _clock(work: str) -> tuple[object, int, int, str]:
    """(the match, hour, minutes, am/pm) of the time in the sentence: "at 3" first, then "noon", then a lone "15:00".
    A lone time counts only at the start, at the end or next to the day: "the 15:00 meeting" is not when."""
    m = AT_RX.search(work)
    if m:
        return m, int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "")
    unsure = False
    for m in NOON_RX.finditer(work):
        if " " in m.group(0) or m.group(0).lower() == "mittags" or _BEFORE_A_TIME.search(work[:m.start()]):
            return m, 12, 0, "h"
    for m in CLOCK_RX.finditer(work):
        before, after = work[:m.start()], work[m.end():]
        first = bool(_BEFORE_A_TIME.search(before))
        next_to = first or bool(re.match(r"(?i)[\s,.!?]*$|" + _GAP + "\x00|[\\s,]+(?:" + _PART_ALT + ")", after))
        if m.group(1):
            hh, mm, suffix = int(m.group(1)), int(m.group(2)), (m.group(3) or "")
            if not suffix and hh < 7 and "\x00" not in work and not PART_RX.search(work):
                next_to = False  # "read John 3:16"
        elif m.group(4):
            hh, mm, suffix = int(m.group(4)), 0, m.group(5)
        elif m.group(6):
            hh, mm, suffix = int(m.group(6)), 0, m.group(7)
            if suffix.lower() in ("часа", "ч.", "ч"):
                if _FOR_HOURS.search(before):
                    continue  # "за 2 часа": how long
                next_to = first  # "да уча 8 часа" is how long as well
        else:
            hh, mm, suffix = int(m.group(8)), 0, ""
            next_to = first
        if next_to:
            return m, hh, mm, suffix
        unsure = True
    return (_UNSURE if unsure else None), 0, 0, ""


def _next_start(date: tuple, hh: int, mm: int, repeat: str, now: float) -> float | None:
    """The first time after `now` of a repeat whose first day has passed ("every month on 1.12", said on 31.12)."""
    from . import agenda

    try:
        first = _dt.datetime(*date, hh, mm)
        for n in range(1, 5000):
            at = agenda._step(first, repeat, n)
            if at.timestamp() > now and (repeat in ("daily", "weekly") or at.day == first.day):
                return at.timestamp()
    except (ValueError, OverflowError, OSError):
        pass
    return None


def _read(text: str, now: float | None, repeating: str | bool) -> tuple[float | None, str, bool, bool]:
    """(timestamp or None, the text without the time words, was an hour said, was a date said)."""
    now = now or time.time()
    nothing = (None, text, False, False)
    if _UNREAD_RX.search(text):
        return nothing
    lt = time.localtime(now)
    today = _dt.date(lt.tm_year, lt.tm_mon, lt.tm_mday)
    work = text  # what was read is overwritten with NULs, so that the words around it can still be found
    date = None  # (year, month, day) from a date, a weekday or "in 3 days"; None = today / relative day word
    explicit_year = False

    def blank(a: int, b: int) -> None:
        nonlocal work
        work = work[:a] + "\0" * (b - a) + work[b:]

    def left() -> str:
        return re.sub(r"\s+", " ", work.replace("\0", " ")).strip()

    m = ISO_RX.search(text)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        blank(m.start(), m.end())
        if m.group(4):
            try:
                return time.mktime((y, mo, d, int(m.group(4)), int(m.group(5)), 0, 0, 0, -1)), left(), True, True
            except (ValueError, OverflowError):
                return nothing
        try:
            _dt.date(y, mo, d)
        except ValueError:
            return nothing
        date, explicit_year = (y, mo, d), True  # "2027-03-03 at 15:00": the time stands in words after it (#168)
    m = None if date else IN_RX.search(work)
    if m:
        raw = (m.group(1) or "1").lower().replace(",", ".")
        amount = _NUM_WORDS.get(raw) if raw in _NUM_WORDS else float(raw)
        unit = next(v for k, v in UNITS.items() if m.group(2).lower().startswith(k))
        if unit < 86400 or amount * unit % 86400:  # minutes and hours: that exact moment
            return now + amount * unit, (text[:m.start()] + text[m.end():]).strip(), True, False
        try:  # days and weeks give the date; the hour is read below ("in 3 days at 10")
            then = today + _dt.timedelta(days=int(amount * unit // 86400))
        except OverflowError:
            return nothing
        date, explicit_year = (then.year, then.month, then.day), True
        blank(m.start(), m.end())
    for rx in () if date else (DAY_MONTH_RX, MONTH_DAY_RX, NUM_DATE_RX):
        m = rx.search(work)
        if not m:
            continue
        if rx is DAY_MONTH_RX:
            d, mo, y = int(m.group(1)), _MONTHS[m.group(2).lower()], m.group(3)
        elif rx is MONTH_DAY_RX:
            mo, d, y = _MONTHS[m.group(1).lower()], int(m.group(2)), m.group(3)
        else:
            if m.group(1):
                d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
            elif m.group(4):
                d, mo, y = int(m.group(4)), int(m.group(5)), m.group(6)
            else:
                d, mo, y = int(m.group(7)), int(m.group(8)), None
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            continue
        explicit_year = bool(y)
        year = (int(y) + 2000 if len(y) == 2 else int(y)) if y else lt.tm_year
        try:  # "31.11" or "29 February" in a common year must not roll over into the next month
            _dt.date(year if explicit_year or not (mo == 2 and d == 29) else _next_leap(year), mo, d)
        except ValueError:
            return nothing
        if mo == 2 and d == 29 and not explicit_year:
            year = _next_leap(year)
        date = (year, mo, d)
        blank(m.start(), m.end())
        break
    if date is None and (_UNREAD_DAY_RX.search(work) or not DAY_RX.search(work) and _UNREAD_PERIOD_RX.search(work)):
        return nothing
    weekday = False
    if date is None:
        m = WEEKDAY_RX.search(work)
        if m:
            ahead = (_WEEKDAYS[m.group(1).lower()] - lt.tm_wday) % 7
            if not repeating:
                ahead = ahead or 7  # "on Friday" said on a Friday: next week (today would be "today")
            then = today + _dt.timedelta(days=ahead)
            date, weekday = (then.year, then.month, then.day), True
            blank(m.start(), m.end())
    dated = date is not None
    said = list(DAY_RX.finditer(work))
    said = [m for m in said if not work[m.end():].startswith(("'s", "’s"))] or said  # "today's invoice" names no day
    ahead_of = [2 if "after" in (w := m.group(1).lower()) else
                {"tomorrow": 1, "утре": 1, "morgen": 1, "вдругиден": 2, "übermorgen": 2}.get(w, 0) for m in said]
    if len(set(ahead_of)) > 1:
        return nothing  # "remind me today to get ready for tomorrow": which day?
    day, add_days, tonight = (said[0] if said else None), (ahead_of[0] if said else 0), False
    if day:
        tonight = day.group(1).lower() in ("tonight", "довечера")
        blank(day.start(), day.end())
    at, hh, mm, suffix = _clock(work)
    if at is _UNSURE:
        return nothing
    if at:
        start, end = at.start(), at.end()
        blank(start, end)
        ranged = at.group(0).lower().startswith("от") or re.search(r"(?i)(?<!\w)(?:from|от|von)\s*$", work[:start])
        tail = re.match(r"(?i)\s*(?:-|–" + ("|to|till|until|до|bis" if ranged else "") +
                        r")\s*\d{1,2}(?:[:.]\d{2})?(?:\s*(?:ч\.?|часа|uhr|a\.?m\.?|p\.?m\.?))?(?![\d\w])", work[end:])
        if tail:  # "from 15:00 to 16:00": the end of it is not part of the title
            blank(end, end + tail.end())
            lead = re.search(r"(?i)(?<!\w)(?:from|от|von)\s*$", work[:start])
            if lead:
                blank(lead.start(), start)
    part = _day_part(work)
    name = part.lastgroup if part else "evening" if tonight else ""
    if tonight and name == "morning":
        return nothing
    if part:
        blank(part.start(), part.end())
    if not day and not at and date is None:
        return nothing
    if at:
        suffix = suffix.lower().replace(".", "")
        if suffix == "pm" and hh < 12:
            hh += 12
        if suffix == "am" and hh == 12:
            hh = 0
        if suffix in ("ч", "часа", "o'clock") and at.re is CLOCK_RX and hh < 7 and not name:
            return nothing  # "2 ч." alone: two o'clock or two hours?
        if name and suffix not in ("am", "pm"):
            hh = _part_hour(hh, name)
        if hh is None or hh > 23 or mm > 59:
            return nothing
        again = AT_RX.search(work)
        if again:
            blank(again.start(), again.end())
    else:
        if _UNREAD_CLOCK_RX.search(work) or (day or date or part) and _LOOSE_HOUR_RX.search(work):
            return nothing  # "Friday 14.30", "at three": a time that is not read - do not put 09:00 in its place
        hh = _PART_HOUR.get(name, 9)
    timed = at is not None
    rest = left()
    if date is None:
        then = today + _dt.timedelta(days=add_days)
        date = (then.year, then.month, then.day)
        ts = time.mktime((*date, hh, mm, 0, 0, 0, -1))
        if ts <= now and not day:
            then += _dt.timedelta(days=1)  # "at 8" when it is already past 8: tomorrow
            ts = time.mktime((then.year, then.month, then.day, hh, mm, 0, 0, 0, -1))
        return ts, rest, timed, False
    try:
        ts = time.mktime((date[0], date[1], date[2], hh, mm, 0, 0, 0, -1))
    except (OverflowError, ValueError):
        return nothing
    if repeating == "monthly" and not explicit_year and not weekday and (_dt.date(*date) - today).days > 60:
        date = (date[0] - 1, date[1], date[2])  # "every month on 1.12", said in January: it began, it does not wait
        ts = time.mktime((date[0], date[1], date[2], hh, mm, 0, 0, 0, -1))
    if repeating in REPEAT_WORDS and not weekday and ts <= now:
        passed = (today - _dt.date(*date)).days
        if repeating in ("monthly", "yearly") or explicit_year or 0 <= passed <= 60:
            later = _next_start(date, hh, mm, repeating, now)
            return (later, rest, timed, dated) if later else nothing
    if weekday and repeating and ts <= now:
        then = _dt.date(*date) + _dt.timedelta(days=7)
        ts = time.mktime((then.year, then.month, then.day, hh, mm, 0, 0, 0, -1))
    if not weekday and not explicit_year and ts < now - 86400:
        ts = time.mktime((date[0] + 1, date[1], date[2], hh, mm, 0, 0, 0, -1))  # "20 March" said in November: next year
    return ts, rest, timed, dated


def read_when(text: str, now: float | None = None, repeating: str | bool = False) -> tuple[float | None, str, bool]:
    """(time as a timestamp or None, the text without the time words, was an hour of the day said)."""
    return _read(text, now, repeating)[:3]


def has_date(text: str) -> bool:
    """Was a day said (a date, a weekday, "tomorrow"), not only an hour?"""
    return _read(text, None, True)[3] or bool(DAY_RX.search(text))


def parse_when(text: str, now: float | None = None, repeating: str | bool = False) -> tuple[float | None, str]:
    """(time as a timestamp or None, the text without the time words)."""
    return _read(text, now, repeating)[:2]


def clean_text(rest: str) -> str:
    """'to call mum' / 'да платя тока' / 'that the oven is on' -> the thing to remember."""
    rest = re.sub(r"(?i)^[\s,:-]*(?:to|that|about|да|че|за)\s+", "", rest.strip())
    return rest.strip(" .,:;-") or "Reminder"


def _path() -> Path:
    return config.HOME / FILE


def load(strict: bool = False) -> list[dict]:
    """The reminders. `strict` (before every write): a file that exists but cannot be read raises - an empty-looking
    read followed by a write would wipe every reminder."""
    p = _path()
    if not p.exists():
        return []
    try:
        return json.loads(vault.decrypt_text(p.read_text("utf-8").strip()))
    except Exception:
        if strict:
            raise RuntimeError("the reminders file could not be read, so nothing was changed")
        return []


def _store(items: list[dict]) -> None:
    config.HOME.mkdir(parents=True, exist_ok=True)
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(vault.encrypt_text(json.dumps(items, ensure_ascii=False)), "utf-8")
    vault.replace(tmp, _path())


def add(when: float, text: str, repeat: str = "") -> dict:
    item = {"id": uuid.uuid4().hex[:6], "when": float(when), "text": text.strip()[:300]}
    if repeat in REPEAT_WORDS:  # "first" keeps the day of the month: 31.01 -> 28.02 -> 31.03
        item.update(repeat=repeat, first=float(when))
    with _lock:
        _store(load(strict=True) + [item])
    return item


def cancel(rid: str) -> bool:
    with _lock:
        items = load(strict=True)
        kept = [i for i in items if i["id"] != rid]
        if len(kept) != len(items):
            _store(kept)
        return len(kept) != len(items)


def describe(ts: float, bg: bool = False, now: float | None = None, dated: bool = False) -> str:
    """`dated`: in a confirmation "tomorrow" also carries its date (#170)."""
    now = now or time.time()
    lt, today = time.localtime(ts), time.localtime(now)
    hhmm = time.strftime("%H:%M", lt)
    days = (time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
            - time.mktime((today.tm_year, today.tm_mon, today.tm_mday, 0, 0, 0, 0, 0, -1))) / 86400
    if round(days) == 0:
        return ("днес в " if bg else "today at ") + hhmm
    if round(days) == 1:
        day = f" ({lt.tm_mday:02d}.{lt.tm_mon:02d})" if dated else ""
        return ("утре" + day + " в " if bg else "tomorrow" + day + " at ") + hhmm
    return time.strftime("%d.%m.%Y ", lt) + ("в " if bg else "at ") + hhmm


def notify(title: str, text: str, kind: str = "reminder", toast: bool = True) -> dict:
    """Tell the user something now: a notice for the app, and a Windows notification."""
    global _seq
    with _lock:
        _seq += 1
        note = {"id": _seq, "ts": time.time(), "kind": kind, "title": title[:80], "text": text[:600]}
        NOTICES.append(note)
        del NOTICES[:-50]
    if toast:
        threading.Thread(target=windows_toast, args=(title, text), daemon=True).start()
    return note


def notices_since(last: int) -> list[dict]:
    with _lock:
        return [n for n in NOTICES if n["id"] > last]


TOAST_PS1 = r"""param($TitleFile, $TextFile)
$title = [IO.File]::ReadAllText($TitleFile, [Text.Encoding]::UTF8)
$text = [IO.File]::ReadAllText($TextFile, [Text.Encoding]::UTF8)
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$nodes = $xml.GetElementsByTagName("text")
$nodes.Item(0).AppendChild($xml.CreateTextNode($title)) | Out-Null
$nodes.Item(1).AppendChild($xml.CreateTextNode($text)) | Out-Null
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)
"""


def windows_toast(title: str, text: str) -> bool:
    """A native notification. Windows: the words travel in files, never on a command line. macOS: Notification
    Center, the words as arguments. Best effort."""
    if sys.platform == "darwin":
        from . import platform_mac

        return platform_mac.notify(title, text)
    if sys.platform != "win32":
        return False
    try:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "toast.ps1").write_text(TOAST_PS1, "utf-8-sig")
            (d / "title.txt").write_text(title[:80], "utf-8")
            (d / "text.txt").write_text(text[:300], "utf-8")
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(d / "toast.ps1"),
                                str(d / "title.txt"), str(d / "text.txt")], capture_output=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode == 0
    except Exception:
        return False


def _next_time(item: dict, now: float) -> float | None:
    """When a repeating reminder rings after `now`. A PC that was off gets one notice, not one per missed day."""
    from . import agenda

    try:
        first = _dt.datetime.fromtimestamp(item.get("first") or item["when"])
        for n in range(1, 100_000):
            at = agenda._step(first, item["repeat"], n).timestamp()
            if at > now:
                return at
    except (ValueError, OverflowError, OSError):
        pass
    return None


def fire_due(now: float | None = None, toast: bool = True) -> list[dict]:
    """Fire every reminder whose time has come (a repeating one stays, moved to its next time). Returns the fired ones."""
    now = now or time.time()
    with _lock:
        items = load()
        due = [i for i in items if i["when"] <= now]
        if due:
            later = [{**i, "when": _next_time(i, now)} for i in due if i.get("repeat") in REPEAT_WORDS]
            _store([i for i in items if i["when"] > now] + [i for i in later if i["when"] is not None])
    for i in due:
        from . import texts

        notify(texts.tr("title.reminder"), i["text"], "reminder", toast)
    return due


_watching = False


def watch(poll_seconds: float = 5.0, cfg=None) -> None:
    """Start the background thread that fires reminders (once per process). `cfg` (the app's settings) tells where
    recurring invoices put their PDFs."""
    global _watching
    if _watching:
        return
    _watching = True

    def loop():
        from . import company

        company.system()  # this thread is Vaelon itself: it only marks what it announced
        try:
            conf = cfg or config.Config.load()
        except Exception:
            conf = None
        while True:
            try:
                fire_due()
            except Exception:
                pass
            try:  # appointments in the calendar: announced `remind` minutes before they start
                from . import agenda

                agenda.fire_due()
            except Exception:
                pass
            if conf is not None:
                try:  # attached files older than the owner chose (off by default; at most once an hour)
                    from . import attachments

                    attachments.auto_clean(conf)
                except Exception:
                    pass
            for d in company.all_dirs():  # every company's bills and deals, not only the one that is open
                try:  # bound to that company and its owner: its PDFs go to its own output folder
                    company.bind(company.owner_id() if company.enabled() else None,
                                 company.PERSONAL if d == config.HOME else d.name)
                except Exception:
                    continue
                with company.use_dir(d):
                    try:  # bills: a few days before the due date, on the day, and once when overdue
                        from . import bills

                        bills.fire_due()
                    except Exception:
                        pass
                    try:  # deals: the day of a next step, and a passed close date
                        from . import deals

                        deals.fire_due()
                    except Exception:
                        pass
                    try:  # quotes: a few days before they expire, and once when they have
                        from . import quotes

                        quotes.fire_due()
                    except Exception:
                        pass
                    try:  # recurring invoices: made on their day (never sent)
                        from . import recurring

                        recurring.run_due(conf)
                    except Exception:
                        pass
                    try:  # overdue invoices: a reminder DRAFT for the client (never sent by itself)
                        from . import payreminders

                        payreminders.fire_due()
                    except Exception:
                        pass
                company.unbind()
            company.unbind()
            time.sleep(poll_seconds)

    threading.Thread(target=loop, daemon=True, name="vaelon-reminders").start()


def from_request(request: str, bg: bool, now: float | None = None) -> str | None:
    """Answer for 'remind me ...' requests, or None if this is not one / the time is unclear."""
    m = ASK_RX.match(request or "")
    if not m:
        return None
    repeat, words = read_repeat(m.group(1))
    if repeat is None:
        return None
    when, rest, _timed, dated = _read(words, now, repeat)
    if when is None or when < (now or time.time()) - 60:
        return None  # no clear time, or one that has passed: let the model ask (#170)
    if repeat in ("monthly", "yearly") and not dated:
        return None  # which day of the month?
    item = add(when, clean_text(rest), repeat)
    at = describe(when, bg, now, dated=True)
    if repeat:
        every = REPEAT_WORDS[repeat][1 if bg else 0]
        return (f"Ще ти напомням {every}, следващият път {at}: {item['text']}" if bg
                else f"I will remind you {every}, next {at}: {item['text']}")
    return (f"Ще ти напомня {at}: {item['text']}" if bg
            else f"I will remind you {at}: {item['text']}")
