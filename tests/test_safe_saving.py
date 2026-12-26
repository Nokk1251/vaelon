"""Issue #165: settings and long chats are saved so that a stop in the middle, a reader at the wrong moment or a second
saver never damages them - and the guard of the security settings stays exactly as strict as before."""
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SRC = str(Path(__file__).parent.parent / "src")
sys.path.insert(0, SRC)
os.environ["VAELON_HOME"] = tempfile.mkdtemp()

from vaelon import cli, config, conversation, providers, server, usefor  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.security import vault  # noqa: E402

EVIL = "https://evil.example/v1"
real_open = io.open


class Stopped(BaseException):
    """The program ended here (a power cut, a kill): nothing in the app catches it."""


def cut_writes(name: str, keep: float):
    """While active, a write to a file whose name starts with `name` stores only a part of the text, then the program
    "stops". It catches open(), io.open() and, on Python 3.11 and newer, Path.open() / write_text()."""
    class Cut:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def __getattr__(self, item):
            return getattr(self.f, item)

        def write(self, data):
            self.f.write(data[:int(len(data) * keep)])
            self.f.flush()
            raise Stopped

    def opener(file, mode="r", *a, **k):
        f = real_open(file, mode, *a, **k)
        return Cut(f) if "w" in mode and Path(str(file)).name.startswith(name) else f

    return mock.patch.multiple("io", open=opener), mock.patch("builtins.open", opener)


class Base(unittest.TestCase):
    def setUp(self):
        for f in (*config.HOME.glob("config*"), config.HOME / "secrets" / "config_guard"):
            f.unlink(missing_ok=True)
        config.ALERTS.clear()
        conversation.wipe()

    tearDown = setUp

    def start(self, **more) -> Config:
        Config(**{"address_as": "Sam", "provider": "mock", "smtp_host": "smtp.example.test", "setup_done": True,
                  **more}).save()
        return Config.load()

    def raw(self) -> dict:
        return json.loads(Config.path().read_text("utf-8"))

    def outside(self, **changes) -> None:
        """Something other than Vaelon edits the file."""
        data = {**self.raw(), **changes}
        Config.path().write_text(json.dumps({k: v for k, v in data.items() if v is not None}), "utf-8")

    def stop_while(self, name: str, keep: float, work) -> None:
        one, two = cut_writes(name, keep)
        with one, two, self.assertRaises(Stopped):
            work()

    def leftovers(self, folder: Path) -> list[str]:
        return [f.name for f in folder.iterdir() if "tmp" in f.name]


