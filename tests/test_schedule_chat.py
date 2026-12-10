"""#94: a scheduled run keeps its result in the inbox and the notification only. It must not write into the open
conversation, must not teach the profile, and must not send the open chat's words to the model."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
os.environ["VAELON_HOME"] = tempfile.mkdtemp()

from vaelon import conversation, profile, reminders, scheduler

NOTES: list = []
reminders.notify = lambda title, text, kind="reminder", toast=True: NOTES.append(text) or {}  # never a real toast
from vaelon.agent import Agent
from vaelon.config import Config
from vaelon.llm import MockLLM
from vaelon.memory import Memory
from vaelon.security.confirm import deny_all

CHAT = [{"role": "user", "content": "my secret plan for the garden"},
        {"role": "assistant", "content": "Plant the tulips in October."}]


class T(unittest.TestCase):
    def setUp(self):
        for j in scheduler.load():
            scheduler.remove(j["id"])
        conversation.new()
        conversation.append(CHAT)
        profile.save({"city": "Sofia"})
        NOTES.clear()
        self.llm = MockLLM(['{"final": "Sunny, 12 degrees."}'])
        self.mem = Memory(":memory:")

    def factory(self):
        # the same shape as desktop.start_core and scheduler.daemon build it: a full agent (persist = True)
        return Agent(Config(provider="mock", allowed_roots=[tempfile.mkdtemp()]), llm=self.llm,
                     approver=deny_all, memory=self.mem)

    def run_job(self, prompt: str) -> int:
        scheduler.add(prompt, every_minutes=60)
        return scheduler.run_due(self.factory)

    def test_full_agent_still_keeps_a_typed_turn(self):
        # the opposite case, so the checks below prove something: a request typed by the user IS kept and learned
        a = self.factory()
        self.assertTrue(a.persist)
        self.assertFalse(a.scheduled)
        a.run("I live in Plovdiv. Give me a short morning greeting")
        self.assertEqual(len(conversation.load(50)), len(CHAT) + 2)
        self.assertEqual(profile.load().get("city"), "Plovdiv")

    def test_model_answer_stays_out_of_the_chat_and_the_profile(self):
        prompt = "I live in Plovdiv and I love jazz. Give me a short morning greeting"
        self.assertEqual(self.run_job(prompt), 1)
        self.assertEqual(conversation.load(50), CHAT)  # the open conversation is unchanged
        self.assertEqual(profile.load(), {"city": "Sofia"})  # the profile learned nothing from the prompt
        last = scheduler.inbox()[-1]
        self.assertEqual((last["prompt"], last["answer"]), (prompt, "Sunny, 12 degrees."))  # the result: the inbox
        self.assertTrue(NOTES and "Sunny, 12 degrees." in NOTES[-1])  # ... and the notification
        sent = "\n".join(m["content"] for m in self.llm.seen[0])
        self.assertNotIn("secret plan", sent)  # the open chat's words never reach the model
        self.assertNotIn("tulips", sent)
        self.assertIn("Sofia", sent)  # the profile is still READ (a morning brief may need the city)

    def test_quick_answer_stays_out_of_the_chat(self):
        # answered by code (no model): the same _turn_done path
        self.assertEqual(self.run_job("what time is it"), 1)
        self.assertEqual(conversation.load(50), CHAT)
        self.assertEqual(self.llm.seen, [])
        self.assertTrue(scheduler.inbox()[-1]["answer"])

    def test_remember_in_a_scheduled_prompt_teaches_nothing(self):
        # the "remember ..." fast path writes memory and the profile without the model: an old instruction must not
        # do that again on every run (senior review of #94)
        typed = self.factory()
        typed.run("Remember that I live in Varna")
        self.assertEqual(profile.load().get("city"), "Varna")  # typed by the user: learned (the control case)
        profile.save({"city": "Sofia"})
        self.mem = Memory(":memory:")
        self.assertEqual(self.run_job("Remember that I live in Varna"), 1)
        self.assertEqual(profile.load(), {"city": "Sofia"})
        self.assertEqual(self.mem.search("Varna", 5), [])  # not added to memory by the fast path either
        self.assertEqual(conversation.load(50)[:len(CHAT)], CHAT)
        self.assertEqual(len(conversation.load(50)), len(CHAT) + 2)  # only the typed turn above is in the chat

    def test_failed_run_still_reports_and_leaves_the_chat(self):
        self.llm = MockLLM([])
        self.llm.chat = lambda m: (_ for _ in ()).throw(RuntimeError("down"))
        self.assertEqual(self.run_job("I live in Plovdiv. Give me a short morning greeting"), 1)
        self.assertEqual(conversation.load(50), CHAT)  # (a failed answer is never kept anyway: this checks the profile)
        self.assertEqual(profile.load(), {"city": "Sofia"})
        self.assertTrue(scheduler.inbox()[-1]["answer"])

    def test_for_schedule(self):
        a = self.factory()
        self.assertEqual(len(a.history), len(CHAT))  # a full agent starts with the open chat ...
        self.assertIs(a.for_schedule(), a)
        self.assertEqual((a.history, a.scheduled), ([], True))  # ... a scheduled run does not
        self.assertTrue(a.fork().scheduled)  # a twin of a scheduled run is a scheduled run too
        a.run("hello")
        self.assertEqual(conversation.load(50), CHAT)
        self.assertEqual(len(a.history), 2)  # its own in-memory history only

    def test_not_due_runs_nothing(self):
        scheduler.add("brief me", every_minutes=60)
        self.assertEqual(scheduler.run_due(self.factory), 1)
        self.assertEqual(scheduler.run_due(lambda: None), 0)  # not due again: the factory is never called
        self.assertEqual(scheduler.run_due(self.factory, now=time.time() + 3601), 1)
        self.assertEqual(conversation.load(50), CHAT)


if __name__ == "__main__":
    unittest.main()
