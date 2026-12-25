"""Perception: read any document, look at images and at the screen.

Who looks at the picture: with a LOCAL model the local vision model (ollama pull gemma3:4b) - nothing leaves the PC.
With a CLOUD model the picture is sent to that same provider (it already receives your text) - the tools say so.
Optional extras:  pip install "vaelon[docs,vision]"
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

import requests

from ..security.injection import fence
from ..security.policy import Risk, resolve_path
from .registry import tool

TEXT_EXT = {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".log", ".html", ".xml", ".yaml", ".yml", ".ini"}


OFFICE_EXT = {".docx", ".xlsx", ".pptx"}
# an Office file is a zip: refuse "zip bombs" (a few KB that unpack to GBs of XML) BEFORE a parser opens them
ZIP_MAX_MEMBERS = 2000
ZIP_MAX_TOTAL = 100 * 1024 * 1024
ZIP_MAX_MEMBER = 50 * 1024 * 1024
ZIP_MAX_RATIO = 100  # for members over 1 MB unpacked


def check_zip(data: bytes) -> None:
    """Raise unless DATA is a zip whose unpacked size and packing ratio are sane (zipfile never reads past the declared
    size, so the declared sizes can be trusted for this)."""
    import zipfile

    try:
        infos = zipfile.ZipFile(io.BytesIO(data)).infolist()
    except zipfile.BadZipFile:
        raise RuntimeError("not a valid Office file (damaged zip)") from None
    if len(infos) > ZIP_MAX_MEMBERS:
        raise RuntimeError("too many parts inside this Office file")
    total = 0
    for i in infos:
        total += i.file_size
        if i.file_size > ZIP_MAX_MEMBER or total > ZIP_MAX_TOTAL:
            raise RuntimeError("this Office file unpacks to far too much data - not read")
        if i.file_size > 1024 * 1024 and i.file_size > ZIP_MAX_RATIO * max(1, i.compress_size):
            raise RuntimeError("this Office file is packed suspiciously tightly (a zip bomb?) - not read")


MAX_COLUMNS = 63  # Word's own limit; a made-up width of millions must not become millions of empty cells
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# parts that only wrap others: form fields (content controls), tracked insertions, links
WRAPS = {W + n for n in ("sdt", "sdtContent", "customXml", "smartTag", "ins", "moveTo", "hyperlink", "fldSimple")}


def _join(parts, sep: str, room: int) -> str:
    """PARTS as one text. Stops soon after ROOM characters, so a hostile file with millions of cells is not built whole."""
    out, size = [], -len(sep)
    for text in parts:
        out.append(text)
        size += len(sep) + len(text)
        if size > room:
            break
    return sep.join(out)


def _rows(rows, sep: str, room: int):
    """One line per table row; a row without any text is left out. Each row is an iterable of cell texts."""
    for cells in rows:
        line = _join(cells, sep, room)
        if line.replace(sep, "").strip():
            yield line


def _inside(el, *names):
    """The children of EL with these tags, in order, also those that sit inside a wrapper."""
    for child in el:
        if child.tag in names:
            yield child
        elif child.tag in WRAPS:
            yield from _inside(child, *names)


def _word_num(el, path: str) -> int:
    """How many columns the setting at PATH says (gridSpan, gridBefore); 0 when it is missing or makes no sense."""
    found = el.find(path)
    try:
        return max(0, min(int(found.get(W + "val")[:9]), MAX_COLUMNS))
    except (AttributeError, TypeError, ValueError):
        return 0


def _word_cells(tr, sep: str, room: int):
    """The text of each cell of a Word table row. A merged cell is written once and the rest of its place stays empty,
    so every value keeps its column. Read from the XML: python-docx's own row.cells repeats merged cells."""
    before = _word_num(tr, f"{W}trPr/{W}gridBefore")
    if before:
        yield sep * (before - 1)
    for tc in _inside(tr, W + "tc"):
        merges = [tc.find(f"{W}tcPr/{W}{name}") for name in ("vMerge", "hMerge")]
        covered = any(m is not None and m.get(W + "val", "continue") == "continue" for m in merges)
        yield ("" if covered else _word_cell(tc, room)) + sep * (_word_num(tc, f"{W}tcPr/{W}gridSpan") - 1)


