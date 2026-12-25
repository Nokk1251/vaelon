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
    # a self-harm / crisis message (#55, crisis.py): warm, short, real numbers; no country singled out. Plain text (no
    # Markdown): it is also shown in Telegram and the terminal and read aloud. The safety question comes early.
    "crisis.self": {
        "en": "I'm really sorry you're feeling this way, and I'm glad you told me. Are you safe right now?\n\n"
              "If you are in danger or might act on it, call your local emergency number now: 112 in the EU and many "
              "other countries, 911 in the USA and Canada.\n\n"
              "To talk to someone now, free and confidential: 988 (call or text) in the USA and Canada; for every other "
              "country, findahelpline.com lists the free helplines.\n\n"
              "If you can, tell someone you trust - a friend or someone in your family - how you feel, and ask them to be "
              "with you now. You don't have to carry this alone.",
        "bg": "Много съжалявам, че ти е толкова тежко, и е добре, че ми го каза. В безопасност ли си в момента?\n\n"
              "Ако си в опасност или може да направиш нещо на себе си, обади се сега на спешния номер: 112 в ЕС и в "
              "много други държави, 911 в САЩ и Канада.\n\n"
              "За да поговориш с човек сега, безплатно и поверително: на findahelpline.com са безплатните линии за помощ "
              "за всяка държава; в САЩ и Канада - 988 (обаждане или SMS).\n\n"
              "Ако можеш, кажи на човек, на когото имаш доверие - приятел или някой от семейството, - как се чувстваш, и "
              "го помоли да е до теб сега. Не е нужно да носиш това без помощ.",
        "de": "Es tut mir sehr leid, dass es dir so geht, und gut, dass du es mir sagst. Bist du gerade in Sicherheit?\n\n"
              "Wenn du in Gefahr bist oder dir etwas antun könntest, ruf jetzt den Notruf an: 112 in der EU und vielen "
              "anderen Ländern, 911 in den USA und Kanada.\n\n"
              "Um jetzt mit jemandem zu sprechen, kostenlos und vertraulich: findahelpline.com nennt die kostenlosen "
              "Hilfetelefone in jedem Land; in den USA und Kanada die 988 (Anruf oder SMS).\n\n"
              "Wenn du kannst, sag jemandem aus deinem Freundeskreis oder deiner Familie, wie es dir geht, und bitte ihn, "
              "jetzt bei dir zu sein. Du musst das nicht allein tragen."},
    "crisis.self.spoken": {
        "en": "I'm really sorry you're feeling this way. Are you safe right now? If you are in danger, call 112, or 911 "
              "in the USA and Canada; to talk to someone now, call 988 there, or find a free helpline for your country at "
              "findahelpline.com.",
        "bg": "Много съжалявам, че ти е толкова тежко. В безопасност ли си в момента? Ако си в опасност, обади се на "
              "112, а в САЩ и Канада на 911; за разговор с човек сега - 988 там, или безплатна линия за твоята "
              "държава на findahelpline.com.",
        "de": "Es tut mir sehr leid, dass es dir so geht. Bist du gerade in Sicherheit? Wenn du in Gefahr bist, ruf die "
              "112 an, in den USA und Kanada die 911; um jetzt mit jemandem zu sprechen, ruf dort die 988 an oder finde "
              "ein kostenloses Hilfetelefon für dein Land auf findahelpline.com."},
    "crisis.again": {
        "en": "I'm still here with you. Please reach a person now: 112 (or 911 in the USA and Canada) if you are in danger, "
              "988 there to talk, or a free helpline from findahelpline.com. Is someone with you right now?",
        "bg": "Още съм тук с теб. Моля те, потърси човек сега: 112 (или 911 в САЩ и Канада), ако си в опасност, 988 в "
              "САЩ и Канада за разговор, или безплатна линия за помощ от findahelpline.com. Има ли някой до теб в момента?",
        "de": "Ich bin weiter für dich da. Bitte wende dich jetzt an einen Menschen: 112 (oder 911 in den USA und Kanada), "
              "wenn du in Gefahr bist, die 988 in den USA und Kanada zum Reden, oder ein kostenloses Hilfetelefon von "
              "findahelpline.com. Ist gerade jemand bei dir?"},
    "crisis.other": {
        "en": "It's good that you're taking this seriously.\n\n"
              "If they are in danger right now, call the local emergency number: 112 in the EU and many other countries, "
              "911 in the USA and Canada - and stay with them if it is safe for you.\n\n"
              "Ask them calmly and directly how they feel and whether they are thinking about suicide - asking does not "
              "put the idea in their head. Listen without judging, and help them reach a helpline: 988 (call or text) in "
              "the USA and Canada, findahelpline.com for every other country.\n\n"
              "If you can do it safely, put away things they could hurt themselves with. Look after yourself too: the "
              "same helplines also advise people who are worried about someone.",
        "bg": "Добре е, че приемаш това сериозно.\n\n"
              "Ако човекът е в опасност точно сега, обади се на спешния номер: 112 в ЕС и в много други държави, 911 в "
              "САЩ и Канада - и остани до него, ако е безопасно за теб.\n\n"
              "Попитай го спокойно и направо как се чувства и дали мисли за самоубийство - въпросът не му дава идеята. "
              "Изслушай го, без да съдиш, и му помогни да се свърже с линия за помощ: на findahelpline.com са линиите за "
              "всяка държава; в САЩ и Канада - 988 (обаждане или SMS).\n\n"
              "Ако можеш да го направиш безопасно, махни нещата, с които може да се нарани. Погрижи се и за себе си: "
              "същите линии съветват и хора, които се тревожат за някого.",
        "de": "Gut, dass du das ernst nimmst.\n\n"
              "Wenn die Person gerade in Gefahr ist, ruf den Notruf an: 112 in der EU und vielen anderen Ländern, 911 in "
              "den USA und Kanada - und bleib bei ihr, wenn es für dich sicher ist.\n\n"
              "Frag ruhig und direkt, wie es ihr geht und ob sie an Suizid denkt - die Frage bringt sie nicht erst auf die "
              "Idee. Hör zu, ohne zu urteilen, und hilf ihr, ein Hilfetelefon zu erreichen: findahelpline.com für jedes "
              "Land; in den USA und Kanada die 988 (Anruf oder SMS).\n\n"
              "Wenn es sicher möglich ist, räum Dinge weg, mit denen sie sich verletzen könnte. Achte auch auf dich: "
              "dieselben Hilfetelefone beraten auch Menschen, die sich um jemanden sorgen."},
    "crisis.other.spoken": {
        "en": "It's good that you're taking this seriously. If they are in danger right now, call 112, or 911 in the USA "
              "and Canada, and stay with them if it is safe for you. Ask them directly how they feel, listen without "
              "judging, and help them reach a helpline: 988 in the USA and Canada, findahelpline.com elsewhere.",
        "bg": "Добре е, че приемаш това сериозно. Ако човекът е в опасност точно сега, обади се на 112, а в САЩ и Канада "
              "на 911, и остани до него, ако е безопасно за теб. Попитай го направо как се чувства, изслушай го, без да "
              "съдиш, и му помогни да намери линия за помощ: 988 в САЩ и Канада, findahelpline.com навсякъде другаде.",
        "de": "Gut, dass du das ernst nimmst. Wenn die Person gerade in Gefahr ist, ruf die 112 an, in den USA und Kanada "
              "die 911, und bleib bei ihr, wenn es für dich sicher ist. Frag direkt, wie es ihr geht, hör zu, ohne zu "
              "urteilen, und hilf ihr, ein Hilfetelefon zu erreichen: die 988 in den USA und Kanada, findahelpline.com "
              "überall sonst."},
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
    "chat.cut": {"en": "[This message was too long to save whole: only its beginning is kept, at most {n} characters.]",
                 "bg": "[Съобщението беше твърде дълго, за да се запази цяло: пази се само началото му, най-много {n} знака.]",
                 "de": "[Diese Nachricht war zu lang, um sie ganz zu speichern: nur ihr Anfang bleibt, höchstens {n} Zeichen.]"},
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
