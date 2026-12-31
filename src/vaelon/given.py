"""The details of a saved record come from the person, not from the model's imagination (#168).

A small local model fills in what nobody said: an old date for an expense, a monthly repeat for a bill, even the amount
from the example in a tool's description. Before a money or calendar tool runs, `settle` compares its arguments with
what was really said or read:

  - a day that stands in the request is worked out here ("yesterday", "in two weeks"), whatever the model wrote;
  - an optional detail is left out when NOTHING speaks for it, so the tool uses its normal value (today, no repeat).
    When something does, but it cannot be worked out here ("on New Year's Eve"), a likely value of the model stays;
  - without an amount or a time there is nothing to save: the person is asked.

It only takes away, corrects or asks. It never approves anything: the approval card comes later and shows the final
values. The rules are word lists, so an unusual wording can get past them or cost a detail; the tool's result names
what was left out.
English, Bulgarian and German.
"""
from __future__ import annotations

import calendar as _cal
import re
import unicodedata
from datetime import date, timedelta

from . import bills as B, reminders

RULES = {  # tool: {argument: how it is checked}
    "expense_add": {"amount": "amount", "date": "past", "note": "what"},
    "income_add": {"amount": "amount", "date": "past", "note": "what"},
    "bill_add": {"amount": "amount", "due": "due", "number": "code", "notes": "words", "repeat": "repeat", "remind": "remind"},
    "bill_update": {"due": "due", "repeat": "repeat"},
    "bill_paid": {"date": "paid"},
    "invoice_paid": {"date": "paid"},
    "invoice_create": {"items": "price"},
    "quote_create": {"items": "price"},
    "recurring_add": {"items": "price", "first": "due"},
    "budget_set": {"amount": "amount"},
    "cashflow_balance": {"amount": "amount"},
    "event_add": {"when": "event", "duration": "duration", "place": "place", "notes": "words", "remind": "remind", "repeat": "repeat"},
    "event_move": {"when": "when"},
    "remind": {"when": "when", "repeat": "repeat"},
}
_USUAL = {"remind": ("3", "15", "15 min", "15 minutes"), "duration": ("1 hour", "1h", "60", "60 min")}  # what the tools use anyway
_LONG = 20_000  # characters of one text that are looked at
_ATTACHED = re.compile(r"\[Attached file: [^\]\n]+\]")  # a number or a date in a file's name was not said

# ---------------------------------------------------------------- numbers in words
_N = {w: n for n, words in {
    1: "a an one един една едно ein eine einen einem einer", 2: "two два две zwei", 3: "three три drei", 4: "four четири vier",
    5: "five пет fünf", 6: "six шест sechs", 7: "seven седем sieben", 8: "eight осем acht", 9: "nine девет neun",
    10: "ten десет zehn", 12: "twelve дванадесет дванайсет zwölf", 14: "fourteen четиринадесет четиринайсет vierzehn",
    15: "fifteen петнадесет петнайсет fünfzehn", 20: "twenty двадесет двайсет zwanzig", 30: "thirty тридесет трийсет dreißig"}.items()
    for w in words.split()}
_N_ALT = "|".join(sorted(_N, key=len, reverse=True))
_IN_WORDS = re.compile(  # an amount: "five euros", "twenty"
    r"(?i)(?<!\w)(?:(?:" + _N_ALT + r")\s+(?:" + B._CUR_ALT + r")|"
    r"ten|eleven|twelve|\w{2,6}teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty(?:[ -]\w+)?|hundred|thousand|"
    r"десет|\w{2,8}(?:надесет|найсет)|\w{2,8}десет|двайсет|трийсет|четирийсет|шейсет|сто|двеста|триста|\w{3,6}стотин|хиляда|хиляди|"
    r"zehn|elf|zwölf|\w{2,8}zehn|\w{2,20}zig|dreißig|\w{0,12}hundert|\w{0,12}tausend)(?!\w)")
_BIG = re.compile(r"(?i)\d\s*(?:k|thousand|million|хил\w*|млн|милион\w*|tsd|tausend|millionen?)(?!\w)")

# ---------------------------------------------------------------- days
_WEEKDAYS = {**reminders._WEEKDAYS, "montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5,
             "sonnabend": 5, "sonntag": 6}
_LAST = r"last|past|минал(?:ия|ата)|предн(?:ия|ата)|letzten?|vergangenen?|vorigen?"
_WEEKDAY = re.compile(rf"(?i)(?<![\w-])(?:({_LAST})\s+|(on|this|в|във|този|тази|am|diesen)\s+|"
                      rf"(next|following|следващ(?:ия|ата)|другия|другата|nächsten?|kommenden?)\s+)?"
                      rf"({'|'.join(sorted(_WEEKDAYS, key=len, reverse=True))})(?![\w-])(?!['’]s)")
