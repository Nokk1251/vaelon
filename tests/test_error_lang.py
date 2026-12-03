"""The core's error texts follow the interface language (#69): errors_i18n.translate and server._send.
Offline, a temporary data folder."""
import ast
import json
import os
import pathlib
import string
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import budget as BU, config, errors_i18n as E, texts  # noqa: E402

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "vaelon"

# Errors that stay English on purpose: only an outside program, a tool call of the model or a broken install meets them
# (the model answers the user in their own language anyway).
ENGLISH_ONLY = ("bad nonce", "bad length", "bad json", "bad path", "bad folder", "the body must be a JSON object",
                "settings must be an object", "only the app itself may", "refused: the skill text",
                "give exactly one of every_minutes", "the study time must", "there is no day left", "tell me the topics",
                "ElevenLabs HTTP", "macOS speech failed", "Windows speech synthesis failed", "Microsoft Defender",
                "ClamAV", "no antivirus engine",
                # the documents library: reasons for one skipped file, inside the list (not the answer's own error)
                "cannot tell where the file really is", "a network file", "not a regular file", "a hard link", "too big",
                "points outside the folder",
                # the Live bridge's state inside /voice (not the answer's own error)
                'the "websockets" package is missing', "no free port for the live bridge")
# Files whose errors only the model (as a tool result - it answers in the user's language), the command line, a start-up
# message box or the Telegram/MCP plumbing ever see. A file that starts to feed the app's forms must leave this list.
ENGLISH_ONLY_FILES = {"aimark.py", "cli.py", "desktop.py", "evolution.py", "llm.py", "market_data.py", "mcp.py", "search.py",
                      "platform_mac.py", "channels/telegram.py", "security/ssrf.py", "security/vault.py", "tools/comms.py",
                      "tools/create.py", "tools/files.py", "tools/github.py", "tools/perception.py", "tools/system.py",
                      "tools/web.py"}


def _sample(node):
    """A message as the core would write it, with 'X1', 'X2' ... where a value goes in."""
    n = [0]

    def walk(x):
        if isinstance(x, ast.Constant) and isinstance(x.value, str):
            return x.value
        if isinstance(x, ast.JoinedStr):
            return "".join(walk(v) for v in x.values)
        if isinstance(x, ast.BinOp) and isinstance(x.op, ast.Add):
            return walk(x.left) + walk(x.right)
        if isinstance(x, ast.BinOp) and isinstance(x.op, ast.Mod) and isinstance(x.left, ast.Constant):
            return x.left.value.replace("%d", "5")
        n[0] += 1
        return f"X{n[0]}"

    return walk(node)


def core_errors():
    """Every error text written in the core: raised ValueError / RuntimeError / Denied, and {"error": ...}."""
    out = {}
    for p in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            found = []
            if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args:
                found.append(node.exc.args[0])  # any raised class: the API answers str(e) of whatever reaches it
            if isinstance(node, ast.Dict):
                found += [v for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and k.value == "error"]
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Subscript) and \
                    isinstance(node.targets[0].slice, ast.Constant) and node.targets[0].slice.value == "error":
                found.append(node.value)
            for f in found:
                if isinstance(f, (ast.Constant, ast.JoinedStr, ast.BinOp)) and \
                        (not isinstance(f, ast.Constant) or isinstance(f.value, str)):
                    msg = _sample(f)
                    if msg and not msg.startswith("X") or ":" in msg:
                        out.setdefault(msg, f"{p.relative_to(SRC).as_posix()}:{node.lineno}")
    return out


