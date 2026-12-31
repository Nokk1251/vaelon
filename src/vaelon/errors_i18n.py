"""The core's error texts in the interface language (#69).

The core writes every error in English, in many places (ValueErrors, `{"error": ...}` answers). The app shows them as
they come, so they are translated in ONE place on the way out: `server._send` calls `translate()` on the `error` of
every answer. English stays the master: the modules keep raising their English text, and an error with no
translation here is shown in English (never empty, never wrong).

`ERRORS` maps the English text, exactly as the core writes it, to (Bulgarian, German). `{name}` marks a part that
changes (a number, a file name, a list): it is matched in the English text and put back into the translation.
Errors only an outside program can meet (bad JSON, a foreign web page, "only the app itself may ...") stay English.
"""
from __future__ import annotations

import re

from . import texts

_BIZ = ("първо попълни данните на бизнеса си (Бизнес > Моят бизнес или кажи: бизнесът ми се казва ...)",
        "fülle zuerst die Angaben zu deinem Geschäft aus (Geschäft > Mein Geschäft, oder sag: mein Geschäft heißt ...)")
_REPEAT_MQY = ("повторението е всеки месец, тримесечие или година", "Wiederholung: monatlich, vierteljährlich oder jährlich")

ERRORS: dict[str, tuple[str, str]] = {
    # calendar
    "the event needs a title": ("събитието трябва да има заглавие", "der Termin braucht einen Titel"),
    "repeat must be daily, weekly, monthly or yearly": ("повторението е всеки ден, седмица, месец или година",
                                                        "Wiederholung: täglich, wöchentlich, monatlich oder jährlich"),
    "give a date (and a time like 09:30)": ("въведи дата (и час като 09:30)", "gib ein Datum an (und eine Uhrzeit wie 09:30)"),
    "no such event": ("няма такова събитие", "diesen Termin gibt es nicht"),
    "only one date of a repeating event can be skipped": ("може да се пропусне само една дата от повтарящо се събитие",
                                                          "nur ein Datum eines wiederkehrenden Termins kann übersprungen werden"),
    # files that could not be read
    "{file} could not be read, so nothing was changed (the file is left as it is)": (
        "{file} не може да се прочете, затова нищо не е променено (файлът е оставен както е)",
        "{file} konnte nicht gelesen werden, daher wurde nichts geändert (die Datei bleibt, wie sie ist)"),
    "{file} could not be read, so nothing was changed": ("{file} не може да се прочете, затова нищо не е променено",
                                                         "{file} konnte nicht gelesen werden, daher wurde nichts geändert"),
    "the reminders file could not be read, so nothing was changed": (
        "файлът с напомнянията не може да се прочете, затова нищо не е променено",
        "die Datei mit den Erinnerungen konnte nicht gelesen werden, daher wurde nichts geändert"),
    "another program is changing the schedule, so nothing was changed": (
        "друга програма променя графика в момента, затова нищо не е променено",
        "ein anderes Programm ändert gerade den Zeitplan, daher wurde nichts geändert"),
    "another program is changing the settings, so nothing was saved": (
        "друга програма променя настройките в момента, затова нищо не е записано",
        "ein anderes Programm ändert gerade die Einstellungen, deshalb wurde nichts gespeichert"),
    "the schedule could not be read, so nothing was changed": ("графикът не може да се прочете, затова нищо не е променено",
                                                               "der Zeitplan konnte nicht gelesen werden, daher wurde nichts geändert"),
    # bank statements
    "this file is too long for the local model to rewrite safely": (
        "този файл е твърде дълъг, за да го пренапише безопасно локалният модел",
        "diese Datei ist zu lang, als dass das lokale Modell sie sicher neu schreiben könnte"),
    "the new file is longer than the model may write in one answer": (
        "новият файл е по-дълъг, отколкото моделът може да напише в един отговор",
        "die neue Datei ist länger, als das Modell in einer Antwort schreiben darf"),
    "the file is too large for a statement (5 MB at most)": ("файлът е твърде голям за извлечение (най-много 5 MB)",
                                                             "die Datei ist zu groß für einen Kontoauszug (höchstens 5 MB)"),
    "I could not find the columns (a date and an amount or debit/credit) - is this a bank statement CSV?": (
        "не намерих колоните (дата и сума или дебит/кредит) - това банково извлечение в CSV ли е?",
        "ich habe die Spalten nicht gefunden (ein Datum und ein Betrag oder Soll/Haben) - ist das ein Kontoauszug als CSV?"),
    "no transactions found in the file": ("във файла няма движения", "in der Datei wurden keine Buchungen gefunden"),
    "only a file you attached in the app can be imported": ("може да се внесе само файл, прикачен в приложението",
                                                            "nur eine in der App angehängte Datei kann importiert werden"),
    "could not read the file: {why}": ("файлът не може да се прочете: {why}", "die Datei konnte nicht gelesen werden: {why}"),
    "choose the statement as a .csv file": ("избери извлечението като .csv файл", "wähle den Kontoauszug als .csv-Datei"),
    # amounts, bills and invoices
    "the amount is out of range": ("сумата е извън допустимите граници", "der Betrag liegt außerhalb des gültigen Bereichs"),
    "no amount": ("няма сума", "kein Betrag"),
    "not an amount": ("това не е сума", "das ist kein Betrag"),
    "that amount is too large": ("сумата е твърде голяма", "der Betrag ist zu groß"),
    "bad value": ("невалидна стойност", "ungültiger Wert"),
    "say who the bill is from (e.g. electricity, rent, the company's name)": (
        "кажи от кого е сметката (напр. ток, наем, името на фирмата)",
        "sag, von wem die Rechnung ist (z. B. Strom, Miete, der Name der Firma)"),
    "currency must be one of {list}": ("валутата трябва да е една от: {list}", "die Währung muss eine von diesen sein: {list}"),
    "repeat must be monthly, quarterly or yearly": _REPEAT_MQY,
    "bad quantity '{value}'": ("невалидно количество „{value}“", "ungültige Menge „{value}“"),
    "the invoice needs at least one item": ("фактурата трябва да има поне един ред", "die Ausgangsrechnung braucht mindestens eine Position"),
    "the invoice needs the client's name": ("фактурата трябва да има името на клиента", "die Ausgangsrechnung braucht den Namen des Kunden"),
    "first fill in your business details (Bills > My business, or say: my business is called ...)": _BIZ,
    "first fill in your business details (Business > My business, or say: my business is called ...)": _BIZ,
    "VAT must be between 0 and 50 %": ("ДДС трябва да е между 0 и 50 %", "die MwSt. muss zwischen 0 und 50 % liegen"),
    "VAT must be a number, e.g. 20": ("ДДС трябва да е число, напр. 20", "die MwSt. muss eine Zahl sein, z. B. 20"),
    "the invoice numbering is full (10 digits) - no invoice was made": (
        "номерацията на фактурите е пълна (10 цифри) - фактура не е издадена",
        "die Rechnungsnummern sind voll (10 Stellen) - es wurde keine Ausgangsrechnung erstellt"),
    'PDF files need: pip install "vaelon[docs]"': ('за PDF файлове е нужно: pip install "vaelon[docs]"',
                                                  'PDF-Dateien brauchen: pip install "vaelon[docs]"'),
    'Excel files need: pip install "vaelon[docs]"': ('за Excel файлове е нужно: pip install "vaelon[docs]"',
                                                    'Excel-Dateien brauchen: pip install "vaelon[docs]"'),
    "an item needs a description: '{item}'": ("всеки ред трябва да има описание: „{item}“",
                                              "jede Position braucht eine Beschreibung: „{item}“"),
    "unknown field: {name}": ("непознато поле: {name}", "unbekanntes Feld: {name}"),
    "the next number must be above {used} (already used)": ("следващият номер трябва да е над {used} (вече е използван)",
                                                            "die nächste Nummer muss über {used} liegen (schon vergeben)"),
    "invoices were already issued (the last one is no. {last}): the next number must stay {nxt} - a jump to {jump} "
    "would leave a gap in the invoice numbering": (
        "вече са издадени фактури (последната е № {last}): следващият номер трябва да остане {nxt} - скок до {jump} "
        "би оставил дупка в номерацията на фактурите",
        "es wurden schon Rechnungen ausgestellt (die letzte ist Nr. {last}): die nächste Nummer muss {nxt} bleiben - "
        "ein Sprung auf {jump} würde eine Lücke in der Rechnungsnummerierung lassen"),
    "an invoice number has at most 10 digits": ("номерът на фактура е най-много 10 цифри",
                                                "eine Rechnungsnummer hat höchstens 10 Stellen"),
    "I could not read the item '{item}'. Use 'description | quantity | price'.": (
        "не можах да прочета реда „{item}“. Пиши „описание | количество | цена“.",
        "ich konnte die Position „{item}“ nicht lesen. Schreib „Beschreibung | Menge | Preis“."),
    "unknown action": ("непознато действие", "unbekannte Aktion"),
    "the due date must look like 2026-11-25": ("падежът трябва да е във вида 2026-11-25",
                                               "das Fälligkeitsdatum muss so aussehen: 2026-11-25"),
    "no such bill": ("няма такава сметка", "diese Rechnung gibt es nicht"),
    "add at least one line with a description and a price": ("добави поне един ред с описание и цена",
                                                             "füge mindestens eine Zeile mit Beschreibung und Preis hinzu"),
    "no such invoice": ("няма такава фактура", "diese Ausgangsrechnung gibt es nicht"),
    "a void invoice cannot be paid": ("анулирана фактура не може да се плати", "eine stornierte Ausgangsrechnung kann nicht bezahlt werden"),
    "it is already void": ("вече е анулирана", "sie ist schon storniert"),
    # budget
    "kind must be expense or income": ("видът трябва да е разход или приход", "die Art muss Ausgabe oder Einnahme sein"),
    "the amount must be above zero": ("сумата трябва да е над нула", "der Betrag muss über null liegen"),
    "the limits are in {old} and cannot be converted exactly - remove them first, then set them again in {new}": (
        "лимитите са в {old} и не могат да се превърнат точно - първо ги махни, после ги задай отново в {new}",
        "die Limits sind in {old} und lassen sich nicht genau umrechnen - entferne sie zuerst und setze sie dann neu in {new}"),
    "the cash-flow balance is in {old} and cannot be converted exactly - remove it first (Planning > Cash flow), "
    "then type it again in {new}": (
        "наличността за паричния поток е в {old} и не може да се превърне точно - първо я махни (Планиране > Паричен поток), "
        "после я въведи отново в {new}",
        "der Kontostand für die Liquidität ist in {old} und lässt sich nicht genau umrechnen - entferne ihn zuerst "
        "(Planung > Liquidität) und gib ihn dann neu in {new} ein"),
    "no such expense": ("няма такъв разход", "diese Ausgabe gibt es nicht"),
    "that expense already has a receipt": ("този разход вече има касова бележка", "diese Ausgabe hat schon einen Beleg"),
    "the limit must be above zero": ("лимитът трябва да е над нула", "das Limit muss über null liegen"),
    "the date must look like 2026-11-25": ("датата трябва да е във вида 2026-11-25", "das Datum muss so aussehen: 2026-11-25"),
    "no such entry": ("няма такъв запис", "diesen Eintrag gibt es nicht"),
    "that file was attached by someone else": ("този файл е прикачен от друг човек", "diese Datei hat jemand anderes angehängt"),
    # deals
    "a deal needs a client (who you are selling to)": ("сделката трябва да има клиент (на кого продаваш)",
                                                       "ein Deal braucht einen Kunden (an wen du verkaufst)"),
    "a deal needs a client": ("сделката трябва да има клиент", "ein Deal braucht einen Kunden"),
    "stage must be one of {list}": ("етапът трябва да е един от: {list}", "die Phase muss eine von diesen sein: {list}"),
    "the value cannot be negative": ("стойността не може да е отрицателна", "der Wert kann nicht negativ sein"),
    "the deal has no value - set it first, or make the invoice with its items": (
        "сделката няма стойност - първо я задай или направи фактурата с редовете ѝ",
        "der Deal hat keinen Wert - setze ihn zuerst oder erstelle die Ausgangsrechnung mit ihren Positionen"),
    "{field} must look like 2026-11-25": ("{field} трябва да е във вида 2026-11-25", "{field} muss so aussehen: 2026-11-25"),
    "no such deal": ("няма такава сделка", "diesen Deal gibt es nicht"),
    "nothing to change": ("няма какво да се промени", "nichts zu ändern"),
    "write the note first": ("първо напиши бележката", "schreib zuerst die Notiz"),
    "the {client} deal already has invoice no. {number}": ("сделката с {client} вече има фактура № {number}",
                                                           "der Deal mit {client} hat schon Ausgangsrechnung Nr. {number}"),
    # getting paid: plans, drafts, payment reminders
    "no such plan": ("няма такъв план", "diesen Plan gibt es nicht"),
    "no such draft": ("няма такава чернова", "diesen Entwurf gibt es nicht"),
    "invoice no. {number} is {status} - no reminder needed": ("фактура № {number} е {status} - не е нужно напомняне",
                                                              "Ausgangsrechnung Nr. {number} ist {status} - keine Erinnerung nötig"),
    "invoice no. {number} is not overdue yet (due {due})": ("фактура № {number} още не е просрочена (падеж {due})",
                                                            "Ausgangsrechnung Nr. {number} ist noch nicht überfällig (fällig am {due})"),
    "this reminder is not a draft any more (sent, dismissed or closed)": (
        "това напомняне вече не е чернова (изпратено, отхвърлено или затворено)",
        "diese Erinnerung ist kein Entwurf mehr (gesendet, verworfen oder geschlossen)"),
    "invoice no. {number} is not unpaid any more - the reminder is not needed": (
        "фактура № {number} вече не е неплатена - напомнянето не е нужно",
        "Ausgangsrechnung Nr. {number} ist nicht mehr offen - die Erinnerung ist nicht nötig"),
    "this is demo data - nothing is sent for it (copy the text to see it)": (
        "това са демо данни - за тях нищо не се изпраща (копирай текста, за да го видиш)",
        "das sind Demodaten - dafür wird nichts gesendet (kopiere den Text, um ihn zu sehen)"),
    "add the client's email address to the draft first": ("първо добави имейла на клиента в черновата",
                                                          "füge zuerst die E-Mail-Adresse des Kunden zum Entwurf hinzu"),
    "the firmer reminder must come later than the friendly one": ("по-твърдото напомняне трябва да е след приятелското",
                                                                  "die deutlichere Erinnerung muss nach der freundlichen kommen"),
    "no such draft (it may be sent or closed)": ("няма такава чернова (може да е изпратена или затворена)",
                                                 "diesen Entwurf gibt es nicht (vielleicht gesendet oder geschlossen)"),
    "a reminder is sent only after the user saw exactly what goes out": (
        "напомнянето се изпраща само след като видиш точно какво заминава",
        "eine Erinnerung wird erst gesendet, wenn du genau gesehen hast, was rausgeht"),
    "the draft changed since it was shown - look at it again": ("черновата се промени, откакто беше показана - погледни я отново",
                                                                "der Entwurf hat sich seit dem Anzeigen geändert - sieh ihn dir noch einmal an"),
    "the mail server did not confirm the reminder for invoice no. {number} - it may have gone out, so it is not sent "
    "again. It is listed under Getting paid > Reminders > Sent as not confirmed": (
        "пощенският сървър не потвърди напомнянето за фактура № {number} - може да е тръгнало, затова няма да се изпрати "
        "отново. То е в Получавам > Напомняния > Изпратени като непотвърдено",
        "der Mailserver hat die Erinnerung zu Rechnung Nr. {number} nicht bestätigt - sie kann hinausgegangen sein, daher "
        "wird sie nicht noch einmal gesendet. Sie steht unter Forderungen > Zahlungserinnerungen > Gesendet als nicht "
        "bestätigt"),
    "the reminder for invoice no. {number} was NOT sent ({why}), but it could not be put back into the drafts - it shows "
    "as not confirmed under Sent": (
        "напомнянето за фактура № {number} НЕ е изпратено ({why}), но не можа да се върне в черновите - показва се като "
        "непотвърдено под Изпратени",
        "die Erinnerung zu Rechnung Nr. {number} wurde NICHT gesendet ({why}), konnte aber nicht zu den Entwürfen "
        "zurückgelegt werden - sie steht als nicht bestätigt unter Gesendet"),
    "only a reminder whose sending was not confirmed can go back to the drafts": (
        "само напомняне, чието изпращане не е потвърдено, може да се върне в черновите",
        "nur eine Erinnerung, deren Versand nicht bestätigt wurde, kann zu den Entwürfen zurück"),
    "invoice no. {number} already has a reminder draft - send or dismiss that one": (
        "фактура № {number} вече има чернова на напомняне - изпрати я или я отхвърли",
        "Rechnung Nr. {number} hat schon einen Erinnerungsentwurf - sende oder verwirf diesen"),
    "email is not set up: Settings > Phone and email (or copy the text into your own mail)": (
        "имейлът не е настроен: Настройки > Телефон и имейл (или копирай текста в своята поща)",
        "E-Mail ist nicht eingerichtet: Einstellungen > Telefon und E-Mail (oder kopiere den Text in dein eigenes Mailprogramm)"),
    "that is not an email address": ("това не е имейл адрес", "das ist keine E-Mail-Adresse"),
    "the subject cannot be empty": ("темата не може да е празна", "der Betreff darf nicht leer sein"),
    "the text cannot be empty": ("текстът не може да е празен", "der Text darf nicht leer sein"),
    "days after the due date must be 1-365": ("дните след падежа трябва да са от 1 до 365",
                                              "die Tage nach Fälligkeit müssen 1-365 sein"),
    # quotes
    "the quote needs the client's name": ("офертата трябва да има името на клиента", "das Angebot braucht den Namen des Kunden"),
    "the quote needs at least one line": ("офертата трябва да има поне един ред", "das Angebot braucht mindestens eine Zeile"),
    "no quote matches that (see quotes_list)": ("няма оферта, която да отговаря на това", "kein Angebot passt dazu"),
    "several quotes match: {list} - say the number": ("отговарят няколко оферти: {list} - кажи номера",
                                                      "mehrere Angebote passen: {list} - nenn die Nummer"),
    "a quote can be marked draft, sent or declined (accepting it makes the invoice)": (
        "офертата може да се отбележи като чернова, изпратена или отказана (приемането ѝ прави фактурата)",
        "ein Angebot kann als Entwurf, gesendet oder abgelehnt markiert werden (Annehmen erstellt die Ausgangsrechnung)"),
    "no such quote": ("няма такава оферта", "dieses Angebot gibt es nicht"),
    "quote {quote} was accepted and invoiced (invoice no. {number}) - void the invoice instead": (
        "офертата {quote} е приета и фактурирана (фактура № {number}) - анулирай фактурата вместо това",
        "Angebot {quote} wurde angenommen und abgerechnet (Ausgangsrechnung Nr. {number}) - storniere stattdessen die Ausgangsrechnung"),
    "quote {quote} is already accepted (invoice no. {number})": ("офертата {quote} вече е приета (фактура № {number})",
                                                                 "Angebot {quote} ist schon angenommen (Ausgangsrechnung Nr. {number})"),
    "quote {quote} was declined - mark it sent first if the client changed their mind": (
        "офертата {quote} е отказана - първо я отбележи като изпратена, ако клиентът е размислил",
        "Angebot {quote} wurde abgelehnt - markiere es zuerst als gesendet, wenn der Kunde es sich anders überlegt hat"),
    "quote {quote} was accepted and invoiced - it stays": ("офертата {quote} е приета и фактурирана - остава",
                                                           "Angebot {quote} wurde angenommen und abgerechnet - es bleibt"),
    "the price '{text}' must be a number, e.g. 1200 or 1,200.50": ("цената „{text}“ трябва да е число, напр. 1200 или 1200,50",
                                                                   "der Preis „{text}“ muss eine Zahl sein, z. B. 1200 oder 1200,50"),
    "a price has at most two decimals: '{text}'": ("цената е с най-много два знака след запетаята: „{text}“",
                                                   "ein Preis hat höchstens zwei Nachkommastellen: „{text}“"),
    "one currency per quote": ("една валута на оферта", "eine Währung pro Angebot"),
    "I could not read the line '{text}'": ("не можах да прочета реда „{text}“", "ich konnte die Zeile „{text}“ nicht lesen"),
    "I could not read the line '{text}'. Use e.g. '10 hours of design at 60 EUR' or 'Design | 10 | 60'.": (
        "не можах да прочета реда „{text}“. Пиши напр. „Дизайн | 10 | 60“ (описание | количество | цена).",
        "ich konnte die Zeile „{text}“ nicht lesen. Schreib z. B. „Design | 10 | 60“ (Beschreibung | Menge | Preis)."),
    # receipts and the accountant's pack
    "a receipt is a photo (JPG, PNG, WebP) or a PDF, Word or text file": (
        "касовата бележка е снимка (JPG, PNG, WebP) или PDF, Word или текстов файл",
        "ein Beleg ist ein Foto (JPG, PNG, WebP) oder eine PDF-, Word- oder Textdatei"),
    "no such file": ("няма такъв файл", "diese Datei gibt es nicht"),
    "the file is too large for a receipt (20 MB at most)": ("файлът е твърде голям за касова бележка (най-много 20 MB)",
                                                            "die Datei ist zu groß für einen Beleg (höchstens 20 MB)"),
    "the amount must be a number": ("сумата трябва да е число", "der Betrag muss eine Zahl sein"),
    "the VAT must be less than the amount": ("ДДС трябва да е по-малко от сумата", "die MwSt. muss kleiner als der Betrag sein"),
    "the date must not be in the future": ("датата не може да е в бъдещето", "das Datum darf nicht in der Zukunft liegen"),
    "this receipt is already saved ({date}, {amount})": ("тази касова бележка вече е запазена ({date}, {amount})",
                                                         "dieser Beleg ist schon gespeichert ({date}, {amount})"),
    "there is nothing for {month} - no invoices, expenses, income or bills": (
        "за {month} няма фактури, разходи, приходи или сметки",
        "für {month} gibt es nichts - keine Ausgangsrechnungen, Ausgaben, Einnahmen oder Rechnungen"),
    "the amount '{text}' must be a number, e.g. 12.50": ("сумата „{text}“ трябва да е число, напр. 12,50",
                                                         "der Betrag „{text}“ muss eine Zahl sein, z. B. 12,50"),
    "that expense cannot take a receipt (it is gone or has one already)": (
        "към този разход не може да се добави касова бележка (изтрит е или вече има)",
        "dieser Ausgabe kann kein Beleg zugeordnet werden (sie ist weg oder hat schon einen)"),
    "that payment is not the same amount as the receipt": ("това плащане не е със същата сума като касовата бележка",
                                                           "diese Zahlung hat nicht denselben Betrag wie der Beleg"),
    "only a file you attached in the app can be read here": ("тук може да се прочете само файл, прикачен в приложението",
                                                             "hier kann nur eine in der App angehängte Datei gelesen werden"),
    "choose a month": ("избери месец", "wähle einen Monat"),
    "that did not work": ("не се получи", "das hat nicht geklappt"),
    # recurring invoices
    "the plan needs the client's name": ("планът трябва да има името на клиента", "der Plan braucht den Namen des Kunden"),
    "the plan needs at least one line": ("планът трябва да има поне един ред", "der Plan braucht mindestens eine Zeile"),
    "every must be monthly, quarterly or yearly": _REPEAT_MQY,
    "the first invoice cannot be in the past": ("първата фактура не може да е в миналото",
                                                "die erste Ausgangsrechnung kann nicht in der Vergangenheit liegen"),
    "the first invoice must be within about a year": ("първата фактура трябва да е до около година напред",
                                                      "die erste Ausgangsrechnung muss innerhalb von etwa einem Jahr liegen"),
    "the day must be 1-31 (a shorter month uses its last day)": ("денят трябва да е от 1 до 31 (по-кратък месец взима последния си ден)",
                                                                 "der Tag muss 1-31 sein (ein kürzerer Monat nimmt seinen letzten Tag)"),
    "say which plan (its client)": ("кажи кой план (клиента му)", "sag, welcher Plan (sein Kunde)"),
    "no recurring invoice matches that (see recurring_list)": ("няма повтаряща се фактура, която да отговаря на това",
                                                               "keine wiederkehrende Rechnung passt dazu"),
    "several plans match: {list} - say the id": ("отговарят няколко плана: {list} - кажи номера в скобите",
                                                 "mehrere Pläne passen: {list} - nenn die Nummer in Klammern"),
    "every line needs a description and a price above 0": ("всеки ред трябва да има описание и цена над 0",
                                                           "jede Zeile braucht eine Beschreibung und einen Preis über 0"),
    "at most {n} plans": ("най-много {n} плана", "höchstens {n} Pläne"),
    # company mode
    "the PIN must be 4 to 8 digits": ("ПИН кодът трябва да е от 4 до 8 цифри", "die PIN muss 4 bis 8 Ziffern haben"),
    "role must be one of {list}": ("ролята трябва да е една от: {list}", "die Rolle muss eine von diesen sein: {list}"),
    "the person needs a name": ("човекът трябва да има име", "die Person braucht einen Namen"),
    "choose at least one company for this person": ("избери поне една фирма за този човек", "wähle mindestens eine Firma für diese Person"),
    "the company needs a name": ("фирмата трябва да има име", "die Firma braucht einen Namen"),
    "no such company": ("няма такава фирма", "diese Firma gibt es nicht"),
    "company mode is already on": ("фирменият режим вече е включен", "der Firmenmodus ist schon an"),
    "company mode is off": ("фирменият режим е изключен", "der Firmenmodus ist aus"),
    "there is already a person with that name": ("вече има човек с това име", "es gibt schon eine Person mit diesem Namen"),
    "no such person": ("няма такъв човек", "diese Person gibt es nicht"),
    "the last owner cannot be removed": ("последният собственик не може да бъде премахнат", "der letzte Inhaber kann nicht entfernt werden"),
    "there is already a company with that name": ("вече има фирма с това име", "es gibt schon eine Firma mit diesem Namen"),
    "the last owner cannot change role": ("последният собственик не може да смени ролята си", "der letzte Inhaber kann seine Rolle nicht ändern"),
    "pick at least one company (or remove the person)": ("избери поне една фирма (или премахни човека)",
                                                         "wähle mindestens eine Firma (oder entferne die Person)"),
    "wait for the running tasks to finish (or stop them) first": ("първо изчакай задачите да свършат (или ги спри)",
                                                                  "warte zuerst, bis die laufenden Aufgaben fertig sind (oder stoppe sie)"),
    "Vaelon is locked - sign in first": ("Vaelon е заключен - първо влез", "Vaelon ist gesperrt - melde dich zuerst an"),
    "Vaelon is locked - sign in": ("Vaelon е заключен - влез", "Vaelon ist gesperrt - melde dich an"),
    "your role ({role}) may not do this ({perm})": ("ролята ти ({role}) няма право на това ({perm})",
                                                    "deine Rolle ({role}) darf das nicht ({perm})"),
    "your role may not read the journal": ("ролята ти няма право да чете дневника", "deine Rolle darf das Protokoll nicht lesen"),
    "too many wrong PINs - wait {n} s": ("твърде много грешни ПИН кодове - изчакай {n} с", "zu viele falsche PINs - warte {n} s"),
    "wrong user or PIN": ("грешен потребител или ПИН", "falscher Benutzer oder falsche PIN"),
    "you have no company to work in - ask the owner": ("нямаш фирма, в която да работиш - попитай собственика",
                                                       "du hast keine Firma zum Arbeiten - frag den Inhaber"),
    "the owner's PIN is required": ("нужен е ПИН кодът на собственика", "die PIN des Inhabers ist nötig"),
    "you have no access to that company": ("нямаш достъп до тази фирма", "du hast keinen Zugriff auf diese Firma"),
    "this is the owner's personal part of Vaelon": ("това е личната част на собственика във Vaelon",
                                                    "das ist der persönliche Bereich des Inhabers in Vaelon"),
    # demo data, feedback, profiles
    "the demo data is already there - remove it first": ("демо данните вече са заредени - първо ги махни",
                                                         "die Demodaten sind schon da - entferne sie zuerst"),
    "write something first": ("първо напиши нещо", "schreib zuerst etwas"),
    "at most {n} characters": ("най-много {n} знака", "höchstens {n} Zeichen"),
    "unknown kind of feedback": ("непознат вид обратна връзка", "unbekannte Art von Feedback"),
    "no mail program is set up - the note is saved as a file": ("няма настроена пощенска програма - бележката е запазена като файл",
                                                                "kein Mailprogramm eingerichtet - die Notiz ist als Datei gespeichert"),
    "profiles must be a list of up to {n} names": ("профилите са списък от най-много {n} имена",
                                                   "Profile sind eine Liste mit höchstens {n} Namen"),
    "unknown profile": ("непознат профил", "unbekanntes Profil"),
    # settings and keys
    "the name must be 1-40 characters": ("името трябва да е от 1 до 40 знака", "der Name muss 1-40 Zeichen haben"),
    "unknown provider": ("непознат доставчик", "unbekannter Anbieter"),
    "store the key {key} first": ("първо запази ключа {key}", "speichere zuerst den Schlüssel {key}"),
    "that is not a model name": ("това не е име на модел", "das ist kein Modellname"),
    "unknown voice engine": ("непознат гласов двигател", "unbekannte Sprachausgabe"),
    "unknown speech-to-text engine": ("непознато разпознаване на говор", "unbekannte Spracherkennung"),
    "the monthly limit is a number from 0 to 1000000": ("месечният лимит е число от 0 до 1000000",
                                                        "das Monatslimit ist eine Zahl von 0 bis 1000000"),
    "unknown email provider": ("непознат доставчик на поща", "unbekannter E-Mail-Anbieter"),
    "attached files are kept for ever (0) or 7, 30, 90 or 365 days": (
        "прикачените файлове се пазят завинаги (0) или 7, 30, 90 или 365 дни",
        "angehängte Dateien bleiben für immer (0) oder 7, 30, 90 oder 365 Tage"),
    # attached files (issue #58)
    "paths must be a list": ("пътищата трябва да са списък", "die Pfade müssen eine Liste sein"),
    "your bills or budget could not be read, so no attached file was deleted": (
        "сметките или бюджетът не можаха да се прочетат, затова не е изтрит нито един прикачен файл",
        "Rechnungen oder Budget konnten nicht gelesen werden, daher wurde keine angehängte Datei gelöscht"),
    "that is not a folder of attached files": ("това не е папка с прикачени файлове",
                                               "das ist kein Ordner mit angehängten Dateien"),
    "days is a whole number, 0 or more": ("дните са цяло число, 0 или повече", "die Tage sind eine ganze Zahl, 0 oder mehr"),
    "that is not a server name": ("това не е име на сървър", "das ist kein Servername"),
    "the mail port is 587 (most) or 465": ("портът за поща е 587 (най-често) или 465", "der Mail-Port ist 587 (meistens) oder 465"),
    "unknown interface language": ("непознат език на интерфейса", "unbekannte Sprache der Oberfläche"),
    "setup can only be marked as finished": ("настройката може само да се отбележи като завършена",
                                             "die Einrichtung kann nur als abgeschlossen markiert werden"),
    "'{field}' cannot be changed from the app": ("„{field}“ не може да се променя от приложението",
                                                 "„{field}“ kann nicht in der App geändert werden"),
    "could not list models ({kind})": ("моделите не могат да се изброят ({kind})", "die Modelle konnten nicht aufgelistet werden ({kind})"),
    "unknown key name": ("непознато име на ключ", "unbekannter Schlüsselname"),
    "the key is empty": ("ключът е празен", "der Schlüssel ist leer"),
    "the number must be in international form, e.g. +15550100123": ("номерът трябва да е в международен вид, напр. +15550100123",
                                                                    "die Nummer muss im internationalen Format sein, z. B. +15550100123"),
    "that does not look like an API key (16-512 characters, no spaces)": (
        "това не прилича на API ключ (16-512 знака, без интервали)",
        "das sieht nicht wie ein API-Schlüssel aus (16-512 Zeichen, ohne Leerzeichen)"),
    "{name} keys start with '{start}' - check that you pasted the right key": (
        "ключовете {name} започват с „{start}“ - провери дали е поставен правилният ключ",
        "{name}-Schlüssel beginnen mit „{start}“ - prüfe, ob du den richtigen Schlüssel eingefügt hast"),
    "could not store the key ({kind})": ("ключът не може да се запази ({kind})", "der Schlüssel konnte nicht gespeichert werden ({kind})"),
    # models, updates, library
    "that model is not in Vaelon's list": ("този модел не е в списъка на Vaelon", "dieses Modell ist nicht in Vaelons Liste"),
    "the configured local model name is not valid": ("името на зададения локален модел не е валидно",
                                                     "der eingestellte Name des lokalen Modells ist ungültig"),
    "the download stopped before it finished": ("изтеглянето спря, преди да завърши", "der Download hat vor dem Ende aufgehört"),
    "still checking - try again in a minute": ("още проверявам - опитай пак след минута",
                                               "die Prüfung läuft noch - versuch es in einer Minute wieder"),
    "no secure connection to GitHub - a firewall or a company network may block it": (
        "няма защитена връзка с GitHub - може да я спира защитна стена или фирмена мрежа",
        "keine sichere Verbindung zu GitHub - eine Firewall oder ein Firmennetz blockiert sie vielleicht"),
    "could not connect to GitHub - check the internet connection and try again": (
        "няма връзка с GitHub - провери интернета и опитай пак",
        "keine Verbindung zu GitHub - prüfe die Internetverbindung und versuch es noch einmal"),
    "GitHub did not answer in time - try again later": ("GitHub не отговори навреме - опитай по-късно",
                                                        "GitHub hat nicht rechtzeitig geantwortet - versuch es später noch einmal"),
    "could not reach GitHub ({kind})": ("GitHub не е достъпен ({kind})", "GitHub nicht erreichbar ({kind})"),
    "already reading a folder": ("вече се чете една папка", "es wird schon ein Ordner gelesen"),
    # chats, tasks, files, voice
    "not found": ("не е намерено", "nicht gefunden"),
    "unauthorized": ("нямаш достъп", "kein Zugriff"),
    "too large": ("твърде голямо", "zu groß"),
    "no such chat": ("няма такъв разговор", "dieses Gespräch gibt es nicht"),
    "no such job": ("няма такава задача", "diese Aufgabe gibt es nicht"),
    "too many tasks are running - wait for one to finish": ("вървят твърде много задачи - изчакай една да свърши",
                                                            "es laufen zu viele Aufgaben - warte, bis eine fertig ist"),
    "wait for the running tasks to finish first": ("първо изчакай задачите да свършат",
                                                   "warte zuerst, bis die laufenden Aufgaben fertig sind"),
    "files of type '{ext}' cannot be attached (pictures and documents only)": (
        "файлове от вида „{ext}“ не могат да се прикачат (само снимки и документи)",
        "Dateien vom Typ „{ext}“ können nicht angehängt werden (nur Bilder und Dokumente)"),
    "file missing or larger than 15 MB": ("файлът липсва или е по-голям от 15 MB", "die Datei fehlt oder ist größer als 15 MB"),
    "attachments open in the app's preview": ("прикачените файлове се отварят в прегледа на приложението",
                                              "Anhänge öffnen sich in der Vorschau der App"),
    "only files in Vaelon's output folder can be opened": ("могат да се отварят само файлове от папката на Vaelon",
                                                           "nur Dateien aus Vaelons Ausgabeordner können geöffnet werden"),
    "this file type is not opened from the app": ("този вид файл не се отваря от приложението",
                                                  "dieser Dateityp wird nicht aus der App geöffnet"),
    "recording missing or too long": ("записът липсва или е твърде дълъг", "die Aufnahme fehlt oder ist zu lang"),
    "recording too long": ("записът е твърде дълъг", "die Aufnahme ist zu lang"),
    "no audio": ("няма звук", "kein Ton"),
    "empty text": ("празен текст", "leerer Text"),
    "too much text to speak at once": ("твърде много текст за изговаряне наведнъж", "zu viel Text, um ihn auf einmal zu sprechen"),
    'no speech-to-text engine: pip install "vaelon[voice]" (local) or use Groq (vaelon provider groq + vaelon key set)': (
        'няма разпознаване на говор: pip install "vaelon[voice]" (локално) или ползвай Groq '
        '(vaelon provider groq + vaelon key set)',
        'keine Spracherkennung: pip install "vaelon[voice]" (lokal) oder nutze Groq (vaelon provider groq + vaelon key set)'),
    "no installed Windows voice for '{lang}' - add one in Settings > Time & language > Speech, or run: "
    "vaelon voice-setup (Piper)": (
        "няма инсталиран глас на Windows за „{lang}“ - добави такъв в настройките на Windows (Час и език) или пусни: "
        "vaelon voice-setup (Piper)",
        "keine installierte Windows-Stimme für „{lang}“ - füge eine in den Windows-Einstellungen hinzu (Zeit und Sprache), "
        "oder führe aus: vaelon voice-setup (Piper)"),
    "ElevenLabs monthly cap reached and no local voice for this language (Help > Voice)": (
        "месечният лимит за ElevenLabs е достигнат и няма локален глас за този език (Помощ > Глас)",
        "das Monatslimit für ElevenLabs ist erreicht und es gibt keine lokale Stimme für diese Sprache (Hilfe > Stimme)"),
    'voice extras missing: pip install "vaelon[voice]"': ('липсват гласовите добавки: pip install "vaelon[voice]"',
                                                         'die Sprach-Extras fehlen: pip install "vaelon[voice]"'),
    "no voice for '{lang}' on this computer - add a system voice (Help > Voice)": (
        "на този компютър няма глас за „{lang}“ - добави системен глас (Помощ > Глас)",
        "auf diesem Computer gibt es keine Stimme für „{lang}“ - füge eine Systemstimme hinzu (Hilfe > Stimme)"),
    # the documents library (Settings)
    "give the full path of the folder (for example C:\\Users\\you\\Documents\\Contracts)": (
        "въведи пълния път до папката (например C:\\Users\\you\\Documents\\Contracts)",
        "gib den vollständigen Pfad des Ordners an (zum Beispiel C:\\Users\\you\\Documents\\Contracts)"),
    "that is not a folder": ("това не е папка", "das ist kein Ordner"),
    "pick a specific folder - not the whole home folder or a drive (too much private data)": (
        "избери конкретна папка - не цялата лична папка или цял диск (твърде много лични данни)",
        "wähle einen bestimmten Ordner - nicht den ganzen Benutzerordner oder ein Laufwerk (zu viele private Daten)"),
    "app settings and hidden folders cannot be added (they hold tokens and passwords)": (
        "папки с настройки на програми и скрити папки не могат да се добавят (в тях има токени и пароли)",
        "Ordner mit App-Einstellungen und versteckte Ordner können nicht hinzugefügt werden (sie enthalten Tokens und Passwörter)"),
    "system folders cannot be added": ("системни папки не могат да се добавят", "Systemordner können nicht hinzugefügt werden"),
    "the folder is gone: {path}": ("папката вече я няма: {path}", "der Ordner ist nicht mehr da: {path}"),
    "already reading a folder - try again in a moment": ("вече се чете една папка - опитай пак след малко",
                                                         "es wird schon ein Ordner gelesen - versuch es gleich noch einmal"),
    "the library file cannot be read right now - nothing was changed": (
        "файлът с папките не може да се прочете в момента - нищо не е променено",
        "die Bibliotheksdatei kann gerade nicht gelesen werden - nichts wurde geändert"),
    "at most {n} folders": ("най-много {n} папки", "höchstens {n} Ordner"),
    # why one file of a library folder was skipped (Settings > Memory and folders, "skipped" list)
    "hidden or a link": ("скрит файл или връзка", "versteckt oder eine Verknüpfung"),
    "only in the cloud (not downloaded to this computer)": ("само в облака (не е свален на този компютър)",
                                                            "nur in der Cloud (nicht auf diesen Computer geladen)"),
    "sensitive name": ("чувствително име", "sensibler Name"),
    "not read - at most {n} documents per folder": ("не са прочетени - най-много {n} документа в папка",
                                                    "nicht gelesen - höchstens {n} Dokumente pro Ordner"),
    "could not be read ({kind}: {why})": ("не може да се прочете ({kind}: {why})", "konnte nicht gelesen werden ({kind}: {why})"),
    "holds a private key": ("съдържа частен ключ", "enthält einen privaten Schlüssel"),
    "looks like a wallet seed or recovery phrase": ("прилича на фраза за портфейл или за възстановяване",
                                                    "sieht aus wie eine Wallet- oder Wiederherstellungsphrase"),
    # what is missing from a file that was read only in part (perception.read_bytes, receipts.text_of)
    "read only to sheet {n} of {total}, row {row}": ("прочетен само до лист {n} от {total}, ред {row}",
                                                     "nur bis Blatt {n} von {total}, Zeile {row} gelesen"),
    "read only to page {n} of {total}": ("прочетен само до страница {n} от {total}", "nur bis Seite {n} von {total} gelesen"),
    "only its first {n} characters were read": ("прочетени са само първите {n} знака", "nur die ersten {n} Zeichen wurden gelesen"),
    "only its first {n} lines were read": ("прочетени са само първите {n} реда", "nur die ersten {n} Zeilen wurden gelesen"),
    "long lines read only to character {n}": ("дългите редове са прочетени само до знак {n}",
                                              "lange Zeilen nur bis Zeichen {n} gelesen"),
    "formulas without a saved result, empty here: {n}": ("формули без записан резултат, тук празни: {n}",
                                                         "Formeln ohne gespeichertes Ergebnis, hier leer: {n}"),
    "damaged pages, not read: {n}": ("повредени страници, непрочетени: {n}", "beschädigte Seiten, nicht gelesen: {n}"),
    "pages with pictures but no text (a scan?): {n}": ("страници с картини, но без текст (сканирани?): {n}",
                                                       "Seiten mit Bildern, aber ohne Text (ein Scan?): {n}"),
    # the Live voice bridge (live.py): what the companion shows when Live cannot start or stops
    "Vaelon is locked - sign in in the app first": ("Vaelon е заключен - първо влез в приложението",
                                                    "Vaelon ist gesperrt - melde dich zuerst in der App an"),
    "Live voice is the owner's": ("Гласът на живо е само за собственика", "Die Live-Stimme ist nur für den Eigentümer"),
    "No Gemini key stored. Run: vaelon key set GEMINI_API_KEY": (
        "Няма запазен ключ за Gemini. Изпълни: vaelon key set GEMINI_API_KEY",
        "Kein Gemini-Schlüssel gespeichert. Führe aus: vaelon key set GEMINI_API_KEY"),
    "Could not reach Gemini Live: {why}": ("Няма връзка с Gemini Live: {why}", "Gemini Live ist nicht erreichbar: {why}"),
    "Live session is ending - start it again.": ("Сесията на живо приключва - пусни я отново.",
                                                 "Die Live-Sitzung endet - starte sie neu."),
    "Vaelon was locked - Live stopped.": ("Vaelon беше заключен - гласът на живо спря.",
                                          "Vaelon wurde gesperrt - Live wurde beendet."),
    "Live stopped: {why}": ("Гласът на живо спря: {why}", "Live wurde beendet: {why}"),
    # what changed in Vaelon's own code files (the red Settings banner, security/integrity.py)
    "modified: {file}": ("променен: {file}", "geändert: {file}"),
    "new file: {file}": ("нов файл: {file}", "neue Datei: {file}"),
    "missing: {file}": ("липсва: {file}", "fehlt: {file}"),
    "the integrity manifest itself was modified (signature invalid)": (
        "самият списък за цялост е променен (подписът не е валиден)",
        "die Integritätsliste selbst wurde verändert (Signatur ungültig)"),
    "the signed list of Vaelon's code files is missing (deleted?) - run: vaelon integrity sign": (
        "подписаният списък с кодовите файлове на Vaelon липсва (изтрит?) - изпълни: vaelon integrity sign",
        "die signierte Liste der Codedateien von Vaelon fehlt (gelöscht?) - führe aus: vaelon integrity sign"),
    "the library is full": ("библиотеката е пълна", "die Bibliothek ist voll"),
    "cannot tell where the file really is": ("не може да се разбере къде е файлът всъщност",
                                             "es lässt sich nicht feststellen, wo die Datei wirklich liegt"),
    "a network file": ("файл в мрежата", "eine Netzwerkdatei"),
    "not a regular file": ("не е обикновен файл", "keine normale Datei"),
    "a hard link (the same file under another name elsewhere)": ("твърда връзка (същият файл под друго име на друго място)",
                                                                 "ein harter Link (dieselbe Datei unter anderem Namen woanders)"),
    "too big": ("твърде голям", "zu groß"),
    "points outside the folder": ("сочи извън папката", "zeigt aus dem Ordner hinaus"),
    "overlaps a folder already in the library: {path}": ("припокрива се с папка, която вече е добавена: {path}",
                                                         "überschneidet sich mit einem Ordner, der schon in der Bibliothek ist: {path}"),
    # paths (files attached in the app, receipts, quotes)
    "a file or folder name may not end with a dot or a space": ("име на файл или папка не може да завършва с точка или интервал",
                                                                "ein Datei- oder Ordnername darf nicht mit einem Punkt oder Leerzeichen enden"),
    "that kind of path is not allowed (streams, devices, network shares)": (
        "такъв път не е разрешен (потоци, устройства, мрежови папки)",
        "diese Art von Pfad ist nicht erlaubt (Streams, Geräte, Netzwerkfreigaben)"),
    "path outside allowed roots: {path}": ("пътят е извън разрешените папки: {path}", "der Pfad liegt außerhalb der erlaubten Ordner: {path}"),
    "Vaelon's own data folder is protected": ("папката с данни на Vaelon е защитена", "Vaelons eigener Datenordner ist geschützt"),
    "sensitive path is protected: {path}": ("чувствителният път е защитен: {path}", "der sensible Pfad ist geschützt: {path}"),
    # money and the calendar, as the app's forms reach them through the tools
    "I could not read the {field}. Use e.g. '25.11', '2026-11-25', '25 November'.": (
        "не можах да прочета {field}. Пиши напр. „25.11“, „2026-11-25“, „25 ноември“.",
        "ich konnte {field} nicht lesen. Schreib z. B. „25.11“ oder „2026-11-25“."),
    "I could not read the amount. Use e.g. '45.20', '45,20 EUR', '€30'.": (
        "не можах да прочета сумата. Пиши напр. „45,20“, „45,20 евро“, „€30“.",
        "ich konnte den Betrag nicht lesen. Schreib z. B. „45,20“, „45,20 EUR“, „€30“."),
    "say the amount, e.g. '2000 EUR'": ("кажи сумата, напр. „2000 EUR“", "nenn den Betrag, z. B. „2000 EUR“"),
    "your role may not read that file": ("ролята ти не позволява да четеш този файл",
                                         "deine Rolle darf diese Datei nicht lesen"),
    "invoice {number} changed after this action - undoing it now would also take back that change. Change it back by "
    "hand.": (
        "фактура {number} е променена след това действие - отмяната сега би върнала и тази промяна. Върни я на ръка.",
        "Ausgangsrechnung {number} wurde nach dieser Aktion geändert - das Rückgängigmachen würde auch diese Änderung "
        "zurücknehmen. Ändere es von Hand zurück."),
    "Could not undo: {why}": ("Отмяната не е възможна: {why}", "Rückgängig machen nicht möglich: {why}"),
    "the data changed after '{label}' - undoing it now would also take back that change. Change it back by hand.": (
        "данните са променени след „{label}“ - отмяната сега би върнала и тази промяна. Върни го на ръка.",
        "die Daten wurden nach „{label}“ geändert - das Rückgängigmachen würde auch diese Änderung zurücknehmen. "
        "Ändere es von Hand zurück."),
    "no deal matches that (see deals_list)": ("няма сделка, която да отговаря на това", "kein Deal passt dazu"),
    "the lines are in {have}, not {want} - say one currency": ("редовете са в {have}, а не в {want} - избери една валута",
                                                                "die Zeilen sind in {have}, nicht in {want} - wähle eine Währung"),
    "invoice no. {number} was made, but linking it to quote {quote} failed ({why}). Accept the quote again to finish - "
    "no second invoice is made.": (
        "фактура № {number} е издадена, но свързването ѝ с оферта {quote} не успя ({why}). Приеми офертата отново, за да "
        "завършиш - втора фактура няма да се издаде.",
        "Ausgangsrechnung Nr. {number} wurde erstellt, aber die Verknüpfung mit Angebot {quote} ist fehlgeschlagen ({why}). "
        "Nimm das Angebot noch einmal an, um es abzuschließen - es wird keine zweite Rechnung erstellt."),
    "I could not understand the date/time. Use e.g. 'Friday at 10', '20.11 at 15:00', 'tomorrow at 9'.": (
        "не разбрах датата или часа. Пиши напр. „петък в 10“, „20.11 в 15:00“, „утре в 9“.",
        "ich habe Datum oder Uhrzeit nicht verstanden. Schreib z. B. „2026-11-20 15:00“."),
    "that time is in the past": ("този час вече е минал", "dieser Zeitpunkt liegt in der Vergangenheit"),
    "the date is in the future - money that was spent or paid cannot have a date to come": (
        "датата е в бъдещето - похарчени или платени пари не могат да имат дата, която предстои",
        "das Datum liegt in der Zukunft - ausgegebenes oder gezahltes Geld kann kein künftiges Datum haben"),
    "only daily, weekly, monthly or yearly repeats exist - nothing was saved. For two days of the week make two; for every few minutes use schedule_task.": (
        "повторенията са само всеки ден, седмица, месец или година - нищо не е записано. За два дни от седмицата направи две; за всеки няколко минути ползвай schedule_task.",
        "Wiederholungen gibt es nur täglich, wöchentlich, monatlich oder jährlich - nichts wurde gespeichert. Für zwei Wochentage lege zwei an; für alle paar Minuten nutze schedule_task."),
    # the update check
    "GitHub answered HTTP {code}": ("GitHub отговори с HTTP {code}", "GitHub antwortete mit HTTP {code}"),
    "the answer held no valid version number": ("отговорът нямаше валиден номер на версия", "die Antwort enthielt keine gültige Versionsnummer"),
    "the answer was not a release": ("отговорът не беше издание", "die Antwort war kein Release"),
    "the answer was too large": ("отговорът беше твърде голям", "die Antwort war zu groß"),
    "the answer took too long": ("отговорът се забави твърде много", "die Antwort hat zu lange gedauert"),
}

