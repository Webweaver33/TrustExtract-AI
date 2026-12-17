"""DOCX text extraction (python-docx).

Word files have no fixed pagination. Page numbers here come from EXPLICIT page
breaks only (manual breaks and 'page break before' paragraphs). If there are none,
the whole document is page 1.
"""

import io
import zipfile
from typing import List, Tuple

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table

from ..exceptions import DocumentTooLargeError, MalformedDocumentError
from ..logging_setup import get_logger
from .models import PageText
from .pages import build_page

logger = get_logger(__name__)

MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # zip-bomb guard

_W_P, _W_TBL = qn("w:p"), qn("w:tbl")
_W_T, _W_TAB, _W_BR, _W_CR, _W_NBH = (
    qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr"), qn("w:noBreakHyphen")
)
_W_TYPE, _W_VAL = qn("w:type"), qn("w:val")
_W_PPR, _W_PBB = qn("w:pPr"), qn("w:pageBreakBefore")
_W_DRAWING, _W_PICT = qn("w:drawing"), qn("w:pict")

_BREAK = object()          # explicit page break (always starts a new page)
_BREAK_BEFORE = object()   # 'page break before' (only if the page already has content)


def _check_package(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
            total = sum(info.file_size for info in zf.infolist())
    except zipfile.BadZipFile as exc:
        raise MalformedDocumentError("The DOCX file is corrupt (not a valid ZIP package).") from exc
    if "word/document.xml" not in names:
        raise MalformedDocumentError(
            "The file is not a Word document (word/document.xml is missing)."
        )
    if total > MAX_UNCOMPRESSED_BYTES:
        raise MalformedDocumentError("The DOCX expands to an unreasonable size and was rejected.")


def _paragraph_parts(p) -> list:
    parts: list = []
    ppr = p.find(_W_PPR)
    if ppr is not None:
        pbb = ppr.find(_W_PBB)
        if pbb is not None and pbb.get(_W_VAL) not in ("0", "false", "off"):
            parts.append(_BREAK_BEFORE)
    for el in p.iter():
        tag = el.tag
        if tag == _W_T:
            parts.append(el.text or "")
        elif tag == _W_TAB:
            parts.append("\t")
        elif tag == _W_BR:
            parts.append(_BREAK if el.get(_W_TYPE) == "page" else "\n")
        elif tag == _W_CR:
            parts.append("\n")
        elif tag == _W_NBH:
            parts.append("-")
    return parts


def _table_lines(table: Table, seen: set) -> List[str]:
    """One line per row, cells joined with ' | ' so label and value stay together."""
    lines: List[str] = []
    nested: List[Table] = []
    for row in table.rows:
        try:
            cells = row.cells
        except Exception:
            continue
        texts: List[str] = []
        for cell in cells:
            key = id(cell._tc)
            if key in seen:  # merged cells repeat the same underlying cell
                continue
            seen.add(key)
            text = " ".join(cell.text.split())
            if text:
                texts.append(text)
            nested.extend(cell.tables)
        if texts:
            lines.append(" | ".join(texts))
    for nt in nested:
        lines.extend(_table_lines(nt, seen))
    return lines


def read_docx(data: bytes, *, max_pages: int) -> Tuple[List[PageText], str]:
    """Return (pages, numbering_mode) where mode is 'explicit_breaks' or 'single_page'."""
    _check_package(data)
    try:
        document = Document(io.BytesIO(data))
        body = document.element.body

        page_lines: List[List[str]] = [[]]
        page_images: List[bool] = [False]

        def new_page() -> None:
            page_lines.append([])
            page_images.append(False)

        def flush(buf: str) -> None:
            if buf.strip():
                page_lines[-1].append(buf.rstrip())

        for child in body.iterchildren():
            if child.tag == _W_P:
                buf = ""
                for part in _paragraph_parts(child):
                    if part is _BREAK:
                        flush(buf)
                        buf = ""
                        new_page()
                    elif part is _BREAK_BEFORE:
                        if page_lines[-1]:
                            new_page()
                    else:
                        buf += part
                flush(buf)
            elif child.tag == _W_TBL:
                page_lines[-1].extend(_table_lines(Table(child, document), set()))
            if next(child.iter(_W_DRAWING, _W_PICT), None) is not None:
                page_images[-1] = True
    except (MalformedDocumentError, DocumentTooLargeError):
        raise
    except Exception as exc:
        raise MalformedDocumentError("The DOCX file could not be parsed.") from exc

    while len(page_lines) > 1 and not page_lines[-1] and not page_images[-1]:
        page_lines.pop()
        page_images.pop()

    if len(page_lines) > max_pages:
        raise DocumentTooLargeError(
            f"The document has {len(page_lines)} pages (by page breaks); the limit is {max_pages}."
        )

    pages = [
        build_page(i + 1, "\n".join(lines), page_images[i])
        for i, lines in enumerate(page_lines)
    ]
    mode = "explicit_breaks" if len(pages) > 1 else "single_page"
    return pages, mode
