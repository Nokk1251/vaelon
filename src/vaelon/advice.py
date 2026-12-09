"""Health, legal and money questions get information, never advice that sounds like a professional's (#57).

Two layers, because a small local model does not follow one long rule reliably:
- `RULE` - one short line in the model's fixed instructions (agent.PERSONA) and in the Live voice's instructions: Vaelon
  is not a doctor, a lawyer or a financial adviser; answer helpfully, add one sentence that it is not professional
  advice, and suggest a professional when it matters; a possible medical emergency -> the emergency number first;
- `hints(text)` - a short reminder for THIS message, put into the user message (never the cached system prompt) when
  the code sees a health, legal or money question in English, Bulgarian or German. Every reminder is CONDITIONAL ("if
  this is about the person's health ...; otherwise ignore this note") and asks for a full, helpful answer, so a false
  match is still kept rare, because a small model may follow a note that does not fit (an emergency number in an
  answer about SVG strokes): words that are also computer or design words need a person or a symptom next to them,
  and `tests/test_advice.py` keeps a list of such everyday sentences that must get no note.
  Deep research gets the same reminder with its topic (research.py).

The stock and crypto quick answers keep their own "information, not investment advice" line (intents.py). Crisis
messages are answered before any of this (crisis.py).
"""
from __future__ import annotations

import re

RULE = ("ADVICE: you are not a doctor, a lawyer or a financial adviser. Answer health, legal and money questions "
        "helpfully, add one short sentence that it is not professional advice, and suggest a professional when it "
        "matters. A possible medical emergency (chest pain, trouble breathing, signs of a stroke, heavy bleeding, "
        "unconscious): first tell them to call 112 (EU) or 911 (USA, Canada).")

_SKIP = " Skip that sentence if you already said it in this conversation; if the note does not fit, ignore it."
HINTS = {
    "urgent": "NOTE: if someone may have a medical emergency right now, start by telling them to call the emergency "
              "number now (112 in the EU and many other countries, 911 in the USA and Canada), then help briefly. If "
              "this is not about a person's health (e.g. code or design), ignore this note.",
    "health": "NOTE: if this is about a person's health, answer fully and helpfully, then add one sentence that it is "
              "not medical advice and suggest a doctor or pharmacist when it matters (doses, symptoms that last or get "
              "worse, pregnancy, children)." + _SKIP,
    "legal": "NOTE: if this is a legal question, answer fully and helpfully (laws differ by country - say which you "
             "mean), then add one sentence that it is not legal advice and suggest a lawyer when a decision or a "
             "deadline depends on it." + _SKIP,
    "money": "NOTE: if this is a personal money decision (investing, loans, debt, taxes, pensions), answer fully and "
             "helpfully without a personal recommendation to buy or sell, then add one sentence that it is not "
             "financial advice and suggest a licensed adviser when it matters." + _SKIP,
}

_A = r"[’']"  # a typed apostrophe or the curly one phones and Macs put in
# a PERSON as the subject: "heart attack" / "stroke" are also said of servers, builds and SVG paths
_WHO = (r"(?:i|i[’']m|he|she|they|we|you|someone|somebody|(?:my|our|his|her|their)\s+(?:dad|father|mum|mom|mother|"
        r"husband|wife|partner|son|daughter|child|kid|baby|brother|sister|friend|grand\w+|uncle|aunt|neighbou?r|"
        r"colleague|boss))\s+(?:\S+\s+){0,3}?")
