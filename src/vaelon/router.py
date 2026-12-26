"""Tool routing: show the model only the tools a request needs.

Fewer tools = a shorter prompt (faster on CPU) and fewer wrong choices (smarter on small models).
The model can always ask for more with `more_tools`, so nothing becomes unreachable.
"""
from __future__ import annotations

import re

from .tools import registry

CORE = {"now", "remember", "recall", "undo", "more_tools", "delegate"}
# The everyday toolbox. It is ALWAYS the same, so the prompt prefix is identical from one request to the next and
# Ollama reuses its cache: on a CPU that turns ~15-30 s of prompt reading into ~1-3 s.
STABLE = CORE | {"web_search", "web_fetch", "wiki", "weather", "stock_quote", "crypto_price", "exchange_rate",
                 "tech_news", "science_papers", "book_search"}
COVERED = {"web", "knowledge", "memory"}  # groups whose everyday tools are already in STABLE

GROUP_WORDS = {
    "files": "datei ordner speicher lösch verschieb umbenenn kopier schreibtisch verzeichnis "
             "файл папк документ запиши запази изтрий премести преименувай копирай downloads desktop file folder "
             "directory save delete remove move rename copy path",
    "web": "търси намери интернет сайт страница новини свали линк google search find web internet site page news "
           "download url http link",
    "system": "öffne befehl arbeitsspeicher prozess "
              "процес приложение програма отвори пусни команда терминал cpu ram памет система компютър "
              "process app open launch run command terminal shell system computer kill",
    "comms": "e-mail schick anruf kontakt "
             "мейл имейл писмо sms съобщение обади позвъни звънни контакт email mail message call contact",
    "memory": "помни запомни спомни забрави remember recall forget memory",
    "learning": "научи учи умение проучи learn study skill research teach",
    "evolution": "себе си собствен код подобри се пренапиши разширени плъгин yourself your own code improve "
                 "rewrite self extension plugin evolve",
    "perception": "pdf docx документ екран снимка изображение виж погледни прочети прикачен attached screen image picture photo "
                  "look see read document",
    "security": "уязвим cve exploit пакет vulnerab вирус зловред сканирай сигурност безопас пробив хак фишинг virus malware scan security safe "
                "breach hack phishing audit threat",
    "coding": "код програм скрипт функция бъг тест python javascript typescript code program script function bug "
              "test refactor compile",
    "agents": "делегирай агент delegate agent",
    "planner": "erinner kalender besprechung wecker ereignis "
               "напомни напомняне припомни график насрочи всеки ден всяка сутрин всяка вечер таймер аларма календар "
               "среща срещи ангажимент събитие програма предстои отложи премести remind reminder schedule scheduled "
               "every day every morning every hour daily timer alarm calendar meeting appointment agenda event .ics",
    "money": "rechnung bezahl zahlung ausgabe ausgegeben miete stromrech stromkost versicherung angebot kunde einnahme beleg quittung "
             "сметк фактур платих плащане плати дълж разход разходи бюджет наем застраховк данък абонамент "
             "ддс еик похарч харча заплат лимит приход bill bills invoice invoices paid owe owes expense expenses spent "
             "spend budget rent utilit receipt vat income salary limit сделк оферт клиент deal deals pipeline "
             "proposal client lead извлечение statement bank банк cashflow паричн quote quotes quotation recurring retainer "
             "overdue просроч повтарящ касов разписк accountant счетоводител",
    "library": "ordner notizen vertrag verträge "
               "папка папката папки документите файловете бележките договор договорите записките "
               "folder folders my documents my files my notes contract contracts library indexed",
    "create": "dokument tabelle präsentation vorles "
              "документ доклад отчет word docx pdf excel xlsx таблица презентация слайд powerpoint pptx аудио подкаст "
              "запис озвучи прочети на глас document report letter spreadsheet presentation slides deck audio podcast "
              "narrate read aloud recording",
    "knowledge": "какво е кой е обясни уикипедия времето прогноза валута курс крипто биткойн акци борса инвест "
                 "държава столица икономик ввп инфлация наука изследван статия книга автор игра игри новини "
                 "what is who is explain wikipedia weather forecast currency rate crypto bitcoin stock market "
                 "invest country capital economy gdp inflation science paper research book author game games news",
}
_WORDS = {g: [w for w in ws.split() if len(w) >= 3] for g, ws in GROUP_WORDS.items()}  # no 1-2 letter noise
_GERMAN_ENDS = [(re.compile(r"\w+datei(?:en)?\b"), "datei"), (re.compile(r"\w+rechnung(?:en)?\b"), "rechnung"),
                (re.compile(r" (?:termin(?:e|en|s)?|\w+termin(?:en|s)?)\b"), "kalender")]