_NEAR_DAYS = [(re.compile(rf"(?i)(?<!\w)(?:{rx})(?!\w)"), n) for rx, n in (
    (r"the\s+day\s+before\s+yesterday|онзи\s+ден|завчера|vorgestern", -2),
    (r"(?<!before\s)yesterday|last\s+night|вчера|снощи|gestern", -1),
    (r"tonight|this\s+(?:morning|afternoon|evening)|довечера|тази\s+(?:сутрин|вечер)|heute", 0),
    (r"(?<!heute\s)(?<!gestern\s)(?<!guten\s)(?<!jeden\s)(?<!am\s)morgen", 1),
    (r"the\s+day\s+after\s+tomorrow|вдругиден|übermorgen", 2))]
_UNIT = r"(days?|дни|дена|ден|tag(?:en?)?|weeks?|седмиц[аи]|wochen?|months?|месец[аи]?|monat(?:en?)?)"
_AWAY = [(re.compile(rf"(?i)(?<!\w){rx}(?!\w)"), sign) for rx, sign in (
    (rf"(\d{{1,3}}|{_N_ALT})\s+{_UNIT}\s+ago", -1), (rf"(?:преди|vor)\s+(?:(\d{{1,3}}|{_N_ALT})\s+)?{_UNIT}", -1),
    (rf"(?:in|след)\s+(?:(\d{{1,3}}|{_N_ALT})\s+)?{_UNIT}", 1))]
_MORE_MONTHS = {**{k: n for n, words in {
    1: "januar jänner ян яну", 2: "februar feber фев", 3: "märz мар", 4: "апр", 5: "mai", 6: "juni", 7: "juli", 8: "авг", 9: "сеп септ",
    10: "oktober okt окт", 11: "ное ноем", 12: "dezember dez дек"}.items() for k in words.split()}, **B._MONTHS}
_MON = "|".join(sorted(_MORE_MONTHS, key=len, reverse=True))
_DAY_MONTH = re.compile(rf"(?i)(?<![\d.,])(\d{{1,2}})(\.|st|nd|rd|th|-?ти|-?ри|-?ви|-?ми|-?и)?\s*(?:of\s+)?(?<!\d)({_MON})(?!\w)\.?(?:\s+(\d{{4}}))?")
_ORDINAL = re.compile(  # "the 5th", "на 24-ти", "am 24."
    rf"(?i)(?<![\w.,])(?:(\d{{1,2}})(?:st|nd|rd|th)(?=\s*(?:$|[.,;:!?)]|(?:at|for|and|please|every|to|from|in)\b))|(\d{{1,2}})-?(?:ти|то|ви|ри|ро|ми|мо|и)(?!\w)(?!\s+(?:{_MON}))|"
    rf"(?:am|zum|bis|vom)\s+(\d{{1,2}})\.(?!\d|\s*(?:{_MON})(?!\w)))")
_MONTH_END = re.compile(r"(?i)(?<!\w)(?:(?:the\s+)?end\s+of\s+(?:the|this)\s+month|(?:края|краят)\s+на\s+(?:този\s+)?месеца|ende\s+(?:des|dieses)\s+monats|monatsende)(?!\w)")
_DAY_SIGN = re.compile(  # a day was said, perhaps not one that can be worked out here
    rf"(?i)(?<!\w)(?:(?!(?:may|mar|mai|ян)(?!\w))(?:{_MON})|(?:in|of|late|early|this|last|next)\s+(?:may|mar)|(?:im|ende|anfang|mitte)\s+mai|"
    rf"(?:{'|'.join(w for w in _WEEKDAYS if len(w) > 3)})(?!['’]s)|(?:due|by|on|last|next|until)\s+(?:mon|tues?|wed|thu(?:rs?)?|fri|sat|sun)|"
    r"(?:am|bis|vom)\s+(?:mo|di|mi|do|fr|sa|so)|"
    r"(?:last|past|next|previous|this|coming)\s+(?:few\s+)?(?:days?|weeks?|weekend|month|year)|(?:days?|weeks?|months?)\s+ago|the\s+weekend|"
    r"(?:end|start|beginning|middle)\s+of|christmas|new\s+year\w*|easter|halloween|"
    r"(?:минал|предн|следващ|друг|тоз|таз)\w*\s+(?:седмиц|месец|годин|уикенд)\w*|преди\s+(?:\w+\s+)?(?:дни|седмиц\w*|месец\w*)|"
    r"края\s+на|краят\s+на|началото\s+на|средата\s+на|уикенда|коледа|бъдни|великден|нова\s+година|"
    r"(?:letzte|vorige|vergangene|nächste|kommende|diese)\w*\s+(?:tage|woche|monat|jahr)\w*|wochenende|(?:ende|anfang|mitte)\s+(?:des|der|dieser?|nächster?)|"
    r"weihnacht\w*|heiligabend|ostern|silvester|neujahr)(?!\w)"
    r"|(?<!\w)\d{1,2}(?:st|nd|rd|th|-(?:ти|ви|ри|ми|и))(?!\w)")
_SIGN = re.compile(  # any sign of a time, for an appointment or a reminder
    _DAY_SIGN.pattern + r"|(?<!\w)(?:noon|midnight|morning|afternoon|evening|night|now|soon|later|after|before|within|weeks?|days?|"
    r"об[ея]д|полунощ|сутрин\w*|вечер\w*|следобед|сега|скоро|после|след|преди|по-късно|седмиц\w*|дни|дена|"
    r"mittags?|mitternacht|abends?|vormittag|nachmittag|jetzt|bald|später|nach|vor|wochen?|tagen?)(?!\w)")