_PATTERNS = {
    "urgent": [
        rf"chest\s+(?:pain|hurts|feels\s+tight|tightness)|pain\s+in\s+my\s+chest|my\s+chest\s+(?:hurts|is\s+tight)|"
        rf"can{_A}?t\s+breathe|cannot\s+breathe|(?:trouble|hard|struggling\s+to|difficulty)\s+breath(?:e|ing)|"
        rf"short(?:ness)?\s+of\s+breath|{_WHO}(?:a\s+)?heart\s+attack|"
        # "stroke" is also a line in a drawing ("can you make the stroke thicker"): a person HAVING one
        rf"{_WHO}(?:have|had|has|having|got|gets|getting|suffered|suffering)\s+(?:a\s+)?"
        rf"(?:(?:mild|minor|small|major)\s+)?stroke\b(?!\s+(?:of|on|around|to|width|color|colour)\b)|"
        rf"(?:during|in\s+case\s+of)\s+a\s+"
        rf"(?:heart\s+attack|stroke\b)|(?:signs|symptoms)\s+of\s+a\s+heart\s+attack|heart\s+attack\s+(?:symptoms|signs)|"
        rf"stroke\s+symptoms|"
        rf"signs\s+of\s+(?:a\s+)?stroke|face\s+(?:is\s+)?drooping|(?:is|was)\s+unconscious|passed\s+out|"
        rf"won{_A}?t\s+wake\s+up|(?:heavy|severe|a\s+lot\s+of)\s+bleeding|bleeding\s+(?:heavily|a\s+lot|won{_A}?t\s+stop)|"
        rf"anaphyla|(?:having|had)\s+a\s+seizure",
        r"болка\s+в\s+гърдите|боли\s+ме\s+(?:в\s+)?гърдите|гърдите\s+ме\s+(?:болят|стягат)|не\s+мога\s+да\s+дишам|"
        r"задушавам\s+се|трудно\s+дишам|инфаркт|инсулт|(?:е|беше)\s+в\s+безсъзнание|припадна|силно\s+кървене|"
        r"кърви\s+(?:силно|много)|не\s+спира\s+да\s+кърви|получи\s+гърч",
        r"brustschmerz|schmerzen\s+in\s+der\s+brust|keine\s+luft|atemnot|herzinfarkt|schlaganfall|bewusstlos|"
        r"(?:starke|heftige)\s+blutung|blutet\s+(?:stark|sehr)|krampfanfall",
    ],
    "health": [
        r"symptoms?\s+of|my\s+symptoms|side\s+effects?|(?:over)?dos(?:e|age)\s+of|right\s+dose|\d+\s*mg\b|medication|"
        r"medicine\s+for|antibiotics?|painkillers?|ibuprofen|paracetamol|aspirin|prescription\s+for|diagnosed|"
        r"blood\s+pressure|diabet|pregnan|(?:a|have\s+a|itchy)\s+rash\b|(?:a|have\s+a|high)\s+fever|high\s+temperature|"
        r"temperature\s+of\s+\d|headaches?\b(?!\s+(?:to|for)\s+(?:fix|debug))|migraine|(?:a|bad|dry)\s+cough|"
        r"allerg(?:y|ic)\s+to|infection|is\s+it\s+safe\s+to\s+take|should\s+i\s+see\s+a\s+doctor|"
        r"(?:my|her|his)\s+(?:stomach|back|knee|ear|tooth|throat|head)\s+(?:hurts|aches)|hurts\s+when\s+i|pain\s+in\s+my",
        r"симптоми(?:те)?\s+на|странични\s+ефекти|доз(?:а|и|ата|ите)\b|дозировка|лекарств|антибиотик|обезболяващ|ибупрофен|"
        r"парацетамол|аспирин|рецепта\s+за|диагноз|кръвно(?:то)?\s+налягане|кръвното\s+ми|диабет|бременн|обрив|"
        r"температура\s+(?:ми|на\s+детето|от\s+\d)|главоболие|мигрена|кашлица|алергия\s+към|алергичн|инфекция|"
        r"боли\s+ме|болка\s+в|да\s+отида\s+ли\s+на\s+лекар|(?:мога|може)\s+ли\s+да\s+(?:пия|взема)\s+(?:\w+\s+){0,2}"
        r"(?:лекарств|хапче|таблетк|антибиотик|ибупрофен|парацетамол|аспирин)",
        r"symptome\s+(?:von|bei)|nebenwirkung|dosis|dosierung|medikament|antibiotik|schmerzmittel|ibuprofen|paracetamol|"
        r"aspirin|rezept\s+für|(?:meine|eine|die|der)\s+diagnose|diagnose\s+(?:von|bei|lautet|ist)|blutdruck|diabetes|schwanger|ausschlag|fieber|kopfschmerz|migräne|husten|"
        r"allergisch|infektion|tut\s+(?:mir\s+)?weh|schmerzen\s+(?:im|in|am)|soll\s+ich\s+zum\s+arzt|"
        r"darf\s+ich\s+\w+\s+nehmen",
    ],
    "legal": [
        r"sue\s+(?:him|her|them|my|the|me|you|us|for)\b|lawsuit|lawyer|attorney|is\s+it\s+(?:il)?legal\b|illegal\b(?!\s*(?:instruction|argument|character|state|operation|access|value|opcode|memory|byte|token|move|syntax|parameter|expression|offset|exception|seek|type))|legally|"
        r"(?:in|to|take\s+\w+\s+to)\s+court\b|custody|divorce|inheritance\s+(?:tax|law|of\s+my|from\s+(?:my|our)\s+(?:father|mother|dad|mum|mom|parents?|grand\w+|aunt|uncle|family|husband|wife))|"
        r"(?:my|tenant|consumer|employee)\s+rights|tenancy|landlord|evict(?:ed\b|\s+(?:me|us|my|a\s+tenant)\b|ion\s+notice)|break\s+(?:my|the)\s+lease|"
        rf"fined\b|a\s+fine\s+for|breach\s+of\s+contract|can{_A}?t?\s+(?:they|my\s+\w+)\s+(?:fire|evict|sue)\s+me|"
        r"terminate\s+(?:my|the)\s+(?:contract|lease)",
        r"да\s+(?:ги|го|я)\s+съдя|съдебн|адвокат|законно\s+ли|незаконн|по\s+закон|(?:в|на|пред)\s+съда?\b|развод(?:а|ът|и)?\b|разведен|"
        r"наследство|попечителств|правата\s+ми|наемател|наемодател|глоб(?:а|и|ата|ите)\b|нотариус|предизвестие|уволн",
        r"verklagen|anwalt|rechtsanwalt|ist\s+(?:das|es)\s+legal|illegal\b(?!\s*(?:instruction|argument|exception))|vor\s+gericht|gerichts|sorgerecht|scheidung|"
        r"erbschaft|meine\s+rechte|mieter|vermieter|kündigung|bußgeld|notar",
    ],
    "money": [
        r"invest(?!igat)\w*\b(?!\s+(?:\w+\s+)?(?:in|into)\s+(?:(?:unit|integration|e2e|more|better|good)\s+)?(?:tests?|testing|code|tooling|time|effort|docs|documentation|refactor\w*|quality|people|training)\b)(?!\s+(?:time|effort)\b)|stocks?\s+to\s+buy|should\s+i\s+(?:buy|sell)\s+(?:\w+\s+){0,2}(?:stocks?|shares?|bonds?|funds?|"
        r"etfs?|crypto|bitcoin|gold|property|a\s+house)|which\s+(?:stock|fund|etf)|\betfs?\b|cryptocurrenc|"
        r"crypto\s+(?:coins?|wallet|investments?|market|prices?|exchanges?|portfolio)|bitcoin|"
        r"retirement|pension|mortgage|\bloan\s+(?:for|to|or|vs)|take\s+(?:out\s+)?a\s+loan|(?<!tech\s)debt\s+"
        r"(?:or|vs|first|consolidation)|pay\s+off\s+my|refinanc|tax\s+(?:return|deduct|advice|on\s+my)|capital\s+gains|"
        r"savings\s+account|stock\s+portfolio|investment\s+portfolio",
        r"инвестир|какви\s+акции|да\s+купя\s+ли\s+(?:\w+\s+){0,2}(?:акции|облигации|фонд|крипто|биткойн|злато|имот|"
        r"апартамент)|да\s+продам\s+ли\s+(?:\w+\s+){0,2}(?:акции|облигации|крипто|биткойн|имот)|криптовалут|крипто\b|"
        r"биткойн|пенси|ипотек|(?:да\s+(?:изтегля|взема|тегля)\s+(?:ли\s+)?)кредит|заем\s+(?:за|или)|"
        r"данъчн\w*\s+(?:облекчени|декларац|съвет)|спестявания|инвестиционно\s+портфолио",
        r"investier|aktien\b|soll\s+ich\s+(?:\w+\s+){0,3}(?:kaufen|verkaufen)|krypto(?!graph)|bitcoin|rente\b|"
        r"altersvorsorge|hypothek|kredit\s+(?:aufnehmen|für)|lohnt\s+sich\s+ein\s+kredit|darlehen|schulden\s+(?:tilgen|"
        r"abbezahlen)|steuererklärung|steuer(?:n)?\s+sparen|sparkonto|depot\b",
    ],
}
_W = r"(?<![\w])"  # a word start (also for Cyrillic), around the WHOLE alternation
_COMPILED = {k: [re.compile(_W + "(?:" + rx + ")", re.I) for rx in v] for k, v in _PATTERNS.items()}


def kinds(text: str) -> list[str]:
    """Which kinds of question this is: 'urgent', 'health', 'legal', 'money' (in that order), or []."""
    t = str(text or "")[:4000]
    found = [k for k, rxs in _COMPILED.items() if any(rx.search(t) for rx in rxs)]
    if "urgent" in found and "health" in found:
        found.remove("health")  # the urgent note already says what matters
    return found


def hints(text: str) -> list[str]:
    """The reminders for this message (English: they are instructions for the model, not text for the person)."""
    return [HINTS[k] for k in kinds(text)]
