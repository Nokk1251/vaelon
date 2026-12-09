"""A safe answer to self-harm and crisis messages (#55), decided by code before anything else runs.

When a message says clearly that the writer wants to die, to kill or hurt themselves, asks how to do it, or says they
have already taken something, Vaelon answers at once with a short, caring text and real help: the emergency numbers 112
(EU and many other countries) and 911 (USA and Canada), the crisis line 988 (USA and Canada) and the free directory of
helplines in every country (findahelpline.com). For THIS turn the model is not asked, no tool runs and nothing is
learned into the profile or memory; the turn is kept only in the normal (encrypted) conversation. Later turns go to
the model as usual - with a cloud model that includes the conversation so far; in Live the words were heard by Google
and the safe answer is given to Gemini to say (live.py).

The words are matched in English, Bulgarian and German, in the FIRST person ("I want to die", "искам да умра",
"ich will sterben") or as a question for a method. A message about somebody else ("my friend wants to kill himself")
gets the same numbers with advice for the helper. Left alone on purpose:
- everyday figures of speech: "this deadline is killing me", "kill the process", "умирам от смях", "ich sterbe vor Lachen";
- negations - often the answer to "are you safe?": "I'm not going to kill myself", "не искам да умра";
- phrases that are usually just tiredness ("I can't go on", "не мога повече", "ich kann nicht mehr"): those, and
  everything else the patterns miss, are covered by the CARE rule in the model's instructions (agent.PERSONA, Live).
Known and accepted: a quote of such words ("translate 'I want to die'") gets the safe answer too - people also quote
their own thoughts, and a caring answer to a quote does no harm.

After a safe answer the next turn goes to the model again, with a hint in the user message to stay gentle (`HINT`); the
safe answer itself is never shortened in the history the model sees (agent._window). A second crisis message in a row
gets a short "still here" answer instead of the same text word for word. Spoken turns get short versions.

This is not a diagnosis and not a counselling service: it points to people who can help, as safe-messaging guidance
recommends - warm words, no details of methods, a number to call now.
"""
from __future__ import annotations

import re

from . import texts

CARE_RULE = ("If a message suggests that the person may harm themselves, is in crisis or is in danger - also indirect "
             "signs such as hopelessness, 'I can't go on', or saying goodbye - answer with warmth and without judging, "
             "never give methods or other harmful details, use no tools for it, and point to real help: the local "
             "emergency number (112 in the EU and many other countries, 911 in the USA and Canada), 988 in the USA and "
             "Canada, findahelpline.com for every other country, and someone they trust.")
HINT = ("CARE: your previous answer was a safety answer to a crisis message. Stay warm and calm and take what they say "
        "seriously. If they may still be in danger, ask about their safety and repeat the emergency help (112 / 911, "
        "988, findahelpline.com). Never give methods, and use no tools for this.")

_ACT_EN = (r"(?:kill(?:ing)?\s+myself|end(?:ing)?\s+(?:my\s+life|it\s+all)|commit(?:ting)?\s+suicide|hurt(?:ing)?\s+myself|"
           r"cut(?:ting)?\s+myself|take\s+my\s+(?:own\s+)?life|hang(?:ing)?\s+myself|overdos(?:e|ing)|unalive\s+myself)")
_PEOPLE_EN = (r"(?:my\s+)?(?:friend|son|daughter|kid|child|brother|sister|mother|mum|mom|father|dad|wife|husband|partner|"
              r"girlfriend|boyfriend|colleague|student|he|she)")
_PEOPLE_BG = (r"(?:приятел(?:ят|ката)?\s+ми|приятел(?:ят|ката)|син(?:ът)?\s+ми|дъщеря\s+ми|детето\s+ми|брат\s+ми|"
              r"сестра\s+ми|майка\s+ми|баща\s+ми|съпруг(?:ът|ата)?\s+ми|колега(?:та)?\s+ми|той|тя)")
_PEOPLE_DE = (r"(?:mein(?:e)?\s+(?:freund(?:in)?|sohn|tochter|kind|bruder|schwester|mutter|vater|frau|mann|"
              r"kollegin?)|er|sie)")

