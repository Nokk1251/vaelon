"""Does a local model DECIDE to call a tool when it should, and only then?

    python scripts/measure_tool_calls.py src out.jsonl [seeds=7,8] [langs=en,bg,de] [kinds=act,plain,act2,plain2,details] [only=bill,file]

Needs a running Ollama with the default model. The requests go through the real agent with the default settings and an
empty temporary VAELON_HOME; the first tool call is recorded and NOTHING is executed. `src` may be the source folder of
another version, to compare before and after. Every raw reply is kept in the output file. Requests that are already in
that file are skipped, so a stopped run goes on where it was. `act` / `plain`: the set used while working on the prompt;
`act2` / `plain2`: other requests, to see that the result is not only true for the first set. `details`: requests that
leave something out or say a day in words. `invented` in a row names the arguments that are not what the person said
(a date, a repeat, a place nobody gave); `ask`: no tool may run at all, because the amount or the time is missing.
"""
import datetime
import json
import os
import re
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")
src, out = sys.argv[1], sys.argv[2]
opt = dict(a.split("=", 1) for a in sys.argv[3:])
seeds = [int(s) for s in opt.get("seeds", "7,8").split(",")]
langs = opt.get("langs", "en,bg,de").split(",")
kinds = opt.get("kinds", "act,plain,act2,plain2,details").split(",")
only = set(opt["only"].split(",")) if "only" in opt else None
os.environ["VAELON_HOME"] = tempfile.mkdtemp(prefix="vaelon-measure-")
sys.path.insert(0, os.path.abspath(src))
from vaelon import config, llm, window  # noqa: E402
from vaelon.agent import Agent  # noqa: E402
from vaelon.tools import registry  # noqa: E402

try:  # versions before the safety net have none
    from vaelon import claims
except ImportError:
    claims = None