def _word_cell(tc, room: int) -> str:
    """A cell on one line; a table inside it becomes "a, b; c, d"."""
    parts = (" ".join("".join(r.text for r in _inside(el, W + "r")).split()) if el.tag == W + "p"
             else _join(_word_rows(el, room, ", "), "; ", room) for el in _inside(tc, W + "p", W + "tbl"))
    return _join(filter(None, parts), " ", room)


def _word_rows(tbl, room: int, sep: str = " | "):
    return _rows((_word_cells(tr, sep, room) for tr in _inside(tbl, W + "tr")), sep, room)


def _word_lines(body, room: int):
    """The paragraphs and the table rows of a Word document, in the order in which they stand in it."""
    for el in body:
        if el.tag == W + "p":
            yield el.text
        elif el.tag == W + "tbl":
            yield from _word_rows(el, room)
        elif el.tag in WRAPS:
            for tbl in _inside(el, W + "tbl"):
                yield from _word_rows(tbl, room)


def _slide_texts(shapes, room: int):
    """The texts of a slide in the order of its shapes: text, table rows, and the same inside groups."""
    from pptx.shapes.group import GroupShape

    for sh in shapes:
        if isinstance(sh, GroupShape):
            yield from _slide_texts(sh.shapes, room)
        elif sh.has_text_frame:
            if sh.text_frame.text.strip():
                yield sh.text_frame.text
        elif getattr(sh, "has_table", False):
            yield from _rows((("" if tc.is_spanned else " ".join(tc.text.split()) for tc in tr.tc_lst)
                              for tr in sh.table._tbl.tr_lst), " | ", room)


def read_bytes(data: bytes, ext: str, limit: int) -> str:
    """The text of a document given as bytes (no file system access: the caller opened and checked the file)."""
    ext = ext.lower()
    if ext in OFFICE_EXT:
        check_zip(data)
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError('PDF support: pip install "vaelon[docs]"')
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((pg.extract_text() or "") for pg in reader.pages[:60])[:limit]
    if ext == ".docx":
        try:
            import docx
        except ImportError:
            raise RuntimeError('Word support: pip install "vaelon[docs]"')
        return _join(_word_lines(docx.Document(io.BytesIO(data)).element.body, limit), "\n", limit)[:limit]
    if ext == ".xlsx":
        try:
            import openpyxl
        except ImportError:
            raise RuntimeError('Excel support: pip install "vaelon[docs]"')
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets[:5]:
            out.append(f"# {ws.title}")
            for row in ws.iter_rows(max_row=400, values_only=True):
                if any(c is not None for c in row):
                    out.append(" | ".join("" if c is None else str(c) for c in row))
        return "\n".join(out)[:limit]
    if ext == ".pptx":
        try:
            from pptx import Presentation
        except ImportError:
            raise RuntimeError('PowerPoint support: pip install "vaelon[docs]"')
        slides = (f"# Slide {n}\n" + _join(_slide_texts(slide.shapes, limit), "\n", limit)
                  for n, slide in enumerate(Presentation(io.BytesIO(data)).slides, 1))
        return _join(slides, "\n\n", limit)[:limit]
    if ext in TEXT_EXT or len(data) < 2_000_000:
        return data[:4 * max(1, min(limit, 400_000))].decode("utf-8", errors="replace")[:max(1, min(limit, 400_000))]
    raise RuntimeError(f"unsupported file type {ext}")


def _read_any(p: Path, limit: int) -> str:
    ext = p.suffix.lower()
    if ext not in OFFICE_EXT and ext != ".pdf" and ext not in TEXT_EXT and p.stat().st_size >= 2_000_000:
        raise RuntimeError(f"unsupported file type {ext}")
    if p.stat().st_size > 200 * 1024 * 1024:
        raise RuntimeError("the file is too large to read")
    if ext not in OFFICE_EXT and ext != ".pdf":  # plain text: only what can be used
        with p.open("rb") as fh:
            return read_bytes(fh.read(4 * max(1, min(limit, 400_000))), ext, limit)
    return read_bytes(p.read_bytes(), ext, limit)


MAX_READ = 12_000  # characters of one document for the model


@tool("read_document", "Read a document of any common type (pdf, docx, txt, code, csv...) - untrusted content",
      {"path": "file path", "?max_chars": f"limit (default {MAX_READ})"}, untrusted=True, group="perception")
