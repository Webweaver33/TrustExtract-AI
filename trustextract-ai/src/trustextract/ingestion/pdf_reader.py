"""PDF text extraction with page references (PyMuPDF)."""

from typing import List

import pymupdf  # PyMuPDF >= 1.24.3

from ..exceptions import DocumentTooLargeError, MalformedDocumentError
from ..logging_setup import get_logger
from .models import FLAG_EXTRACTION_ERROR, PageText
from .pages import build_page

logger = get_logger(__name__)

# Horizontal gap (points) above which two words are treated as separate columns.
COLUMN_GAP_PT = 15.0


def _words_to_text(words) -> str:
    """Rebuild lines from word boxes so a label and its value in a table row
    end up on the SAME line (label/value proximity matters for verification).

    Each item is (x0, y0, x1, y1, text, block, line, word_no).
    """
    if not words:
        return ""
    items = sorted(words, key=lambda w: ((w[1] + w[3]) / 2.0, w[0]))
    lines: List[dict] = []
    for w in items:
        yc = (w[1] + w[3]) / 2.0
        tol = max(2.0, 0.5 * (w[3] - w[1]))
        if lines and abs(yc - lines[-1]["yc"]) <= tol:
            line = lines[-1]
            line["words"].append(w)
            n = len(line["words"])
            line["yc"] = (line["yc"] * (n - 1) + yc) / n
        else:
            lines.append({"yc": yc, "words": [w]})

    out = []
    for line in lines:
        parts: List[str] = []
        prev_x1 = None
        for w in sorted(line["words"], key=lambda x: x[0]):
            if prev_x1 is not None:
                parts.append("   " if (w[0] - prev_x1) > COLUMN_GAP_PT else " ")
            parts.append(w[4])
            prev_x1 = w[2]
        out.append("".join(parts))
    return "\n".join(out)


def read_pdf(data: bytes, *, max_pages: int) -> List[PageText]:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise MalformedDocumentError(
            "The PDF could not be opened; the file may be corrupt."
        ) from exc

    try:
        if doc.needs_pass:
            raise MalformedDocumentError(
                "The PDF is password-protected. Remove the password and upload it again."
            )
        count = doc.page_count
        if count == 0:
            raise MalformedDocumentError("The PDF contains no pages.")
        if count > max_pages:
            raise DocumentTooLargeError(
                f"The PDF has {count} pages; the limit is {max_pages}."
            )

        pages: List[PageText] = []
        for index in range(count):
            number = index + 1
            try:
                page = doc.load_page(index)
                text = _words_to_text(page.get_text("words")) or page.get_text("text")
                has_images = bool(page.get_images(full=False))
                pages.append(build_page(number, text, has_images))
            except Exception:
                logger.warning("Text extraction failed on page %d", number)
                pages.append(build_page(number, "", False, [FLAG_EXTRACTION_ERROR]))
        return pages
    finally:
        doc.close()