_CLOCK = re.compile(rf"(?i)(?<!\d)(\d{{1,2}}):(\d{{2}})(?!\d)|(?<![\d.,:])(\d{{1,2}})\s*(am|pm)(?!\w)")
_HOUR = re.compile(rf"(?i)(?<!\w)(?:at|в|във|um)\s+(?:\d{{1,2}}|{_N_ALT})(?!\w)(?!\s*(?:{B._CUR_ALT})(?!\w))|"
                   rf"(?<!\w)(?:in|след)\s+(?:\d{{1,3}}|{_N_ALT}|половин|half|einer\s+halben)\s+(?:an?\s+)?(?:min|мин|hour|час|stund)\w*|"
                   rf"(?<!\d)\d{{1,2}}\s*(?:часа|ч\.|uhr)(?!\w)")


def _months_on(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, _cal.monthrange(y, m + 1)[1]))


def _on_the(n: int, today: date, past: bool) -> date | None:
    """"the 5th": the last one for money that was spent, the next one for a bill to pay."""
    for step in range(13):
        first = _months_on(today.replace(day=1), -step if past else step)
        if 1 <= n <= _cal.monthrange(first.year, first.month)[1]:
            d = first.replace(day=n)
            if d <= today if past else d >= today:
                return d
    return None


def _marks(text: str, today: date, past: bool):
    """(day, start, end) of every day in the text that can be worked out."""
    yield from B.dates_in(text, today, past)
    for m in _DAY_MONTH.finditer(text):
        word = m.group(3).lower()
        if word in B._MONTHS and not (m.group(2) in ("-и", "и") or re.search(r"(?i)\bof\b", m.group())):
            continue  # B.dates_in has it
        if word == "mai" and m.group(2) != ".":
            continue  # "2 mai tais"
        try:
            mo, d, y = _MORE_MONTHS[word], int(m.group(1)), int(m.group(4) or today.year)
            found = date(y, mo, d)
            if not m.group(4) and past:
                found = B.last_such_day(mo, d, today)
            elif not m.group(4) and found < today - timedelta(days=183):
                found = date(y + 1, mo, d)
            yield found, m.start(), m.end()
        except ValueError:
            continue
    for rx, n in _NEAR_DAYS:
        for m in rx.finditer(text):
            yield today + timedelta(days=n), m.start(), m.end()
    for rx, sign in _AWAY:
        for m in rx.finditer(text):
            n, unit = m.group(1) or "1", m.group(2).lower()
            n = sign * (int(n) if n.isdigit() else _N[n.lower()])
            yield (_months_on(today, n) if unit.startswith(("month", "месец", "monat")) else
                   today + timedelta(days=n * (7 if unit.startswith(("week", "седм", "woche")) else 1))), m.start(), m.end()
    for m in _ORDINAL.finditer(text):
        d = _on_the(int(next(g for g in m.groups() if g)), today, past)
        if d:
            yield d, m.start(), m.end()
    if not past:
        for m in _MONTH_END.finditer(text):
            yield _months_on(today.replace(day=1), 1) - timedelta(days=1), m.start(), m.end()
    for m in _WEEKDAY.finditer(text):
        wd = _WEEKDAYS[m.group(4).lower()]
        if m.group(3):
            continue  # "next Friday" on a Sunday: this week's or the one after?
        if m.group(1) or past and m.group(2):  # "I paid on Friday": the last one; "last Friday" is never today
            back = (today.weekday() - wd) % 7
            yield today - timedelta(days=back or (7 if m.group(1) else 0)), m.start(), m.end()
        elif not past:
            yield today + timedelta(days=(wd - today.weekday()) % 7 or 7), m.start(), m.end()


_FROM_THERE = re.compile(  # "the first Monday of February", "a week from Monday", "the day before my exam on 10 January"
    r"(?i)(?<!\w)(?:before|after|following|starting|beginning|(?:next|last|previous)\s+month|(?:days?|weeks?|months?)\s+from|"
    r"(?:first|second|third|fourth|last|1st|2nd|3rd|4th)\s+\w+\s+(?:of|in)|"
    r"преди|след|считано|започва\w*|начало|(?:следващ|друг|минал|предн)\w*\s+месец|(?:ден|дни|седмиц[аи]|месеца?)\s+от|"
    r"(?:първ|втор|трет|четвърт|последн)\w*\s+\w+\s+(?:на|от|през)|"
    r"vor|nach|danach|davor|ab|beginnend|(?:nächste|letzte|vorige|kommende)\w*\s+monat\w*|"
    r"(?:erste|zweite|dritte|vierte|letzte)\w*\s+\w+\s+(?:im|des))(?!\w)")


