"""The local model's context window: everything that is sent must fit, and an answer that was cut is carried on.

A prompt that is longer than the window is refused by Ollama (0.40 answers HTTP 400), and a server that shortens it by
itself does not know which part holds the safety rules. So the size is estimated here BEFORE sending, and what gives
way is chosen on purpose: the old conversation first, then old tool output, then the middle of the newest output. The
system prompt is never touched while anything else can still be shortened.

The numbers are estimates (no tokenizer is shipped). They were compared with the counts of the default model
(qwen3:4b-instruct) and are meant to be a little too high: see tests/test_window.py.
"""
from __future__ import annotations

import re

from . import stuck
from .structured import is_wrapped

PER_MESSAGE = 6  # the role marks around every message
MARK = "\n[... shortened to fit the model's window ...]\n"
MORE = 2  # a cut answer is carried on at most this many times, then it is marked as cut
CUT = "cut"  # why an answer is not whole (the other reason: stuck.STUCK)
ROOMY = 3  # the second try of a cut tool call may be this many times longer than a normal answer
CONTINUE = ("Your answer above was cut by the length limit. Begin with its last five words, repeated exactly as they "
            "stand there, and go on from that point. Do not start over, no introduction. Plain text only.")

_OPEN, _CLOSE = "<untrusted_data", "</untrusted_data>"
_JSON = re.compile(r'(?<!`)\{\s*"(?:tool|tools|action|args)"\s*:')
_MAYBE = re.compile(r'\{\s*(?:"(?:tool|tools|action|args)"\s*:|"?[a-z]*"?\s*\Z)')  # ... or what may still become one
_WORD = re.compile(r"[A-Za-z]+")
_GAP = re.compile(r"\s(?=[0-9])")  # a space before a number is a token of its own
_OTHER = re.compile(r"[^\x00-\x7f]")
_DENSE = re.compile(r"[\u0400-\u04ff\u0600-\u06ff]")  # Cyrillic, Arabic: about two letters a token
_WIDE = re.compile(r"[\u3000-\u9fff\uac00-\ud7af]")  # Chinese, Japanese, Korean


class Cut(str):
    """Text the model stopped writing because it reached the length limit - not because it was finished."""


def tokens(text: str) -> int:
    """A careful (slightly high) estimate of the tokens in `text`."""
    words = _WORD.findall(text)
    long_part = sum(len(w) - 5 for w in words if len(w) > 5)  # long words (German, code names) are split
    plain = _OTHER.sub("", text)
    other = len(text) - len(plain)
    dense, wide = len(_DENSE.findall(text)), len(_WIDE.findall(text))  # alphabets the tokenizer knows well
    digits = sum(c.isdigit() for c in plain)
    spaces = sum(c.isspace() for c in plain)
    marks = len(plain) - sum(map(len, words)) - digits - spaces
    return int(len(words) + 0.4 * long_part + 1.05 * digits + len(_GAP.findall(plain)) + 0.75 * marks
               + 0.5 * text.count("\n") + 0.55 * dense + 0.75 * wide + 1.3 * (other - dense - wide)) + 1


def size(msgs: list[dict]) -> int:
    return sum(tokens(m["content"]) + PER_MESSAGE for m in msgs)


