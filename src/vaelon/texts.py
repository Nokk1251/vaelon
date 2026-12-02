"""Words Vaelon shows by itself - notifications that answer no request - in the interface language (#69).

The app tells the core which language its interface shows (Settings > Look and sound, saved as `Config.ui_lang`);
the reminder thread then announces bills, appointments, deals and quotes in that language. Answers to requests do not
use this: they follow the language the user writes in. English is the master table; a missing translation falls back
to it, so a notification is never empty.
"""
from __future__ import annotations

from datetime import date

LANGS = ("en", "bg", "de")
_lang = "en"


def set_lang(lang: str) -> None:
    """Called at start (from the config) and when the app changes the interface language."""
    global _lang
    _lang = lang if lang in LANGS else "en"


def lang() -> str:
    return _lang


T: dict[str, dict[str, str]] = {
    # notification titles
    "title.calendar": {"en": "Vaelon - calendar", "bg": "Vaelon - календар", "de": "Vaelon - Kalender"},
    "title.bill": {"en": "Vaelon - bill", "bg": "Vaelon - сметка", "de": "Vaelon - Rechnung"},
    "title.deal": {"en": "Vaelon - deal", "bg": "Vaelon - сделка", "de": "Vaelon - Deal"},
    "title.quote": {"en": "Vaelon - quote", "bg": "Vaelon - оферта", "de": "Vaelon - Angebot"},
    "title.payreminder": {"en": "Vaelon - payment reminder", "bg": "Vaelon - напомняне за плащане",
                          "de": "Vaelon - Zahlungserinnerung"},
    # days and times
    "day.today": {"en": "today", "bg": "днес", "de": "heute"},
    "day.tomorrow": {"en": "tomorrow", "bg": "утре", "de": "morgen"},
    "day.yesterday": {"en": "yesterday", "bg": "вчера", "de": "gestern"},
    "day.on": {"en": "on {d}", "bg": "на {d}", "de": "am {d}"},
    "time.now": {"en": "now", "bg": "сега", "de": "jetzt"},
    "time.at": {"en": "at {t}", "bg": "в {t}", "de": "um {t}"},
    "title.reminder": {"en": "Vaelon - reminder", "bg": "Vaelon - напомняне", "de": "Vaelon - Erinnerung"},
    "title.task": {"en": "Vaelon - scheduled task", "bg": "Vaelon - насрочена задача", "de": "Vaelon - geplante Aufgabe"},
    "title.recurring": {"en": "Vaelon - recurring invoice", "bg": "Vaelon - повтаряща се фактура",
                        "de": "Vaelon - wiederkehrende Rechnung"},
    "more": {"en": "and {n} more - see the app", "bg": "и още {n} - виж приложението", "de": "und {n} weitere - siehe die App"},
    "stage.lead": {"en": "lead", "bg": "контакт", "de": "Lead"},
    "stage.contacted": {"en": "contacted", "bg": "свързахме се", "de": "kontaktiert"},
    "stage.proposal": {"en": "proposal", "bg": "оферта", "de": "Angebot"},
    "stage.negotiation": {"en": "negotiation", "bg": "преговори", "de": "Verhandlung"},
    "stage.won": {"en": "won", "bg": "спечелена", "de": "gewonnen"},
    "stage.lost": {"en": "lost", "bg": "загубена", "de": "verloren"},
    # bills
    "bill.before": {"en": "{who}: {amount} is due {day}", "bg": "{who}: {amount} с падеж {day}",
                    "de": "{who}: {amount} ist {day} fällig"},
    "bill.due": {"en": "{who}: {amount} is due TODAY", "bg": "{who}: {amount} е с падеж ДНЕС",
                 "de": "{who}: {amount} ist HEUTE fällig"},
    "bill.late": {"en": "{who}: {amount} is OVERDUE (was due {day})", "bg": "{who}: {amount} е ПРОСРОЧЕНА (падежът беше {day})",
                  "de": "{who}: {amount} ist ÜBERFÄLLIG (war {day} fällig)"},
    # deals
    "deal.follow": {"en": "follow up", "bg": "проследи", "de": "nachfassen"},
    "deal.closed": {"en": "{who}: the expected close date ({d}) has passed - still {stage}",
                    "bg": "{who}: очакваната дата на приключване ({d}) мина - още е на етап „{stage}“",
                    "de": "{who}: der erwartete Abschluss ({d}) ist vorbei - noch in der Phase „{stage}“"},
    # quotes
    "quote.who": {"en": "quote {number} for {client}", "bg": "оферта {number} за {client}", "de": "Angebot {number} für {client}"},
    "quote.expired": {"en": "{who} expired on {d} - ask the client, or mark it declined",
                      "bg": "{who} изтече на {d} - попитай клиента или я отбележи като отказана",
                      "de": "{who} ist am {d} abgelaufen - frag beim Kunden nach oder markiere es als abgelehnt"},
    "quote.soon": {"en": "{who} is valid until {day} - a good moment to follow up",
                   "bg": "{who} е валидна до {day} - добър момент да се обадиш",
                   "de": "{who} gilt bis {day} - ein guter Moment zum Nachfassen"},
    # payment reminders
    "pay.ready": {"en": "{kind} payment reminder for invoice no. {number} ({client}, {late} days late) is ready to check in "
                        "Getting paid > Reminders. It was NOT sent",
                  "bg": "{kind} напомняне за плащане на фактура № {number} ({client}, закъсняла с {late} дни) е готово за "
                        "проверка в Получавам > Напомняния. НЕ е изпратено",
                  "de": "{kind} Zahlungserinnerung für Rechnung Nr. {number} ({client}, {late} Tage überfällig) liegt zur "
                        "Prüfung bereit unter Forderungen > Zahlungserinnerungen. Sie wurde NICHT gesendet"},
    "pay.friendly": {"en": "a friendly", "bg": "Приятелско", "de": "Eine freundliche"},
    "pay.firmer": {"en": "a firmer", "bg": "По-строго", "de": "Eine deutlichere"},
}


def tr(key: str, **kw) -> str:
    """The text of `key` in the interface language, with {fields} filled in."""
    row = T[key]
    return (row.get(_lang) or row["en"]).format(**kw)


_MONTHS = {
    "bg": ["януари", "февруари", "март", "април", "май", "юни", "юли", "август", "септември", "октомври", "ноември", "декември"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
}


def month_name(n: int, lang: str) -> str:
    """The name of month n (1-12) in Bulgarian or German."""
    return _MONTHS[lang][n - 1]


def stage(name: str) -> str:
    """A deal stage in the interface language (the core keeps its English name)."""
    return tr(f"stage.{name}") if f"stage.{name}" in T else name


def day(d: date, today: date | None = None, on: bool = False) -> str:
    """'today' / 'tomorrow' / 'yesterday' / '25 November' in the interface language (the year only when it differs).
    `on`: German puts "am" before a date ("ist am 25. Dezember fällig", but "ist morgen fällig")."""
    today = today or date.today()
    diff = (d - today).days
    if diff == 0:
        return tr("day.today")
    if diff == 1:
        return tr("day.tomorrow")
    if diff == -1:
        return tr("day.yesterday")
    year = f" {d.year}" if d.year != today.year else ""
    if _lang == "en":
        return d.strftime("%d %B").lstrip("0") + year
    if _lang == "de":
        return ("am " if on else "") + f"{d.day}. {_MONTHS['de'][d.month - 1]}{year}"
    return f"{d.day} {_MONTHS['bg'][d.month - 1]}{year}"