def _relative(text: str, today: date) -> bool:
    """Is a day of the text perhaps only the point to count from? "Yesterday" and "in 2 weeks" never are."""
    if re.search(r"(?i)(?<!\w)(?:first|second|third|fourth|last|първ\w+|втор\w+|трет\w+|последн\w+|erste\w*|letzte\w*)\s+\w+\s+(?:of|in|на|през|im)(?!\w)", text):
        return True
    rest = text
    for rx, _n in _AWAY + _NEAR_DAYS:
        rest = rx.sub(" ", rest)
    return bool(_FROM_THERE.search(rest)) and (rest == text or bool(days(rest, today)))


_NOT_ONE_DAY = re.compile(  # a time in the past that names no single day
    r"(?i)(?<!for )(?<!for the )(?<!за )(?<!\w)(?:(?:a\s+)?(?:few|couple\s+of|several|some)\s+(?:days|weeks|months)\s+(?:ago|back)|"
    r"(?:days|weeks)\s+back|\d+\s*(?:-|–|or|to)\s*\d+\s+(?:days|weeks)\s+ago|a\s+while\s+ago|the\s+other\s+(?:day|week)|"
    r"earlier\s+(?:this|in\s+the)\s+(?:week|month)|in\s+the\s+(?:last|past)\s+(?:\w+\s+)?(?:days?|weeks?|months?)|"
    r"(?:on|at|over)\s+the\s+weekend|преди\s+(?:(?:няколко|малко)\s+\w+|\w+\s*-\s*\w+\s+(?:дни|дена|седмици))|"
    r"(?:последн\w+|изминал\w+)\s+(?:няколко\s+)?(?:дни|седмиц\w*|месец\w*)|(?:през|на)\s+уикенда|"
    r"vor\s+(?:ein\s+paar|einigen|ein\s+bis\s+\w+)\s+(?:tagen|wochen)|in\s+den\s+letzten\s+\w+|neulich|am\s+wochenende)(?!\w)")
_FOR_THE_DAY = re.compile(r"(?i)(?<!\w)(?:for|за|für|until|till|by|до|bis)\s+$")  # "tickets for Friday" were paid today
_NOT_PAID_ON = re.compile(r"(?i)(?<!\w)(?:for|за|für|until|till|by|до|bis|from|от|vom|since|seit)\s+$")
_BY_WHEN = re.compile(r"(?i)(?:by|until|till|before|pay by|payable by|due|до|срок\w*|падеж|платима до|за плащане до)(?!\w)")
_MONEY_SIGN = re.compile(r"(?i)(?:[€$£]|(?<!\w)(?:eur|bgn|usd|gbp))\s*$")  # "€12.10" is an amount, not 12 October
_AN_ORDINAL = re.compile(r"(?i)\d(?:st|nd|rd|th|-?(?:ти|то|ви|ри|ро|ми|мо|и))?\.?\s*$")
_AFTER_AN_ORDINAL = re.compile(r"(?i)\s*(?:$|[.,;:!?)]|(?:at|for|за|für)(?!\w))")  # "на 3-ти етаж" is a floor
_LEAP_DAY = re.compile(r"(?i)(?<!\d)29(?:[./]0?2(?![./]?\d)|\s*(?:feb|фев)\w*)")


def spent_day(text: str, today: date | None = None) -> tuple[date | None, str, str]:
    """(the day money was spent, received or paid, the text without it, "" | "ask" | "future"). No day = None: today.
    "ask": a past time that is not one day, or two different days (#170)."""
    today = today or date.today()
    if _LAST_WEEK.search(text) or _NOT_ONE_DAY.search(text):
        return None, text, "ask"
    found, spans = set(), []
    for d, a, b in _marks(text, today, True):
        words = text[a:b].strip()
        lead = text[max(0, a - 60):a] + re.match(r"[^\d]*\s|", text[a:b]).group()
        if _MONEY_SIGN.search(text[:a]) or _PAPER.search(lead) or _DUE.search(lead) or _BY_WHEN.match(words):
            continue  # an amount, the date on the paper, the day it was to be paid by
        if words[:1].isdigit() and _NOT_PAID_ON.search(text[:a]):
            continue  # "the rent for 1.01": what it is for, not when it was paid
        if _ORDINAL.search(words) and _AN_ORDINAL.search(words) and not _AFTER_AN_ORDINAL.match(text[b:]):
            continue
        if d > today:  # "tickets for tomorrow" were paid today; a written date to come is refused
            if re.search(r"(?<!\d)\d{4}(?!\d)", words):
                return None, text, "future"
            if re.search(rf"(?i)\d{{1,2}}[./]\d{{1,2}}|(?<!\w)(?:{_MON})(?!\w)", words):
                return None, text, "ask"  # "the concert on 5 January", said in December: paid when?
            continue
        found.add(d)
        spans.append((a, b))
    if len(found) > 1 or not found and _LEAP_DAY.search(text):  # "29.02" in a year that has none
        return None, text, "ask"
    if not found:
        for m in _WEEKDAY.finditer(text):  # "20 euro Friday": which day? "a Friday night dinner" is a name
            if not (m.group(1) or m.group(2) or m.group(3) or _FOR_THE_DAY.search(text[:m.start()])) \
                    and re.match(r"(?i)[\s.,!?]*$|\s+(?:for|at|in|за|в|на|für|bei)(?!\w)", text[m.end():]):
                return None, text, "ask"
        return None, text, ""
    rest = list(text)
    for a, b in spans:
        rest[a:b] = " " * (b - a)
    left = re.sub(r"\s+", " ", "".join(rest)).strip()
    return found.pop(), re.sub(r"(?i)\s+(?:на|on|am)(?=$|\s+(?:за|for|für)(?!\w))", "", left), ""


