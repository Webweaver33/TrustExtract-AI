import io

import pytest
from docx import Document

from doc_factory import (
    docx_bytes,
    png_bytes,
    simple_docx,
    zip_without_document_xml,
)
from trustextract.exceptions import (
    DocumentTooLargeError,
    MalformedDocumentError,
    ScannedDocumentError,
)
from trustextract.ingestion import docx_reader, load_document

LINE = "Annual income statement figures for the tax year"


def test_docx_basic_paragraphs():
    doc = load_document(simple_docx([LINE, "Gross income: $85,000.00"]), "t.docx")
    assert doc.file_format == "docx"
    assert doc.page_count == 1
    assert doc.page_numbering == "single_page"
    assert "Gross income: $85,000.00" in doc.get_page(1).text
    assert any("page 1" in w for w in doc.warnings)


def test_docx_explicit_page_breaks_create_pages():
    d = Document()
    d.add_paragraph(LINE + " ALPHA")
    d.add_page_break()
    d.add_paragraph(LINE + " BRAVO")
    d.add_page_break()
    d.add_paragraph(LINE + " CHARLIE")
    doc = load_document(docx_bytes(d), "t.docx")
    assert doc.page_count == 3
    assert doc.page_numbering == "explicit_breaks"
    assert "ALPHA" in doc.get_page(1).text and "ALPHA" not in doc.get_page(2).text
    assert "BRAVO" in doc.get_page(2).text
    assert "CHARLIE" in doc.get_page(3).text


def test_docx_page_break_before_paragraph_property():
    d = Document()
    first = d.add_paragraph(LINE + " ALPHA")
    first.paragraph_format.page_break_before = True  # no content yet: no empty page
    second = d.add_paragraph(LINE + " BRAVO")
    second.paragraph_format.page_break_before = True
    doc = load_document(docx_bytes(d), "t.docx")
    assert doc.page_count == 2
    assert "BRAVO" in doc.get_page(2).text


def test_docx_trailing_page_break_does_not_add_empty_page():
    d = Document()
    d.add_paragraph(LINE)
    d.add_page_break()
    doc = load_document(docx_bytes(d), "t.docx")
    assert doc.page_count == 1


def test_docx_table_rows_keep_label_and_value_together():
    d = Document()
    d.add_paragraph(LINE)
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "Gross income"
    t.cell(0, 1).text = "$85,000.00"
    t.cell(1, 0).text = "Tax withheld"
    t.cell(1, 1).text = "$12,750.00"
    doc = load_document(docx_bytes(d), "t.docx")
    lines = doc.get_page(1).text.splitlines()
    assert "Gross income | $85,000.00" in lines
    assert "Tax withheld | $12,750.00" in lines


def test_docx_merged_cells_not_duplicated():
    d = Document()
    d.add_paragraph(LINE)
    t = d.add_table(rows=2, cols=3)
    t.cell(0, 0).merge(t.cell(0, 1)).text = "Merged Header"
    t.cell(0, 2).text = "Total"
    t.cell(1, 0).text = "Alpha"
    t.cell(1, 1).text = "Bravo"
    t.cell(1, 2).text = "Charlie"
    doc = load_document(docx_bytes(d), "t.docx")
    text = doc.get_page(1).text
    assert text.count("Merged Header") == 1
    assert "Merged Header | Total" in text


def test_docx_body_order_is_preserved():
    d = Document()
    d.add_paragraph("BEFORE the table with enough text")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Row"
    t.cell(0, 1).text = "Value"
    d.add_paragraph("AFTER the table with enough text")
    text = load_document(docx_bytes(d), "t.docx").get_page(1).text
    assert text.index("BEFORE") < text.index("Row | Value") < text.index("AFTER")


def test_docx_empty_document_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(docx_bytes(Document()), "empty.docx")
    assert "no extractable text" in str(exc.value)


def test_docx_image_only_treated_as_scanned():
    d = Document()
    d.add_picture(io.BytesIO(png_bytes()))
    with pytest.raises(ScannedDocumentError):
        load_document(docx_bytes(d), "scan.docx")


def test_docx_corrupt_zip_rejected():
    with pytest.raises(MalformedDocumentError):
        load_document(b"PK\x03\x04" + b"garbage" * 40, "bad.docx")


def test_zip_that_is_not_word_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(zip_without_document_xml(), "fake.docx")
    assert "not a Word document" in str(exc.value)


def test_docx_zip_bomb_guard(monkeypatch):
    monkeypatch.setattr(docx_reader, "MAX_UNCOMPRESSED_BYTES", 10)
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(simple_docx([LINE]), "t.docx")
    assert "unreasonable" in str(exc.value)


def test_docx_page_limit():
    d = Document()
    for i in range(3):
        d.add_paragraph(f"{LINE} {i}")
        if i < 2:
            d.add_page_break()
    with pytest.raises(DocumentTooLargeError):
        load_document(docx_bytes(d), "t.docx", max_pages=2)
