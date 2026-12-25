"""German interface: German text is read by a LOCAL German voice when there is one; otherwise, and for every English
or Bulgarian text, nothing changes. Offline: Piper and the system voices are replaced by stand-ins (no model is loaded,
nothing is downloaded, no PowerShell is started)."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import config, server, tts  # noqa: E402
from vaelon.config import Config  # noqa: E402

GERMAN = "Das ist eine kurze Antwort und sie ist nicht schwer."
ENGLISH = "This is a short answer and it is not hard."
BULGARIAN = "Това е кратък отговор."


class Words(unittest.TestCase):
    def test_clearly_english(self):
        self.assertTrue(clearly(ENGLISH))
        self.assertTrue(clearly("The file is ready."))
        self.assertFalse(clearly(GERMAN))
        self.assertFalse(clearly("Größe und Maße"))  # an umlaut or ß is German whatever else is there
        self.assertFalse(clearly("Hello"))  # short / unclear text is never "clearly English"
        self.assertFalse(clearly("Ok"))
        self.assertFalse(clearly(""))
        self.assertFalse(clearly("Das ist the plan"))  # German words equal or outnumber the English ones


def clearly(text):
    return tts.clearly_english(text)


class Fake(unittest.TestCase):
    """Stand-ins: which languages have a Piper model / a system voice, and a Piper that only records the language."""

    def setUp(self):
        self.real = (tts._piper_ready, tts._piper, tts._system_voice, tts._sapi)
        self.piper_has = {"bg", "en"}
        self.system_has = set()
        self.said = []
        tts._piper_ready = lambda lang: lang in self.piper_has
        tts._system_voice = lambda lang: lang in self.system_has
        self.log = []  # (text, lang) - the server's own warm-up also speaks, so a test picks out its own sentences
        tts._piper = lambda text, lang, *a, **k: (self.said.append(("piper", lang)), self.log.append((text, lang)),
                                                  tts._write_wav(_tone(), 22050))[-1]
        tts._sapi = lambda text, lang, td: self.said.append(("sapi", lang)) or tts._write_wav(_tone(), 22050)
        tts._wav_cache.clear()
        Config(tts_engine="auto", voice={"preset": "clean"}).save()

    def tearDown(self):
        tts._piper_ready, tts._piper, tts._system_voice, tts._sapi = self.real
        tts._wav_cache.clear()


def _tone():
    import numpy as np

    return (np.sin(np.arange(2205) / 10.0) * 0.3).astype("float32")


class Pick(Fake):
    def test_german_interface_german_text_with_a_local_voice(self):
        self.piper_has.add("de")
        self.assertEqual(tts.pick_lang(GERMAN, "de"), "de")
        self.assertEqual(tts.pick_lang("Ja.", "de"), "de")  # short text follows the interface language
        self.assertEqual(tts.pick_lang("Fertig", "de"), "de")

    def test_a_german_system_voice_is_enough(self):
        self.system_has.add("de")
        if sys.platform in ("win32", "darwin"):
            self.assertEqual(tts.pick_lang(GERMAN, "de"), "de")

    def test_english_and_bulgarian_keep_their_own_voice(self):
        self.piper_has.add("de")
        self.assertEqual(tts.pick_lang(ENGLISH, "de"), "en")
        self.assertEqual(tts.pick_lang(BULGARIAN, "de"), "bg")

    def test_only_a_german_interface_asks_for_german(self):
        self.piper_has.add("de")
        for ui in (None, "en", "bg", "fr"):
            self.assertEqual(tts.pick_lang(GERMAN, ui), "en", ui)
        self.assertEqual(tts.pick_lang(BULGARIAN, None), "bg")

    def test_no_german_voice_keeps_today_s_fallback(self):
        self.assertEqual(tts.pick_lang(GERMAN, "de"), "en")  # no Piper model, no system voice

    def test_the_chosen_engine_decides(self):
        self.piper_has.add("de")
        Config(tts_engine="sapi").save()  # the user chose the system voice, and it has no German voice
        self.assertEqual(tts.pick_lang(GERMAN, "de"), "en")
        self.system_has.add("de")
        if sys.platform in ("win32", "darwin"):
            self.assertEqual(tts.pick_lang(GERMAN, "de"), "de")

    def test_the_cloud_voice_alone_does_not_count(self):
        os.environ["ELEVENLABS_API_KEY"] = "sk_" + "germantest" * 3  # made up; no request is made here
        try:
            Config(tts_engine="elevenlabs").save()
            self.assertEqual(tts.pick_lang(GERMAN, "de"), "en")  # no LOCAL German voice to fall back to
            self.piper_has.add("de")
            self.assertEqual(tts.pick_lang(GERMAN, "de"), "de")
        finally:
            os.environ.pop("ELEVENLABS_API_KEY", None)


class Speak(Fake):
    def test_the_german_voice_reads_german(self):
        self.piper_has.add("de")
        tts.synthesize(GERMAN, ui="de")
        self.assertEqual(self.said, [("piper", "de")])

    def test_today_s_voices_are_unchanged(self):
        self.piper_has.add("de")
        tts.synthesize(GERMAN)  # no interface language: the English voice, as before
        tts.synthesize(ENGLISH, ui="de")
        tts.synthesize(BULGARIAN, ui="de")
        self.assertEqual(self.said, [("piper", "en"), ("piper", "en"), ("piper", "bg")])

    def test_without_a_german_voice_the_english_voice_still_speaks(self):
        tts.synthesize(GERMAN, ui="de")
        self.assertEqual(self.said, [("piper", "en")])

    def test_the_clip_cache_keeps_the_two_voices_apart(self):
        self.piper_has.add("de")
        tts.synthesize(GERMAN)
        tts.synthesize(GERMAN, ui="de")
        tts.synthesize(GERMAN, ui="de")  # the second German one comes from the cache
        self.assertEqual(self.said, [("piper", "en"), ("piper", "de")])

    def test_the_german_model_path_and_download_source(self):
        self.assertTrue(str(tts.model_path("de")).endswith("de_DE-thorsten-medium.onnx"))
        self.assertEqual(tts._voices()["de"][0], "de/de_DE/thorsten/medium")
        self.assertNotIn("de", tts.download_voices.__defaults__[0])  # nothing downloads it unless asked by name


class Api(Fake):
    def setUp(self):
        super().setUp()
        self.token = server.get_token()
        self.srv = server.serve(Config(provider="mock"), port=0)
        tts.UI_UP.set()
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def post(self, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/tts", data=json.dumps(body).encode(), method="POST",
                                     headers={"Origin": "http://localhost:3100", "Authorization": f"Bearer {self.token}"})
        try:
            return urllib.request.urlopen(req, timeout=20).status
        except urllib.error.HTTPError as e:
            return e.code

    def test_the_app_tells_the_core_its_interface_language(self):
        self.piper_has.add("de")
        self.assertEqual(self.post({"text": GERMAN, "lang": "de", "stream": True}), 200)
        self.assertEqual(self.post({"text": GERMAN + " Zwei.", "lang": "de"}), 200)
        self.assertEqual(self.post({"text": GERMAN + " Drei.", "lang": "xx"}), 200)  # an unknown value is ignored
        self.assertEqual(self.post({"text": GERMAN + " Vier."}), 200)
        mine = {t.split()[-1]: lang for t, lang in self.log if t.startswith("Das ist")}
        self.assertEqual(mine, {"schwer.": "de", "Zwei.": "de", "Drei.": "en", "Vier.": "en"})


if __name__ == "__main__":
    unittest.main()