def read_document(ctx, path, max_chars=MAX_READ):
    p = resolve_path(path, ctx.cfg.allowed_roots)
    limit = max(1, min(int(max_chars), MAX_READ))
    text = _read_any(p, limit + 1)  # one more than allowed: this is how a cut is noticed
    note = (f"NOTE: this document is longer; only its first {limit} characters were read. Tell the user that the rest "
            "is missing here.\n") if len(text) > limit else ""
    return note + fence(text, f"document:{p.name}", limit=limit)[0]


# Cloud models that can see, per provider host (checked 2026-11-09 with a test picture). Other OpenAI-compatible
# providers: the chat model itself is tried (most current ones accept images).
CLOUD_VISION = {"groq.com": "qwen/qwen3.8-27b"}


def vision_target(cfg) -> tuple[str, str]:
    """("cloud", model) when a cloud provider will look at the picture, else ("local", model)."""
    if cfg.provider == "openai" and not cfg.is_local:
        custom = getattr(cfg, "vision_cloud_model", "")
        model = custom or next((m for host, m in CLOUD_VISION.items() if host in (cfg.base_url or "")), cfg.model)
        return "cloud", model
    return "local", cfg.vision_model


def _vision_cloud(cfg, model: str, jpeg: bytes, question: str) -> str:
    from ..llm import _key

    base = cfg.base_url or "https://api.openai.com/v1"
    r = requests.post(f"{base}/chat/completions", timeout=120, allow_redirects=False,
                      headers={"Authorization": f"Bearer {_key(cfg)}"},
                      json={"model": model, "max_tokens": 900, "temperature": 0.2, "messages": [{"role": "user", "content": [
                          {"type": "text", "text": question or "Describe what you see, precisely and briefly."},
                          {"type": "image_url", "image_url": {
                              "url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}}]}]})
    if r.status_code >= 400:
        raise RuntimeError(f"the cloud model '{model}' did not accept the picture (HTTP {r.status_code}). Set another "
                           "one with: vaelon config vision_cloud_model <name>  (see: vaelon models)")
    return r.json()["choices"][0]["message"].get("content") or ""


def _jpeg(png: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(png)) as img:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=85)
        return buf.getvalue()


def _vision(ctx, png: bytes, question: str) -> str:
    where, model = vision_target(ctx.cfg)
    if where == "cloud":
        return _vision_cloud(ctx.cfg, model, _jpeg(png), question)
    base = ctx.cfg.base_url if ctx.cfg.provider == "ollama" and ctx.cfg.base_url else "http://localhost:11434"
    r = requests.post(f"{base}/api/chat", timeout=300, json={
        "model": ctx.cfg.vision_model, "stream": False, "think": False, "keep_alive": "10m",
        "messages": [{"role": "user", "content": question or "Describe what you see, precisely and briefly.",
                      "images": [base64.b64encode(png).decode()]}]})
    if r.status_code == 404:
        raise RuntimeError(f"vision model missing: ollama pull {ctx.cfg.vision_model}")
    r.raise_for_status()
    return r.json()["message"]["content"]


def _png(img, max_w: int = 1280) -> bytes:
    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


@tool("see_screen", "Look at the user's screen and answer a question about it (local vision model; with a cloud "
                    "model the screenshot is sent to that provider)",
      {"?question": "what to look for"}, risk=Risk.DANGEROUS, untrusted=True,
      summary=lambda a: "CAPTURE YOUR SCREEN and analyse it (with a cloud model the screenshot LEAVES this PC)",
      group="perception")
def see_screen(ctx, question=""):
    try:
        from PIL import ImageGrab
    except ImportError:
        raise RuntimeError('screen capture: pip install "vaelon[vision]"')
    emit = ctx.extra.get("emit")
    if emit:
        emit("detail", "looking at your screen")
    return fence(_vision(ctx, _png(ImageGrab.grab(), 1600), question), "screen")[0]


@tool("look_at_image", "Describe or answer a question about an image file (local vision model; with a cloud model "
                       "the image is sent to that provider)",
      {"path": "image file", "?question": "question"}, untrusted=True, group="perception")
def look_at_image(ctx, path, question=""):
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError('images: pip install "vaelon[vision]"')
    p = resolve_path(path, ctx.cfg.allowed_roots)
    with Image.open(p) as img:
        return fence(_vision(ctx, _png(img), question), f"image:{p.name}")[0]
