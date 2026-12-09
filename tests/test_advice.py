"""Health, legal and money questions get information, not professional advice (#57): a fixed rule for the model and the
Live voice, and a short reminder in the user message when the code sees such a question. Made-up questions. Offline."""
import os
import sys
import tempfile
import unittest

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import advice  # noqa: E402
from vaelon.agent import PERSONA, Agent  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.llm import MockLLM  # noqa: E402
from vaelon.memory import Memory  # noqa: E402

KINDS = {
    "urgent": ["I have chest pain and my left arm is numb", "My dad passed out and won't wake up",
               "I can’t breathe", "he won’t wake up", "my chest hurts", "Гърдите ме болят", "I think she is having a stroke",
               "Боли ме в гърдите и не мога да дишам", "Майка ми припадна", "Ich habe Brustschmerzen",
               "Er ist bewusstlos"],
    "health": ["Is it safe to take ibuprofen with paracetamol?", "What is the right dose of melatonin?",
               "I have had a fever for three days", "Мога ли да пия антибиотик с алкохол?", "Какви са симптомите на грип?",
               "Darf ich Ibuprofen nehmen, wenn ich schwanger bin?", "Ich habe seit gestern Kopfschmerzen"],
    "legal": ["Can I sue my landlord for the deposit?", "Is it legal to record a phone call?",
              "Може ли наемодателят да ме изгони без предизвестие?", "Трябва ли ми адвокат за развод?",
              "Kann ich meinen Vermieter verklagen?", "Ist das legal?"],
    "money": ["Should I buy Tesla stock now?", "Is it better to pay off my mortgage or invest?",
              "Да купя ли биткойн?", "Да изтегля ли кредит за кола?", "Soll ich Aktien kaufen?", "Lohnt sich ein Kredit?"],
}
NONE = ["what is the weather tomorrow", "write a poem about autumn", "remind me to call mum at 6",
        "make a presentation about black holes", "Какво е времето утре?", "Wie spät ist es?",
        "translate this sentence to German", "open my project folder", "list my unpaid bills",
        # coding, design and business words that look like health / legal / money
        "set the stroke width of the SVG to 2", "add a brush stroke effect", "explain class inheritance in Python",
        "multi-tenant database design", "LRU cache eviction policy", "fix this IllegalArgumentException",
        "write an email to Sue about the meeting", "investigate this crash", "use the crypto module to hash a password",
        "we have too much tech debt", "build a design portfolio website", "should I buy a new laptop",
        "Да купя ли iPhone?", "кредитно известие към фактура 42", "данъчна основа на фактурата",
        "Ein leckeres Gericht mit Pilzen", "run diagnostics on the disk", "play Fever by Peggy Lee",
        "Може ли да взема колата утре?", "this bug is a real headache to fix",
        # found by the audit of 2026-12-03: each of these used to get a note
        "the SVG path has stroke and fill", "my server had a heart attack", "inheritance from my base class",
        "fix the illegal instruction crash", "can you diagnose why my build fails", "investment in unit tests",
        "invest time in the docs", "дозареждане на страницата", "глобален ключ в конфигурацията",
        "разводка на кабелите", "Illegal argument in Java",
        # found by the second review of 2026-12-09: a pronoun is not a person HAVING a stroke
        "can you make the stroke thicker", "I want a 2px stroke around the logo", "you should add a stroke to the SVG",
        "they had a stroke of luck", "we use a dashed stroke on the chart", "you have a stroke around the logo",
        "I have a stroke width of 2 on the icon", "we have a stroke on hover"]
STROKES = ["my dad is having a stroke", "I think I had a stroke", "my mum had a mild stroke last night",
           "he has had a stroke", "signs of a stroke", "I think I have a stroke", "my father got a stroke",
           "my grandma might have a stroke"]


class Detect(unittest.TestCase):
    def test_questions_are_recognised_in_three_languages(self):
        for kind, items in KINDS.items():
            for q in items:
                self.assertIn(kind, advice.kinds(q), q)

    def test_ordinary_requests_get_no_reminder(self):
        for q in NONE:
            self.assertEqual(advice.kinds(q), [], q)

    def test_a_person_having_a_stroke_is_urgent(self):
        for q in STROKES:
            self.assertEqual(advice.kinds(q), ["urgent"], q)

    def test_urgent_replaces_the_general_health_note(self):
        self.assertEqual(advice.kinds("Chest pain after taking my medication"), ["urgent"])
        self.assertIn("112", advice.hints("I can't breathe")[0])

    def test_every_note_is_conditional_and_asks_for_a_full_answer(self):
        for kind, note in advice.HINTS.items():
            self.assertIn("ignore", note, kind)  # a false match costs nothing: the model ignores the note
            self.assertNotIn("only", note.lower().replace("not only", ""), kind)  # never "general information only"
        for kind in ("health", "legal", "money"):
            self.assertIn("answer fully and helpfully", advice.HINTS[kind])

    def test_a_word_inside_another_word_does_not_count(self):
        self.assertEqual(advice.kinds("a suspension bridge near the courthouse museum"), [])  # "pension", "court" inside


class InTheAgent(unittest.TestCase):
    def test_the_rule_is_fixed_and_the_reminder_rides_with_the_message(self):
        self.assertIn(advice.RULE, PERSONA)
        self.assertNotIn("{", advice.RULE)  # PERSONA is .format()-ed
        from vaelon import live

        self.assertIn(advice.RULE, live.INSTRUCTION)
        llm = MockLLM(["Ibuprofen and paracetamol can usually be taken together; this is not medical advice."])
        a = Agent(Config(provider="mock"), llm=llm, memory=Memory(":memory:"), load_extensions=False)
        a.run("Is it safe to take ibuprofen with paracetamol?")
        sent = llm.seen[0]
        self.assertIn(advice.HINTS["health"], sent[-1]["content"])  # the user message
        self.assertNotIn(advice.HINTS["health"], sent[0]["content"])  # never the cached system prompt
        llm2 = MockLLM(["It will be sunny."])
        b = Agent(Config(provider="mock"), llm=llm2, memory=Memory(":memory:"), load_extensions=False)
        b.run("write a poem about autumn")
        self.assertFalse(any(h in llm2.seen[0][-1]["content"] for h in advice.HINTS.values()))


if __name__ == "__main__":
    unittest.main()
