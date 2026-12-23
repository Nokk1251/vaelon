"""Issue #142: a model that only repeats itself is stopped, its loop is removed, and nothing else is ever stopped."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
os.environ["VAELON_HOME"] = tempfile.mkdtemp()

from vaelon import evolution, research, stuck
from vaelon import llm as L
from vaelon.agent import Agent, _pairs
from vaelon.config import Config
from vaelon.memory import Memory
from vaelon.stuck import Guard
from vaelon.tools import registry
from vaelon.window import Cut

ASK = "Explain how bread is made"
ASK_BG = "Обясни подробно как се прави хляб"
GOOD = "Mix the flour with water and wait an hour. Then add the starter and the salt.\n\n"
GOOD_BG = "Смеси брашното с вода и изчакай един час. После добави кваса и солта.\n\n"
SENTENCE = "Leave the dough in a warm place until it doubles. "
# name: (what is written once, the loop as the model writes it)
LOOPS = {
    "one word": ("The dough is ", "warm " * 80),
    "two words": ("It becomes ", "cultural bacterial " * 60),
    "with commas": ("It needs ", "more flour, " * 60),
    "a sentence": ("", SENTENCE * 20),
    "a list item": ("", "- Add a little water.\n" * 30),
    "numbered items": ("", "".join(f"{i}. Add a little water to the dough.\n" for i in range(3, 40))),
    "numbered steps": ("", "".join(f"Step {i}: Leave it in a warm place.\n" for i in range(3, 40))),
    "three sentences": ("", (SENTENCE + "Fold it twice from every side with wet hands. Cover it with a clean cloth "
                                        "and wait for half an hour before you go on. ") * 10),
    "no spaces": ("It smells good ", "ха" * 300),
}
FINE = {
    "a table": "| Day | Work | Rest |\n|---|---|---|\n" + "| any day | yes | no |\n" * 30,
    "equal beginnings": "".join(f"- You can add {x} to the dough.\n" for x in
                                ("salt", "oil", "milk", "honey", "seeds", "nuts", "olives", "cheese", "herbs", "butter")),
    "code": "```python\n" + "    print('hello world')\n" * 40 + "```\nThat is all.",
    "numbers": "0, 0, 0, " * 80 + "\n" + "10 EUR, 10 EUR, " * 30,
    "a plan": "".join(f"{d}: squats 3 x 12, push-ups 3 x 10, rest 60 seconds.\n" for d in
                      ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")),
    "a form": "Name: ________  Date: ________\n" * 20,
    "growing numbers": "".join(f"Week {i}: run for {i * 5} minutes.\n" for i in range(1, 20)),
    "a little emphasis": "This is very, very, very, very important. No, no, no, no and no.",
    "a line": "One.\n\n" + "-" * 300 + "\n\nTwo.",
}


class Fake:
    """A local model: each reply is (text, was it cut). Counts how much of a stream was really read."""
    supports_schema = supports_prefill = supports_roomy = True

    def __init__(self, *replies):
        self.replies, self.read, self.closed, self.asked = list(replies), 0, 0, 0

    def _next(self):
        self.asked += 1
        r = self.replies.pop(0)
        return r if isinstance(r, tuple) else (r, False)

    def chat(self, msgs, **kw):
        text, cut = self._next()
        return Cut(text) if cut else text


class FakeStream(Fake):
    size = 4

    def chat_stream(self, msgs, **kw):
        text, cut = self._next()
        try:
            for i in range(0, len(text), self.size):
                self.read += len(text[i:i + self.size])
                yield text[i:i + self.size]
            if cut:
                yield Cut("")
        finally:
            self.closed += 1


def agent(llm, **cfg):
    return Agent(Config(auto_learn=False, **cfg), llm=llm, memory=Memory(":memory:"), load_extensions=False)


def shown(events):
    text = ""
    for kind, data in events:
        text = "" if kind == "reset" else text + data if kind == "token" else text
    return text


def wrapped(text, end='"}'):
    return '{"tool": "none", "args": {}, "answer": "' + json.dumps(text, ensure_ascii=False)[1:-1] + end


def flat(text):
    return " ".join(text.split())


def through(text, size, request=""):
    g, out = Guard(request), ""
    for i in range(0, len(text), size):
        out += g.feed(text[i:i + size])
        if g.stuck:
            break
    return g, out + g.end()


class TheGuard(unittest.TestCase):
    def test_every_loop_is_found_early_and_only_its_first_copy_stays(self):
        for name, (lead, loop) in LOOPS.items():
            good = GOOD_BG + lead
            for size in (1, 3, 7, 10_000):
                with self.subTest(name, size=size):
                    g, out = through(good + loop, size)
                    self.assertTrue(g.stuck)
                    self.assertTrue(g.kept.startswith(good.rstrip()), g.kept)
                    self.assertLess(len(g.kept) - len(good), 200)  # the loop is gone but for one round
                    self.assertEqual(out, g.kept)  # what was shown is never taken back
                    if size < 10:
                        self.assertLess(len(g.text) - len(good), max(320, len(loop) // 2))

    def test_what_is_kept(self):
        self.assertEqual(stuck.check(GOOD + SENTENCE * 9)[0].rstrip(), (GOOD + SENTENCE).rstrip())
        self.assertEqual(stuck.check(GOOD + "It is warm " + "warm " * 40)[0], GOOD + "It is warm ")

    def test_bulgarian_and_german_steps(self):
        for step, text in (("Стъпка", "Остави тестото на топло място."), ("Schritt", "Den Teig an einem warmen Ort lassen.")):
            self.assertTrue(through("".join(f"{step} {i}: {text}\n" for i in range(1, 9)), 5)[0].stuck, step)

    def test_a_loop_of_the_real_model(self):
        """Written by qwen3:4b-instruct when it was asked how sourdough bread is made (the measurement of #142)."""
        line = "   - Ако няма квас, може да се използва квас от квасни дъги (например от квасни дъги в кутия). \n"
        good = ("1. Подготвяне на квасната култура (квас): \n   - Ако няма квас, може да се направи от квасни бактерии "
                "(например от квасни дъги или от квасни бактерии в кутия). \n")
        g, out = through(good + line * 20, 4)
        self.assertEqual((g.stuck, out.rstrip()), (True, (good + line).rstrip()))
        self.assertLess(len(g.text), len(good + line * 5))

    def test_nothing_else_is_stopped_or_changed(self):
        for name, text in FINE.items():
            for size in (1, 5, 10_000):
                with self.subTest(name, size=size):
                    g, out = through(GOOD + text, size)
                    self.assertFalse(g.stuck)
                    self.assertEqual(out, GOOD + text)

    def test_a_repetition_that_was_asked_for(self):
        for ask in ("Repeat the word hello 50 times", "write 'I will not talk' 100 times", "Повтори думата здравей 50 пъти",
                    "напиши здравей двайсет пъти", "Напиши ми песен за морето", "write a poem about rain",
                    "Schreib zehn mal Hallo", "Schreibe ein Gedicht"):
            self.assertTrue(stuck.wanted(ask), ask)
        for ask in ("a workout for three times a week", "план за тренировки 3 пъти седмично", "природна стихия",
                    "wie funktioniert ein Kühlschrank", ASK, ASK_BG):
            self.assertFalse(stuck.wanted(ask), ask)
        self.assertEqual(through("hello " * 50, 5, "Repeat the word hello 50 times")[1], "hello " * 50)

    def test_a_tool_call_in_the_text_is_left_alone(self):
        call = 'Here:\n{"tool": "fs_write", "args": {"path": "a", "content": "' + "ha " * 200
        self.assertEqual(through(call, 5)[1], call)

    def test_the_guard_is_protected(self):
        self.assertTrue(evolution.is_protected(Path("stuck.py")))


class Answers(unittest.TestCase):
    def check(self, llm, good, ask=ASK, note="began to repeat itself", **cfg):
        events, a = [], agent(llm, **cfg)
        out = a.run(ask, on_event=lambda k, d: events.append((k, d)))
        self.assertTrue(flat(out).startswith(flat(good)), out)
        self.assertEqual(out.count(note), 1)
        self.assertLess(len(out), len(good) + 400)
        self.assertEqual(flat(shown(events)), flat(out))
        self.assertEqual(a.history[-1]["content"], out)  # the saved conversation has no loop either
        return events

    def test_first_piece(self):
        for name, (lead, loop) in LOOPS.items():
            for cls in (Fake, FakeStream):
                for cut in (True, False):
                    with self.subTest(name, cls=cls.__name__, cut=cut):
                        llm = cls((wrapped(GOOD + lead + loop, "" if cut else '"}'), cut), "NEVER ASKED FOR")
                        events = self.check(llm, GOOD + lead)
                        self.assertEqual(llm.asked, 1)  # never carried on
                        self.assertNotIn("reset", [k for k, _ in events])  # the voice does not start over
                        if cls is FakeStream:
                            self.assertEqual(llm.closed, 1)
                            self.assertLess(llm.read, len(GOOD + lead) + 600)  # stopped at once, not at the end

    def test_plain_text_models(self):
        for cls in (Fake, FakeStream):
            llm = cls((GOOD + SENTENCE * 30, True), "NEVER ASKED FOR")
            self.check(llm, GOOD + SENTENCE, provider="anthropic")
            self.assertEqual(llm.asked, 1)

    def test_a_carried_on_piece(self):
        half = GOOD + "After that shape the lo"
        for name, (lead, loop) in LOOPS.items():
            for cls in (Fake, FakeStream):
                with self.subTest(name, cls=cls.__name__):
                    llm = cls((wrapped(half, ""), True), ("af. " + lead + loop, True), "NEVER ASKED FOR")
                    self.check(llm, half + "af. " + lead)
                    self.assertEqual(llm.asked, 2)

    def test_a_loop_that_begins_just_before_the_cut(self):
        for cls in (Fake, FakeStream):
            llm = cls((wrapped(GOOD + SENTENCE * 2 + "Leave the do", ""), True), ("ugh in" + SENTENCE[18:] + SENTENCE * 20, True))
            self.check(llm, GOOD + SENTENCE)

    def test_bulgarian_note(self):
        lead, loop = "Получава се ", "културен бактериален " * 60
        self.check(FakeStream((wrapped(GOOD_BG + lead + loop, ""), True)), GOOD_BG + lead, ASK_BG, "започна да повтаря")

    def test_nothing_useful_left(self):
        for cls in (Fake, FakeStream):
            for ask, word, line in ((ASK, "bread ", stuck.NOTHING[0]), (ASK_BG, "хляб ", stuck.NOTHING[1])):
                events, a = [], agent(cls((wrapped(word * 90, ""), True)))
                out = a.run(ask, on_event=lambda k, d: events.append((k, d)))
                self.assertEqual((out, shown(events)), (line, line))
                self.assertEqual(a.history, [])  # like every other failed answer: not kept
        self.assertEqual(_pairs([{"role": "user", "content": "a"}, {"role": "assistant", "content": stuck.NOTHING[1]}]), [])

    def test_answers_that_must_stay_whole(self):
        for name, text in FINE.items():
            for cls in (Fake, FakeStream):
                with self.subTest(name, cls=cls.__name__):
                    events = []
                    out = agent(cls(wrapped(GOOD + text))).run(ASK, on_event=lambda k, d: events.append((k, d)))
                    self.assertEqual(flat(out), flat(GOOD + text))
                    self.assertEqual(flat(shown(events)), flat(out))
        out = agent(FakeStream(wrapped("hello " * 50))).run("Repeat the word hello 50 times", on_event=lambda *_: None)
        self.assertEqual(out.split(), ["hello"] * 50)

    def test_a_translation_that_gets_stuck(self):
        german = "Das Brot ist gut und das Mehl ist nicht teuer, aber der Teig ist noch nicht fertig."
        good = "The bread is good and the flour is not expensive. "
        out = agent(Fake(wrapped(german), (good + "The dough " + "is not ready " * 40, True), "NEVER ASKED FOR")).run(ASK)
        self.assertTrue(out.startswith(good), out)
        self.assertLess(out.count("is not ready"), 3)
        self.assertIn("began to repeat itself", out)
        self.assertEqual(agent(Fake(wrapped(german), "bread " * 80)).run(ASK), german)  # useless: the original stays


class Calls(unittest.TestCase):
    def test_a_call_with_repeated_text_runs_unchanged(self):
        text = "hello there " * 60
        call = json.dumps({"tool": "now", "args": {"text": text}, "answer": ""})
        for cls in (Fake, FakeStream):
            ran = []
            with mock.patch.object(registry, "execute", side_effect=lambda c, n, a: ran.append((n, a)) or "ok"):
                out = agent(cls(call, wrapped("Done."))).run(ASK, on_event=lambda *_: None)
            self.assertEqual((out, ran), ("Done.", [("now", {"text": text})]))

    def test_a_cut_call_with_repeated_text_never_runs(self):
        call = '{"tool": "now", "args": {"text": "' + "hello there " * 60
        for cls in (Fake, FakeStream):
            with mock.patch.object(registry, "execute") as run:
                out = agent(cls((call, True), (call, True))).run(ASK, on_event=lambda *_: None)
            run.assert_not_called()
            self.assertIn("I did not run the last step", out)

    def test_no_call_runs_after_a_loop(self):
        """Keys may come in any order: a stuck answer first, a call after it. The model is stopped before the call."""
        text = '{"answer": "' + GOOD.strip() + " " + SENTENCE * 20 + '", "tool": "now", "args": {}}'
        with mock.patch.object(registry, "execute") as run:
            agent(FakeStream(text)).run(ASK, on_event=lambda *_: None)
        run.assert_not_called()


class Research(unittest.TestCase):
    def run_it(self, llm, events=None):
        return research.run(SimpleNamespace(cfg=Config(), llm=llm), "solar panels",
                            (lambda k, d: events.append((k, d))) if events is not None else None, "en",
                            search=lambda q, *x: [{"href": f"https://s{i}.example/{len(q)}", "title": "T"} for i in range(3)],
                            fetch=lambda u: ("words " * 400, []))

    def test_a_stuck_report(self):
        report = "# Solar panels\n\n## Summary\nThey turn light into power [1]. " + SENTENCE * 30
        for cls in (Fake, FakeStream):
            events, llm = [], cls('["one query", "two queries"]', (report, True), "NEVER ASKED FOR")
            out = self.run_it(llm, events)
            self.assertEqual(out.count(SENTENCE.strip()), 1)
            self.assertIn("began to repeat itself", out)
            self.assertIn("## Sources", out)
            self.assertEqual(flat(shown(events)), flat(out))
            self.assertEqual(len(llm.replies), 1)
        out = self.run_it(Fake('["one query"]', ("# Solar pan", True), ("els\n\nLight becomes power in them. " + SENTENCE * 30, True)))
        self.assertEqual(out.count(SENTENCE.strip()), 1)

    def test_nothing_useful(self):
        events = []
        self.assertEqual(self.run_it(FakeStream('["one query"]', "solar " * 90), events), stuck.NOTHING[0])
        self.assertEqual(shown(events), stuck.NOTHING[0])


class RealStream(unittest.TestCase):
    def test_closing_the_stream_closes_the_connection(self):
        """That is what makes Ollama stop writing."""
        class Reply:
            closed = False

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.closed = True

            def raise_for_status(self):
                pass

            def iter_lines(self):
                yield json.dumps({"message": {"content": wrapped(GOOD, "")}}).encode()
                while True:
                    yield json.dumps({"message": {"content": SENTENCE}}).encode()

        reply = Reply()
        with mock.patch.object(L._http, "post", return_value=reply):
            out = agent(L.LLM(Config())).run(ASK, on_event=lambda *_: None)
        self.assertTrue(reply.closed)
        self.assertEqual(out.count(SENTENCE.strip()), 1)


if __name__ == "__main__":
    unittest.main()