def days(text: str, today: date | None = None, past: bool = False) -> set[date]:
    return {d for d, _a, _b in _marks(text[:_LONG], today or date.today(), past)}


def _without_days(text: str, today: date) -> str:
    """The text with its days and times of day blanked."""
    for _d, a, b in list(_marks(text, today, False)):
        text = text[:a] + " " * (b - a) + text[b:]
    return re.sub(r"\d{1,2}:\d{2}", " ", text)


# ---------------------------------------------------------------- amounts
_WORKED_OUT = re.compile(  # the amount may be the result of a calculation
    r"(?i)%|[*×/+=]|\d\s*x(?!\w)|(?<!\w)x\s*\d|(?<!\w)(?:half|quarter|third|each|per|split|shared?|double|twice|times|plus|minus|less|without|and|tip|vat|tax|total|sum|all|every|"
    r"половин\w*|четвърт|всек\w+|по|разделен\w*|двойно|плюс|минус|без|и|бакшиш|ддс|общо|сбор\w*|сума\w*|всички|"
    r"hälfte|halbe\w*|viertel|je|pro|jede\w*|geteilt|doppelt|ohne|und|trinkgeld|mwst|summe|insgesamt|alle)(?!\w)")


def _numbers(text: str) -> set[str]:
    """The numbers of a text as plain digits: "1 200,50" -> 120050; "12.50" -> 1250 and 125; "20.00" -> 2000 and 20."""
    out = set()
    for m in re.finditer(r"(?<!\d)\d{1,15}(?:[\s.,'’]\d{3}){0,4}(?:[.,]\d{1,2})?(?!\d)", text):
        raw = m.group()
        out.add(re.sub(r"\D", "", raw))
        cut = re.search(r"[.,](\d{1,2})$", raw)
        if cut:
            out.add(re.sub(r"\D", "", raw[:cut.start()]) + cut.group(1).rstrip("0"))
    return out


def _amount_given(value: str, said: "Said", today: date) -> bool:
    """Was this amount said or read, or is there something in the request to work it out from?"""
    if value and not re.search(r"\d", value):
        return True  # "none" removes a limit; anything else the tool refuses by itself
    if value and any(_numbers(value) & _numbers(t) for t in said.money):
        return True
    if not value and any(B.AMOUNT_RX.search(t) for t in said.money):
        return True  # the model forgot it: the tool says so, and the model can look again
    return _money_said(said.request, today) or bool(
        _WORKED_OUT.search(said.request) and any(_numbers(t) for t in said.read))


def _money_said(text: str, today: date) -> bool:
    return (bool(B.AMOUNT_RX.search(text) or _BIG.search(text) or _IN_WORDS.search(text))
            or len(re.findall(r"\d+(?:[.,]\d+)?", _without_days(text, today))) >= 2)


# ---------------------------------------------------------------- words
_REPEATS = re.compile(
    r"(?i)(?<!\w)(?:every|each|daily|weekly|monthly|quarterly|yearly|annual\w*|recurring|repeat\w*|subscription|birthday|anniversary|"
    r"(?:per|a|pro|im|на|за|once\s+a|twice\s+a)\s+(?:day|week|month|quarter|year|ден|седмица|месец|година|tag|woche|monat|quartal|jahr)|"
    r"всек\w+|всяк\w+|ежедневн\w*|ежеседмичн\w*|седмичн\w*|ежемесечн\w*|месечн\w*|тримесеч\w*|годишн\w*|ежегодн\w*|повтаря\w*|абонамент\w*|"
    r"рожден\w*|годишнина\w*|на\s+\d+\s+месеца|"
    r"jede[nrsm]?|täglich\w*|wöchentlich\w*|monatlich\w*|vierteljährlich\w*|jährlich\w*|wiederhol\w*|abo|abonnement|\w{0,20}geburtstag\w*|"
    r"jahrestag\w*|montags|dienstags|mittwochs|donnerstags|freitags|samstags|sonntags)(?!\w)|/\s*(?:month|mo|year|week|месец|monat|jahr)(?!\w)")
_REMINDS = re.compile(r"(?i)remind|alert|notif|warn|let\s+me\s+know|напомн|припомн|подсе|предупре|извест|erinner|benachricht|bescheid")
_LENGTHS = re.compile(
    rf"(?i)(?<!\w)(?:\d+(?:[.,]\d+)?|{_N_ALT}|\w{{3,5}}ty(?:[ -]five)?|\w{{2,8}}десет|\w{{3,20}}zig|half|several|половин|halbe\w*)[\s-]*(?:an?\s+)?(?:min|h(?!\w)|hour|hr|час|мин|ч(?!\w)|std|stunde)\w*|"
    r"(?<!\w)(?:all|whole|full)[\s-]+day|(?<!\w)(?:until|till|between|между|zwischen|цял(?:ия)?\s+ден|целодневн\w*|ganztägig\w*|ganzen\s+tag)(?!\w)|"
    r"(?<!\w)(?:до|to|bis)\s+\d|\d\s*[-–]\s*\d")