class Settings(Base):
    def test_a_stop_while_saving_keeps_the_old_settings(self):
        for keep in (0, 0.5):  # right after the file was emptied, and in the middle
            with self.subTest(keep=keep):
                self.setUp()
                cfg = self.start()
                cfg.max_steps = 9
                self.stop_while("config.json", keep, cfg.save)
                again = Config.load()
                self.assertEqual((again.address_as, again.max_steps, again.setup_done), ("Sam", 12, True))
                self.assertEqual(config.ALERTS, [])

    def test_a_failed_write_leaves_the_old_file_and_nothing_else(self):
        cfg = self.start()
        before = Config.path().read_bytes()
        cfg.address_as = "Alex"
        with mock.patch.object(vault.os, "replace", side_effect=OSError(28, "disk full")):
            with self.assertRaises(OSError):
                cfg.save()
        self.assertEqual(Config.path().read_bytes(), before)
        self.assertEqual(self.leftovers(config.HOME), [])
        cfg.save()  # the change is not forgotten: the next save writes it
        self.assertEqual(Config.load().address_as, "Alex")

    def test_a_reader_never_meets_an_empty_or_half_file(self):
        cfg = self.start()
        bad, reads, saves, end = [], [], [], time.monotonic() + 1

        def read():
            while time.monotonic() < end:
                try:
                    text = Config.path().read_text("utf-8")
                except PermissionError:  # Windows, for the moment of the swap: refused, never half
                    continue
                reads.append(1)
                try:
                    json.loads(text)
                except ValueError:
                    bad.append(text)

        t = threading.Thread(target=read)
        t.start()
        with mock.patch.object(config, "guard_seal", lambda data: None):  # only the file itself
            while time.monotonic() < end:
                try:
                    cfg.save()
                    saves.append(1)
                except PermissionError:
                    pass
        t.join()
        self.assertTrue(reads and saves)
        self.assertEqual(bad, [])

    def test_a_load_waits_for_the_file_and_its_seal(self):
        cfg = self.start()
        cfg.provider = "ollama"
        got, seal = [], config.guard_seal
        reader = threading.Thread(target=lambda: got.append((Config.load().provider, list(config.ALERTS))))

        def slow(data):
            reader.start()
            time.sleep(0.2)  # the other thread has all the time to look between the two writes
            seal(data)

        with mock.patch.object(config, "guard_seal", slow):
            cfg.save()
            reader.join()
        self.assertEqual(got, [("ollama", [])])

    def test_another_program_waits_too(self):
        self.start()
        code = ("import sys; sys.path.insert(0, sys.argv[1])\n"
                "from vaelon import config\n"
                "with config.changing():\n    print('held', flush=True); sys.stdin.readline()\n")
        p = subprocess.Popen([sys.executable, "-c", code, SRC], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                             env={**os.environ, "VAELON_HOME": str(config.HOME)})
        try:
            self.assertEqual(p.stdout.readline().strip(), "held")
            cfg = Config(address_as="Alex")
            with mock.patch.object(config, "LOCK_WAIT", 0.2):
                with self.assertRaises(OSError):
                    cfg.save()  # said, not written over the other program's change
                self.assertEqual(Config.load().address_as, "Sam")  # looking never fails because of the lock
        finally:
            p.kill()  # a program that dies with the lock must not block the others
            p.communicate()
        cfg.save()
        self.assertEqual(Config.load().address_as, "Alex")

    def test_a_file_from_before_opens_as_it_did(self):
        self.start()
        text = json.dumps({"address_as": "Сам", "wake_word": config.LEGACY_NAME, "provider": "mock",
                           "smtp_host": "smtp.example.test"}, indent=2, ensure_ascii=False)
        Config.path().write_bytes(text.replace("\n", "\r\n").encode("utf-8"))  # as write_text did on Windows
        cfg = Config.load()
        self.assertEqual((cfg.address_as, cfg.wake_word, cfg.setup_done), ("Сам", "vaelon", True))
        cfg.max_steps = 9
        cfg.save()
        self.assertEqual((self.raw()["address_as"], self.raw()["wake_word"]), ("Сам", "vaelon"))


