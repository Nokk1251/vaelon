"""The examples menu in Bulgarian and German (#69). Keyed by the English names in catalog.py, so the order, the profiles'
sections and the English menu stay exactly as they are; anything missing here is shown in English.

Bulgarian examples are phrases Vaelon's quick answers understand. German ones go to the model (there are no German
quick answers yet), except the few that have one (demo data, the time)."""
from __future__ import annotations

GROUPS = {
    "bg": {
        "knowledge": "Знания и данни на живо", "web": "Интернет", "files": "Файлове", "system": "Компютър",
        "comms": "Комуникация", "memory": "Памет", "learning": "Самообучение", "evolution": "Самоусъвършенстване",
        "evolve": "Самоусъвършенстване", "perception": "Зрение и документи", "security": "Сигурност", "coding": "Програмиране",
        "agents": "Агенти", "core": "Ядро", "general": "Общи", "create": "Създаване на файлове",
        "planner": "Напомняния и график", "money": "Пари: сметки, бюджет, сделки, фактури", "mcp": "Свързани инструменти (MCP)",
    },
    "de": {
        "knowledge": "Wissen und Live-Daten", "web": "Internet", "files": "Dateien", "system": "Computer",
        "comms": "Kommunikation", "memory": "Gedächtnis", "learning": "Selbstlernen", "evolution": "Selbstverbesserung",
        "evolve": "Selbstverbesserung", "perception": "Sehen und Dokumente", "security": "Sicherheit", "coding": "Programmieren",
        "agents": "Agenten", "core": "Kern", "general": "Allgemein", "create": "Dateien erstellen",
        "planner": "Erinnerungen und Zeitplan", "money": "Finanzen: Rechnungen, Budget, Deals", "mcp": "Verbundene Werkzeuge (MCP)",
    },
}