_HAS_NOTE = re.compile(r"(?i)(?<!\w)(?:notes?|details?|comment|description|бележк\w*|описание|коментар|забележк\w*|notiz\w*|"
                       r"anmerkung\w*|beschreibung|kommentar)(?!\w)")
_SMALL = {"of", "at", "a", "an", "the", "in", "on", "for", "to", "and", "or", "from", "by", "with", "my", "и", "в", "във", "на", "от", "за",
          "с", "със", "до", "при", "по", "der", "die", "das", "den", "dem", "des", "ein", "am", "im", "um", "zu", "von", "bei", "für", "und", "mit"}


def _plain(text: str) -> str:
    """Lower case without accents: "Café" and "cafe" are the same word."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _words(value: str, said: "Said") -> tuple[str, bool]:
    """(the part of the value that was said, was most of it said?)"""
    known = _plain(" ".join([said.request, *said.far]))
    solid = re.sub(r"[\W_]", "", known)  # "co-working" and "coworking"
    if re.sub(r"[\W_]", "", _plain(value)) in solid:
        return value, True
    tokens = [(t, re.sub(r"[\W_]", "", _plain(t))) for t in value.split()]

    def there(w: str) -> bool:
        if len(w) > 3:
            return (w if re.search(r"\d", w) else w[:5]) in solid
        return bool(re.search(rf"(?<!\w){re.escape(w)}" + (r"(?!\w)" if w.isdigit() else ""), known))

    kept: list = [None if w and w not in _SMALL and not there(w) else t for t, w in tokens]
    big = [k for k, (_t, w) in zip(kept, tokens) if w and w not in _SMALL]
    if not big or 3 * sum(k is not None for k in big) >= 2 * len(big):
        return value, True
    out, small = [], []  # a small word stays only when the word after it stays ("Lunch at a café" -> "Lunch")
    for k, (_t, w) in zip(kept, tokens):
        if k is None:
            small = []
        elif w in _SMALL or not w:
            small.append(k)
        else:
            out += (small if out else []) + [k]
            small = []
    return " ".join(out).strip(" ,.;:-–"), False


def _purpose(request: str, today: date) -> str:
    """What an amount was for, in the person's own words: "Add 12.50 EUR for lunch" -> "lunch"."""
    text = " ".join(_without_days(B.AMOUNT_RX.sub(" ", request[:2000]), today).split())
    for only in (r"for|für|за", r"on|from|von|от"):
        m = re.search(rf"(?i)(?<!\w)(?:{only})\s+(?!(?:for|für|за)\b)(\S.*)$", text)
        if m:
            what = m.group(1)[:100].split()
            while what and what[0].lower() in {"a", "an", "the", "my", "das", "den", "die", "dem", "der", "ein", "eine", "einen"}:
                what.pop(0)
            while what and what[-1].lower().strip(".,!") in {"", "ein", "hinzu", "please", "bitte", "моля", "on", "from", "от", "на", "von", "am", "vom"}:
                what.pop()
            return " ".join(what).strip(" ,.!")
    return ""


# ---------------------------------------------------------------- the check
_ASK = {
    "amount": {"en": "What is the amount? There was none in your request, so nothing was saved.",
               "bg": "Каква е сумата? В заявката ти няма сума, затова нищо не е записано.",
               "de": "Wie hoch ist der Betrag? In deiner Anfrage stand keiner, deshalb wurde nichts gespeichert."},
    "when": {"en": "When should it be? There was no date or time in your request, so nothing was saved.",
             "bg": "Кога да бъде? В заявката ти няма дата или час, затова нищо не е записано.",
             "de": "Wann soll es sein? In deiner Anfrage stand kein Datum und keine Uhrzeit, deshalb wurde nichts gespeichert."},
    "day": {"en": "Which day exactly? Please give me the date (for example 5 December). Nothing was saved yet.",
            "bg": "Кой ден точно? Кажи ми датата (например 5 декември). Още нищо не е записано.",
            "de": "Welcher Tag genau? Bitte nenne mir das Datum (zum Beispiel 5. Dezember). Es wurde noch nichts gespeichert."}}


def question(what: str, lang: str) -> str:
    return _ASK[what].get(lang, _ASK[what]["en"])


