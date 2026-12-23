"""A model that is stuck: it writes the same words again and again until its limit (issue #142).

Small local models do this now and then in a long answer. `Guard` reads the text while it is being written and says
when it only repeats itself, so the caller can stop the model at once. Text that MAY become a loop is held back until
it is clear what it is: the screen (and the voice) never gets the repeated part, only its first copy.

What counts is the same words in the same order, right after each other. So lists whose lines only begin alike, code,
tables and rows of numbers are no loop, and nothing is checked when the person asked for a repetition, a song or a poem.
"""
from __future__ import annotations

import re

STUCK = "stuck"  # why an answer is not whole (the other reason: window.CUT)
LONGEST = 150  # the longest repeated part that is looked for, in words
USEFUL = 6  # fewer words than this before the loop: nothing worth reading is left

_WORD = re.compile(r"[^\W_]+|_{3,}")
_GAP = re.compile(r"[^\w\s]*\s*")  # what belongs to the word before it: ". " or ",\n"
_STOP = re.compile(r"[.!?…]+(?=\s)|\n")  # the end of a sentence or a line
_CALL = re.compile(r'"(?:tools?|args)"\s*:')
_COUNTER = re.compile(r"[\s>#*•-]*(?:(?:step|стъпка|schritt)\s+)?\Z", re.I)  # "7." at the start of a line, "Step 7:"
_NUMBER = (r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten|twenty|fifty|hundred|два|три|четири|пет|шест|седем|осем|"
           r"девет|десет|двайсет|двадесет|петдесет|сто|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwanzig|hundert)")
_WANTED = re.compile(
    rf"(?i)\brepeat|over and over|\b{_NUMBER} times\b(?!\s+(?:a|an|per|as|more|each|every|the)\b)|"
    r"\b(?:song|lyrics|poem|chorus|chant|mantra|refrain|nursery rhyme|tongue.twister)s?\b|"
    rf"\bповтор|\bповтар|\b{_NUMBER} пъти\b(?!\s+(?:на|в|по|седмично|дневно|месечно|годишно|повече)\b)|"
    r"\bпесен|\bпесничк|\bпесни\b|\bстих(?!и[йя])|\bприпев|\bрефрен|\bмантр|\bскоропоговорк|"
    rf"\bwiederhol|\b{_NUMBER}\s?mal\b(?!\s+(?:am|pro|die|in|im|so|mehr)\b)|\blied(?:er|text)?\b|\bgedicht|\breim|\bkehrreim")


class Stuck(str):
    """The good beginning of an answer that was stopped because the model only repeated itself."""


def wanted(request: str) -> bool:
    """Did the person ask for something that repeats (a word ten times, a song, a poem)?"""
    return bool(_WANTED.search(request or ""))