# Words inside an error that have a translation of their own: {placeholder: {English word: (Bulgarian, German)}}.
VALUES: dict[str, dict[str, tuple[str, str]]] = {
    "status": {"paid": ("платена", "bezahlt"), "void": ("анулирана", "storniert"), "unpaid": ("неплатена", "offen")},
    "field": {"close": ("датата на приключване", "das Abschlussdatum"),
              "next_date": ("датата на следващата стъпка", "das Datum des nächsten Schritts"),
              "close date": ("датата на приключване", "das Abschlussdatum"), "due date": ("падежа", "das Fälligkeitsdatum"),
              "date": ("датата", "das Datum")},
}

MAX_NESTING = 3  # "could not read: could not read: ..." - deeper reasons stay English (no runaway recursion)


def _part(name: str, value: str, i: int, depth: int = 0) -> str:
    """One changing part of a message: a known word translated, an English month name replaced, else as it is."""
    known = VALUES.get(name, {}).get(value)
    if known:
        return known[i]
    if name == "month":
        value = texts.months(value, ("bg", "de")[i])
    if name == "why" and depth < MAX_NESTING:  # an English reason inside the message: translated too when known
        value = translate(value, ("bg", "de")[i], depth + 1)
    return value

_EXACT: dict[str, tuple[str, str]] = {}
_PATTERNS: list[tuple[re.Pattern, tuple[str, str]]] = []
for _en, _pair in ERRORS.items():
    _parts = re.split(r"\{(\w+)\}", _en)
    if len(_parts) == 1:
        _EXACT[_en] = _pair
    else:  # literal pieces escaped, every {name} becomes a named group
        _rx = "".join(re.escape(p) if i % 2 == 0 else f"(?P<{p}>.+?)" for i, p in enumerate(_parts))
        _PATTERNS.append((re.compile(_rx, re.S), _pair))
_PATTERNS.sort(key=lambda x: -len(x[0].pattern))  # the longest (most specific) text first


def translate(message, lang: str | None = None, _depth: int = 0):
    """`message` in the interface language; anything unknown (or not text) comes back unchanged."""
    lang = lang or texts.lang()
    if lang not in ("bg", "de") or not isinstance(message, str) or not message:
        return message
    i = 0 if lang == "bg" else 1
    hit = _EXACT.get(message)
    if hit:
        return hit[i]
    for rx, pair in _PATTERNS:
        m = rx.fullmatch(message)
        if m:
            parts = {k: _part(k, v, i, _depth) for k, v in m.groupdict().items()}
            return pair[i].format(**parts)
    return message