class Table(unittest.TestCase):
    def test_every_translation_has_the_same_fields_as_english(self):
        def fields(s):
            return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)

        for en, pair in E.ERRORS.items():
            for said in pair:
                self.assertEqual(fields(said), fields(en), en)
                self.assertNotIn("\n", said)

    def test_every_error_of_the_core_has_a_translation(self):
        missing = []
        for msg, where in core_errors().items():
            if msg.startswith(ENGLISH_ONLY) or msg.startswith("X") or where.split(":")[0] in ENGLISH_ONLY_FILES:
                continue
            for lang in ("bg", "de"):
                if E.translate(msg, lang) == msg:
                    missing.append(f"{where} [{lang}] {msg}")
        self.assertEqual(missing, [], "\n".join(missing))

    def test_the_reasons_of_settings_and_keys_are_translated(self):
        from vaelon import settings

        cfg = config.Config.load()
        reasons = [settings.key_problem("NOT_A_KEY", "x"), settings.key_problem("GROQ_API_KEY", " "),
                   settings.key_problem("GROQ_API_KEY", "short"), settings.key_problem("TWILIO_FROM", "12"),
                   settings.key_problem("VAELON_SMTP_USER", "nobody"),
                   settings.apply(cfg, {"address_as": "x" * 50})[1], settings.apply(cfg, {"provider": "nope"})[1],
                   settings.apply(cfg, {"tts_engine": "nope"})[1],
                   settings.apply(cfg, {"allowed_roots": []})[1], settings.apply(cfg, {"ui_lang": "fr"})[1]]
        for why in reasons:
            self.assertTrue(why)
            for lang in ("bg", "de"):
                self.assertNotEqual(E.translate(why, lang), why, why)

    def test_the_exempt_files_exist(self):
        for name in ENGLISH_ONLY_FILES:
            self.assertTrue((SRC / name).is_file(), name)

    def test_month_names_inside_a_message(self):
        msg = "there is nothing for November 2026 - no invoices, expenses, income or bills"
        self.assertEqual(E.translate(msg, "bg"), "за ноември 2026 няма фактури, разходи, приходи или сметки")
        self.assertTrue(E.translate(msg, "de").startswith("für November 2026 gibt es nichts"))
        self.assertEqual(E.translate("I could not read the due date. Use e.g. '25.11', '2026-11-25', '25 November'.", "bg"),
                         "не можах да прочета падежа. Пиши напр. „25.11“, „2026-11-25“, „25 ноември“.")

    def test_english_and_unknown_pass_through(self):
        msg = "no such invoice"
        self.assertIs(E.translate(msg, "en"), msg)
        self.assertEqual(E.translate(msg, "bg"), "няма такава фактура")
        self.assertEqual(E.translate("something new nobody translated", "de"), "something new nobody translated")
        self.assertIsNone(E.translate(None, "bg"))

    def test_changing_parts_are_kept_and_known_words_translated(self):
        self.assertEqual(E.translate("invoice no. 0000000042 is paid - no reminder needed", "bg"),
                         "фактура № 0000000042 е платена - не е нужно напомняне")
        self.assertEqual(E.translate("close must look like 2026-11-25", "de"),
                         "das Abschlussdatum muss so aussehen: 2026-11-25")
        self.assertEqual(E.translate("currency must be one of EUR, USD", "de"),
                         "die Währung muss eine von diesen sein: EUR, USD")
        # the longer text wins over its shorter start
        self.assertTrue(E.translate("I could not read the line 'abc'. Use e.g. '10 hours of design at 60 EUR' or "
                                    "'Design | 10 | 60'.", "bg").endswith("(описание | количество | цена)."))


class Nesting(unittest.TestCase):
    def test_a_deeply_nested_reason_cannot_run_away(self):
        # audit 2026-12-03: "could not read the file: " repeated ~800 times raised RecursionError
        deep = "could not read the file: " * 900 + "x"
        out = E.translate(deep, "bg")
        self.assertTrue(out.startswith("файлът не може да се прочете: " * 3))
        self.assertIn("could not read the file: ", out)  # deeper than MAX_NESTING stays English
        self.assertEqual(E.translate("could not read the file: could not read the file: x", "de"),
                         "die Datei konnte nicht gelesen werden: die Datei konnte nicht gelesen werden: x")


class BudgetWarning(unittest.TestCase):
    def test_the_warning_after_an_expense_in_german(self):
        BU.set_limit("groceries", 10000)
        BU.add("expense", 9000, "EUR", "groceries", "test shop")
        self.assertEqual(BU.warning("groceries", False, de=True).strip(), "Lebensmittel: 90 % des Limits sind verbraucht.")
        BU.add("expense", 2000, "EUR", "groceries", "test shop")
        self.assertIn("Achtung: Lebensmittel liegt über dem Limit", BU.warning("groceries", False, de=True))
        self.assertIn("is over its limit", BU.warning("groceries", False))  # English unchanged


class Server(unittest.TestCase):
    """Through the real HTTP server: the app sees the error in its language, plus the English one for its checks."""

    def setUp(self):
        from vaelon import server

        out = tempfile.mkdtemp()
        self.token = server.get_token()
        self.srv = server.serve(config.Config(provider="mock", output_dir=out, allowed_roots=[out]), port=0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        texts.set_lang("en")

    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_the_error_comes_in_the_interface_language(self):
        code, body = self.post("/budget", {"action": "delete", "id": "nope"})
        self.assertEqual((code, body.get("error")), (400, "no such entry"))  # English: unchanged, no error_en
        self.assertNotIn("error_en", body)
        texts.set_lang("de")
        code, body = self.post("/budget", {"action": "delete", "id": "nope"})
        self.assertEqual((body["error"], body["error_en"]), ("diesen Eintrag gibt es nicht", "no such entry"))
        texts.set_lang("bg")
        self.assertEqual(self.post("/budget", {"action": "delete", "id": "nope"})[1]["error"], "няма такъв запис")


if __name__ == "__main__":
    unittest.main()
