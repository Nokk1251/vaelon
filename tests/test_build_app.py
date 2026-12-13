"""build_app.prune() with and without the optional local voice (issue #97). Offline: works on a temp folder only,
"piper installed or not" is replaced by a mock, nothing is built."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_app as B  # noqa: E402


def make_bundle(root: Path, piper: bool, espeak_keep: bool = True) -> Path:
    """A fake `_internal` folder: onnxruntime.dll always, piper (with espeak data) only when asked."""
    internal = root / "_internal"
    dll = internal / "onnxruntime" / "capi" / "onnxruntime.dll"
    dll.parent.mkdir(parents=True)
    dll.write_bytes(b"x")
    if piper:
        data = internal / "piper" / "espeak-ng-data"
        data.mkdir(parents=True)
        (internal / "piper" / "hebrew").mkdir()
        if espeak_keep:
            for k in sorted(B.ESPEAK_KEEP) + ["de", "fr"]:  # de / fr are not used by the app: must be removed
                (data / f"{k}_dict").write_bytes(b"x")
            (data / "phondata").write_bytes(b"x")
    return internal


class PruneTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_without_piper_the_build_finishes(self):
        internal = make_bundle(self.tmp, piper=False)
        with mock.patch.object(B, "_has", lambda m: m != "piper"):
            B.prune(internal)  # must not exit
        self.assertFalse((internal / "onnxruntime" / "capi" / "onnxruntime.dll").exists())  # the rest still runs
        self.assertFalse((internal / "piper").exists())  # prune never creates the folder

    def test_with_piper_missing_espeak_data_still_stops(self):  # the piper-tts 1.9.0 release failure
        internal = make_bundle(self.tmp, piper=True, espeak_keep=False)
        with mock.patch.object(B, "_has", lambda m: True):
            with self.assertRaises(SystemExit) as cm:
                B.prune(internal)
        self.assertIn("espeak data incomplete", str(cm.exception))

    def test_with_piper_no_espeak_folder_at_all_still_stops(self):  # piper installed, its data folder not in the bundle
        internal = make_bundle(self.tmp, piper=True)
        shutil.rmtree(internal / "piper" / "espeak-ng-data")
        with mock.patch.object(B, "_has", lambda m: True):
            with self.assertRaises(SystemExit) as cm:
                B.prune(internal)
        self.assertIn("espeak data incomplete", str(cm.exception))

    def test_with_piper_one_dictionary_missing_still_stops(self):
        internal = make_bundle(self.tmp, piper=True)
        (internal / "piper" / "espeak-ng-data" / "bg_dict").unlink()
        with mock.patch.object(B, "_has", lambda m: True):
            with self.assertRaises(SystemExit) as cm:
                B.prune(internal)
        self.assertIn("bg", str(cm.exception))

    def test_with_piper_complete_data_is_thinned(self):
        internal = make_bundle(self.tmp, piper=True)
        data = internal / "piper" / "espeak-ng-data"
        with mock.patch.object(B, "_has", lambda m: True):
            B.prune(internal)
        self.assertFalse((data / "de_dict").exists())
        self.assertFalse((data / "fr_dict").exists())
        for k in B.ESPEAK_KEEP:
            self.assertTrue((data / f"{k}_dict").is_file(), k)
        self.assertTrue((data / "phondata").is_file())
        self.assertFalse((internal / "piper" / "hebrew").exists())
        self.assertFalse((internal / "onnxruntime" / "capi" / "onnxruntime.dll").exists())


if __name__ == "__main__":
    unittest.main()