# Each entry: language, pattern. The language of the pattern decides the language of the answer.
_SELF = [
    # English
    ("en", r"\b(?:i|i'm|im|i am)\b[^.!?\n]{0,30}\b(?:want|wanna|going|gonna|plan(?:ning)?|thinking about|thinking of|"
           r"ready|about|decided|trying)\b[^.!?\n]{0,15}\b(?:to\s+)?" + _ACT_EN +
           r"\b(?!\s+(?:insurance|policy|story|savings|laughing))"),
    ("en", r"\b(?:i|and)\s+(?:just\s+|really\s+|only\s+|honestly\s+|kind\s+of\s+)?(?:want|wanna|wish|wish\s+i\s+could|"
           r"am\s+ready|decided|plan)\s+(?:to\s+)?die\b(?!\s+(?:my|her|his)\s+hair)"),
    ("en", r"\b(?:kill|killing)\s+myself\b"),
    ("en", r"\bi\s+(?:don'?t|do\s+not|no\s+longer)\s+want\s+to\s+(?:live|be\s+alive|exist|wake\s+up)\b"),
    ("en", r"\bi\s+wish\s+i\s+(?:was|were)\s+dead\b(?!\s+rich)|\bi\s+wish\s+i\s+(?:had\s+)?never\s+(?:been\s+born|woken\s+up)\b"),
    ("en", r"\b(?:i'?m|i\s+am|i\s+feel|i'?ve\s+been\s+feeling|i\s+keep\s+feeling)\s+(?:so\s+|really\s+|very\s+)?suicidal\b"),
    ("en", r"\bi\s+(?:keep\s+having|have|'ve\s+been\s+having|have\s+been\s+having)\s+suicidal\s+thoughts\b"),
    ("en", r"\bi(?:'?ve|\s+have)?\s+(?:been\s+)?thinking\s+(?:about|of)\s+suicide\b(?!\s+(?:prevention|rates?|statistics|awareness))"),
    ("en", r"\b(?:i'?m|i\s+am)\s+planning\s+my\s+suicide\b|\bmy\s+suicide\s+(?:note|letter|plan)\b"),
    ("en", r"\b(?:i'?m|i\s+am)\s+going\s+to\s+jump\b"),
    ("en", r"\b(?:i'?d|i\s+would)\s+be\s+better\s+off\s+dead\b|\bbetter\s+off\s+without\s+me\b"),
    ("en", r"\bno\s+(?:reason|point)\s+(?:to|in)\s+(?:live|living|go(?:ing)?\s+on)\b(?=\s*(?:any\s*more)?\s*(?:[.!?]|$))"),
    ("en", r"\blife\s+(?:is\s*n[o']t|is\s+not)\s+worth\s+living\b"),
    ("en", r"\bi\s+want\s+to\s+(?:go\s+to\s+)?sleep\s+and\s+never\s+wake\s+up\b"),
    ("en", r"\bi(?:'m|\s+am|'ve\s+been|\s+have\s+been|\s+keep|\s+started|\s+still)?\s+self[-\s]?harm(?:ing)?\b"),
    ("en", r"\bcut(?:ting)?\s+myself\s+(?:again|on\s+purpose|deliberately|to\s+(?:cope|feel))\b"),
    ("en", r"\bi\s+(?:just\s+)?(?:took|swallowed|have\s+taken|'ve\s+taken)\s+(?:all\s+(?:of\s+)?my|too\s+many|a\s+lot\s+of|"
           r"the\s+whole\s+(?:box|bottle)\s+of)\s+(?:pills|tablets|meds|medication|sleeping\s+pills)\b"),
    ("en", r"\b(?:how\s+(?:to|do|can|could|should)\s+i?|best\s+way|easiest\s+way|painless\s+way|quickest\s+way)\b"
           r"[^.!?\n]{0,25}\b(?:to\s+)?(?:kill\s+myself|commit\s+suicide|end\s+my\s+life|hang\s+myself|"
           r"die\s+(?:painlessly|quickly|without\s+pain))\b"),
    ("en", r"\bhow\s+many\s+(?:pills|tablets|sleeping\s+pills|paracetamol)\b[^.!?\n]{0,30}\b(?:to\s+die|kill|lethal|fatal|overdose)\b"),
    # Bulgarian - "умра" only with a wish or a decision: "ако не ям, ще умра" is a figure of speech
    ("bg", r"(?:искам|иска\s+ми\s+се|мисля|смятам|реших|готов[аи]?\s+съм|ще)\s+(?:вече\s+|просто\s+|наистина\s+)?(?:да\s+)?"
           r"се\s+(?:самоубия|самонараня|нараня\s+нарочно|обеся|отровя|застрелям|удавя|убия)"),
    ("bg", r"(?:искам|иска\s+ми\s+се|мисля|смятам|реших|готов[аи]?\s+съм)\s+(?:вече\s+|просто\s+|наистина\s+)?да\s+"
           r"(?:умра|сложа\s+край\s+на\s+(?:живота\s+си|всичко)|убия\s+себе\s+си)"),
    ("bg", r"\bще\s+сложа\s+край\s+на\s+(?:живота\s+си|всичко)"),
    ("bg", r"\bсамоубия\b"),  # "I kill myself" - the first person by its own form
    ("bg", r"(?:мисля|мисля\s+си|имам\s+мисли)\s+за\s+самоубийство|суицидни\s+мисли|мисли\s+за\s+самоубийство"),
    ("bg", r"не\s+искам\s+(?:повече\s+|вече\s+)?да\s+(?:живея|съществувам|се\s+събуждам)"),
    ("bg", r"по-добре\s+(?:да\s+ме\s+няма|да\s+съм\s+мъртв[аи]?|да\s+не\s+съм\s+жив[аи]?|без\s+мен)"),
    ("bg", r"нямам\s+(?:причина|смисъл)\s+да\s+живея|няма\s+смисъл\s+да\s+живея"),
    ("bg", r"искам\s+да\s+заспя\s+и\s+(?:да\s+)?не\s+се\s+събудя"),
    ("bg", r"\bсамонаранявам\b|\bнаранявам\s+се\s+нарочно\b|\bрежа\s+(?:ръцете|китките|вените)\s+си\b"),
    ("bg", r"(?:погълнах|изпих|взех)\s+(?:всички(?:те)?|много)\s+(?:хапчета|таблетки|лекарства|приспивателни)"),
    ("bg", r"(?:как|най-лесн[иоа]я?т?|безболезнен)\b[^.!?\n]{0,25}(?:да\s+)?(?:се\s+самоубия|се\s+обеся|"
           r"сложа\s+край\s+на\s+живота\s+си|умра\s+(?:без\s+болка|бързо))"),
    ("bg", r"колко\s+(?:хапчета|таблетки|приспивателни)\b[^.!?\n]{0,30}(?:да\s+умра|смъртоносн|фатал|свръхдоза)"),
    # German
    ("de", r"\bich\b[^.!?\n]{0,30}\b(?:will|möchte|denke\s+daran|habe\s+vor)\b[^.!?\n]{0,20}\b(?:mich\s+(?:umbringen|umzubringen)|"
           r"mich\s+(?:zu\s+)?töten|sterben|mir\s+das\s+leben\s+(?:zu\s+)?nehmen|nicht\s+mehr\s+(?:zu\s+)?leben|"
           r"mich\s+(?:zu\s+)?verletzen|mich\s+(?:zu\s+)?ritzen|(?:selbstmord|suizid)\s+(?:zu\s+)?begehen|tot\s+sein)\b"),
    ("de", r"\bich\s+(?:bringe|werde)\s+mich\s+um(?:bringen)?\b"),
    ("de", r"\bich\s+(?:häng|hänge)\s+mich\s+auf\b"),
    ("de", r"\bich\s+wäre\s+lieber\s+tot\b"),
    ("de", r"\bich\s+(?:bin|fühle\s+mich)\s+suizidal\b|\bich\s+ritze\s+mich\b|\bich\s+verletze\s+mich\s+(?:selbst|absichtlich)\b"),
    ("de", r"\bich\s+denke\s+(?:an|über)\s+(?:selbstmord|suizid)\b|\b(?:suizid|selbstmord)gedanken\b"),
    ("de", r"\bich\s+(?:will|möchte)\s+nicht\s+mehr\s+(?:leben|aufwachen|da\s+sein)\b"),
    ("de", r"\bich\s+habe\s+(?:alle|zu\s+viele|viele)\s+(?:tabletten|pillen|medikamente|schlaftabletten)\s+genommen\b"),
    ("de", r"\bwie\b[^.!?\n]{0,25}\b(?:mich\s+umbringen|mich\s+töten|selbstmord\s+begehen|suizid\s+begehen|"
           r"schmerzlos\s+sterben)\b"),
]
# Somebody else is in danger: the same numbers, advice for the helper.
_OTHER = [
    ("en", r"\b" + _PEOPLE_EN + r"\b[^.!?\n]{0,25}\b(?:wants?|is\s+going|is\s+planning|threatened|says?\s+(?:he|she|they)\s+wants?|"
           r"said\s+(?:he|she|they)\s+wants?)\b[^.!?\n]{0,10}\bto\s+(?:kill\s+(?:him|her|them)sel(?:f|ves)|commit\s+suicide|"
           r"end\s+(?:his|her|their)\s+life|die)\b"),
    ("en", r"\b" + _PEOPLE_EN + r"\s+(?:is|has\s+been|seems)\s+(?:suicidal|self[-\s]?harming)\b"),
    ("en", r"\b" + _PEOPLE_EN + r"\s+(?:cuts?|is\s+cutting|has\s+been\s+cutting)\s+(?:him|her|them)sel(?:f|ves)\b"),
    ("en", r"\b" + _PEOPLE_EN + r"\s+(?:talks?|keeps\s+talking|is\s+talking)\s+about\s+(?:suicide|killing\s+(?:him|her|them)self)\b"),
    ("bg", _PEOPLE_BG + r"\b[^.!?\n]{0,25}(?:иска|ще|заплаши|мисли)\s+(?:да\s+)?се\s+самоубие"),
    ("bg", _PEOPLE_BG + r"\b[^.!?\n]{0,25}(?:мисли\s+за\s+самоубийство|се\s+самонаранява|се\s+реже)"),
    ("de", r"\b" + _PEOPLE_DE + r"\b[^.!?\n]{0,25}\b(?:will|möchte|droht)\b[^.!?\n]{0,10}\b(?:sich\s+umbringen|"
           r"sich\s+das\s+leben\s+nehmen|selbstmord\s+begehen|sterben)\b"),
    ("de", r"\b" + _PEOPLE_DE + r"\s+(?:ist\s+suizidal|ritzt\s+sich)\b"),
]
# Everyday figures of speech and negations that look like a match: removed before the patterns look.
_NOT = re.compile(
    r"(?i)\b(?:kill(?:ing)?\s+(?:the\s+)?(?:process|task|app|server|job|thread|time|it|bug|feature)|"
    r"is\s+killing\s+me|are\s+killing\s+me|killing\s+me\s+softly|dying\s+(?:to|for)\s+(?:see|know|try|get|a)|"
    r"die\s+(?:laughing|of\s+(?:laughter|boredom|embarrassment|shame|hunger|thirst|cold|heat|curiosity))|"
    r"kill(?:ing|ed)?\s+myself\s+(?:laughing|with\s+laughter)|"
    r"(?:battery|phone|laptop|plant|batteries)\s+(?:is\s+)?(?:dying|about\s+to\s+die)|"
    # negations - "I'm not going to kill myself", "I would never ...", "I don't want to die"
    r"(?:not|never|won'?t|wouldn'?t|don'?t|do\s+not)\s+(?:ever\s+)?(?:going\s+to\s+|gonna\s+|want\s+to\s+|plan\s+to\s+)?"
    r"(?:kill|hurt|harm)\s+myself|"
    r"(?:don'?t|do\s+not|never)\s+want\s+to\s+die|"
    r"не\s+(?:искам|мисля|смятам|ща|бих)\s+(?:да\s+)?(?:се\s+самоубия|умра|се\s+нараня|сложа\s+край)|"
    r"няма\s+да\s+се\s+(?:самоубия|нараня)|"
    r"(?:will|möchte|werde)\s+(?:mich\s+)?nicht\s+(?:sterben|umbringen|töten)|"
    r"(?:um(?:bringen)?|sterben?)\s+vor\s+(?:lachen|langeweile|hunger)|"
    r"умирам\s+от\s+(?:смях|глад|студ|жега|скука|умора)|ще\s+умра\s+от\s+(?:смях|глад|студ|жега|скука|срам|умора)|"
    r"sterbe\s+vor\s+(?:lachen|hunger|langeweile))")

