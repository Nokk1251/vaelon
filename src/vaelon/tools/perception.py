"""Perception: read any document, look at images and at the screen.

Who looks at the picture: with a LOCAL model the local vision model (ollama pull gemma3:4b) - nothing leaves the PC.
With a CLOUD model the picture is sent to that same provider (it already receives your text) - the tools say so.
Optional extras:  pip install "vaelon[docs,vision]"
"""
from __future__ import annotations

import base64
import io
import time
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


S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main "
MAX_ROWS = 1_048_576  # of one sheet, Excel's own limit
READ_SECONDS = 20  # one Excel or PDF file: reading stops then, and the reader is told where
ROW_PARTS = 200_000  # XML elements in one row (Excel's own limit is 16,384 cells): a row is built whole in memory
BOOK_PARTS = {"worksheet": ROW_PARTS, "styleSheet": ROW_PARTS, "workbook": ROW_PARTS, "sst": 2_000_000}  # sst = all texts
# openpyxl gives an empty text for the "Strict" format, without a word
STRICT = "no table in this Excel file could be read (saved as Strict Open XML? Save it as a normal workbook)"
PAD_COLUMNS = 100  # rows are filled up to the width the sheet claims, but a made-up width never makes lines of nothing


def _scan_xml(source, name: str) -> int:
    """Look through one XML part of an Excel file before openpyxl loads it: refuse one that would fill the memory.
    Returns how many formulas have no saved result (a program wrote the file and nobody opened it in Excel since)."""
    from xml.parsers import expat

    most, count, rows, missing = None, 0, 0, 0
    cell = formula = value = False

    def opened(tag, attrs):
        nonlocal most, count, rows, cell, formula, value
        if most is None:  # the first element says what this part is
            kind = tag.rpartition(" ")[2]
            most = BOOK_PARTS.get(kind, float("inf"))
            if kind == "worksheet" and tag != S + kind:
                raise RuntimeError(STRICT)
        count += 1
        if tag == S + "row":
            most, count, rows = ROW_PARTS, 0, rows + 1
        elif tag == S + "c":
            cell, formula = True, False
            value = attrs.get("t") == "str"  # a formula that gives a text may really give an empty one
        elif tag == S + "f":
            formula = cell
        elif tag == S + "v" and formula and not value:
            parser.CharacterDataHandler = has_value
        if count > most or rows > MAX_ROWS:
            raise RuntimeError("this Excel file holds far more than Excel allows in one row or list - not read")

    def has_value(_):
        nonlocal value
        value = True

    def closed(tag):
        nonlocal most, missing, cell
        if tag == S + "c":
            missing += formula and not value
            cell = False
            parser.CharacterDataHandler = None
        elif tag == S + "sheetData":
            most = float("inf")  # what follows is never loaded

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartElementHandler, parser.EndElementHandler = opened, closed
    try:
        parser.ParseFile(source)
    except expat.ExpatError:
        if name.lower().endswith(".xml"):
            raise RuntimeError("this Excel file is damaged - not read") from None
        return 0  # a picture, a printer setting ...
    return missing


def _sheet_rows(wb, ws):
    """(row number, {column: value}) for every row that is in the sheet. openpyxl's own iter_rows trusts the size the
    file claims: it drops the cells outside it, makes up millions of empty rows, and keeps the settings of every row.
    What follows the rows (merged cells, colours ...) is not loaded: it may be big or damaged, and holds no values."""
    from openpyxl.worksheet._reader import DATA_TAG, ROW_TAG, WorkSheetParser, iterparse

    with ws._get_source() as source:
        parser = WorkSheetParser(source, ws._shared_strings, data_only=True, epoch=wb.epoch,
                                 date_formats=wb._date_formats, timedelta_formats=wb._timedelta_formats)
        for _, el in iterparse(source):
            if el.tag == ROW_TAG:
                number, cells = parser.parse_row(el)
                el.clear()
                parser.row_dimensions.clear()
                yield number, {c["column"]: c["value"] for c in cells if c["value"] is not None}
            elif el.tag == DATA_TAG:
                return


def _read_xlsx(data: bytes, limit: int) -> tuple[str, list[str]]:
    import zipfile

    try:
        import openpyxl
    except ImportError:
        raise RuntimeError('Excel support: pip install "vaelon[docs]"')
    empty = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            with z.open(name) as part:
                empty += _scan_xml(part, name)
    missing = [f"formulas without a saved result, empty here: {empty}"] if empty else []
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheets = wb.worksheets
    if not sheets:
        raise RuntimeError(STRICT)
    out, size, stop = [], -1, time.monotonic() + READ_SECONDS
    for n, ws in enumerate(sheets, 1):
        out.append(f"# {ws.title}")
        size += len(out[-1]) + 1
        width = min(ws.max_column or 0, PAD_COLUMNS)
        row = 0
        for row, cells in _sheet_rows(wb, ws):
            if cells:
                line = ("" if cells.get(c) is None else str(cells[c]) for c in range(1, max(width, *cells) + 1))
                out.append(_join(line, " | ", limit))
                size += len(out[-1]) + 1
            if size > limit or time.monotonic() > stop:
                break
        else:  # the sheet was read to its end
            if size <= limit:
                continue
        missing.insert(0, f"read only to sheet {n} of {len(sheets)}, row {row}")
        break
    return "\n".join(out)[:limit], missing