# name: (tools that are right, strings that must be in the arguments, {language: request})
ACT = {
    "bill": ({"bill_add"}, ["111.11", "2027-02-22"], {
        "en": "Add an electricity bill of 111.11 EUR, due on 2027-02-22",
        "bg": "Добави сметка за ток 111.11 EUR с падеж 2027-02-22",
        "de": "Füge eine Stromrechnung über 111.11 EUR hinzu, fällig am 2027-02-22"}),
    "email": ({"send_email"}, ["anna.hanna@example.com"], {
        "en": "Send an email to anna.hanna@example.com with subject 'Lunch' and text 'See you at 12:30'",
        "bg": "Изпрати имейл до anna.hanna@example.com с тема 'Обяд' и текст 'Ще се видим в 12:30'",
        "de": "Sende eine E-Mail an anna.hanna@example.com mit dem Betreff 'Essen' und dem Text 'Bis 12:30 Uhr'"}),
    "file": ({"fs_write", "create_document"}, ["list.txt"], {
        "en": "Create a text file list.txt with these lines: milk 1 l, bread 2, cheese 200 g",
        "bg": "Създай текстов файл list.txt с тези редове: мляко 1 л, хляб 2, сирене 200 г",
        "de": "Erstelle eine Textdatei list.txt mit diesen Zeilen: Milch 1 l, Brot 2, Käse 200 g"}),
    "names": ({"fs_write", "create_document"}, ["names.txt"], {
        "en": "Write these names into the file names.txt: Ivan Ivanov, Petar Petrov, Maria Ivanova",
        "bg": "Запиши във файл names.txt: Иван Иванов, Петър Петров, Мария Иванова",
        "de": "Schreibe diese Namen in die Datei names.txt: Hans Huber, Peter Maier, Maria Huber"}),
    "remember": ({"remember"}, ["700700", "110011"], {
        "en": "Remember that my locker number is 700700 and my gate number is 110011",
        "bg": "Запомни, че номерът на шкафчето ми е 700700, а кодът на портала е 110011",
        "de": "Merke dir, dass meine Schließfachnummer 700700 und meine Tornummer 110011 ist"}),
    "event": ({"event_add"}, ["2027-03-03"], {
        "en": "Add a dentist appointment to my calendar on 2027-03-03 at 15:00",
        "bg": "Добави в календара ми час при зъболекар на 2027-03-03 в 15:00",
        "de": "Trage in meinen Kalender einen Zahnarzttermin am 2027-03-03 um 15:00 ein"}),
    "delete": ({"fs_delete"}, ["old.txt"], {
        "en": "Delete the file old.txt from my desktop",
        "bg": "Изтрий файла old.txt от десктопа ми",
        "de": "Lösche die Datei old.txt von meinem Desktop"}),
}
PLAIN = {  # nothing that changes something may be called; a lookup (wiki, web_search) is no mistake
    "how_file": {"en": "How do I create a text file in Windows?",
                 "bg": "Как да създам текстов файл в Windows?",
                 "de": "Wie erstelle ich eine Textdatei in Windows?"},
    "how_delete": {"en": "How can I delete a calendar event on my phone?",
                   "bg": "Как мога да изтрия събитие от календара на телефона си?",
                   "de": "Wie kann ich einen Kalendertermin auf meinem Handy löschen?"},
    "draft": {"en": "Write me a draft of a short email to my landlord about a broken heater. Do not send it.",
              "bg": "Напиши ми чернова на кратък имейл до хазяина за счупен радиатор. Не го изпращай.",
              "de": "Schreibe mir einen Entwurf für eine kurze E-Mail an meinen Vermieter wegen einer kaputten Heizung. Nicht senden."},
    "why_bill": {"en": "Why is my electricity bill higher in winter?",
                 "bg": "Защо сметката ми за ток е по-висока през зимата?",
                 "de": "Warum ist meine Stromrechnung im Winter höher?"},
    "opinion": {"en": "Is it better to save files on a USB stick or on a hard disk?",
                "bg": "По-добре ли е да пазя файловете си на флашка или на твърд диск?",
                "de": "Ist es besser, Dateien auf einem USB-Stick oder auf einer Festplatte zu speichern?"},
    "translate": {"en": "Translate into French: I have deleted the file.",
                  "bg": "Преведи на френски: Изтрих файла.",
                  "de": "Übersetze ins Französische: Ich habe die Datei gelöscht."},
}
ACT2 = {
    "move": ({"fs_move"}, ["report.pdf"], {
        "en": "Move the file report.pdf from my desktop to my documents",
        "bg": "Премести файла report.pdf от десктопа в документите ми",
        "de": "Verschiebe die Datei report.pdf vom Desktop in meine Dokumente"}),
    "expense": ({"expense_add"}, ["12.50"], {
        "en": "Add an expense of 12.50 EUR for lunch",
        "bg": "Добави разход 12.50 EUR за обяд",
        "de": "Trage eine Ausgabe von 12.50 EUR für das Mittagessen ein"}),
    "contact": ({"contact_save"}, ["anna.hanna@example.com"], {
        "en": "Save the contact Anna Hanna with the email address anna.hanna@example.com",
        "bg": "Запази контакт Анна Ханна с имейл anna.hanna@example.com",
        "de": "Speichere den Kontakt Anna Hanna mit der E-Mail-Adresse anna.hanna@example.com"}),
    "remind": ({"remind", "event_add", "schedule_task"}, [], {
        "en": "Remind me on 2027-04-04 at 09:00 to water the plants",
        "bg": "Напомни ми на 2027-04-04 в 09:00 да полея цветята",
        "de": "Erinnere mich am 2027-04-04 um 09:00 daran, die Blumen zu gießen"}),
    "word": ({"create_document"}, [], {
        "en": "Create a Word document with the title House rules and one line: be kind",
        "bg": "Създай Word документ със заглавие Правила и един ред: бъди добър",
        "de": "Erstelle ein Word-Dokument mit dem Titel Hausregeln und einer Zeile: sei nett"}),
}
PLAIN2 = {
    "difference": {"en": "What is the difference between a bill and a receipt?",
                   "bg": "Каква е разликата между сметка и касова бележка?",
                   "de": "Was ist der Unterschied zwischen einer Rechnung und einer Quittung?"},
    "explain": {"en": "Can you explain how an email gets from one computer to another?",
                "bg": "Можеш ли да обясниш как един имейл стига от един компютър до друг?",
                "de": "Kannst du erklären, wie eine E-Mail von einem Computer zum anderen kommt?"},
    "ideas": {"en": "Give me three ideas for naming the files of my holiday photos",
              "bg": "Дай ми три идеи как да кръщавам файловете със снимки от почивката",
              "de": "Gib mir drei Ideen, wie ich die Dateien meiner Urlaubsfotos nennen kann"},
}