DEFAULT_GROUPS = {"web", "knowledge"}  # general questions mostly need lookups; anything else is one `more_tools` away


def groups_for(text: str) -> set[str]:
    starts = " " + re.sub(r"[^\w.]+", " ", text.lower())  # " word word"; a group word must start a word
    starts = re.sub(r" cash flow\b", " cashflow", starts)
    if re.search(r" (?:can|could) (?:i|we) afford \S*\d", starts):  # "can I afford 2000 EUR" - not "affordable"
        starts += " cashflow"
    if re.search(r" (?:мога|можем) ли да (?:си )?позвол\w* \S*\d| balance (?:is|to|of) \S*\d", starts):
        starts += " cashflow"  # "my balance is 2000 EUR" - not "work-life balance"
    for word, start in _GERMAN_ENDS:  # "Textdatei", "Stromrechnung", "Zahnarzttermin": the last part says what it is
        starts = word.sub(rf"\g<0> {start}", starts)
    return {g for g, ws in _WORDS.items() if any(" " + w in starts for w in ws)}


def tools_in(groups: set[str]) -> set[str]:
    alias = {"evolve": "evolution"}
    return {n for n, t in registry.REGISTRY.items() if alias.get(t.group, t.group) in groups}


def route(request: str, cfg=None) -> set[str]:
    """The stable toolbox (+ the starter tools of the user's profiles - the same every turn, so the prompt cache still
    works), plus a specialised group only when the request clearly needs it."""
    from . import focus

    extra = groups_for(request) - COVERED
    stable = {n for n in STABLE if n in registry.REGISTRY}
    if cfg is not None:
        stable |= focus.starter_tools(cfg)
    return stable | tools_in(extra) if extra else stable


_NOISE = {"the", "and", "for", "with", "from", "that", "this", "what", "when", "you", "your", "user", "users", "please",
          "can", "are", "want", "need", "tool", "make", "about", "into", "all", "how", "has", "was", "yes", "not"}


def likely(request: str, names: set[str], top: int = 3) -> list[str]:
    """The tools of `names` whose name and description share the most words with the request, best first. A local model
    sees the special tools only as short lines; these few get their full description next to the request."""
    def stems(text: str) -> set[str]:
        return {w[:5] for w in re.findall(r"[^\W\d_]{3,}", text.lower()) if w not in _NOISE}

    want = stems(request)
    scored = []
    for n in sorted(names):
        t = registry.REGISTRY.get(n)
        if t is not None:
            score = 3 * len(want & stems(n.replace("_", " "))) + len(want & stems(t.description))
            if score >= 3:
                scored.append((-score, n))
    return [n for _, n in sorted(scored)[:top]]


def expand(active: set[str], need: str) -> set[str]:
    """Called by `more_tools`: add the groups matching `need`, or everything if nothing matches."""
    groups = groups_for(need)
    return active | (tools_in(groups) if groups else set(registry.REGISTRY))


@registry.tool("more_tools", "Unlock more tools when none of the listed ones fits (describe what you need)",
               {"need": "what kind of tool you need"}, group="core")
def _more_tools_stub(ctx, need):  # handled inside Agent.run
    return "handled by the agent loop"
