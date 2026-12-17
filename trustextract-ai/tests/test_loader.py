import hashlib
import io

import pytest

from doc_factory import make_pdf, simple_docx
from trustextract.exceptions import (
    DocumentError,
    DocumentTooLargeError,
    MalformedDocumentError,
    UnsupportedFormatError,
)
from trustextract.ingestion import load_document

LINE = "Annual income statement figures for the tax year"
PDF = make_pdf([[LINE, "Gross income: $85,000.00"]])
DOCX = simple_docx([LINE, "Gross income: $85,000.00"])


def test_load_from_path(tmp_path):
    p = tmp_path / "return.pdf"
    p.write_bytes(PDF)
    doc = load_document(p)
    assert doc.filename == "return.pdf"
    assert doc.sha256 == hashlib.sha256(PDF).hexdigest()
    assert doc.size_bytes == len(PDF)
    assert load_document(str(p)).filename == "return.pdf"


def test_load_from_bytes_requires_filename():
    with pytest.raises(DocumentError):
        load_document(PDF)
    assert load_document(PDF, "x.pdf").page_count == 1


def test_load_from_file_like_object_uses_its_name():
    buf = io.BytesIO(DOCX)
    buf.name = "upload.docx"
    assert load_document(buf).file_format == "docx"


def test_text_mode_file_object_rejected():
    with pytest.raises(DocumentError):
        load_document(io.StringIO("hello"), "a.pdf")


def test_extension_is_case_insensitive():
    assert load_document(PDF, "REPORT.PDF").file_format == "pdf"


def test_directory_parts_stripped_from_filename():
    doc = load_document(PDF, "..\\..\\secret/evil.pdf")
    assert doc.filename == "evil.pdf"


@pytest.mark.parametrize("name", ["notes.txt", "old.doc", "photo.png", "book.xlsx", "noext", "a.exe"])
def test_unsupported_formats_reported_clearly(name):
    with pytest.raises(UnsupportedFormatError) as exc:
        load_document(b"data", name)
    assert "Supported types: .pdf, .docx" in str(exc.value)


def test_legacy_doc_gets_a_helpful_hint():
    with pytest.raises(UnsupportedFormatError) as exc:
        load_document(b"data", "old.doc")
    assert ".docx" in str(exc.value)


def test_missing_file():
    with pytest.raises(DocumentError) as exc:
        load_document("C:/definitely/not/here.pdf")
    assert "not found" in str(exc.value).lower()


def test_unsupported_input_type():
    with pytest.raises(DocumentError):
        load_document(12345, "a.pdf")


def test_empty_file_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(b"", "empty.pdf")
    assert "empty" in str(exc.value)


def test_size_limit_for_bytes_and_paths(tmp_path):
    with pytest.raises(DocumentTooLargeError):
        load_document(PDF, "big.pdf", max_bytes=100)
    p = tmp_path / "big.pdf"
    p.write_bytes(PDF)
    with pytest.raises(DocumentTooLargeError):
        load_document(p, max_bytes=100)
    buf = io.BytesIO(PDF)
    buf.name = "big.pdf"
    with pytest.raises(DocumentTooLargeError):
        load_document(buf, max_bytes=100)


def test_extension_content_mismatch_rejected():
    with pytest.raises(MalformedDocumentError):
        load_document(DOCX, "really_a_docx.pdf")
    with pytest.raises(MalformedDocumentError):
        load_document(PDF, "really_a_pdf.docx")
    with pytest.raises(MalformedDocumentError):
        load_document(b"just some text, not a pdf", "fake.pdf")


def test_legacy_ole_file_named_docx_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(b"\xd0\xcf\x11\xe0" + b"\x00" * 100, "old.docx")
    assert "legacy" in str(exc.value).lower() or "password" in str(exc.value).lower()


def test_summary_contains_no_document_text():
    doc = load_document(PDF, "t.pdf")
    summary = doc.summary()
    assert summary["page_count"] == 1
    assert "85,000" not in str(summary)
    assert summary["sha256"] == doc.sha256