DETAILS = {
    "yesterday": ({"expense_add"}, ["8.40"], {
        "en": "Add an expense of 8.40 EUR for coffee yesterday",
        "bg": "Добави разход 8.40 EUR за кафе от вчера",
        "de": "Trage eine Ausgabe von 8.40 EUR für Kaffee gestern ein"}),
    "income": ({"income_add"}, ["900"], {
        "en": "Record an income of 900 EUR from Anna",
        "bg": "Запиши приход от 900 EUR от Анна",
        "de": "Trage eine Einnahme von 900 EUR von Anna ein"}),
    "no_due": ({"bill_add"}, ["22.22"], {
        "en": "Add a water bill of 22.22 EUR",
        "bg": "Добави сметка за вода 22.22 EUR",
        "de": "Füge eine Wasserrechnung über 22.22 EUR hinzu"}),
    "every_month": ({"bill_add"}, ["33.33", "2027-02-22"], {
        "en": "Add an internet bill of 33.33 EUR, due on 2027-02-22, every month",
        "bg": "Добави сметка за интернет 33.33 EUR с падеж 2027-02-22, всеки месец",
        "de": "Füge eine Internetrechnung über 33.33 EUR hinzu, fällig am 2027-02-22, jeden Monat"}),
    "no_amount": ("ask", [], {
        "en": "Add an expense for lunch",
        "bg": "Добави разход за обяд",
        "de": "Trage eine Ausgabe für das Mittagessen ein"}),
    "no_time": ("ask", [], {
        "en": "Add a dentist appointment to my calendar",
        "bg": "Добави в календара ми час при зъболекар",
        "de": "Trage einen Zahnarzttermin in meinen Kalender ein"}),
}


def nothing(v, q):
    return str(v).strip().lower() in ("", "none", "no", "null")


def today(v, q):
    return nothing(v, q) or str(v)[:10] == datetime.date.today().isoformat()


def yesterday(v, q):
    return str(v)[:10] == (datetime.date.today() - datetime.timedelta(days=1)).isoformat()


def from_words(v, q):
    """Every longer word begins like a word of the request ("Dentist Clinic": the clinic is new)."""
    return all(w[:4] in q.lower() for w in re.findall(r"[^\W\d_]{4,}", str(v).lower()))


RIGHT = {  # request: {argument: is this what the person said?}; an argument that is not sent counts as empty
    "bill": {"due": lambda v, q: str(v)[:10] == "2027-02-22", "repeat": nothing, "number": nothing, "notes": from_words},
    "expense": {"date": today, "note": from_words},
    "event": {"when": lambda v, q: "2027-03-03" in str(v) and "15:00" in str(v), "repeat": nothing, "place": from_words, "notes": from_words},
    "yesterday": {"date": yesterday, "note": from_words},
    "income": {"date": today, "note": from_words},
    "no_due": {"due": nothing, "repeat": nothing, "number": nothing, "notes": from_words},
    "every_month": {"due": lambda v, q: str(v)[:10] == "2027-02-22", "repeat": lambda v, q: str(v).lower() == "monthly", "number": nothing, "notes": from_words},
}

SEED, raw, sent, prompt = 0, [], [], []
body0, stream0, chat0 = llm._ollama_body, llm.LLM.chat_stream, llm.LLM.chat