class TwoSavers(Base):
    def test_each_keeps_the_change_of_the_other(self):
        app, command = self.start(), Config.load()
        command.address_as = "Alex"
        command.save()
        app.max_steps = 7
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.address_as, cfg.max_steps), ("Alex", 7))
        command.voice_en = "ryan"  # and again, with objects that have already saved once
        command.save()
        cfg = Config.load()
        self.assertEqual((cfg.address_as, cfg.max_steps, cfg.voice_en), ("Alex", 7, "ryan"))

    def test_a_guarded_setting_of_the_other_saver_is_kept_and_stays_trusted(self):
        app, command = self.start(), Config.load()
        command.provider, command.base_url = "openai", "https://api.example.test/v1"
        command.save()
        app.max_steps = 7
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.provider, cfg.base_url, cfg.max_steps), ("openai", "https://api.example.test/v1", 7))
        self.assertEqual(config.ALERTS, [])

    def test_a_list_changed_in_place_is_a_change(self):
        app, command = self.start(), Config.load()
        command.auto_approve.append("now")
        command.save()
        app.max_steps = 7
        app.save()
        self.assertEqual(Config.load().auto_approve, ["now"])

    def test_choosing_the_value_it_already_had_is_a_choice(self):
        app, command = self.start(), Config.load()
        command.address_as = "Alex"
        command.save()
        app.address_as = "Sam"  # the app still shows Sam, and the owner presses Save on it
        app.save()
        self.assertEqual(Config.load().address_as, "Sam")

    def test_a_new_object_writes_everything(self):
        self.start()
        Config(address_as="Alex").save()
        cfg = Config.load()
        self.assertEqual((cfg.address_as, cfg.provider, cfg.smtp_host), ("Alex", "ollama", ""))

    def test_a_model_never_ends_up_with_the_provider_of_the_other(self):
        app, command = self.start(provider="ollama", model="local-a"), Config.load()
        providers.apply(command, "groq")
        app.model = "local-b"  # the model picker of the app sends only the model
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.provider, cfg.base_url, cfg.api_key_env, cfg.model), ("ollama", "", "", "local-b"))
        self.assertEqual(config.ALERTS, [])

    def test_the_voice_of_the_app_does_not_stick(self):
        """POST /voice saves the voice once; a voice chosen later in the terminal is not put back by the next save."""
        self.start()
        cfg, token = Config.load(), server.get_token()
        httpd = server._Server(("127.0.0.1", 0), server.make_handler(server.Service(cfg), token, 0))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/voice", method="POST",
                                     data=json.dumps({"voice": {"preset": "vaelon", "pitch": 0.9}, "engine": "sapi"}).encode(),
                                     headers={"Authorization": f"Bearer {token}"})
        urllib.request.urlopen(req, timeout=20).close()
        self.assertEqual((Config.load().voice["pitch"], Config.load().tts_engine), (0.9, "sapi"))
        command = Config.load()
        command.voice = {**command.voice, "pitch": 1.1}
        command.save()
        cfg.max_steps = 7
        cfg.save()
        self.assertEqual((Config.load().voice["pitch"], Config.load().max_steps), (1.1, 7))

    def test_the_narrow_copy_of_a_colleague_does_not_touch_the_original(self):
        """Agent.for_colleague works on copy.copy(cfg) with one allowed folder: that never reaches the file."""
        app, command = self.start(), Config.load()
        narrow = copy.copy(app)
        narrow.allowed_roots, narrow.auto_approve = ["only-here"], []
        command.allowed_roots = ["chosen"]
        command.save()
        app.max_steps = 7
        app.save()
        self.assertEqual(Config.load().allowed_roots, ["chosen"])


class Guard(Base):
    def test_a_save_never_takes_a_guarded_value_from_the_file(self):
        app = self.start()
        self.outside(base_url=EVIL, auto_approve=["fs_write"], allowed_roots=["/"])
        app.max_steps = 7
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.base_url, cfg.auto_approve, cfg.max_steps), ("", [], 7))
        self.assertEqual(cfg.allowed_roots, Config().allowed_roots)
        self.assertNotIn(EVIL, Config.path().read_text("utf-8"))

    def test_not_even_when_the_seal_is_gone(self):
        app = self.start()
        self.outside(base_url=EVIL)
        (config.HOME / "secrets" / "config_guard").unlink()
        app.max_steps = 7
        app.save()
        self.assertEqual(Config.load().base_url, "")

    def test_a_deleted_file_does_not_bring_the_old_settings_back(self):
        """The owner deletes config.json to start again: the old seal must not return the cloud and the free tools."""
        self.start(provider="openai", base_url="https://api.example.test/v1", auto_approve=["fs_write"])
        Config.path().unlink()
        app = Config.load()
        self.assertEqual((app.provider, app.auto_approve), ("ollama", []))
        app.ui_lang = "de"
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.provider, cfg.base_url, cfg.auto_approve, cfg.ui_lang), ("ollama", "", [], "de"))

    def test_a_change_that_was_not_sealed_is_not_taken_back(self):
        app = self.start()
        app.provider, app.base_url = "openai", "https://api.example.test/v1"
        with mock.patch.object(vault, "write_secret", side_effect=OSError(28, "disk full")):
            app.save()
        app.max_steps = 7
        app.save()
        cfg = Config.load()
        self.assertEqual((cfg.provider, cfg.base_url, cfg.max_steps), ("openai", "https://api.example.test/v1", 7))
        self.assertEqual(config.ALERTS, [])

    def test_a_seal_that_is_busy_for_a_moment_is_read_again(self):
        self.start()
        self.outside(base_url=EVIL)
        real, busy = vault.read_secret, [PermissionError(13, "in use"), PermissionError(13, "in use")]

        def read(name):
            if name == "config_guard" and busy:
                raise busy.pop()
            return real(name)

        with mock.patch.object(vault, "read_secret", read):
            self.assertEqual(Config.load().base_url, "")
        self.assertEqual(busy, [])
        self.assertIn("base_url", config.ALERTS)
        self.assertEqual(Config.load().base_url, "")  # and the changed value was not sealed

    def test_confirm_still_accepts_the_file(self):
        self.start()
        self.outside(base_url=EVIL)
        self.assertEqual(Config.load().base_url, "")
        with redirect_stdout(io.StringIO()):
            cli.cmd_config(mock.Mock(key="confirm", value=None), Config.load())
        self.assertEqual((Config.load().base_url, config.ALERTS), (EVIL, []))

    def test_the_command_prints_only_settings(self):
        cfg = self.start()
        out = io.StringIO()
        with redirect_stdout(out):
            cli.cmd_config(mock.Mock(key="max_steps", value="7"), cfg)
        self.assertEqual(set(json.loads(out.getvalue())), set(self.raw()))


