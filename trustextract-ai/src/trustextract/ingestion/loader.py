"""Single entry point for ingestion: validates input, dispatches by format."""

import hashlib
from pathlib import Path, PureWindowsPath
from typing import Any, List, Optional, Tuple

from ..exceptions import (
    DocumentError,
    DocumentTooLargeError,
    MalformedDocumentError,
    ScannedDocumentError,
    UnsupportedFormatError,
)
from ..logging_setup import get_logger
from .docx_reader import read_docx
from .models import (
    FLAG_EXTRACTION_ERROR,
    FLAG_GARBLED,
    FLAG_LOW_TEXT,
    FLAG_NO_TEXT_LAYER,
    IngestedDocument,
    PageText,
)
from .pdf_reader import read_pdf

logger = get_logger(__name__)

DEFAULT_MAX_BYTES = 20 * 1024 * 1024
DEFAULT_MAX_PAGES = 200
SUPPORTED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx"}

_OLE_MAGIC = b"\xd0\xcf\x11\xe0"  # legacy .doc, or password-protected Office file

_UNSUPPORTED_HINTS = {
    ".doc": "Legacy .doc files are not supported. Save the file as .docx or PDF.",
    ".png": "Image files need OCR, which is not supported. Use a text-based PDF or DOCX.",
    ".jpg": "Image files need OCR, which is not supported. Use a text-based PDF or DOCX.",
    ".jpeg": "Image files need OCR, which is not supported. Use a text-based PDF or DOCX.",
    ".tiff": "Image files need OCR, which is not supported. Use a text-based PDF or DOCX.",
    ".xlsx": "Spreadsheets are not supported. Export the relevant sheet to PDF.",
    ".xls": "Spreadsheets are not supported. Export the relevant sheet to PDF.",
    ".txt": "Plain text files are not supported. Use PDF or DOCX.",
}


def _clean_filename(name: Any) -> str:
    # PureWindowsPath treats both / and \ as separators: strips any directory part.
    base = PureWindowsPath(str(name)).name
    base = "".join(ch for ch in base if ch.isprintable()).strip()[:255]
    return base


def _resolve_format(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    fmt = SUPPORTED_EXTENSIONS.get(ext)
    if fmt is None:
        hint = _UNSUPPORTED_HINTS.get(ext, "")
        shown = ext or "(no extension)"
        raise UnsupportedFormatError(
            f"Unsupported file type {shown}. Supported types: .pdf, .docx. {hint}".strip()
        )
    return fmt


def _read_source(source: Any, filename: Optional[str], max_bytes: int) -> Tuple[bytes, str, str]:
    """Return (data, clean_filename, format). Checks the extension BEFORE reading content."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.is_file():
            raise DocumentError(f"File not found: {path.name or str(source)}")
        name = _clean_filename(filename or path.name)
        if not name:
            raise DocumentError("A filename is required.")
        fmt = _resolve_format(name)
        size = path.stat().st_size
        if size > max_bytes:
            raise DocumentTooLargeError(
                f"The file is {size / 1_048_576:.1f} MB; the limit is {max_bytes / 1_048_576:.0f} MB."
            )
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise DocumentError(f"The file could not be read: {exc.strerror or exc}") from exc
        return data, name, fmt

    if isinstance(source, (bytes, bytearray, memoryview)):
        name = _clean_filename(filename or "")
        if not name:
            raise DocumentError("A filename is required when passing raw bytes.")
        fmt = _resolve_format(name)
        return bytes(source), name, fmt

    if hasattr(source, "read"):  # open file or Streamlit UploadedFile
        name = _clean_filename(filename or getattr(source, "name", "") or "")
        if not name:
            raise DocumentError("A filename is required.")
        fmt = _resolve_format(name)
        data = source.read(max_bytes + 1)
        if not isinstance(data, (bytes, bytearray)):
            raise DocumentError("The file object must be opened in binary mode.")
        return bytes(data), name, fmt

    raise DocumentError(f"Unsupported input type: {type(source).__name__}")


def _check_signature(data: bytes, fmt: str, filename: str) -> None:
    if fmt == "pdf":
        if b"%PDF-" not in data[:1024]:
            raise MalformedDocumentError(
                f"'{filename}' has a .pdf extension but its content is not a PDF."
            )
    else:
        if data[:4] == _OLE_MAGIC:
            raise MalformedDocumentError(
                f"'{filename}' is a legacy .doc or a password-protected Word file, "
                "not a standard .docx. Save an unprotected .docx or a PDF."
            )
        if data[:2] != b"PK":
            raise MalformedDocumentError(
                f"'{filename}' has a .docx extension but its content is not a DOCX."
            )


def _page_warnings(pages: List[PageText]) -> List[str]:
    def pages_with(flag: str) -> List[int]:
        return [p.page_number for p in pages if flag in p.flags]

    messages = [
        (FLAG_NO_TEXT_LAYER, "Pages {p} look scanned (images, no text layer). OCR is not "
                             "supported, so nothing on them can be extracted or verified."),
        (FLAG_LOW_TEXT, "Pages {p} contain almost no text."),
        (FLAG_GARBLED, "Pages {p} contain garbled text (broken font encoding); results "
                       "from them are unreliable."),
        (FLAG_EXTRACTION_ERROR, "Text extraction failed on pages {p}."),
    ]
    warnings = []
    for flag, template in messages:
        found = pages_with(flag)
        if found:
            warnings.append(template.format(p=found))
    return warnings


def load_document(source: Any, filename: Optional[str] = None, *,
                  max_bytes: int = DEFAULT_MAX_BYTES,
                  max_pages: int = DEFAULT_MAX_PAGES) -> IngestedDocument:
    """Load a PDF or DOCX from a path, raw bytes, or a binary file-like object.

    Raises a DocumentError subclass for every expected failure.
    """
    data, name, fmt = _read_source(source, filename, max_bytes)

    if len(data) == 0:
        raise MalformedDocumentError(f"'{name}' is empty.")
    if len(data) > max_bytes:
        raise DocumentTooLargeError(
            f"The file is {len(data) / 1_048_576:.1f} MB; the limit is {max_bytes / 1_048_576:.0f} MB."
        )
    _check_signature(data, fmt, name)

    if fmt == "pdf":
        pages = read_pdf(data, max_pages=max_pages)
        numbering = "physical"
    else:
        pages, numbering = read_docx(data, max_pages=max_pages)

    if not any(p.is_usable for p in pages):
        if any(p.has_images for p in pages):
            raise ScannedDocumentError(
                f"'{name}' has no usable text layer and appears to be scanned. "
                "OCR is not supported in this version."
            )
        if any(FLAG_GARBLED in p.flags for p in pages):
            raise MalformedDocumentError(f"'{name}' contains only garbled, unreadable text.")
        raise MalformedDocumentError(f"'{name}' contains no extractable text.")

    warnings = _page_warnings(pages)
    if fmt == "docx":
        if numbering == "single_page":
            warnings.append("No explicit page breaks found; the whole document is treated as page 1.")
        else:
            warnings.append("DOCX page numbers follow explicit page breaks only and may differ "
                            "from Word's rendered pagination.")

    doc = IngestedDocument(
        filename=name,
        file_format=fmt,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        page_numbering=numbering,
        pages=pages,
        warnings=warnings,
    )
    # Log metadata only: never log document text (financial data).
    logger.info("Ingested %s: %d page(s), quality=%.2f, %d warning(s)",
                name, doc.page_count, doc.text_quality, len(warnings))
    return doc
