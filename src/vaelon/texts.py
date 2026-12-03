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
    "mark.note": {"en": "Created with Vaelon, an AI assistant.", "bg": "Създадено с Vaelon, асистент с изкуствен интелект.",
                  "de": "Erstellt mit Vaelon, einem KI-Assistenten."},
    "title.integrity": {"en": "Vaelon - code changed", "bg": "Vaelon - кодът е променен", "de": "Vaelon - Code geändert"},
    "note.integrity": {"en": "Vaelon's code was changed outside approved updates. Open Vaelon to see what changed.",
                       "bg": "Кодът на Vaelon е променен извън одобрените обновления. Отвори Vaelon, за да видиш какво е "
                             "променено.",
                       "de": "Der Code von Vaelon wurde außerhalb genehmigter Updates geändert. Öffne Vaelon, um zu sehen, "
                             "was sich geändert hat."},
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
    # recurring invoices (notifications, and the app's "Make the invoices due now")
    "rec.skipped": {"en": "{n} older period(s) of the plan for {client} were not invoiced (from {since}; Vaelon was not "
                          "running) - make them by hand if they are owed",
                    "bg": "Нефактурирани по-стари периоди от плана за {client}: {n} (от {since}; Vaelon не работеше) - "
                          "направи ги ръчно, ако се дължат",
                    "de": "Nicht abgerechnete ältere Zeiträume des Plans für {client}: {n} (ab {since}; Vaelon lief "
                          "nicht) - erstelle sie von Hand, falls sie geschuldet sind"},
    "rec.made": {"en": "invoice no. {number} for {client}: {total} was made by the recurring plan{late}. It was NOT sent - "
                       "check it and send it yourself",
                 "bg": "фактура № {number} за {client}: {total} е издадена от повтарящия се план{late}. НЕ е изпратена - "
                       "провери я и я изпрати",
                 "de": "Ausgangsrechnung Nr. {number} für {client}: {total} wurde vom wiederkehrenden Plan erstellt{late}. "
                       "Sie wurde NICHT gesendet - prüfe sie und sende sie selbst"},
    "rec.late": {"en": " (it was due on {period}; Vaelon was not running then)",
                 "bg": " (трябваше да се издаде на {period}; тогава Vaelon не работеше)",
                 "de": " (sie hätte am {period} erstellt werden sollen; Vaelon lief da nicht)"},
    "rec.failed": {"en": "the recurring invoice for {client} could not be made: {why}",
                   "bg": "повтарящата се фактура за {client} не можа да се направи: {why}",
                   "de": "die wiederkehrende Rechnung für {client} konnte nicht erstellt werden: {why}"},
    "rec.busy": {"en": "Vaelon is making the recurring invoices right now - try again in a moment",
                 "bg": "Vaelon прави повтарящите се фактури в момента - опитай пак след малко",
                 "de": "Vaelon erstellt gerade die wiederkehrenden Rechnungen - versuch es gleich noch einmal"},
    "rec.pdf": {"en": "the PDF of invoice no. {number} could not be made ({why}) - Vaelon tries again in an hour",
                "bg": "PDF файлът на фактура № {number} не можа да се направи ({why}) - Vaelon ще опита пак след час",
                "de": "das PDF der Ausgangsrechnung Nr. {number} konnte nicht erstellt werden ({why}) - Vaelon versucht es "
                      "in einer Stunde noch einmal"},
    # the accountant's pack
    "pack.ready": {"en": "The pack for {label} is ready: {invoices} invoice(s), {expenses} expense(s), {income} income "
                         "line(s), {bills} bill(s) and {files} file(s), in {folder}{zip}. Nothing was sent - pass it on to "
                         "your accountant.",
                   "bg": "Пакетът за {label} е готов: фактури {invoices}, разходи {expenses}, приходи {income}, сметки "
                         "{bills} и файлове {files}, в {folder}{zip}. Нищо не е изпратено - предай го на счетоводителя.",
                   "de": "Das Paket für {label} ist fertig: {invoices} Ausgangsrechnung(en), {expenses} Ausgabe(n), "
                         "{income} Einnahme(n), {bills} Rechnung(en) und {files} Datei(en), in {folder}{zip}. Nichts wurde "
                         "gesendet - gib es an deine Buchhaltung weiter."},
    "pack.zip": {"en": " (and {zip})", "bg": " (и {zip})", "de": " (und {zip})"},
    "pack.docs": {"en": " Only expenses with a receipt or a bill file are in it.",
                  "bg": " В него са само разходите с касова бележка или файл на сметка.",
                  "de": " Darin sind nur Ausgaben mit einem Beleg oder einer Rechnungsdatei."},
    "pack.missing": {"en": " {n} file(s) could not be added - see 'Missing files.txt'.",
                     "bg": " Файлове, които не можаха да се добавят: {n} - виж „Missing files.txt“.",
                     "de": " Dateien, die nicht hinzugefügt werden konnten: {n} - siehe „Missing files.txt“."},
    # a deal turned into an invoice (Planning > Deals)
    "deal.invoiced": {"en": "invoice no. {number} for {client}: {amount}", "bg": "фактура № {number} за {client}: {amount}",
                      "de": "Ausgangsrechnung Nr. {number} für {client}: {amount}"},
    # the red banner in Settings
    "warn.integrity": {"en": "Vaelon's code was changed outside approved updates: {problems}. If you did not change it, "
                             "reinstall Vaelon (from a source install, check with: vaelon integrity verify)",
                       "bg": "Кодът на Vaelon е променен извън одобрените обновления: {problems}. Ако промяната не е твоя, "
                             "инсталирай Vaelon отново (при инсталация от изходния код провери с: vaelon integrity verify)",
                       "de": "Vaelons Code wurde außerhalb genehmigter Updates geändert: {problems}. Wenn du ihn nicht "
                             "geändert hast, installiere Vaelon neu (bei einer Installation aus dem Quellcode prüfe mit: "
                             "vaelon integrity verify)"},
    "lib.more": {"en": "({n} more documents)", "bg": "(още документи: {n})", "de": "(weitere Dokumente: {n})"},
    "warn.config": {"en": "These security settings were changed in config.json by something other than Vaelon, so the last "
                          "trusted values are used: {fields}. Nothing else to do - if YOU changed them on purpose, confirm "
                          "them from a source install with: vaelon config confirm",
                    "bg": "Тези настройки за сигурност са променени в config.json от нещо друго, не от Vaelon, затова се "
                          "ползват последните доверени стойности: {fields}. Нищо друго не е нужно - ако промяната е твоя и "
                          "е нарочна, потвърди я от инсталация от изходния код с: vaelon config confirm",
                    "de": "Diese Sicherheitseinstellungen wurden in config.json von etwas anderem als Vaelon geändert, "
                          "daher gelten die letzten vertrauenswürdigen Werte: {fields}. Sonst ist nichts zu tun - wenn DU "
                          "sie absichtlich geändert hast, bestätige sie aus einer Quellcode-Installation mit: "
                          "vaelon config confirm"},
}


def tr(key: str, lang: str | None = None, **kw) -> str:
    """The text of `key` in the interface language (or `lang`), with {fields} filled in."""
    row = T[key]
    return (row.get(lang or _lang) or row["en"]).format(**kw)


_MONTHS = {
    "bg": ["януари", "февруари", "март", "април", "май", "юни", "юли", "август", "септември", "октомври", "ноември", "декември"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
}


_EN_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December")


def months(text: str, lang: str | None = None) -> str:
    """English month names inside `text` ("November 2026") in the interface language; English stays as it is."""
    import re

    lang = lang or _lang
    if lang not in _MONTHS:
        return text
    for n, en in enumerate(_EN_MONTHS):
        text = re.sub(rf"\b{en}\b", _MONTHS[lang][n], text)
    return text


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