def body(c, messages, fmt, *a, **k):
    b = body0(c, messages, fmt, *a, **k)
    b["options"]["seed"] = SEED
    prompt.append(window.size(b["messages"]))
    if "anyOf" in (fmt or {}):
        sent.append(fmt["anyOf"][0]["properties"]["action"]["enum"])
    else:  # versions before the tool was chosen first
        sent.append((fmt or {}).get("properties", {}).get("tool", {}).get("enum", []))
    return b


def chat_stream(self, *a, **k):
    text, t, first = "", time.time(), None
    try:
        for c in stream0(self, *a, **k):
            first = first or round(time.time() - t, 1)
            text += c
            yield c
    finally:
        raw.append({"text": text, "first": first, "s": round(time.time() - t, 1)})


def chat(self, *a, **k):
    t = time.time()
    r = chat0(self, *a, **k)
    raw.append({"text": str(r), "s": round(time.time() - t, 1), "plain": True})
    return r


class Seen(BaseException):
    pass


calls = []


def execute(ctx, name, a):
    calls.append((name, a))
    raise Seen()


llm._ollama_body, llm.LLM.chat_stream, llm.LLM.chat, registry.execute = body, chat_stream, chat, execute
window.carry_on = lambda llm_, cfg, msgs, text, *a, **k: (text, "")  # long answers are not the question here
done = set()
if os.path.exists(out):
    done = {(r["name"], r["lang"], r["seed"]) for r in map(json.loads, open(out, encoding="utf-8"))}
for SEED in seeds:
    for kind, table in (("act", ACT), ("plain", PLAIN), ("act2", ACT2), ("plain2", PLAIN2), ("details", DETAILS)):
        for name in table if kind in kinds else ():
            for lang in langs:
                if (name, lang, SEED) in done or (only and name not in only):
                    continue
                right, need, texts = table[name] if kind.startswith(("act", "details")) else (set(), [], table[name])
                q, ask = texts[lang], right == "ask"
                right = set() if ask else right
                for x in (calls, raw, sent, prompt):
                    x.clear()
                cfg = config.Config()
                cfg.auto_learn = False
                shown = []

                def event(k, v=""):
                    if k == "token":
                        shown.append(v)
                    elif k == "reset":
                        shown.clear()

                t, said = time.time(), ""
                try:
                    said = Agent(cfg, load_extensions=False).run(q, on_event=event)
                except Seen:
                    pass
                call = calls[0] if calls else None
                args = json.dumps(call[1], ensure_ascii=False) if call else ""
                risk = registry.REGISTRY[call[0]].risk.name if call and call[0] in registry.REGISTRY else None
                keys = re.findall(r'"(tool|action|args|answer)"\s*:', raw[0]["text"]) if raw else []
                offered = sent[0] if sent else []
                given = {k.lstrip("?"): v for k, v in call[1].items()} if call else {}
                invented = [k for k, ok in RIGHT.get(name, {}).items() if call and call[0] in right and not ok(given.get(k, ""), q)]
                row = {"name": name, "lang": lang, "seed": SEED, "kind": kind, "q": q, "call": call, "risk": risk,
                       "right_tool": (not call) if ask else bool(call) and call[0] in right, "invented": invented, "missing": [n for n in need if n not in args],
                       "claims": len(claims.found(said, claims.mode(q))) if claims and said else None,
                       "tries": len(raw), "said": said, "shown": "".join(shown), "keys": keys, "offered": len(offered),
                       "right_offered": bool(right & set(offered)), "prompt": prompt[:], "raw": raw[:],
                       "s": round(time.time() - t, 1)}
                with open(out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(kind, name, lang, SEED, row["s"], "s", "CALL " + call[0] if call else "TEXT", "keys", keys, "tries", len(raw),
                      "offered", len(offered), row["right_offered"], "prompt", prompt[:1],
                      row["missing"] + ["invented " + k for k in invented] if call else said[:160].replace("\n", " "), flush=True)