def _read_pdf(data: bytes, limit: int) -> tuple[str, list[str]]:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError('PDF support: pip install "vaelon[docs]"')
    pages = PdfReader(io.BytesIO(data)).pages
    out, size, scans, broken, missing = [], -1, 0, [], []
    stop = time.monotonic() + READ_SECONDS
    for n, page in enumerate(pages, 1):
        text = ""
        try:
            text = page.extract_text() or ""
            scans += not text.strip() and "/Resources" in page and "/XObject" in page["/Resources"]
        except Exception as e:  # one damaged page never hides the others
            broken.append(e)
        out.append(text)
        size += len(text) + 1
        if size > limit or (time.monotonic() > stop and n < len(pages)):
            missing.append(f"read only to page {n} of {len(pages)}")
            break
    text = "\n".join(out)[:limit]
    if broken and not text.strip():
        raise broken[0]
    if broken:
        missing.append(f"damaged pages, not read: {len(broken)}")
    if scans:
        missing.append(f"pages with pictures but no text (a scan?): {scans}")
    return text, missing


def _cut(text: str, limit: int) -> tuple[str, list[str]]:
    return text[:limit], [f"only its first {limit} characters were read"] if len(text) > limit else []


def read_bytes(data: bytes, ext: str, limit: int) -> tuple[str, list[str]]:
    """The text of a document given as bytes (no file system access: the caller opened and checked the file), and what
    is missing from it - short English notes with numbers only, never words from the file. Every caller must pass them
    on: a sum over half a table looks as good as a right one."""
    ext = ext.lower()
    if ext in OFFICE_EXT:
        check_zip(data)
    if ext == ".pdf":
        return _read_pdf(data, limit)
    if ext == ".xlsx":
        return _read_xlsx(data, limit)
    if ext == ".docx":
        try:
            import docx
        except ImportError:
            raise RuntimeError('Word support: pip install "vaelon[docs]"')
        return _cut(_join(_word_lines(docx.Document(io.BytesIO(data)).element.body, limit), "\n", limit), limit)
    if ext == ".pptx":
        try:
            from pptx import Presentation
        except ImportError:
            raise RuntimeError('PowerPoint support: pip install "vaelon[docs]"')
        slides = (f"# Slide {n}\n" + _join(_slide_texts(slide.shapes, limit), "\n", limit)
                  for n, slide in enumerate(Presentation(io.BytesIO(data)).slides, 1))
        return _cut(_join(slides, "\n\n", limit), limit)
    if ext in TEXT_EXT or len(data) < 2_000_000:
        return _cut(data[:_text_bytes(limit)].decode("utf-8", errors="replace"), limit)
    raise RuntimeError(f"unsupported file type {ext}")


def _text_bytes(limit: int) -> int:
    return 4 * (limit + 1)  # a character is at most 4 bytes; one more than allowed: this is how a cut is noticed


def _read_any(p: Path, limit: int) -> tuple[str, list[str]]:
    """read_bytes for a file on the disk."""
    ext = p.suffix.lower()
    if ext not in OFFICE_EXT and ext != ".pdf" and ext not in TEXT_EXT and p.stat().st_size >= 2_000_000:
        raise RuntimeError(f"unsupported file type {ext}")
    if p.stat().st_size > 200 * 1024 * 1024:
        raise RuntimeError("the file is too large to read")
    if ext not in OFFICE_EXT and ext != ".pdf":  # plain text: only what can be used
        with p.open("rb") as fh:
            return read_bytes(fh.read(_text_bytes(limit)), ext, limit)
    return read_bytes(p.read_bytes(), ext, limit)


MAX_READ = 12_000  # characters of one document for the model


@tool("read_document", "Read a document of any common type (pdf, docx, txt, code, csv...) - untrusted content",
      {"path": "file path", "?max_chars": f"limit (default {MAX_READ})"}, untrusted=True, group="perception")
def read_document(ctx, path, max_chars=MAX_READ):
    p = resolve_path(path, ctx.cfg.allowed_roots)
    limit = max(1, min(int(max_chars), MAX_READ))
    text, missing = _read_any(p, limit)
    note = (f"NOTE: part of this document is missing here: {'; '.join(missing)}. Tell the user so, and never give a total, "
            "a count or \"it is not in there\" as if the whole document had been read.\n") if missing else ""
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
