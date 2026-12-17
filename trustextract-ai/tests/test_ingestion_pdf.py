import pytest

from doc_factory import (
    make_encrypted_pdf,
    make_mixed_pdf,
    make_pdf,
    make_scanned_pdf,
)
from trustextract.exceptions import (
    DocumentTooLargeError,
    MalformedDocumentError,
    ScannedDocumentError,
)
from trustextract.ingestion import load_document

LINE = "Annual income statement figures for the tax year"


def test_pdf_pages_and_page_references():
    data = make_pdf([
        [LINE, "Page one marker ALPHA"],
        [LINE, "Page two marker BRAVO"],
        [LINE, "Page three marker CHARLIE"],
    ])
    doc = load_document(data, "report.pdf")
    assert doc.file_format == "pdf"
    assert doc.page_numbering == "physical"
    assert doc.page_count == 3
    assert "ALPHA" in doc.get_page(1).text
    assert "BRAVO" in doc.get_page(2).text
    assert "CHARLIE" in doc.get_page(3).text
    assert doc.get_page(9) is None
    assert doc.text_quality == 1.0
    assert doc.warnings == []


def test_pdf_label_and_value_stay_on_same_line():
    data = make_pdf([[LINE, ("Gross income:", "$85,000.00"), ("Tax withheld:", "$12,750.00")]])
    doc = load_document(data, "t.pdf")
    lines = doc.get_page(1).text.splitlines()
    assert any("Gross income:" in l and "$85,000.00" in l for l in lines)
    assert any("Tax withheld:" in l and "$12,750.00" in l for l in lines)


def test_pdf_text_for_llm_has_page_markers():
    data = make_pdf([[LINE, "first"], [LINE, "second"]])
    text = load_document(data, "t.pdf").text_for_llm()
    assert "[[PAGE 1]]" in text and "[[PAGE 2]]" in text


def test_scanned_pdf_rejected_clearly():
    with pytest.raises(ScannedDocumentError) as exc:
        load_document(make_scanned_pdf(2), "scan.pdf")
    assert "scanned" in str(exc.value).lower()


def test_partially_scanned_pdf_loads_with_warning():
    data = make_mixed_pdf([LINE, "Gross income: $85,000.00"])
    doc = load_document(data, "mixed.pdf")
    assert doc.page_count == 2
    assert doc.get_page(1).is_usable
    assert "no_text_layer" in doc.get_page(2).flags
    assert doc.unusable_pages == [2]
    assert doc.text_quality == 0.5
    assert any("[2]" in w and "scanned" in w for w in doc.warnings)


def test_blank_middle_page_is_flagged():
    data = make_pdf([[LINE, "first page content"], [], [LINE, "third page content"]])
    doc = load_document(data, "t.pdf")
    assert doc.get_page(2).flags == ["low_text"]
    assert round(doc.text_quality, 2) == 0.67
    assert any("[2]" in w for w in doc.warnings)


def test_pdf_with_no_text_and_no_images_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(make_pdf([[]]), "blank.pdf")
    assert "no extractable text" in str(exc.value)


def test_encrypted_pdf_rejected():
    with pytest.raises(MalformedDocumentError) as exc:
        load_document(make_encrypted_pdf(), "locked.pdf")
    assert "password" in str(exc.value).lower()


def test_corrupt_pdf_rejected():
    with pytest.raises(MalformedDocumentError):
        load_document(b"%PDF-1.4\n" + b"\x00\x01garbage" * 50, "bad.pdf")


def test_pdf_page_limit():
    data = make_pdf([[LINE]] * 3)
    with pytest.raises(DocumentTooLargeError):
        load_document(data, "long.pdf", max_pages=2)