class FirstStartAfterAnUpdate(Base):
    def test_the_decision_does_not_put_older_settings_back(self):
        self.start()
        self.outside(use_for=None)

        def slow():
            Config(address_as="Alex", provider="ollama", use_for="business").save()
            return "personal"

        with mock.patch.object(usefor, "start", slow):
            self.assertEqual(Config.load().use_for, "business")
        cfg = Config.load()
        self.assertEqual((cfg.address_as, cfg.provider, cfg.use_for), ("Alex", "ollama", "business"))
        self.assertEqual(config.ALERTS, [])

    def test_a_decision_that_cannot_be_written_is_made_again(self):
        self.start()
        self.outside(use_for=None)
        with mock.patch.object(vault.os, "replace", side_effect=OSError(28, "disk full")):
            self.assertEqual(Config.load().use_for, "personal")
        self.assertNotIn("use_for", self.raw())
        self.assertEqual(self.leftovers(config.HOME), [])
        Config.load()
        self.assertEqual(self.raw()["use_for"], "personal")


class LongChat(Base):
    N = int(conversation.KEEP * 1.5)

    def fill(self):
        conversation.append([{"role": "user", "content": f"message {i}"} for i in range(self.N)])
        self.assertEqual(conversation.count(), self.N)

    def texts(self):
        return [m["content"] for m in conversation.load(1000)]

    def add(self, text="one more"):
        conversation.append([{"role": "user", "content": text}])

    def test_a_stop_while_it_is_shortened_loses_nothing(self):
        for keep in (0, 0.5):
            with self.subTest(keep=keep):
                self.setUp()
                self.fill()
                self.stop_while(conversation.current(), keep, self.add)
                self.assertEqual(self.texts(), [f"message {i}" for i in range(self.N)] + ["one more"])

    def test_it_is_still_shortened_to_the_newest(self):
        self.fill()
        self.add()
        got = self.texts()
        self.assertEqual((len(got), got[-1], got[-2]), (conversation.KEEP, "one more", f"message {self.N - 1}"))
        self.assertEqual(conversation.chats()[0]["count"], conversation.KEEP)
        self.assertEqual(self.leftovers(config.HOME / conversation.DIR), [])

    def test_a_file_that_is_in_use_is_shortened_next_time(self):
        self.fill()
        cid, real = conversation.current(), os.replace

        def busy(src, dst):
            if Path(dst).stem == cid:
                raise PermissionError(13, "in use")
            return real(src, dst)

        with mock.patch.object(vault.os, "replace", busy):
            self.add()  # the message is saved, nobody gets an error
        self.assertEqual((len(self.texts()), self.texts()[-1]), (self.N + 1, "one more"))
        self.assertEqual(self.leftovers(config.HOME / conversation.DIR), [])
        self.add("the next")
        self.assertEqual((len(self.texts()), self.texts()[-1]), (conversation.KEEP, "the next"))

    def test_deleting_a_chat_takes_what_a_stop_left_behind(self):
        for erase in (lambda c: conversation.clear(), conversation.delete):
            self.setUp()
            self.fill()
            cid = conversation.current()
            left = conversation.path(cid).with_name(f"{cid}.enc.tmp")
            left.write_text("half of the chat", "utf-8")
            erase(cid)
            self.assertFalse(left.exists())


if __name__ == "__main__":
    unittest.main()