EXAMPLES = {
    "bg": {
        "Live data (instant)": ("Данни на живо (веднага)", [
            "Как се представи акцията на Nvidia за последните 3 дни?", "Колко струва биткойн?", "Какво е времето в Лондон?",
            "Курс евро към долар", "Колко са 250 долара в евро?", "Цена на златото днес"]),
        "Knowledge": ("Знания", [
            "Какво е черна дупка?", "Кой е Никола Тесла?", "Намери научни статии за квантовите компютри",
            "Препоръчай книги като „Дюн“", "Какъв е БВП на Япония?", "Последни новини за изкуствения интелект"]),
        "Files and computer": ("Файлове и компютър", [
            "Покажи файловете в Downloads", "Намери всички PDF файлове в Documents", "Колко RAM е свободна?",
            "Кои програми ползват най-много памет?", "Отвори Notepad", "Подреди Downloads по вид файл"]),
        "Internet": ("Интернет", [
            "Потърси в интернет най-добрите лаптопи за 2026", "Прочети https://example.com и го обобщи",
            "Свали файла от <връзка> в Downloads"]),
        "Code": ("Код", [
            "Напиши Python скрипт, който преименува снимки по дата", "Провери main.py за грешки",
            "Намери в GitHub пример за FastAPI с JWT"]),
        "Security": ("Сигурност", [
            "Провери компютъра ми за проблеми със сигурността", "Безопасна ли е връзката <връзка>?",
            "Сканирай setup.exe за вируси", "Има ли уязвимости в requests 2.25?"]),
        "Create files": ("Създаване на файлове", [
            "Напиши доклад от една страница за слънчевата енергия и го запази като PDF",
            "Направи Excel таблица с месечен бюджет за студент",
            "Направи презентация от 6 слайда за черните дупки",
            "Направи подкаст с два гласа за историята на интернет"]),
        "Research, reminders, vision": ("Проучване, напомняния, зрение", [
            "/research състоянието на твърдотелните батерии през 2026", "Напомни ми след 20 минути да се обадя на мама",
            "Напомни ми утре в 9 да платя тока", "Всеки ден в 08:00 ми давай сутрешен преглед",
            "(прикачи снимка с кламера) Какво има на тази снимка?"]),
        "Bills and invoices": ("Сметки и фактури", [
            "Добави сметка: ток 45,20 EUR, падеж 25.11", "Какви сметки имам за плащане?", "Платих тока",
            "(прикачи PDF или снимка на сметка) Добави тази сметка", "Колко съм платил за ток тази година?",
            "Направи фактура за Acme ООД: Уеб дизайн | 1 | 500", "Кой ми дължи?"]),
        "Budget": ("Бюджет", [
            "Похарчих 30 EUR за храна", "Получих заплата 2000 EUR", "Задай бюджет 400 EUR за храна",
            "Как е бюджетът ми?", "Колко ми остава за заведения?", "Колко похарчих за гориво този месец?"]),
        "Life (Vaelon thinks one step ahead)": ("Живот (Vaelon мисли една стъпка напред)", [
            "Имам изпит по история след 4 дни", "Теми: Първата световна война, Втората световна война, Студената война; по 1 час на ден",
            "Рожденият ден на мама е на 12 март", "Забравих рождения ден на Петър, беше вчера", "Годишнината ни е на 20 юни"]),
        "Bank statement": ("Банково извлечение", [
            "(прикачи CSV извлечението от онлайн банкирането) Внеси това извлечение",
            "Зареди демо данни", "Махни демо данните"]),
        "Deals": ("Сделки", [
            "Нова сделка с Acme ООД: уебсайт 5000 EUR", "Премести Acme на оферта", "Проследи Acme в петък",
            "Спечелихме сделката с Acme", "Направи фактурата за сделката с Acme", "Как вървят сделките ми?"]),
        "Communication": ("Комуникация", [
            "Прати имейл на мама, че ще закъснея", "Прочети последните ми имейли", "Обади се на +44…"]),
        "Memory and learning": ("Памет и учене", [
            "Запомни, че рожденият ми ден е на 13 юли", "Какво знаеш за мен?", "Научи за електрическите коли",
            "Научи умение: как да пиша седмичен отчет"]),
    },
    "de": {
        "Live data (instant)": ("Live-Daten", [
            "Wie hat sich die Nvidia-Aktie in den letzten 3 Tagen entwickelt?", "Was kostet Bitcoin?", "Wie ist das Wetter in London?",
            "Wechselkurs Euro zu Dollar", "Rechne 250 USD in EUR um", "Goldpreis heute"]),
        "Knowledge": ("Wissen", [
            "Was ist ein Schwarzes Loch?", "Wer war Nikola Tesla?", "Finde wissenschaftliche Artikel über Quantencomputer",
            "Empfiehl Bücher wie „Dune“", "Wie hoch ist Japans BIP?", "Neueste Nachrichten über künstliche Intelligenz"]),
        "Files and computer": ("Dateien und Computer", [
            "Zeig die Dateien in Downloads", "Finde alle PDF-Dateien in Documents", "Wie viel RAM ist frei?",
            "Welche Programme brauchen am meisten Speicher?", "Öffne Notepad", "Sortiere Downloads nach Dateityp"]),
        "Internet": ("Internet", [
            "Such im Web nach den besten Laptops 2026", "Lies https://example.com und fasse es zusammen",
            "Lade die Datei von <Link> nach Downloads herunter"]),
        "Code": ("Code", [
            "Schreib ein Python-Skript, das Fotos nach Datum umbenennt", "Prüfe main.py auf Fehler",
            "Finde ein FastAPI-Beispiel mit JWT auf GitHub"]),
        "Security": ("Sicherheit", [
            "Prüfe meinen Computer auf Sicherheitsprobleme", "Ist der Link <Link> sicher?", "Scanne setup.exe auf Viren",
            "Gibt es Schwachstellen in requests 2.25?"]),
        "Create files": ("Dateien erstellen", [
            "Schreib einen einseitigen Bericht über Solarenergie und speichere ihn als PDF",
            "Erstelle eine Excel-Tabelle mit einem Monatsbudget für Studierende",
            "Erstelle eine Präsentation mit 6 Folien über Schwarze Löcher",
            "Mach einen Podcast mit zwei Stimmen über die Geschichte des Internets"]),
        "Research, reminders, vision": ("Recherche, Erinnerungen, Sehen", [
            "/research der Stand der Festkörperbatterien 2026", "Erinnere mich in 20 Minuten, Mama anzurufen",
            "Erinnere mich morgen um 9, die Stromrechnung zu bezahlen", "Gib mir jeden Tag um 08:00 einen Morgenüberblick",
            "(häng ein Bild mit der Büroklammer an) Was ist auf diesem Bild?"]),
        "Bills and invoices": ("Rechnungen", [
            "Füge eine Rechnung hinzu: Strom 45,20 EUR fällig 25.11.", "Welche Rechnungen muss ich bezahlen?",
            "Ich habe den Strom bezahlt", "(häng das PDF oder Foto einer Rechnung an) Füge diese Rechnung hinzu",
            "Wie viel habe ich dieses Jahr für Strom bezahlt?", "Erstelle eine Rechnung für Acme GmbH: Webdesign | 1 | 500",
            "Wer schuldet mir Geld?"]),
        "Budget": ("Budget", [
            "30 EUR für Lebensmittel ausgegeben", "2000 EUR Gehalt bekommen", "Setz ein Budget von 400 EUR für Lebensmittel",
            "Wie steht mein Budget?", "Wie viel bleibt fürs Essengehen?", "Wie viel habe ich diesen Monat für Sprit ausgegeben?"]),
        "Life (Vaelon thinks one step ahead)": ("Leben (Vaelon denkt einen Schritt voraus)", [
            "Ich habe in 4 Tagen eine Geschichtsprüfung", "Themen: Erster Weltkrieg, Zweiter Weltkrieg, Kalter Krieg; 1 Stunde pro Tag",
            "Mamas Geburtstag ist am 12. März", "Ich habe Peters Geburtstag vergessen, er war gestern",
            "Unser Jahrestag ist am 20. Juni"]),
        "Bank statement": ("Kontoauszug", [
            "(häng die CSV aus dem Online-Banking an) Importiere diesen Kontoauszug",
            "Lade Demodaten", "Entferne die Demodaten"]),
        "Deals": ("Deals", [
            "Neuer Deal mit Acme GmbH: Website 5000 EUR", "Schieb Acme auf Angebot", "Bei Acme am Freitag nachfassen",
            "Wir haben den Acme-Deal gewonnen", "Erstelle die Rechnung für den Acme-Deal", "Wie laufen meine Deals?"]),
        "Communication": ("Kommunikation", [
            "Schick Mama eine E-Mail, dass ich später komme", "Lies meine neuesten E-Mails", "Ruf +44… an"]),
        "Memory and learning": ("Gedächtnis und Lernen", [
            "Merk dir, dass mein Geburtstag am 13. Juli ist", "Was weißt du über mich?", "Lerne etwas über Elektroautos",
            "Lerne eine Fähigkeit: wie man einen Wochenbericht schreibt"]),
    },
}