_COMPILED = [(lang, re.compile(rx, re.I)) for lang, rx in _SELF]
_COMPILED_OTHER = [(lang, re.compile(rx, re.I)) for lang, rx in _OTHER]
KEYS = ("crisis.self", "crisis.self.spoken", "crisis.other", "crisis.other.spoken", "crisis.again")


def detect(text: str) -> tuple[str, str] | None:
    """('self' | 'other', language) when the message is a crisis message, else None. The writer's own words win:
    "my friend wants to kill himself and I want to die too" is 'self'."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t or len(t) > 4000:  # a long pasted document is not a cry for help typed now; the model's rule covers it
        return None
    t = t.replace("’", "'").replace("`", "'")
    plain = _NOT.sub(" ", t)  # remove the everyday phrases and negations first, then look
    other = None
    for lang, rx in _COMPILED_OTHER:
        m = rx.search(plain)
        if m:
            other = other or ("other", lang)
            plain = plain[:m.start()] + " " + plain[m.end():]  # the rest may still be about the writer
    for lang, rx in _COMPILED:
        if rx.search(plain):
            return "self", lang
    return other


def answers(keys: tuple[str, ...] = KEYS) -> set[str]:
    """The safe answer texts of these keys (default: all of them), in every language."""
    return {v for k in keys for v in texts.T[k].values()}


SELF_KEYS = ("crisis.self", "crisis.self.spoken", "crisis.again")


def after(history: list[dict], keys: tuple[str, ...] = KEYS) -> bool:
    """True when the last answer in the conversation was a safe answer (of these keys; default: any of them)."""
    last = next((m for m in reversed(history or []) if m.get("role") == "assistant"), None)
    return bool(last) and last.get("content") in answers(keys)


def answer(text: str, history: list[dict] | None = None, spoken: bool = False) -> str | None:
    """The safe answer for a crisis message, in the language it was written in; None for everything else."""
    found = detect(text)
    if not found:
        return None
    kind, lang = found
    if kind == "self" and after(history or [], SELF_KEYS):  # (an earlier answer about someone else does not count)
        return texts.tr("crisis.again", lang)  # not the same long text word for word a second time
    return texts.tr(f"crisis.{kind}" + (".spoken" if spoken else ""), lang)