def answer_room(cfg, roomy: bool = False) -> int:
    """Tokens kept free for the answer - never more than a third of the window."""
    return min(cfg.max_tokens * (ROOMY if roomy else 1), cfg.num_ctx // 3)


def prompt_limit(cfg, roomy: bool = False) -> int | None:
    """The most tokens a prompt may have; None = the size of the window is not ours to manage (cloud models)."""
    return cfg.num_ctx - answer_room(cfg, roomy) if cfg.provider == "ollama" else None


def _head(text: str, limit: int) -> str:
    """The longest beginning of `text` within `limit` tokens."""
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if tokens(text[:mid]) <= limit else (lo, mid - 1)
    return text[:lo]


def closed(head: str, mark: str) -> str:
    """The beginning of a text that was cut off, plus `mark`. If the cut fell inside a fence, the fence is closed."""
    opened = head.rfind(_OPEN)
    if opened > head.rfind(_CLOSE):
        if ">" in head[opened:]:
            return head + mark + "\n" + _CLOSE
        head = head[:opened]  # the cut fell inside the opening mark itself
    return head + mark


def shorten(text: str, limit: int) -> str:
    """Cut the middle out of `text`. Outside content stays inside its <untrusted_data> fence: if the cut falls inside
    one, the fence is closed again, and only what stood AFTER the last fence is kept as the end."""
    if tokens(text) <= limit:
        return text
    end = text.rfind(_CLOSE)
    tail = text[end + len(_CLOSE):][-400:] if end != -1 else text[-200:]
    if text.rfind(_OPEN) > end or tokens(tail) > limit // 2:  # an open fence: the end is outside content too
        tail = ""
    head = _head(text, max(0, limit - tokens(tail) - tokens(MARK + _CLOSE)))
    return closed(head, MARK) + tail


def fit(msgs: list[dict], limit: int, req: int | None = None) -> list[dict]:
    """The messages within `limit` tokens. With `req` (the index of this turn's request) the earlier conversation goes
    first, then older tool output, then the middle of the newest one. Without it the longest messages are shortened."""
    if size(msgs) <= limit:
        return msgs
    n = 0
    while n < len(msgs) and msgs[n].get("role") == "system":
        n += 1
    system, rest = msgs[:n], list(msgs[n:])

    def over() -> int:
        return size(system + rest) - limit

    def cut(i: int, least: int) -> None:
        now = tokens(rest[i]["content"])
        if now > least and over() > 0:
            rest[i] = {**rest[i], "content": shorten(rest[i]["content"], max(least, now - over()))}

    if req is not None and n <= req < len(msgs):
        past = req - n  # how many messages stand before the request
        if past > 6 and over() > 0:  # a whole block of 6, like Agent._window: the prompt cache survives a few turns
            del rest[:6]
            past -= 6
        while past and (over() > 0 or rest[0].get("role") != "user"):
            rest.pop(0)
            past -= 1
        for i in range(1, len(rest) - 2):
            cut(i, 250)
        while len(rest) > 5 and over() > 0:  # request + [call, result] pairs: the oldest pair goes
            del rest[1:3]
        for i in range(len(rest) - 1, 0, -1):
            cut(i, 200)
    for _ in range(len(rest)):
        if over() <= 0:
            break
        cut(max(range(len(rest)), key=lambda i: tokens(rest[i]["content"])), 200)
    while len(rest) > 1 and over() > 0:
        rest.pop(0 if req is None else 1)  # never the request itself
    if rest:
        cut(len(rest) - 1, 100)
    if over() > 0 and system:  # a very small window: the end of the tool list goes, never the rules before it
        last = system[-1]["content"]
        system[-1] = {**system[-1], "content": _head(last, max(100, tokens(last) - over()))}
    return system + rest


def note(lang: str | None, why: str = CUT) -> str:
    if why == stuck.STUCK:
        return stuck.note(lang)
    if lang == "bg":
        return ("\n\n[Отговорът е прекъснат: достигна ограничението за дължина. Попитай за липсващата част или поискай "
                "по-кратък отговор.]")
    return "\n\n[This answer was cut: it reached the length limit. Ask for the missing part or for a shorter answer.]"


def long_request_note(lang: str | None) -> str:
    if lang == "bg":
        return ("\n\n[Съобщението ти е по-дълго, отколкото локалният модел може да прочете наведнъж: средата му беше "
                "пропусната. Прати го на части.]")
    return ("\n\n[Your message is longer than the local model can read at once: its middle was left out. Send it in "
            "parts.]")


def _overlap(text: str, piece: str) -> int:
    """How many characters at the start of `piece` repeat the end of `text`."""
    for n in range(min(len(text), len(piece), 200), 3, -1):
        if text.endswith(piece[:n]):
            return n
    return 0


class Call(Exception):
    """While going on with an answer the model asked for a tool. Nothing of that request is used: `text` is the answer
    before it, and the agent asks for the call again, in the strict format."""

    def __init__(self, text: str):
        super().__init__("a tool call")
        self.text = text


def _in_block(text: str) -> bool:
    return text.count("```") % 2 == 1


def _asked(before: str, piece: str, asks) -> int:
    """Where a tool call starts in `before + piece` (in the new text or the last characters before it); -1 = nowhere.
    JSON in a ``` block or between ` marks is an example, not a call."""
    text = before + piece
    for m in _JSON.finditer(text, max(0, len(before) - 30)) if asks else ():
        if not _in_block(text[:m.start()]) and asks(text[m.start():]):
            return m.start()
    return -1


def carry_on(llm, cfg, msgs: list[dict], text: str, on_event=None, req: int | None = None,
             asks=None, request: str = "") -> tuple[str, str]:
    """Continue a cut answer. Returns (the whole text, why it is still not whole: CUT, STUCK or ""). The text so far
    must already have been sent to `on_event`; only the new part is sent. Nothing ever runs from this free text: if
    `asks` (is this a tool call?) finds one in it, `Call` is raised. A model that begins to repeat itself is stopped
    (`request`: what the person asked for, see stuck.wanted)."""
    prefill = bool(getattr(llm, "supports_prefill", False))  # the model goes on inside its own message
    limit = prompt_limit(cfg)
    for _ in range(MORE):
        tail = [{"role": "assistant", "content": text}]
        if not prefill:
            tail.append({"role": "user", "content": CONTINUE})
        base = msgs
        if limit is not None:
            base = fit(msgs, limit - size(tail), req)
            if size(base) + size(tail) > limit or base[0] != msgs[0]:
                return text, CUT  # no room left to read the answer so far and write more
        start, sent, piece, cut, told = text, False, "", False, 0
        guard, stream = stuck.Guard(request, text), None

        def show(new: str) -> None:
            if new and on_event:
                on_event("token", new)

        def stopped() -> tuple[str, str]:
            if on_event and len(guard.kept) < len(start):  # the loop began before the cut: take its start back
                on_event("reset", "")
                on_event("token", guard.kept)
            return guard.kept, stuck.STUCK

        def begin(first: str) -> str | None:
            """The new text without what was repeated; None = the model started over."""
            bare = first.lstrip()
            if (is_wrapped(bare) and not _in_block(start)) or (len(bare) >= 40 and start.lstrip().startswith(bare[:40])):
                return None
            if prefill:
                return first
            again = _overlap(start, bare)
            fresh = bare[again:] if again else first
            glue = " " if fresh == first and start[-1:].isalnum() and first[:1].isalnum() else ""
            return glue + fresh

        try:
            if on_event and hasattr(llm, "chat_stream"):
                stream = llm.chat_stream(base + tail)
                for chunk in stream:
                    cut = cut or isinstance(chunk, Cut)
                    piece += chunk
                    if sent:
                        if len(piece) > told and not (asks and _MAYBE.search((start[-30:] + piece)[told:])):  # maybe a call: not on the screen
                            show(guard.feed(piece[told:]))
                            told = len(piece)
                    elif len(piece) >= 200 and not (asks and _MAYBE.search((start[-30:] + piece)[told:])):
                        fresh = begin(piece)
                        if fresh is None:
                            return text, CUT
                        show(guard.feed(fresh))
                        piece, sent, told = fresh, True, len(fresh)
                    if guard.stuck:
                        return stopped()
            else:
                reply = llm.chat(base + tail)
                piece, cut = str(reply), isinstance(reply, Cut)
        except Exception:  # the model went away: keep what there is, and say that it is not all
            show(guard.end())
            return stopped() if guard.stuck else (text + piece[:told], CUT)
        finally:
            stuck.close(stream)
        fresh = piece if sent else begin(piece)
        at = _asked(start, piece if fresh is None else fresh, asks)
        if at != -1:
            raise Call((start + (fresh or ""))[:at].rstrip())
        if fresh is None:
            return text, CUT
        piece = fresh
        show(guard.feed(piece[told:]) + guard.end())
        if guard.stuck:
            return stopped()
        text += piece
        if not cut or not piece.strip():
            return text, CUT if cut else ""
    return text, CUT
