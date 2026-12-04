"""AI-made files are marked (#56, EU AI Act article 50(2)): machine-readable properties in every file the AI writes,
one visible line in the interface language, and nothing on files plain code builds from the user's records.
Offline, a temporary data folder."""
import io
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import aimark, texts  # noqa: E402
from vaelon.tools import create  # noqa: E402

BODY = "# Plan\n\nSome text.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
OURS = {"AIGenerated": "true", "DigitalSourceType": aimark.SOURCE_TYPE, "Generator": aimark.generator()}


def has(mod: str) -> bool:
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


class Marks(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        texts.set_lang("en")

    @unittest.skipUnless(has("docx"), "python-docx not installed")
    def test_word(self):
        import docx

        p = self.dir / "a.docx"
        create._docx(p, "Plan", create.blocks(BODY))
        self.assertEqual(aimark.custom_properties(p), OURS)
        d = docx.Document(p)
        self.assertEqual(d.core_properties.author, aimark.AUTHOR)
        self.assertTrue(aimark.is_marked_text(d.core_properties.comments))
        self.assertEqual(d.sections[0].footer.paragraphs[0].text, "Created with Vaelon, an AI assistant.")
        self.assertEqual(d.paragraphs[0].text, "Plan")  # the document itself is unchanged

    @unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
    def test_excel(self):
        import openpyxl

        p = self.dir / "a.xlsx"
        texts.set_lang("de")
        create.write_table_xlsx(p, "Sales", [["Month", "Sales"], ["Jan", "10"], ["Feb", "12"]], subtitle="Q1")
        self.assertEqual(aimark.custom_properties(p), OURS)
        wb = openpyxl.load_workbook(p)
        self.assertEqual({c.name: c.value for c in wb.custom_doc_props}, OURS)  # another reader agrees
        self.assertEqual(wb.properties.creator, aimark.AUTHOR)
        self.assertEqual(wb.active["A2"].value, "Q1 · Erstellt mit Vaelon, einem KI-Assistenten.")

    @unittest.skipUnless(has("pptx"), "python-pptx not installed")
    def test_powerpoint(self):
        import pptx

        p = self.dir / "a.pptx"
        create.write_deck(p, "Deck", [{"title": "One", "points": ["a", "b"], "notes": ""}])
        self.assertEqual(aimark.custom_properties(p), OURS)
        deck = pptx.Presentation(p)
        self.assertEqual(deck.core_properties.keywords, aimark.KEYWORD)
        cover = [s.text_frame.text for s in deck.slides[0].shapes if s.has_text_frame]
        self.assertIn("Created with Vaelon, an AI assistant.", cover)

    @unittest.skipUnless(has("fpdf") and has("pypdf"), "fpdf2 / pypdf not installed")
    def test_pdf(self):
        from pypdf import PdfReader

        p = self.dir / "a.pdf"
        create._pdf(p, "Plan", create.blocks(BODY))
        r = PdfReader(p)
        self.assertEqual(r.metadata.creator, aimark.generator())
        self.assertTrue(aimark.is_marked_text(r.metadata.subject))
        self.assertIn(aimark.SOURCE_TYPE, r.xmp_metadata.stream.get_data().decode("utf-8"))
        self.assertTrue(r.pages[-1].extract_text().rstrip().endswith("Created with Vaelon, an AI assistant."))

    def test_markdown_and_text(self):
        texts.set_lang("bg")
        md = aimark.text_file("# Hi\n", "md")
        self.assertTrue(md.startswith("<!-- AI-generated: made by Vaelon"))  # invisible when rendered
        self.assertTrue(md.endswith("_Създадено с Vaelon, асистент с изкуствен интелект._\n"))
        self.assertEqual(aimark.text_file("Hi\n", "txt"), "Hi\n\nСъздадено с Vaelon, асистент с изкуствен интелект.\n")

    def test_wav(self):
        import struct

        raw = io.BytesIO()
        with wave.open(raw, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\0\0" * 2205)
        marked = aimark.wav(raw.getvalue())
        info = aimark.wav_info(marked)
        self.assertEqual(info["ISFT"], aimark.generator())
        self.assertEqual(info["IKEY"], aimark.KEYWORD)
        self.assertTrue(aimark.is_marked_text(info["ICMT"]))
        self.assertEqual(struct.unpack("<I", marked[4:8])[0], len(marked) - 8)  # the RIFF size covers the new chunk
        with wave.open(io.BytesIO(marked)) as w:  # still a valid WAV with the same sound
            self.assertEqual((w.getnframes(), w.getframerate()), (2205, 22050))
        with self.assertRaises(ValueError):
            aimark.wav(b"not a wav file at all")

    def test_properties_already_in_a_file_are_kept(self):
        old = (b'<?xml version="1.0"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/'
               b'custom-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
               b'<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Client"><vt:lpwstr>X</vt:lpwstr>'
               b'</property><property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="3" name="AIGenerated">'
               b'<vt:lpwstr>false</vt:lpwstr></property></Properties>')
        import xml.etree.ElementTree as ET

        root = ET.fromstring(aimark._custom_xml(old))
        props = {p.get("name"): ("".join(p.itertext()), p.get("pid")) for p in root}
        self.assertEqual(props["Client"], ("X", "2"))
        self.assertEqual(props["AIGenerated"][0], "true")  # ours replaces a stale value, never two of a name
        self.assertEqual(len([p for p in root if p.get("name") == "AIGenerated"]), 1)
        self.assertEqual(len({p.get("pid") for p in root}), len(root))  # every pid unique

    def test_the_tools_save_marked_files(self):
        from vaelon.config import Config
        from vaelon.tools import registry

        cfg = Config(provider="mock", allowed_roots=[str(self.dir)], output_dir=str(self.dir / "Vaelon"))
        ctx = registry.Ctx(cfg, extra={"emit": lambda k, d: None})
        for fmt in ("md", "txt"):
            said = create.create_document(ctx, "Notes", "Line one", fmt)
            files = list(self.dir.rglob(f"Notes*.{fmt}"))
            self.assertEqual(len(files), 1, said)
            self.assertIn("Created with Vaelon, an AI assistant.", files[0].read_text("utf-8"))
        self.assertTrue(aimark.is_marked_text(next(self.dir.rglob("Notes*.md")).read_text("utf-8")))


class Package(unittest.TestCase):
    """The zip package is edited as text: other prefixes, an empty properties part, a failure halfway."""

    def test_a_prefixed_or_empty_properties_part(self):
        import xml.etree.ElementTree as ET

        cp = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
        for old in (f'<op:Properties xmlns:op="{cp}"/>'.encode(), f'<Properties xmlns="{cp}"></Properties>'.encode()):
            root = ET.fromstring(aimark._custom_xml(old))
            props = {p.get("name"): "".join(p.itertext()) for p in root}
            self.assertEqual(props, OURS)
            self.assertTrue(all(p.tag == f"{{{cp}}}property" for p in root))  # in the right namespace either way

    def test_marking_twice_gives_one_set(self):
        raw = aimark._custom_xml(aimark._custom_xml(None))
        self.assertEqual(raw.count(b'name="AIGenerated"'), 1)
        ct = aimark._content_types(aimark._content_types(b'<Types xmlns="x"></Types>'))
        self.assertEqual(ct.count(b"/docProps/custom.xml"), 1)
        rels = aimark._rels(b'<Relationships xmlns="y"><Relationship Id="rIdVaelon1" Type="t" Target="a"/></Relationships>')
        self.assertIn(b'Id="rIdVaelon2"', rels)  # a free id, never a duplicate

    @unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
    def test_a_failure_leaves_the_file_and_no_temporary_copy(self):
        from unittest import mock

        from vaelon.security import vault

        d = Path(tempfile.mkdtemp())
        p = d / "a.xlsx"
        create.write_table_xlsx(p, "Sales", [["Month", "Sales"], ["Jan", "10"]])
        before = p.read_bytes()
        with mock.patch.object(vault, "replace", side_effect=PermissionError("held by another program")):
            with self.assertRaises(PermissionError):
                aimark.ooxml(p)
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual([f.name for f in d.iterdir()], ["a.xlsx"])

    def test_markdown_front_matter_stays_first(self):
        md = aimark.text_file("---\ntitle: Post\n---\n# Hi\n", "md")
        self.assertTrue(md.startswith("---\ntitle: Post\n---\n<!-- AI-generated"))
        # audit 2026-12-03: Windows line ends, and front matter that is the whole text
        md = aimark.text_file("---\r\ntitle: Post\r\n---\r\n# Hi\r\n", "md")
        self.assertTrue(md.startswith("---\ntitle: Post\n---\n<!-- AI-generated"))
        md = aimark.text_file("---\ntitle: x\n---", "md")
        self.assertTrue(md.startswith("---\ntitle: x\n---\n<!-- AI-generated"))


class KeptOnFailure(unittest.TestCase):
    @unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
    def test_a_document_is_kept_when_its_metadata_cannot_be_written(self):
        # audit 2026-12-03: a scanner holding the file made the whole tool fail and delete the finished document
        from unittest import mock

        from vaelon.config import Config
        from vaelon.security import vault
        from vaelon.tools import registry

        d = Path(tempfile.mkdtemp())
        ctx = registry.Ctx(Config(provider="mock", allowed_roots=[str(d)], output_dir=str(d / "Vaelon")),
                           extra={"emit": lambda k, v: None})
        with mock.patch.object(vault, "replace", side_effect=PermissionError("held by another program")):
            out = create.create_spreadsheet(ctx, "Sales", "Month,Sales\nJan,10")
        self.assertTrue(out.startswith("created "), out)
        files = list((d / "Vaelon").glob("*.xlsx"))
        self.assertEqual(len(files), 1)
        self.assertEqual(aimark.custom_properties(files[0]), {})  # unmarked metadata, but the file is there


class ThroughTheTools(unittest.TestCase):
    def setUp(self):
        from vaelon.config import Config
        from vaelon.tools import registry

        self.dir = Path(tempfile.mkdtemp())
        cfg = Config(provider="mock", allowed_roots=[str(self.dir)], output_dir=str(self.dir / "Vaelon"))
        self.ctx = registry.Ctx(cfg, extra={"emit": lambda k, d: None})

    @unittest.skipUnless(has("openpyxl") and has("pptx"), "openpyxl / python-pptx not installed")
    def test_sheet_and_deck(self):
        create.create_spreadsheet(self.ctx, "Sales", "Month, Sales\nJan, 10\nFeb, 12")
        create.create_presentation(self.ctx, "Deck", "# One\n- a\n- b")
        for pattern in ("Sales*.xlsx", "Deck*.pptx"):
            self.assertEqual(aimark.custom_properties(next(self.dir.rglob(pattern))), OURS)

    def test_audio(self):
        from unittest import mock

        import numpy as np

        with mock.patch.object(create, "synth_audio", return_value=(np.zeros(2205, np.float32), 22050)):
            create.create_audio(self.ctx, "Talk", "Hello")
        info = aimark.wav_info(next(self.dir.rglob("Talk*.wav")).read_bytes())
        self.assertEqual(info["IKEY"], aimark.KEYWORD)


class Protected(unittest.TestCase):
    def test_vaelon_cannot_rewrite_its_own_marks(self):
        from vaelon import evolution

        self.assertTrue(evolution.is_protected(Path("aimark.py")))
        self.assertTrue(evolution.is_protected(Path("tools/create.py")))


class NotMarked(unittest.TestCase):
    """Plain code builds these from the user's own records: no AI mark (it would be untrue)."""

    @unittest.skipUnless(has("fpdf") and has("pypdf"), "fpdf2 / pypdf not installed")
    def test_an_invoice_pdf_is_not_marked(self):
        from datetime import date

        from pypdf import PdfReader

        from vaelon import bills as B

        B.set_profile(name="Test Seller Ltd", vat_id="XX123", vat_rate="20")
        inv = B.new_invoice({"name": "Test Client"}, [{"desc": "Work", "qty": "1", "price": 10000}], lang="en",
                            issued=date(2026, 11, 2))
        p = Path(tempfile.mkdtemp()) / "inv.pdf"
        B.invoice_pdf(inv, p)
        meta = PdfReader(p).metadata or {}
        self.assertFalse(aimark.is_marked_text(str(meta.get("/Subject", ""))))
        self.assertNotIn("AI assistant", PdfReader(p).pages[0].extract_text())

    @unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
    def test_the_money_export_is_not_marked(self):
        from vaelon import bills as B

        p = Path(tempfile.mkdtemp()) / "money.xlsx"
        B.write_xlsx(p, [], [])
        self.assertEqual(aimark.custom_properties(p), {})


if __name__ == "__main__":
    unittest.main()
