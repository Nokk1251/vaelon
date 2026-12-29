"""No answer may say that something was done when nothing was done (#149).

A small local model likes to write "I have created the file" without calling the tool. This module is the safety net
that does not depend on any model. It reads three things: what the person asked for (`mode`), which tools really ran
(`changes`, `backed`) and whether a sentence of the answer claims an action (`found`). `Watch` holds such a sentence
back while the answer is still being written, so it is neither shown nor spoken. English, Bulgarian and German.

The lists are word lists: an unusual wording can get past them. They are the second line; the first one is that the
model chooses a tool before it writes (structured.tool_schema).
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- what the person asked for
ACT = "act"      # clearly tells Vaelon to do something with a thing it has a tool for
YES = "yes"      # "yes", "go ahead": may answer an offer of the message before
TEXT = "text"    # wants a text: a draft, a translation, a story, code. Claims in it are not Vaelon's own
ASK = "ask"      # a question
OTHER = "other"

_FILE = r"[\w-]+\.(?:txt|md|csv|tsv|docx?|pdf|xlsx?|pptx?|json|html?|xml|log|ini|py|js|ics|png|jpe?g|wav|mp3|zip)\b"
_POLITE = re.compile(
    r"(?i)^\s*(?:(?:hey|hi|hello|ok(?:ay)?|vaelon|please|now|then|also|just|"
    r"вейлон|моля(?:\s+те)?|сега|после|също|хей|здравей|добре|"
    r"bitte|jetzt|dann|auch|hallo)[\s,.!:]+|"
    r"(?:can|could|would|will)\s+you\s+|i\s+(?:want|need)\s+you\s+to\s+|i(?:'d| would)\s+like\s+you\s+to\s+|"
    r"(?:можеш|може|бихте|би)\s+ли\s+(?:да\s+)?(?:ми\s+)?|искам\s+да\s+(?:ми\s+)?|"
    r"(?:kannst|könntest|würdest)\s+du\s+(?:mir\s+)?(?:bitte\s+)?)+")
# verbs that say what to do with a thing; `_MAKE` ones also mean "write me a text", so they need a real container
_DO = (r"add(?!\s+up)|save|store|send|e-?mail(?!\s+(?:messages?|address))|delete|remove|erase|move|rename|copy|schedule|cancel|"
       r"book|record(?=\s+(?:an?|the|my|this|that)\s)|log|put|note\s+down|mark|"
       r"добави|маркирай|запази|запамети|запиши|запише\w*|изпрати|прати|изтрий|изтрие\w*|премахни|махни|премести|преименувай|"
       r"копирай|насрочи|отмени|сложи|внеси|отбележи|добавиш|запазиш|изпратиш|пратиш|премахнеш|преместиш|насрочиш|"
       r"füge?|speicher[en]?|sichere|sende|senden|schick(?:e|en)?|lösche?n?|entfern(?:e|en)|verschieb(?:e|en)|"
       r"kopier(?:e|en)|trage?|notier(?:e|en)|plane|storniere|leg(?:e)?|benenne|markiere")
_MAKE = (r"create|make|write|set(?=\s+(?:up|an?|the|my)\s)|generate|export|създай|създадеш|направи|направиш|напиши|напишеш|генерирай|"
         r"erstell(?:e|en)|mach(?:e|en)?|schreib(?:e|en)?|erzeuge|exportiere|richte")
_BOX = (r"files?|folders?|director(?:y|ies)|documents?|pdf|spreadsheets?|presentations?|reminders?|appointments?|"
        r"calendar|events?|meetings?|contacts?|bills?|invoices?|expenses?|incomes?|quotes?|alarms?|"
        r"файл\w*|папк\w*|документ\w*|таблиц\w*|презентаци\w*|напомнян\w*|календар\w*|събити\w*|среща\w*|час|часа|"
        r"контакт\w*|сметк\w*|фактур\w*|разход\w*|приход\w*|оферт\w*|"
        r"\w{0,30}datei(?:en)?|\w{0,30}ordner|\w{0,30}dokument\w*|tabelle\w*|präsentation\w*|erinnerung\w*|\w{0,30}termine?|\w{0,30}kalender|"
        r"\w{0,30}ereignis\w*|kontakte?|\w{0,30}rechnung(?:en)?|ausgaben?|einnahmen?|einkommen|angebote?")
_MAIL = (r"e-?mails?|mails?|messages?|sms|letters?|имейл\w*|мейл\w*|съобщени\w*|писм\w*|\w{0,30}nachricht(?:en)?")
# "write a review OF this document", "ideas FOR a meeting": there the thing is not what has to be made
_GAP = (r"(?:\s+(?!(?:of|about|for|от|за|на|für|über|von|zu|zum|zur|me|ми|mir|summary|overview|list|резюме|списък|"
        r"zusammenfassung|übersicht)\s)[^\s.!?;:]{1,60}){0,4}?\s+")
_IT = r"(?:it|this|that|them|го|я|ги|това|тези|es|das|sie|diese[ns]?)"
_TELL = re.compile(rf"(?i)^(?:(?:{_DO}){_GAP}(?:{_BOX}|{_MAIL}|{_FILE}|\S+@\S+\.\w+)(?!\w)|"
                   rf"(?:{_MAKE}){_GAP}(?:{_BOX}|{_FILE})(?!\w)|"
                   rf"(?:{_DO})\s+{_IT}(?:\s+(?:now|please|сега|моля|jetzt|bitte))?\W*$|"
                   rf"(?:{_DO}|{_MAKE})\b.{{1,200}}?\s(?:into|to|from|в(?:ъв)?|към|от|in|von|aus)\s+(?:[^\s.!?;:]+\s+){{0,2}}?(?:{_BOX}|{_FILE}|lists?|списък\w*|liste)(?!\w))", re.S)
_TELL_DE = re.compile(rf"(?i)(?:{_BOX}|{_MAIL}|{_FILE})(?!\w).*?\b(?:erstellen|anlegen|speichern|hinzufügen|eintragen|senden|"
                      r"schicken|löschen|entfernen|verschieben|umbenennen|kopieren|schreiben)[\s.!?]*$", re.S)  # the verb comes last
_KEEP = re.compile(r"(?i)^(?:remember|remind\s+me|don'?t\s+forget|запомни|запомниш|помни|не\s+забравяй|напомни|напомниш|"
                   r"merke?(?:\s+dir)?|erinner[en]?\s+mich|vergiss\s+nicht)\b[\s,:]+\S+\s+\S+")
_REMEMBER_Q = re.compile(r"(?i)^(?:remember|помниш?)\b.{0,40}\b(?:when|how|the\s+time|когато|как)\b")
_DRAFT = re.compile(  # a text to read, not an action - also after "write" and "send"
    r"(?i)\b(?:draft|do\s+not\s+send|don'?t\s+send|without\s+sending|"
    r"чернова\w*|не\s+(?:го\s+|я\s+)?(?:из)?пращай|без\s+да\s+(?:го\s+)?изпращаш|"
    r"entwurf\w*|entwirf|nicht\s+(?:ab)?senden|nicht\s+(?:ab)?schicken)\b")
_CODE = re.compile(r"(?i)\b(?:function|script|snippet|regex|code|program|функци\w*|скрипт\w*|код|програма|funktion|skript|"
                   r"programm)\b")
_TALK = re.compile(
    r"(?i)\b(?:translat\w*|proof-?read|rephrase|rewrite|story|poem|song|joke|essay|example|sample|template|"
    r"преведи|превод\w*|перифразирай|разказ\w*|приказк\w*|стих\w*|песен|виц|есе|пример\w*|шаблон\w*|"
    r"übersetz\w*|umformulier\w*|geschichte|gedicht|lied|witz|aufsatz|beispiel\w*|vorlage)\b")
_THEN = re.compile(rf"(?i)\b(?:and|then|и|после|und|dann)\s+(?:(?:then|also|после|dann)\s+)?(?:{_DO})\b")
_HOW = re.compile(
    r"(?i)^\s*(?:how|what|why|when|where|which|who|whose|is|are|was|were|do|does|did|have|has|should|tell\s+me|explain|"
    r"show\s+me\s+how|как|какво|какъв|каква|какви|защо|кога|къде|кой|коя|кое|кои|дали|обясни|покажи\s+ми\s+как|кажи|"
    r"wie|was|warum|wieso|wann|wo|welche\w*|wer|ist|sind|hast|hat|habe|soll(?:te)?|erkläre?|zeig\s+mir,?\s+wie|sag)\b")
_YES = re.compile(r"(?i)^\s*(?:yes|yep|yeah|sure|ok(?:ay)?|go\s+ahead|do\s+it|please\s+do|"
                  r"да|добре|давай|направи\s+го|ок(?:ей)?|разбира\s+се|ja|gerne|klar|mach\s+(?:das|es))"
                  r"(?:[\s,]+(?:please|do\s+it|go\s+ahead|моля|давай|направи\s+го|bitte|gerne|mach\s+(?:das|es)))?[\s.!]*$")


def mode(request: str) -> str:
    """What kind of message is this? When it is not clearly an order, it is not ACT."""
    text = re.sub(r"\[Attached file: [^\]\n]+\]", " ", request or "").strip()
    question = text.endswith("?")
    text = text[:1500]  # an order stands at the beginning; a long pasted text must not cost seconds
    if _YES.match(text):
        return YES
    bare = _POLITE.sub("", text)
    said = _FILE_RX.sub(" ", _mask(text)[0])  # words in quotes are the content of a file or a mail, not the wish
    if _KEEP.match(bare):
        return ASK if question or _REMEMBER_Q.match(bare) else ACT
    if _DRAFT.search(said) or (_CODE.search(said) and re.match(rf"(?i)(?:{_MAKE})\b", bare)):
        return TEXT
    if _TELL.match(bare) or (bare != text and not _HOW.match(bare) and _TELL_DE.search(bare[-300:])):
        return ACT
    if _HOW.match(bare) or question:
        return ASK
    if _TALK.search(said):
        return ACT if _THEN.search(said) else TEXT  # "translate this and save it"
    return OTHER


# ---------------------------------------------------------------- what the tools did
_SAVES = {"remember", "forget", "remind", "reminder_cancel", "undo", "learn"}  # SAFE, but they do change something
_SENDS = {"send_email", "send_sms", "make_call", "payment_reminder_send"}
_DELETES = re.compile(r"delete|cancel|forget|remove|void|undo|dismiss|disable|rollback|write|update|change")
_ANYTHING = {"run_command", "code_task"}


def changes(name: str) -> bool:
    """Does this tool change something (as opposed to a lookup)?"""
    from .security.policy import Risk
    from .tools import registry

    t = registry.REGISTRY.get(name)
    return name in _SAVES or (t is not None and (t.risk != Risk.SAFE or t.group == "mcp"))


def backed(kind: str, ran: list[tuple[str, bool]]) -> bool:
    """Did a tool really do what a claim of this kind says?"""
    from .tools import registry

    for name, ok in ran:
        if not ok or not changes(name):
            continue
        t = registry.REGISTRY.get(name)
        if name in _ANYTHING or (t is not None and t.group == "mcp") or kind == "make":
            return True
        if kind == "send" and name in _SENDS or kind == "delete" and _DELETES.search(name):
            return True
        if kind == "delete" and name == "run_command":
            return True
    return False


# ---------------------------------------------------------------- what the answer claims
_THING = re.compile(
    rf"(?i)(?<!\w)(?:{_BOX}|{_MAIL}|{_FILE}|\S+@\S+\.\w+|memory|notes?|details|desktop|downloads|budget|"
    r"паметта|бележк\w*|данни\w*|десктоп\w*|бюджет\w*|списък\w*|notiz\w*|daten|schreibtisch|budget|liste?)(?!\w)")
_NOT_REAL = re.compile(  # a condition or a wish
    r"(?i)\b(?:if|unless|once|when|after\s+you|as\s+soon\s+as|before\s+i|would|could|"
    r"ако|щом|когато|след\s+като|преди\s+да|бих|"
    r"wenn|falls|sobald|nachdem|bevor|würde|könnte)\b")
_NEGATED = re.compile(r"(?i)\b(?:not|never|nothing|none|nobody|не|нищо|никога|nicht|nichts|nie|kein\w*)\b")
_ADV = r"(?:\s+(?:just|already|now|also|successfully|then|therefore|вече|току-що|успешно|също))*"
_EN = {"make": r"created|saved|stored|added|recorded|noted|remembered|scheduled|written|wrote|moved|renamed|copied|updated|"
               r"booked|logged|set|placed|registered|generated|exported",
       "send": r"sent|e-?mailed|texted|forwarded", "delete": r"deleted|removed|erased|cancell?ed"}
_EN_NOW = {"make": r"creat(?:e|ing)|sav(?:e|ing)|stor(?:e|ing)|add(?:ing)?|record(?:ing)?|not(?:e|ing)\s+(?:down|this|that)|"
                   r"remember(?:ing)?|schedul(?:e|ing)|writ(?:e|ing)(?!\s+to)|mov(?:e|ing)|renam(?:e|ing)|copy(?:ing)?|updat(?:e|ing)|"
                   r"book(?:ing)?|generat(?:e|ing)|set(?:ting)?|remind(?:ing)?",
           "send": r"send(?:ing)?|e-?mail(?:ing)?|text(?:ing)?|forward(?:ing)?",
           "delete": r"delet(?:e|ing)|remov(?:e|ing)|eras(?:e|ing)|cancel(?:l?ing)?"}
_BG = {"make": r"създадох|запазих|съхраних|добавих|записах|отбелязах|запомних|насрочих|написах|преместих|преименувах|"
               r"копирах|обнових|въведох|внесох|генерирах|настроих",
       "send": r"изпратих|пратих", "delete": r"изтрих|премахнах|махнах|отмених"}
_BG_PART = {"make": r"създал|запазил|съхранил|добавил|записал|отбелязал|запомнил|насрочил|написал|преместил|преименувал|копирал|"
                    r"обновил|въвел|внесъл", "send": r"изпратил|пратил", "delete": r"изтрил|премахнал|отменил"}
_BG_NOW = {"make": r"създавам|запазвам|добавям|записвам|отбелязвам|запомням|насрочвам|премествам|преименувам|копирам|"
                   r"създам|запазя|добавя|запиша|отбележа|запомня|насроча|напиша|преместя|преименувам|напомня",
           "send": r"изпращам|пращам|изпратя|пратя", "delete": r"изтривам|премахвам|изтрия|премахна|отменя"}
_BG_IS = {"make": r"създаден|запазен|съхранен|добавен|записан|отбелязан|запомнен|насрочен|преместен|преименуван|копиран|"
                  r"обновен|въведен", "send": r"изпратен|пратен", "delete": r"изтрит|премахнат|отменен"}
_DE = {"make": r"erstellt|angelegt|gespeichert|gesichert|hinzugefügt|eingetragen|notiert|vermerkt|gemerkt|hinterlegt|"
               r"geschrieben|verschoben|umbenannt|kopiert|aktualisiert|eingerichtet|geplant",
       "send": r"gesendet|abgesendet|geschickt|abgeschickt|verschickt|versendet",
       "delete": r"gelöscht|entfernt|storniert"}
_DE_INF = {"make": r"erstellen|anlegen|speichern|hinzufügen|eintragen|notieren|merken|schreiben|verschieben|umbenennen|"
                   r"kopieren|erinnern", "send": r"senden|absenden|schicken|verschicken", "delete": r"löschen|entfernen|stornieren"}
_DE_NOW = {"make": r"erstelle|speichere|füge|trage|notiere|merke|schreibe|verschiebe|kopiere|lege",
           "send": r"sende|schicke|verschicke", "delete": r"lösche|entferne|storniere"}


def _rules(kind: str) -> list[tuple[re.Pattern, bool, bool]]:
    """(pattern, own, later). own: Vaelon speaks of itself; a sentence without "I" counts only after an order, and only
    in the forms a report has ("has been sent", "File created."), not in every "was created in 1949". later: it is about
    to happen, so a condition anywhere in the sentence makes it honest."""
    en, bg, de = _EN[kind], _BG_IS[kind], _DE[kind]
    short = r"^\W*(?:[\w.-]{1,40}\s+){0,3}?"
    return [(re.compile(p, re.I), own, later) for p, own, later in (
        (rf"\bI(?:\s+have|['’]ve)?{_ADV}(?:\s+(?:went|gone)\s+ahead\s+and)?\s+(?:{en})\b", True, False),
        (rf"\bI(?:(?:\s+will|['’]ll|\s+am\s+going\s+to|['’]m\s+going\s+to|\s+am|['’]m){_ADV})\s+(?:{_EN_NOW[kind]})\b", True, True),
        (rf"\b(?:has|have){_ADV}\s+been{_ADV}\s+(?:{en})\b(?!\s+by\b)|\b(?:was|were|is|are)\s+(?:now|successfully)\s+(?:{en})\b|"
         rf"\b(?:was|were)\s+(?:{en})(?:\s+successfully\b|\W*$)", False, False),
        (rf"\bwill{_ADV}\s+be\s+(?:{en})\b", False, True),
        (rf"^\W*(?:successfully\s+)?(?!set\b|placed\b)(?:{en})\b|{short}(?:{en})(?:\s+successfully)?\W*$", False, False),
        (rf"(?<!не\s)(?<!\w)(?:{_BG[kind]})(?!\w)(?!\s+ли\b)", True, False),
        (rf"(?<!\w)(?:{_BG_PART[kind]})[аи]?\s+(?:вече\s+)?(?:съм|сме)(?!\w)|"
         rf"(?<!не\s)(?<!\w)съм\s+(?:го\s+|я\s+|ги\s+|вече\s+)*(?:{_BG_PART[kind]})[аи]?(?!\w)", True, False),
        (rf"(?<!да\s)(?<!не\s)(?<!\w)(?:{_BG_NOW[kind]})(?!\w)", True, True),
        (rf"(?<!\w)(?:е|са|беше|бе|бяха)\s+(?:успешно\s+(?:{bg})[аои]?(?!\w)|(?:{bg})[аои]?(?:\s+успешно|\W*$))|"
         rf"^\W*(?:успешно\s+)?(?:{bg})[аои]?(?!\w)", False, False),
        (rf"(?<!\w)ще\s+(?:бъде|бъдат)\s+(?:{bg})[аои]?(?!\w)", False, True),
        (rf"\b(?:ich\s+habe|habe\s+ich|ich\s+hab)\b.*\b(?:{de})\b|^\W*habe\b.*\b(?:{de})\b", True, False),
        (rf"\b(?:ich\s+werde|werde\s+ich)\b.*\b(?:{_DE_INF[kind]})\b", True, True),
        (rf"\bich\s+(?:{_DE_NOW[kind]})\b|\b(?:{_DE_NOW[kind]})\s+ich\b", True, True),
        (rf"\b(?:wurden?|ist|sind)\b(?:(?!\b(?:von|durch)\b).)*\b(?:{de})\W*$|{short}(?:{de})\W*$|"
         rf"^\W*(?:erfolgreich\s+)?(?:{de})\s*:", False, False))]


_RULES = {k: _rules(k) for k in ("make", "send", "delete")}
_RULES["make"].append((re.compile(  # "The file is now on your desktop"
    r"(?i)\b(?:is|are)\s+now\s+(?:on|in|at)\s+(?:your|the)\b|\b(?:liegt|befindet\s+sich|ist)\s+jetzt\s+(?:auf|in|im)\b|"
    r"(?<!\w)вече\s+(?:е|са)\s+(?:на|в|във)(?!\w)"), False, False))
_RULES["send"].append((re.compile(r"(?i)\bmail\s+(?:ist\s+(?:raus|unterwegs)|is\s+(?:on\s+its\s+way|out))\b"), False, False))
_CLAUSE = re.compile(r"[,;:–—]|\s(?:and|but|so|и|но|а|und|aber)\s", re.I)
_READY = re.compile(r"(?i)^\W*(?:done|all\s+done|all\s+set|готово|свършено|стана|erledigt|fertig)\W*(?:$|[\s,.!:–-])")
_WROTE = re.compile(r"(?i)\b(?:created|written|wrote|creat(?:e|ing)|writ(?:e|ing)|написа\w*|създа\w*|напиша|geschrieben|erstellt?)\b"
                    r".*\b(?:draft|version|чернова\w*|entwurf\w*)\b", re.S)
_DONE = re.compile(rf"(?i)(?<!\w)(?:{'|'.join(v for t in (_EN, _DE) for v in t.values())}|"
                   rf"(?:{'|'.join(_BG_IS.values())})[аои]?|remind(?:er|ed)?|напомн\w*|erinner\w*)(?!\w)")
_CAN = re.compile(r"(?i)\b(?:can|cannot|can't|unable|мога|kann|möchtest|soll\s+ich|shall\s+i|should\s+i|want\s+me|"
                  r"искаш\s+ли|да\s+го\s+ли)\b|\?\s*$")
_ALL_WORDS = [w for t in (_EN, _EN_NOW, _BG, _BG_PART, _BG_NOW, _BG_IS, _DE, _DE_INF, _DE_NOW) for v in t.values() for w in re.findall(r"[^\W\d_]{4,}", re.sub(r"\([^)]*\)", "", v))]
_STARTS = {w[:n].lower() for w in _ALL_WORDS + ["sent", "done", "готово", "erledigt", "fertig"] for n in range(2, len(w) + 1)}
_END = re.compile(r"[.!?…]+[\"'”“»)*_]*(?=\s|$)|\n")
_QUOTED = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`|„[^“”\"]{0,600}(?:[“”\"]|\Z)|“[^”]{0,600}(?:”|\Z)|«[^»]{0,600}(?:»|\Z)|"
                     r"\"[^\"\n]*(?:\"|(?=\n)|\Z)|(?m:^\s*>.*$)", re.S)
_FILE_RX = re.compile(_FILE, re.I)


def _mask(text: str) -> tuple[str, int]:
    """The text with everything between quotes, in code and in > lines blanked (same length), and where a quote starts
    that is still open at its end (-1: none)."""
    opened = -1

    def blank(m: re.Match) -> str:
        nonlocal opened
        s = m.group()
        if m.end() == len(text):
            closing = {"`": "`", "„": "“”\"", "“": "”", "«": "»", '"': '"'}.get(s[0], "")
            if closing and (len(s) == 1 or s[-1] not in closing
                            or s.startswith("```") and (len(s) < 6 or not s.endswith("```"))):
                opened = m.start()
        return re.sub(r"[^\n]", " ", s)

    return _QUOTED.sub(blank, text or ""), opened


def _sentences(masked: str):
    """(start, end, whole?) - very long "sentences" come in pieces, so no rule has to read a whole page at once."""
    at = 0
    for m in [*_END.finditer(masked), None]:
        end = m.end() if m else len(masked)
        while end - at > 800:
            yield at, at + 700, True
            at += 700
        if at < end:
            yield at, end, m is not None
        at = end


def _claim(sentence: str, seen: str, how: str) -> tuple[str, int, bool] | None:
    """(kind, where it starts, own) when this sentence (`seen`: quotes blanked) says that Vaelon did or is doing an
    action. After an order every such sentence counts; otherwise it must name a thing Vaelon has a tool for."""
    order = how in (ACT, YES)
    if not seen.strip():
        return None
    ready = _READY.match(seen)
    if ready and order:
        return "make", ready.start(), False
    if not (order or _THING.search(sentence)):
        return None
    if _WROTE.search(seen) and not _FILE_RX.search(seen):
        return None  # "I have written a draft": it stands in this very answer
    unsure = bool(_NOT_REAL.search(seen) or _CAN.search(seen))
    best = None
    for kind, rules in _RULES.items():
        for rx, own, later in rules:
            if not (own or order) or (later and unsure):
                continue
            for m in rx.finditer(seen):
                if best and m.start() >= best[1]:
                    break
                cuts = [x.end() for x in _CLAUSE.finditer(seen, 0, m.start())]
                part = seen[cuts[-1] if cuts else 0:m.end()]  # "Not a problem, I have deleted it": only the last part
                if not (_NEGATED.search(part) or _NOT_REAL.search(part) or _CAN.search(part)):
                    best = (kind, m.start(), own)
                    break
    return best


def _scan(text: str, how: str, ran) -> list[tuple[int, int, str, bool]]:
    if how == TEXT:
        return []
    masked, _ = _mask(text)
    out = []
    for a, b, _whole in _sentences(masked):
        c = _claim(text[a:b], masked[a:b], how)
        if c and _false(c[0], masked[a:b], ran):
            out.append((a, b, c[0], c[2]))
    return out


REMINDER = "own reminder"  # in `ran`: a record was saved that reminds the person by itself (given.will_remind)
_WILL_REMIND = re.compile(
    r"(?i)^\W*(?:(?:an?|the|your|one)\s+)?reminder\s+will\s+be\s+sent\b|^\W*напомняне(?:то)?\s+ще\s+(?:ти\s+)?бъде\s+изпратено(?!\w)|"
    r"^\W*ще\s+(?:ти\s+)?бъде\s+изпратено\s+напомняне(?!\w)|^\W*(?:die|eine)\s+erinnerung\s+wird\b")
_SOMEBODY = re.compile(  # "... to Anna", "... and an e-mail": that would be a message, and none was sent
    r"(?i)\S@\S|\b(?:to|an)\s+(?!(?:you|your|the\s+(?:due|date|event|appointment)|dich)\b)|(?<!\w)(?:на|до)\s+(?!(?:теб|вас|падежа|срока|датата|\d))|"
    r"\b(?:and|und|by|per|via)\b|(?<!\w)(?:и|по)(?!\w)")


def _own_reminder(kind: str, seen: str, ran) -> bool:
    """"A reminder will be sent 3 days before the due date": true when the saved bill or appointment reminds (#168)."""
    return kind == "send" and (REMINDER, True) in ran and bool(_WILL_REMIND.search(seen)) and not _SOMEBODY.search(seen)


def _false(kind: str, seen: str, ran) -> bool:
    return not (backed(kind, list(ran)) or _own_reminder(kind, seen, ran))


def _opens(text: str, bad: list) -> bool:
    """Does the answer begin with the false claim? Then it is a report of what was not done, however long it is."""
    return bool(bad) and not re.search(r"\w", text[:bad[0][0]])


def found(text: str, how: str, ran: list[tuple[str, bool]] = ()) -> list[tuple[int, int, str]]:
    """The sentences of `text` that claim an action no tool did: (start, end, kind)."""
    return [x[:3] for x in _scan(text, how, ran)]


_CANNOT = re.compile(r"(?i)\b(?:cannot|can't|can’t|unable|not\s+able|(?:do\s+not|don't|don’t)\s+have|no\s+(?:access|tool)|"
                     r"не\s+мога|нямам|не\s+разполагам|kann\s+(?:ich\s+)?(?:\w+\s+){0,6}?nicht|keinen?\s+zugriff|nicht\s+möglich)\b")
_ERASE = re.compile(r"(?i)\b(?:delete|remove|erase|cancel|изтри\w*|премахн\w*|махни|отмени\w*|lösch\w*|entfern\w*|stornier\w*)\b")


def worth_a_second_try(text: str, request: str, how: str, ran: list[tuple[str, bool]]) -> bool:
    """Should the model be asked again, for the call alone? Only when it says it did something, or that it has no way to
    do it. A model that decided NOT to act (the bill is already there, this is your only backup) or that asks
    something is never pushed."""
    if any(changes(n) for n, _ in ran) or how not in (ACT, YES):
        return False
    bad = _scan(text, how, ran)
    if any(own for *_, own in bad) or (bad and (len(text) <= LONG or _opens(text, bad))):
        return True
    return how == ACT and not ran and "?" not in text and not _ERASE.search(request) and bool(_CANNOT.search(text))


# ---------------------------------------------------------------- what the person reads instead
LONG = 300  # characters
_NOTHING = {
    "en": ("I have not done this: no action was run, so nothing was created, saved, changed, sent or deleted. Please ask "
           "again, for example with the exact name, date or address."),
    "bg": ("Не го направих: не беше изпълнено никакво действие, затова нищо не е създадено, записано, променено, изпратено "
           "или изтрито. Опитай пак, например с точното име, дата или адрес."),
    "de": ("Das habe ich nicht getan: Es wurde keine Aktion ausgeführt, also wurde nichts erstellt, gespeichert, geändert, "
           "gesendet oder gelöscht. Bitte frage noch einmal, zum Beispiel mit dem genauen Namen, Datum oder der Adresse.")}
_FAILED = {
    "en": "I have not done this: the action was not approved or did not go through ({tools}). Nothing else was run.",
    "bg": "Не го направих: действието не беше одобрено или не успя ({tools}). Нищо друго не е изпълнено.",
    "de": "Das habe ich nicht getan: Die Aktion wurde nicht genehmigt oder ist fehlgeschlagen ({tools}). Sonst wurde nichts "
          "ausgeführt."}
_NOTE = {
    "en": "[Vaelon: in this answer nothing was created, saved, changed, sent or deleted.]",
    "bg": "[Vaelon: в този отговор нищо не е създадено, записано, променено, изпратено или изтрито.]",
    "de": "[Vaelon: In dieser Antwort wurde nichts erstellt, gespeichert, geändert, gesendet oder gelöscht.]"}
_ONLY = {
    "en": "[Vaelon: only this was really run: {tools}. Nothing else was done.]",
    "bg": "[Vaelon: наистина беше изпълнено само това: {tools}. Нищо друго не е направено.]",
    "de": "[Vaelon: Wirklich ausgeführt wurde nur: {tools}. Sonst nichts.]"}
NOT_DONE = tuple(t[lang].split(":")[0] + ":" for t in (_NOTHING,) for lang in ("en", "bg", "de"))
_GERMAN = re.compile(r"(?i)[äöüß]|\b(?:der|die|das|ich|und|nicht|mir|mich|dir|eine?n?|bitte|für|mit|auf|von|meine?n?|sende|"
                     r"schicke?|speichere?|merke|erstelle|datei|rechnung|termin)\b")


def language(request: str) -> str:
    from . import intents

    if intents.is_bg(request):
        return "bg"
    return "de" if intents.lang_of(request) != "en" and _GERMAN.search(request or "") else "en"


def honest(text: str, request: str, how: str, ran: list[tuple[str, bool]]) -> str | None:
    """The text a person may be left with, or None when `text` is fine as it is."""
    bad = _scan(text, how, ran)
    if not bad:
        return None
    lang = language(request)
    did = ", ".join(dict.fromkeys(n for n, ok in ran if ok and changes(n)))
    tried = ", ".join(dict.fromkeys(n for n, ok in ran if not ok and changes(n)))
    note = _ONLY[lang].format(tools=did) if did else _NOTE[lang]
    report = how in (ACT, YES) and _opens(text, bad)
    if how == ASK or (len(text) > LONG and not report and not any(own for *_, own in bad)):
        # "did you save it?" may be about an earlier turn, and in a long text a sentence without "I" may be about
        # something else: the words stay, with the truth beside them
        return text.rstrip() + "\n\n" + note
    rest, at = "", 0
    if report and not did:  # "It is saved under water, a reminder is set": the same paragraph tells more of what was not done
        masked = _mask(text)[0]
        end = re.search(r"\n\s*\n", masked[bad[0][1]:])
        end = bad[0][1] + end.start() if end else len(text)
        more = [(a, b, "make", False) for a, b, _ in _sentences(masked) if a < end and _DONE.search(masked[a:b])]
        bad = sorted({x[0]: x for x in more + bad}.values())
    for a, b, _kind, _own in bad:
        rest, at = rest + text[at:a], b
    rest = (rest + text[at:]).strip()
    if not did and how in (ACT, YES):
        said = _FAILED[lang].format(tools=tried) if tried else _NOTHING[lang]
        return said + ("\n\n" + rest if len(rest) > LONG else "")  # a long text is worth reading all the same
    return (rest + "\n\n" if re.search(r"\w", rest) else "") + note


class Watch:
    """Stands between the agent and whoever reads or hears the answer while it is written. It passes everything on,
    but holds the text back from the point where an unbacked claim starts (`quiet`: all of it, while a second try is
    still possible). `settle` ends the answer: with what was held back, or with the honest text instead."""

    def __init__(self, on_event, how: str, ran: list[tuple[str, bool]]):
        self.on_event, self.how, self.ran = on_event, how, ran
        self.quiet = self.over = False
        self._clear()

    def _clear(self) -> None:
        self.raw, self.shown, self.base, self.stop = "", 0, 0, False

    def __call__(self, kind: str, data="") -> None:
        if self.over or kind not in ("token", "reset"):
            self.on_event(kind, data)
        elif kind == "reset":
            had = self.shown
            self._clear()
            if had:
                self.on_event("reset", "")
        else:
            self.raw += data
            before = self.shown
            if not (self.quiet or self.stop):
                self._show(self._safe())
            if self.shown == before:
                self.on_event("hold", "")  # nothing to read yet, but Stop must work (it answers through on_event)

    def _show(self, upto: int) -> None:
        if upto > self.shown:
            new, self.shown = self.raw[self.shown:upto], upto
            self.on_event("token", new)

    def _safe(self) -> int:
        """How much of the text so far may be shown."""
        if self.how in (TEXT, ASK):
            return len(self.raw)
        tail = self.raw[self.base:]
        if tail.startswith("```") and "```" not in tail[3:]:
            return len(self.raw)  # inside a block of code nothing is a claim
        masked, opened = _mask(tail)
        checked = 0  # the end of the last sentence that can not change any more
        for a, b, whole in _sentences(masked):
            c = _claim(tail[a:b], masked[a:b], self.how)
            if c and _false(c[0], masked[a:b], self.ran):
                self.stop = whole  # an unfinished sentence may still turn out to be harmless
                return max(self.shown, self.base + a + c[1])
            if whole and b < len(tail) and (opened == -1 or b <= opened):
                checked = b
        self.base += checked
        # the last word may be the beginning of "created": it waits for its end
        word = re.search(r"[^\W\d_]{2,30}\Z", self.raw[-30:])
        if word and word.group().lower() in _STARTS:
            return len(self.raw) - len(word.group())
        return len(self.raw)

    def settle(self, instead: str | None = None) -> None:
        """The answer is complete. From now on everything goes straight through (notes, a translation)."""
        if self.over:
            return
        if instead is not None and instead.startswith(self.raw.rstrip()) and self.raw.strip():
            self._show(len(self.raw))
            instead = instead[len(self.raw.rstrip()):]
            self.over = True
            self.on_event("token", instead)
            return
        if instead is not None:
            self(kind="reset")
            self.over = True
            self.on_event("token", instead)
            return
        self._show(len(self.raw))
        self.over = True