class Said:
    """What the details may come from. `request`: the person's message. `window`: the conversation before it.
    `facts`: what Vaelon remembers about the person. `read` grows with what the tools of this turn found."""

    def __init__(self, request: str, window: list[str] = (), facts: list[str] = ()):
        self.request, self.read = _ATTACHED.sub(" ", request)[:_LONG], []
        self.window, self.facts = [t[:_LONG] for t in window], [t[:_LONG] for t in facts]

    @property
    def talk(self) -> list[str]:
        """The messages before this one that it goes on from: the person answers a question or only says "yes, do it"."""
        return self.window[-6:] if self.window and ("?" in self.window[-1] or len(self.request.split()) <= 3) else []

    @property
    def near(self) -> list[str]:  # for what must not come from an old message: a repeat, a time
        return [self.request, *self.talk, *self.facts, *self.read]

    @property
    def money(self) -> list[str]:  # an amount is compared as a number, so a longer look back is safe
        return [self.request, *self.window[-6:], *self.facts, *self.read]

    @property
    def far(self) -> list[str]:
        return [*self.window, *self.facts, *self.read]

    def asked(self, what: str) -> bool:
        """Was this the question before the person's message?"""
        return bool(self.window) and any(self.window[-1].startswith(t) for t in _ASK[what].values())

    def found(self, text: str) -> None:
        self.read.append(text[:_LONG])


def _without_amount(text: str, amount: str) -> str:
    """"5.10 for lunch" is money, not the fifth of October."""
    try:
        hit = B.find_amount(amount)
    except ValueError:  # no amount anybody could mean; the tool says so
        hit = None

    def same(m: re.Match) -> str:
        return " " if hit and B.cents(m.group()) == hit[0] else m.group()

    return re.sub(r"(?<![\d.,:/-])\d{1,9}(?:[.,]\d{1,2})?(?![\d:/-]|[.,]\d)", same, B.AMOUNT_RX.sub(" ", text), count=1)


# a day that belongs to something else: "the bill due 1 December", "the invoice of 1 December"
_DUE = re.compile(r"(?i)(?<!\w)(?:due|deadline|падеж\w*|срок\w*|платим[аи]|fällig\w*)\W*(?:[^\W\d]+\W+){0,2}$")
_PAPER = re.compile(r"(?i)(?<!\w)(?:invoice|bill|receipt|фактура\w*|сметка\w*|бележка\w*|rechnung|quittung)\W+(?:[^\W\d]+\W+){0,2}?(?:of|from|dated|от|vom|von)\s*$")


def _meant(text: str, today: date, kind: str) -> tuple[set[date], str]:
    """(the days of the request that can be the day we look for, the text without the days that belong to something else)"""
    out, rest = set(), text
    for d, a, b in _marks(text, today, kind != "due"):
        lead = re.match(r"[^\d]*\s|", text[a:b]).group()  # "due 1 December" is matched with its first word
        before = text[max(0, a - 60):a] + lead
        if _PAPER.search(before) or kind != "due" and _DUE.search(before):
            rest = rest[:a] + " " * (b - a) + rest[b:]
            continue
        out.add(d)
    return out, rest


_LAST_WEEK = re.compile(  # a time in the past that is not one day; "for last month" is what the money was for
    r"(?i)(?<!for\s)(?<!of\s)(?<!for\sthe\s)(?<!за\s)(?<!für\s)(?<!\w)(?:(?:last|past|previous)\s+(?:few\s+days|week(?:end)?|month|year)(?!['’]s)|"
    r"(?:минал|предн)\w*\s+(?:седмиц|месец|годин|уикенд)\w*|(?:letzte|vorige|vergangene)\w*\s+(?:tage|woche|monat|jahr)\w*)(?!\w)")


def _likely(d: date, today: date, kind: str) -> bool:
    """A made-up day is years away; a day that was said in a way not known here is not."""
    ahead = (d - today).days
    return -100 <= ahead <= 400 if kind == "due" else -100 <= ahead <= 0


def _day(value: str, said: Said, today: date, kind: str, amount: str) -> tuple[str, str]:
    """(the day to use as YYYY-MM-DD, "" = none; "day" when the person has to be asked)"""
    past, request = kind != "due", _without_amount(said.request, amount)
    mine = days(value, today, past)
    mine = next(iter(mine)) if len(mine) == 1 else None
    theirs, request = _meant(request, today, kind)
    bare = re.fullmatch(r"\W*(\d{1,2})\W*", said.request) if said.asked("day") else None
    if bare and _on_the(int(bare.group(1)), today, past):
        theirs = {_on_the(int(bare.group(1)), today, past)}
    if past and mine in (None, today) and not theirs and _LAST_WEEK.search(request) and not said.asked("day"):
        return "", "day"  # "from last week" is not today
    if mine in theirs or past and mine == today:  # a small model does not know what day it is: "today" is no guess
        return mine.isoformat(), ""
    if _relative(request, today):
        if mine and _likely(mine, today, kind):
            return mine.isoformat(), ""
        if value and theirs:
            return "", "" if said.asked("day") else "day"
    fits = {d for d in theirs if (d <= today if past else d >= today)}
    if not fits and mine and not past:  # "due on 1 December" said late: the same day, the right year
        fits = {d for d in theirs if (d.month, d.day) == (mine.month, mine.day)}
    if len(fits) == 1 and (value or kind == "past"):
        return next(iter(fits)).isoformat(), ""
    if not value:
        return "", ""
    if mine and any(mine in days(t, today, past) for t in said.far):
        return mine.isoformat(), ""
    here = bool(theirs or _DAY_SIGN.search(request))
    if mine and _likely(mine, today, kind) and (here or any(_DAY_SIGN.search(t) or days(t, today, past) for t in said.talk) or any(_SIGN.search(t) for t in said.read)):
        return mine.isoformat(), ""
    return "", "day" if here and not said.asked("day") else ""