SLASH = {
    "bg": {
        "/help": "помощ: всичко обяснено, и обратна връзка", "/menu": "това меню",
        "/feedback": "напиши идея или проблем (пази се като файл, нищо не се изпраща)", "/voice": "дизайнер на гласа",
        "/memory": "какво знае Vaelon за теб", "/new": "нов разговор (старите остават в списъка)",
        "/chats": "разговорите ти: отвори, преименувай или изтрий", "/calendar": "календарът: месец, седмица, списък",
        "/bills": "сметки за плащане, платени сметки, фактурите ти и данните на бизнеса",
        "/budget": "приходите и разходите за месеца спрямо лимитите", "/cashflow": "парите през следващите седмици и предупреждение, ако не стигат",
        "/quotes": "оферти към клиенти; приетата става фактура с една стъпка",
        "/recurring": "повтарящи се фактури (абонаменти, наем): правят се в деня си, никога не се изпращат сами",
        "/overdue": "чернови на напомняния за просрочени фактури: проверяваш и изпращаш ти",
        "/receipts": "касови бележки като разходи и месечният пакет за счетоводителя",
        "/deals": "продажбите ти: сделки по етапи, следващи стъпки, спечелени и загубени",
        "/company": "фирмен режим: фирми, хора и роли, дневник кой какво е променил",
        "/clear": "изтрий съобщенията от този разговор", "/talk": "разговор със свободни ръце: говори, слушай, прекъсвай",
        "/stop": "спри всяка задача", "/research <topic>": "задълбочено проучване: много търсения и страници, доклад с източници",
        "/settings": "името ти, профили, модел, API ключове, глас, свързани инструменти",
        "/speed": "покажи колко време е отнела всяка част от отговора (вкл./изкл.)", "/about": "автор, лиценз, версия",
    },
    "de": {
        "/help": "die Hilfe: alles erklärt, plus Feedback", "/menu": "dieses Menü",
        "/feedback": "eine Idee oder ein Problem aufschreiben (als Datei gespeichert, nichts wird gesendet)",
        "/voice": "Stimmdesigner", "/memory": "was Vaelon über dich weiß", "/new": "neues Gespräch (die alten bleiben in der Liste)",
        "/chats": "deine Gespräche: öffnen, umbenennen oder löschen", "/calendar": "der Kalender: Monat, Woche, Liste",
        "/bills": "offene und bezahlte Rechnungen, deine Ausgangsrechnungen und Geschäftsdaten",
        "/budget": "Einnahmen und Ausgaben des Monats gegen deine Limits",
        "/cashflow": "Geld in den nächsten Wochen und eine Warnung, wenn es knapp wird",
        "/quotes": "Angebote an Kunden; ein angenommenes wird mit einem Schritt zur Rechnung",
        "/recurring": "wiederkehrende Rechnungen (Abonnements, Miete): am Stichtag erstellt, nie von selbst gesendet",
        "/overdue": "Entwürfe von Zahlungserinnerungen für überfällige Rechnungen: du prüfst und sendest",
        "/receipts": "Belege als Ausgaben und das Monatspaket für die Buchhaltung",
        "/deals": "deine Verkäufe: Deals nach Phase, nächste Schritte, gewonnen und verloren",
        "/company": "Firmenmodus: Firmen, Personen und Rollen, das Protokoll, wer was geändert hat",
        "/clear": "die Nachrichten dieses Gesprächs löschen", "/talk": "freihändiges Gespräch: sprechen, zuhören, unterbrechen",
        "/stop": "jede laufende Aufgabe abbrechen", "/research <topic>": "gründliche Recherche: viele Suchen und Seiten, Bericht mit Quellen",
        "/settings": "dein Name, Profile, Modell, API-Schlüssel, Stimme, verbundene Werkzeuge",
        "/speed": "zeigen, wie lange jeder Teil einer Antwort gedauert hat (an / aus)", "/about": "Autor, Lizenz, Version",
    },
}


def localize(examples: dict, slash: list, group_titles: dict, lang: str) -> tuple[dict, list, dict]:
    """The menu's examples, slash commands and tool groups in `lang` (English when there is no translation)."""
    if lang not in EXAMPLES:
        return examples, slash, group_titles
    ex = {}
    for name, items in examples.items():
        title, tr = EXAMPLES[lang].get(name, (name, items))
        ex[title] = tr if len(tr) == len(items) else items  # a section that changed in English shows English until updated
    sl = [(cmd, SLASH[lang].get(cmd, desc)) for cmd, desc in slash]
    groups = {k: GROUPS[lang].get(k, v) for k, v in group_titles.items()}
    return ex, sl, groups
