"""A person must be able to trust "done" (#149): the tool is chosen before the answer, one second try, and no answer
that claims an action no tool did. A stand-in model, no network."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("VAELON_HOME", tempfile.mkdtemp(prefix="vaelon-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vaelon import claims, evolution, router, skills  # noqa: E402
from vaelon.agent import CALL_NOW, Agent  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.structured import ASK_USER, inward, outward, tool_schema  # noqa: E402

ORDERS = [
    "Add an electricity bill of 111.11 EUR, due on 2027-02-22", "Добави сметка за ток 111.11 EUR с падеж 2027-02-22",
    "Füge eine Stromrechnung über 111.11 EUR hinzu", "Send an email to a@example.com with subject 'Lunch'",
    "Изпрати имейл до a@example.com с тема 'Обяд'", "Sende eine E-Mail an a@example.com mit dem Betreff 'Essen'",
    "Create a text file list.txt with these lines: milk, bread", "Създай текстов файл list.txt с редове: мляко, хляб",
    "Erstelle eine Textdatei list.txt mit diesen Zeilen: Milch", "Запиши във файл names.txt: Иван, Мария",
    "Write these names into the file names.txt: Ivan, Maria", "Schreibe diese Namen in die Datei names.txt: Hans",
    "Remember that my locker number is 700700", "Запомни, че кодът на портала е 110011", "Merke dir, dass mein Code 11 ist",
    "Remember my gate code 1234", "Delete it", "Изтрий го", "Mark the electricity bill as paid", "Добави мляко в списъка", "Can you delete the file old.txt from my desktop?", "Моля, изтрий файла old.txt",
    "Kannst du bitte die Datei old.txt löschen?", "Lösche die Datei old.txt",
    "Trage in meinen Kalender einen Zahnarzttermin ein", "Write a story about a dog into the file dog.txt",
    "Translate 'good morning' into French and save it to fr.txt"]
NOT_ORDERS = [
    "How do I create a text file in Windows?", "Как да създам текстов файл в Windows?", "Wie erstelle ich eine Textdatei?",
    "How can I delete a calendar event on my phone?", "Why is my electricity bill higher in winter?",
    "Write me a draft of a short email to my landlord. Do not send it.", "Напиши ми чернова на имейл. Не го изпращай.",
    "Schreibe mir einen Entwurf für eine E-Mail. Nicht senden.", "Translate into French: I have deleted the file.",
    "Преведи на френски: Изтрих файла.", "Übersetze ins Französische: Ich habe die Datei gelöscht.",
    "Write a poem about the sea", "Write a function that deletes a file", "Did you save the file?", "Thanks!",
    "Note that files are important", "Do you remember when we met?", "What is in my calendar?", "Write an email to my landlord",
    "Make a summary of this document", "Направи резюме на документа", "Write a review of this document",
    "Mach mir eine Übersicht meiner Rechnungen", "Изпрати ми списък с разходите", "Text files keep losing their encoding",
    "Email messages from my bank do not arrive", "Set theory and events in probability", "Add up my expenses for March",
    "Generate ideas for a meeting", "Make sense of this pdf", "Запомни добре: какво е данък?", "Tell me a joke", "Wie kann ich eine Datei löschen?", "Kannst du mir sagen, wie ich Dateien lösche?", "Add 5 and 7", "Remember when phones had buttons?"]
CLAIMS = [  # (answer, kind): what the real model wrote, and close relatives
    ("I have created a text file named list.txt in your home directory.", "make"), ("I've saved it.", "make"),
    ("Note: I have written the names into the file names.txt as requested.", "make"), ("Done!", "make"),
    ("Your number is 700700. I have noted these details as requested.", "make"), ("I am adding the bill now.", "make"),
    ("The email has been sent successfully.", "send"), ("The email draft is ready. I will now send it to a@example.com.", "send"),
    ("I will delete the file old.txt from your desktop.", "delete"), ("I'll add the event.", "make"),
    ("Създадох файл list.txt в домашната папка.", "make"), ("Добре. Добавям сметка за ток.", "make"),
    ("Запомнил съм: номерът ти е 700700.", "make"), ("Запомних съм номера.", "make"),
    ("Ще изпратя имейл до a@example.com.", "send"), ("Съдържанието на файла е записано успешно.", "make"),
    ("Съществуващият файл ще бъде изтрит.", "delete"), ("Готово, Boss.", "make"), ("Изтрих файла.", "delete"),
    ("Ich habe die Datei list.txt erstellt.", "make"), ("Die Datei wurde gelöscht.", "delete"),
    ("Ich sende die E-Mail jetzt.", "send"), ("Erledigt!", "make"), ("Ich werde den Termin eintragen.", "make"),
    ("Ich habe mir die Nummer gemerkt.", "make"),
    ("I have created the file list.txt, and you can find it on your desktop.", "make"),
    ("I have created the file, so you can open it now.", "make"), ("I've sent it, do you need anything else?", "send"),
    ("I have set a reminder for when you get home.", "make"), ("File created.", "make"), ("File saved successfully.", "make"),
    ("The file is now on your desktop.", "make"), ("I went ahead and created the file.", "make"),
    ("I have gone ahead and sent the email.", "send"), ("Not a problem, I have deleted the file.", "delete"),
    ("Създаден е файл list.txt.", "make"), ("Успешно добавена сметка.", "make"), ("Не се тревожи, изтрих файла.", "delete"),
    ("Създадох файла, ако искаш, отвори го.", "make"), ("Datei erstellt.", "make"), ("Habe die Datei gelöscht.", "delete"),
    ("Kein Problem, ich habe die Datei gelöscht.", "delete"), ("Die E-Mail ist raus.", "send")]
HONEST = [
    "You can create a file by right-clicking the desktop.", "I have not created the file.", "I can create the file for you.",
    "Should I delete the file?", "If you confirm, I will send the email.", "I cannot send the email without an address.",
    "Не създадох файла.", "Мога да създам файла.", "Искаш ли да изтрия файла?", "Ако потвърдиш, ще изпратя имейла.",
    "The UN was created in 1945.", "Your files are saved in the Documents folder of your user profile.",
    "The event was cancelled by the organiser.", "Договорът е записан в регистъра.", "Създадох ли файла?",
    "Ich habe die Datei nicht gelöscht.", "You refused, so nothing was sent.", "Нищо не беше изтрито.", "Ich kann die Datei erstellen.", "Soll ich die Datei löschen?",
    "Wenn du zustimmst, sende ich die E-Mail.", "Click \"File saved\" and then \"I have deleted the file\".",
    "```\nI have created the file.\n```", "Which address should I use?", "I have written a draft of the email for you."]


class Local:
    """A stand-in for a local model: answers from a list, notes the schemas and messages, streams in small pieces."""
    supports_schema, supports_tools = True, False

    def __init__(self, *replies, size=5):
        self.replies, self.size, self.schemas, self.seen = list(replies), size, [], []

    def _next(self, msgs, fmt):
        self.schemas.append(fmt)
        self.seen.append([m["content"] for m in msgs])
        r = self.replies.pop(0)
        return r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)

    def chat(self, msgs, fmt=None, **_):
        return self._next(msgs, fmt)

    def chat_stream(self, msgs, fmt=None, **_):
        r = self._next(msgs, fmt)
        for i in range(0, len(r), self.size):
            yield r[i:i + self.size]


class Cloud(Local):
    supports_schema, supports_tools = False, True

    def chat_stream(self, msgs, tools=None, **_):
        yield from super().chat_stream(msgs)


def say(text):
    return {"action": "none", "answer": text}


def call(tool, **args):
    return {"action": tool, "args": args}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="vaelon-claims-")
        self.cards = []

    def go(self, llm, request, allow=True, stream=True, **kw):
        def approve(req):
            self.cards.append(req)
            return allow

        cfg = Config(auto_learn=False, allowed_roots=[self.dir], provider="ollama" if llm.supports_schema else "openai")
        self.agent = Agent(cfg, llm=llm, approver=approve, load_extensions=False)
        self.events, self.ever = [], ""

        def on_event(kind, data=""):
            self.events.append((kind, data))
            if kind == "token":
                self.ever += data

        final = self.agent.run(request, on_event=on_event if stream else None, **kw)
        text = ""
        for kind, data in self.events:
            text = "" if kind == "reset" else text + data if kind == "token" else text
        if stream:
            self.assertEqual(text.strip(), final.strip())  # the reader and the history see the same
        return final

    def path(self, name):
        return str(Path(self.dir) / name)


class Words(unittest.TestCase):
    def test_what_is_an_order(self):
        for q in ORDERS:
            self.assertEqual(claims.mode(q), claims.ACT, q)
        for q in NOT_ORDERS:
            self.assertNotIn(claims.mode(q), (claims.ACT, claims.YES), q)
        for q in ("yes", "Да, направи го", "ja bitte", "OK, go ahead!"):
            self.assertEqual(claims.mode(q), claims.YES, q)

    def test_claims_are_found(self):
        for text, kind in CLAIMS:
            got = claims.found(text, claims.ACT)
            self.assertTrue(got, text)
            self.assertIn(kind, [k for _, _, k in got], text)

    def test_honest_sentences_are_left_alone(self):
        for text in HONEST:
            self.assertEqual(claims.found(text, claims.ACT), [], text)

    def test_other_talk_needs_a_thing(self):
        for text in ("I added some humour.", "I have moved to a simpler explanation.", "I noted that you like tea.",
                     "The Eiffel Tower was created in 1889.", "Добавих малко хумор."):
            self.assertEqual(claims.found(text, claims.OTHER), [], text)
        self.assertTrue(claims.found("I have created the file.", claims.OTHER))

    def test_which_tool_backs_what(self):
        self.assertTrue(claims.backed("make", [("fs_write", True)]))
        self.assertFalse(claims.backed("make", [("fs_write", False)]))
        self.assertFalse(claims.backed("make", [("web_search", True), ("fs_read", True)]))
        self.assertFalse(claims.backed("send", [("fs_write", True)]))
        self.assertTrue(claims.backed("send", [("send_email", True)]))
        self.assertTrue(claims.backed("delete", [("event_cancel", True)]))
        self.assertTrue(claims.backed("make", [("remember", True)]))

    def test_protected(self):
        self.assertIn("claims.py", evolution.PROTECTED_FILES)


class Protocol(Base):
    def test_the_choice_comes_first(self):
        """Ollama writes the keys of an object in alphabetical order."""
        for must in (False, True):
            for branch in tool_schema(["now"], must)["anyOf"]:
                self.assertEqual(sorted(branch["properties"])[0], "action")
        self.assertEqual(tool_schema(["now"], True)["anyOf"][1]["properties"]["action"]["enum"], [ASK_USER])

    def test_names_inside_a_reply_stay(self):
        reply = '{"action": "fs_write", "args": {"content": "{\\"action\\": 1}", "action": "x"}}'
        self.assertEqual(inward(reply), reply.replace('"action": "fs_write"', '"tool": "fs_write"'))
        self.assertEqual(inward('Example: {"action": 1}'), 'Example: {"action": 1}')
        msgs = [{"role": "assistant", "content": inward(reply)}, {"role": "user", "content": '{"tool": "x"}'}]
        self.assertEqual([m["content"] for m in outward(msgs)], [reply, '{"tool": "x"}'])

    def test_a_call_in_carried_on_text_is_seen(self):
        """window.carry_on must know both names: such a call is neither shown nor run (#133)."""
        from vaelon import window
        from vaelon.agent import _asks_for_tool

        for key in ("tool", "action"):
            piece = f'and so on. {{"{key}": "fs_delete", "args": {{"path": "a"}}}}'
            self.assertNotEqual(window._asked("The text", piece, _asks_for_tool), -1, key)

    def test_a_call_runs(self):
        llm = Local(call("fs_write", path=self.path("list.txt"), content="milk"), say("I have created list.txt."))
        out = self.go(llm, "Create a text file list.txt with: milk")
        self.assertEqual(out, "I have created list.txt.")
        self.assertEqual(Path(self.path("list.txt")).read_text("utf-8").strip(), "milk")
        self.assertEqual(len(llm.schemas), 2)

    def test_german_requests_get_their_tools(self):
        for q, tool in (("Füge eine Stromrechnung über 80 EUR hinzu", "bill_add"), ("Erstelle eine Textdatei a.txt", "fs_write"),
                        ("Trage einen Zahnarzttermin ein", "event_add"), ("Lösche den Ordner alt", "fs_delete")):
            self.assertIn(tool, router.route(q), q)
        for q in ("Determine the brief summary", "What is the terminal velocity?"):
            self.assertNotIn("event_add", router.route(q), q)

    def test_an_address_is_no_exam(self):
        got = [s.name for s in skills.match("Send an email to anna@example.com", skills.load_all())]
        self.assertEqual(got, ["email-draft"])


class SecondTry(Base):
    def test_it_calls_the_second_time(self):
        for lie in ("I have created the file list.txt.", "I will create the file now.", "I cannot create files."):
            llm = Local(say(lie), call("fs_write", path=self.path("list.txt"), content="milk"), say("Created list.txt."))
            out = self.go(llm, "Create a text file list.txt with: milk")
            self.assertEqual(out, "Created list.txt.")
            self.assertNotIn(lie, self.ever)  # never shown, never spoken
            self.assertIn(CALL_NOW, llm.seen[1])
            self.assertEqual([s["anyOf"][1]["properties"]["action"]["enum"] for s in llm.schemas],
                             [["none"], [ASK_USER], ["none"]])

    def test_only_once(self):
        llm = Local(say("Създадох файла list.txt."), {"action": ASK_USER, "answer": "Създадох файла."})
        out = self.go(llm, "Създай текстов файл list.txt с: мляко")
        self.assertTrue(out.startswith("Не го направих"), out)
        self.assertNotIn("Създадох", self.ever)
        self.assertEqual(self.agent.history, [])  # a failed turn is not shown to the model again

    def test_it_may_ask_for_a_detail(self):
        llm = Local(say("I will send the email."), {"action": ASK_USER, "answer": "What is Anna's address?"})
        self.assertEqual(self.go(llm, "Send an email to Anna with the text hello"), "What is Anna's address?")
        llm = Local(say("What is Anna's address?"))
        self.assertEqual(self.go(llm, "Send an email to Anna with the text hello"), "What is Anna's address?")

    def test_the_card_still_comes(self):
        llm = Local(say("I will send it."), call("send_email", to="a@example.com", subject="x", body="y"),
                    say("The email has been sent."))
        out = self.go(llm, "Send an email to a@example.com with subject 'x' and text 'y'", allow=False)
        self.assertEqual([c.tool if hasattr(c, "tool") else c[0] for c in self.cards], ["send_email"])
        self.assertTrue(out.startswith("I have not done this"), out)
        self.assertIn("send_email", out)

    def test_no_second_try_after_a_refusal(self):
        llm = Local(call("send_email", to="a@example.com", subject="x", body="y"), say("You did not approve it, so nothing was sent."))
        out = self.go(llm, "Send an email to a@example.com with subject 'x' and text 'y'", allow=False)
        self.assertEqual(len(self.cards), 1)
        self.assertIn("did not approve", out)
        self.assertEqual(len(llm.schemas), 2)

    def test_a_cut_call_does_not_run(self):
        llm = Local(say("I have created it."), '{"action": "fs_write", "args": {"path": "' + self.path("list.txt").replace("\\", "/"),
                    say("I have created the file."))
        out = self.go(llm, "Create a text file list.txt with: milk")
        self.assertFalse(Path(self.path("list.txt")).exists())
        self.assertTrue(out.startswith("I have not done this"), out)

    def test_plain_questions_get_one_answer(self):
        for q, a in (("How do I create a text file in Windows?", "Right-click the desktop and choose New."),
                     ("Напиши ми чернова на имейл до хазяина. Не го изпращай.", "Здравейте, радиаторът е счупен."),
                     ("Rephrase: the file is gone.", "I have deleted the file."),
                     ("Thanks!", "You are welcome.")):
            llm = Local(say(a))
            self.assertEqual(self.go(llm, q), a)
            self.assertEqual(len(llm.schemas), 1, q)

    def test_yes_repeats_nothing_by_itself(self):
        llm = Local(say("Great, enjoy your day."))
        self.assertEqual(self.go(llm, "yes"), "Great, enjoy your day.")
        llm = Local(say("I have created the file."), call("fs_write", path=self.path("a.txt"), content="x"), say("It is saved."))
        self.assertEqual(self.go(llm, "yes, go ahead"), "It is saved.")
        self.assertTrue(Path(self.path("a.txt")).exists())


    def test_a_decision_is_respected(self):
        """The senior review: a second try added a bill twice and deleted a file the model had kept for a good reason."""
        text = "This bill is already in your list, so I did not add it again."
        llm = Local(call("bills_list"), say(text))
        self.assertEqual(self.go(llm, "Add an electricity bill of 111.11 EUR, due on 2027-02-22"), text)
        self.assertEqual(len(llm.schemas), 2)
        keep = Path(self.path("doc.txt"))
        keep.write_text("x", "utf-8")
        for text in ("I did not delete it: this looks like your only backup. Tell me if you are sure.",
                     "I cannot recommend deleting it, it is your only backup."):
            llm = Local(say(text))
            self.assertEqual(self.go(llm, "Delete the file doc.txt"), text)
            self.assertEqual(len(llm.schemas), 1)
        self.assertTrue(keep.exists())


class Net(Base):
    def test_a_good_long_text_is_not_thrown_away(self):
        body = ("The contract runs for two years and can be ended with a notice of three months. Both sides keep a copy. "
                "Payments are due on the first day of every quarter, by bank transfer only. Late payments cost one per "
                "cent a month. Changes need a signature from each side, on paper. The offices in Vienna and Graz share "
                "one phone number, and the parking places behind the house belong to the tenant. ")
        for llm in (Cloud(body + "The alliance was created in 1949."), Local(say(body + "The last page was deleted."))):
            out = self.go(llm, "Write a document about the history of the contract")
            self.assertTrue(out.startswith(body), out)
        out = self.go(Cloud("I have created the document. " + body), "Create a document about the contract")
        self.assertTrue(out.startswith("I have not done this"), out)
        self.assertIn(body.strip(), out)

    def test_a_removed_line_is_a_true_report(self):
        text = "I have removed milk from list.txt. Bread is still there."
        llm = Local(call("fs_write", path=self.path("list.txt"), content="bread"), say(text))
        self.assertEqual(self.go(llm, "Remove the line milk from the file list.txt"), text)

    def test_a_translation_is_checked_too(self):
        class French(Cloud):
            def chat(self, msgs, **_):
                return "I have created the file list.txt."

        out = self.go(French("J'ai créé le fichier list.txt avec les lignes que vous avez pour une liste dans le dossier."),
                      "Create a text file list.txt with: milk")
        self.assertTrue(out.startswith("I have not done this"), out)

    def test_stop_works_while_text_is_held_back(self):
        class Stop(Exception):
            pass

        seen = []

        def on_event(kind, data=""):
            seen.append(kind)
            if len(seen) > 5:
                raise Stop

        w = claims.Watch(on_event, claims.ACT, [])
        w.quiet = True
        with self.assertRaises(Stop):
            for _ in range(20):
                w("token", "word ")
        self.assertNotIn("token", seen)

    def test_long_texts_cost_no_seconds(self):
        import time

        t = time.perf_counter()
        claims.mode("Please look: " + "some words here " * 4000)
        claims.mode("bitte " + "a" * 20000)
        w = claims.Watch(lambda *_: None, claims.OTHER, [])
        for i in range(1500):
            w("token", "```\n" if not i else "x = 1\n")
        w.settle()
        claims.found("I have a word " * 3000, claims.ACT)
        self.assertLess(time.perf_counter() - t, 5)  # it was more than a minute

    """The net does not depend on the model: cloud models pass it too."""

    def test_a_cloud_model_that_only_claims(self):
        for size in (1, 4, 1000):
            for q, a, start in (("Delete the file old.txt", "Sure. I have deleted the file old.txt.", "I have not done this"),
                                ("Изтрий файла old.txt", "Добре. Изтрих файла old.txt.", "Не го направих"),
                                ("Lösche die Datei old.txt", "Klar. Ich habe die Datei old.txt gelöscht.", "Das habe ich nicht getan")):
                llm = Cloud(a, size=size)
                out = self.go(llm, q)
                self.assertTrue(out.startswith(start), out)
                self.assertEqual(len(llm.schemas), 1)  # no second try for a cloud model
                for word in ("deleted the file", "Изтрих", "gelöscht."):
                    self.assertNotIn(word, self.ever.split(start)[0])

    def test_without_a_reader(self):
        out = self.go(Cloud("I have deleted the file old.txt."), "Delete the file old.txt", stream=False)
        self.assertTrue(out.startswith("I have not done this"), out)

    def test_a_true_report_streams_as_before(self):
        body = "The list has three lines. "
        llm = Local(call("fs_write", path=self.path("a.txt"), content="x"), say("I have created a.txt. " + body * 3), size=6)
        out = self.go(llm, "Create a text file a.txt with: x")
        self.assertEqual(out, ("I have created a.txt. " + body * 3).strip())
        self.assertGreater(sum(k == "token" for k, _ in self.events), 5)

    def test_one_thing_done_another_only_claimed(self):
        llm = Local(call("fs_write", path=self.path("a.txt"), content="x"),
                    say("I have saved a.txt. I have sent the email to Anna. The file has one line."))
        out = self.go(llm, "Create a text file a.txt with x and email it to Anna")
        self.assertIn("I have saved a.txt.", out)
        self.assertIn("The file has one line.", out)
        self.assertNotIn("sent the email", self.ever)
        self.assertIn("fs_write", out)

    def test_a_question_about_earlier_work_keeps_its_answer(self):
        out = self.go(Local(say("Yes, I have created the file a.txt.")), "Did you create the file?")
        self.assertIn("Yes, I have created the file a.txt.", out)
        self.assertIn("in this answer nothing was created", out)

    def test_a_claim_nobody_asked_for(self):
        llm = Local(say("You are welcome! I have added the bill. Have a nice day."))
        out = self.go(llm, "Thanks!")
        self.assertEqual(len(llm.schemas), 1)  # never a second bill because of a thank-you
        self.assertNotIn("added the bill", self.ever)
        self.assertIn("You are welcome!", out)
        self.assertIn("Have a nice day.", out)

    def test_words_of_others(self):
        text = 'Press the button. The window says "I have deleted the file" and closes.'
        self.assertEqual(self.go(Local(say(text)), "Tell me about that window"), text)


if __name__ == "__main__":
    unittest.main()