def _said_due(text: str, today: date) -> str:
    """The due date of the request when the model forgot it: only behind a word like "due" or "до"."""
    found = {d for d, a, b in _marks(text, today, False)
             if _DUE.search(text[max(0, a - 60):a] + re.match(r"[^\d]*\s|", text[a:b]).group()) or re.match(r"(?i)(?:due|by|до|bis)\s", text[a:b])}
    return next(iter(found)).isoformat() if len(found) == 1 and not _relative(text, today) else ""


def _event_time(value: str, said: Said, today: date) -> str:
    """The `when` of a new appointment, on the day of the request when that is clear. The hour stays as it is."""
    ts, _, timed = reminders.read_when(value)
    theirs = {d for d in _meant(said.request, today, "due")[0] if d >= today}
    if (ts is None or len(theirs) != 1 or reminders.IN_RX.search(value) or reminders.read_repeat(value)[0]
            or _relative(said.request, today)):
        return value
    then, day = reminders._dt.datetime.fromtimestamp(ts), next(iter(theirs))
    if day == then.date():
        return value
    return f"{day.isoformat()} {then:%H:%M}" if timed else day.isoformat()


def _time_said(said: Said, today: date) -> bool:
    """Is there any sign of a time in the request, or a day or an hour in the talk before it?"""
    if _SIGN.search(said.request) or re.search(r"\d", said.request) and said.window and "?" in said.window[-1]:
        return True
    return any(days(t, today) or _CLOCK.search(t) or _HOUR.search(t) for t in said.near)


def settle(name: str, args: dict, said: Said, today: date | None = None) -> tuple[dict, str, list[str]]:
    """(the arguments to use, what to ask the person ("" = nothing), what was left out or changed)."""
    rules = RULES.get(name)
    if not rules or not isinstance(args, dict):
        return args, "", []
    today = today or date.today()
    out = dict(args)
    keys = {str(k).lstrip("?"): k for k in args}
    left: list[str] = []
    for arg, kind in rules.items():
        key = keys.get(arg, arg)
        raw = args.get(key)
        value = "" if raw is None else str(raw).strip()
        new = value
        if kind == "amount":
            if not _amount_given(value, said, today):
                return args, "amount", []
        elif kind == "price":
            if not (_money_said(said.request, today) or re.search(r"\d", _without_days(said.request, today))
                    or any(B.AMOUNT_RX.search(t) for t in said.money)):
                return args, "amount", []
        elif kind in ("when", "event"):
            if not _time_said(said, today):
                return args, "when", []
            if kind == "event" and value:
                new = _event_time(value, said, today)
        elif kind in ("past", "paid", "due"):
            money = str(args.get(keys.get("amount", "amount")) or "")
            new, ask = _day(value, said, today, kind, money)
            if not value and name == "bill_add":
                new = _said_due(_without_amount(said.request, money), today)
            if ask:
                return args, ask, []
        elif not value:
            continue
        elif kind == "repeat":
            new = value if value.lower() == "none" or any(_REPEATS.search(t) for t in said.near) else ""
        elif kind == "remind":
            new = value if any(_REMINDS.search(t) for t in said.near) else ""
        elif kind == "duration":
            new = value if any(_LENGTHS.search(t) for t in said.near) else ""
        elif kind == "code":
            plain = re.sub(r"\W", "", value).lower()
            new = value if any(plain in re.sub(r"\W", "", t).lower() for t in (said.request, *said.far)) else ""
        elif not (kind == "words" and _HAS_NOTE.search(said.request)):
            part, whole = _words(value, said)
            new = value if whole else "" if kind == "place" else part or (_purpose(said.request, today) if kind == "what" else "")
        if new != value:
            out[key] = new
            same_day = kind in ("past", "paid", "due") and days(value, today, kind != "due") == {date.fromisoformat(new)} if new else False
            if (value or kind == "due") and not same_day and value.lower() not in _USUAL.get(kind, ()):
                left.append(f"{arg} {value[:80] or 'missing'}" + (f" (used: {new[:80]})" if new else ""))
    return out, "", left


def note(left: list[str]) -> str:
    """What the model reads about it. Without the made-up values: a small model would repeat them in its answer."""
    said = [re.sub(r"(?s)^(\w+) .*?( \(used: .*\))?$", r"\1\2", x) for x in left]
    return "\n(Vaelon compared this with the request. Not saved as you wrote it: " + "; ".join(said) + ". Report only what was saved.)"


_NO = re.compile(r"(?i)\s*(?:no|none|off|never|0|не|без|няма|false)\s*")


def will_remind(name: str, args: dict, result: str) -> bool:
    """Does the record that was just saved remind the person by itself? (claims.py)"""
    if name == "bill_add":
        return bool(str(args.get("due") or "").strip()) and not _NO.fullmatch(str(args.get("remind") or "3"))
    return name == "remind" or name == "event_add" and bool(re.search(r", (?:reminder|напомням) \d", result))