class Guard:
    """Feed it the text of an answer as it arrives; it returns what may be shown. When `stuck` turns True the model
    must be stopped, and `kept` is the answer without the loop. `before`: text that is on the screen already."""

    def __init__(self, request: str = "", before: str = ""):
        self.text, self.shown, self.stuck, self.off = "", 0, False, wanted(request)
        self._at = self._safe = 0  # read up to here; what may be shown ends here
        self._keep: int | None = None
        self._code = False
        self._words: list[tuple[str | None, int]] = []  # (the word, None = never equal to another; where it ends)
        self._runs = [0] * (LONGEST + 1)  # [p] = how many of the last words are equal to the word p places before
        if before:
            self.feed(before)
            self.shown = len(before)

    @property
    def kept(self) -> str:
        return self.text if self._keep is None else self.text[:self._keep]

    def feed(self, chunk: str) -> str:
        return self._step(chunk, False)

    def end(self) -> str:
        """No more text comes: whatever was held back and is no loop."""
        return self._step("", True)

    def _step(self, chunk: str, last: bool) -> str:
        if self.stuck:
            return ""
        self.text += chunk
        if not self.off and _CALL.search(self.text, max(0, len(self.text) - len(chunk) - 20)):
            self.off = True  # a tool call: never touched here
        if not self.off:
            self._read(last)
        upto = self._keep if self.stuck else len(self.text) if last or self.off else self._safe
        new, self.shown = self.text[self.shown:upto], max(self.shown, upto)
        return new

    def _read(self, last: bool) -> None:
        for m in _WORD.finditer(self.text, self._at):
            if m.end() == len(self.text) and not last:  # maybe only half a word
                self._endless(m.group())
                break
            self._add(m)
            if self.stuck:
                return
        held = max(self._runs)  # these words may be the start of another round
        self._safe = self._after(len(self._words) - held)

    def _after(self, n: int) -> int:
        """Where the first n words end, with the marks and spaces behind them."""
        return _GAP.match(self.text, self._words[n - 1][1]).end() if n else 0

    def _add(self, m: re.Match) -> None:
        start = m.start()
        if self.text.count("```", self._at, start) % 2:
            self._code = not self._code
        self._at = m.end()
        line = self.text[self.text.rfind("\n", 0, start) + 1:start]
        word: str | None = m.group().lower()
        if word.isdigit() and self.text[m.end():m.end() + 1] in (".", ")", ":") and _COUNTER.match(line):
            return  # the number of a list item: "7. Add water. 8. Add water." is a loop too
        if self._code or "|" in line or word[0] == "_":  # code, a table, a blank to fill in
            word = None
        words, runs = self._words, self._runs
        words.append((word, m.end()))
        n = len(words)
        for p in range(1, min(LONGEST, n - 1) + 1):
            runs[p] = runs[p] + 1 if word is not None and words[-1 - p][0] == word else 0
        for p in range(1, min(LONGEST, n - 1) + 1):
            if runs[p] >= 10 and runs[p] >= self._enough(p):
                self.stuck, self._keep = True, self._whole(n - runs[p], p)
                return

    def _whole(self, n: int, p: int) -> int:
        """Where the answer ends: after its first n words, or - if that is the middle of a sentence - after the end of
        that sentence, when there is one within the next round of p words."""
        end = self._after(n)
        head = self.text[:end].rstrip()
        if not head or head[-1] in ".!?…" or "\n" in self.text[len(head):end]:
            return end
        stop = _STOP.search(self.text, end, self._after(n + p))
        return stop.end() if stop else end

    def _enough(self, p: int) -> float:
        """How many repeated words make a loop of p words: about 12 copies of one word, 6 of two, 4 of a sentence, 3 of
        a longer part."""
        unit = "".join({w for w, _ in self._words[-p:] if w})
        letters = sum(c.isalpha() for c in unit)
        if letters < len(unit) and letters < 12:  # a row of numbers, amounts
            return float("inf")
        need = max(11 if p == 1 else 10, (3 if p <= 20 else 2) * p)
        return need if letters >= 3 else need * 4

    def _endless(self, word: str) -> None:
        """One "word" without an end: aaaaaaa... or hahahaha..."""
        tail = word[-200:]
        if len(word) > 240 and any(c.isalpha() for c in tail) and not self._code and any(
                tail[p:] == tail[:-p] for p in range(1, 21)):
            self.stuck, self._keep = True, self._after(len(self._words))


def check(text: str, request: str = "") -> tuple[str, str]:
    """A whole answer that did not come as a stream: (the text without a loop, STUCK or "")."""
    guard = Guard(request)
    guard.feed(text)
    guard.end()
    return (guard.kept, STUCK) if guard.stuck else (text, "")


def useful(text: str) -> bool:
    return len(_WORD.findall(text)) >= USEFUL


def close(stream) -> None:
    """Stop the model now: closing the stream closes the connection, and the server stops writing."""
    getattr(stream, "close", lambda: None)()


NOTHING = ("I stopped the model: it only repeated the same words. Please ask again in other words.",
           "Спрях модела: той само повтаряше едни и същи думи. Попитай пак с други думи.")


def nothing(lang: str | None) -> str:
    return NOTHING[lang == "bg"]


def note(lang: str | None) -> str:
    if lang == "bg":
        return ("\n\n[Спрях отговора дотук: моделът започна да повтаря едно и също. Попитай за липсващата част или "
                "поискай по-кратък отговор.]")
    return ("\n\n[I stopped this answer here: the model began to repeat itself. Ask for the missing part or for a "
            "shorter answer.]")
