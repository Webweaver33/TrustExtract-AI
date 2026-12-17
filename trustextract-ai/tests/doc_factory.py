"""Builders for in-memory test documents (no files on disk needed)."""

import io
import zipfile

import pymupdf
from docx import Document


def make_pdf(pages) -> bytes:
    """pages: list of pages; each page is a list of lines.
    A line is a string, or a (label, value) tuple placed in two columns on one row."""
    doc = pymupdf.open()
    for lines in pages:
        page = doc.new_page()
        y = 72
        for item in lines:
            if isinstance(item, tuple):
                page.insert_text((72, y), item[0], fontsize=11)
                page.insert_text((380, y), item[1], fontsize=11)
            else:
                page.insert_text((72, y), item, fontsize=11)
            y += 18
    data = doc.tobytes()
    doc.close()
    return data


def _pixmap():
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 120), False)
    pix.clear_with(200)
    return pix


def png_bytes() -> bytes:
    return _pixmap().tobytes("png")


def make_scanned_pdf(n_pages: int = 1) -> bytes:
    pix = _pixmap()
    doc = pymupdf.open()
    for _ in range(n_pages):
        page = doc.new_page()
        page.insert_image(page.rect, pixmap=pix)
    data = doc.tobytes()
    doc.close()
    return data


def make_mixed_pdf(text_lines) -> bytes:
    """Page 1 has text, page 2 is an image only."""
    pix = _pixmap()
    doc = pymupdf.open()
    p1 = doc.new_page()
    y = 72
    for line in text_lines:
        p1.insert_text((72, y), line, fontsize=11)
        y += 18
    p2 = doc.new_page()
    p2.insert_image(p2.rect, pixmap=pix)
    data = doc.tobytes()
    doc.close()
    return data


def make_encrypted_pdf(text: str = "Confidential tax summary for the year") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                       user_pw="secret", owner_pw="owner")
    doc.close()
    return data


def docx_bytes(document) -> bytes:
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def simple_docx(paragraphs) -> bytes:
    d = Document()
    for text in paragraphs:
        d.add_paragraph(text)
    return docx_bytes(d)


def zip_without_document_xml() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "not a word document")
    return buf.getvalue()


SAMPLE_RETURN_LINES = [
    "Individual Tax Return Summary",
    ("Taxpayer name:", "Jane Q. Public"),
    ("Tax year:", "2025"),
    "Income",
    ("Gross income:", "$85,000.00"),
    "Deductions",
    ("Student loan interest:", "$2,500.00"),
    ("Home office:", "$1,800.00"),
    ("Total deductions:", "$4,300.00"),
    "Tax",
    ("Taxable income:", "$80,700.00"),
    ("Effective tax rate:", "15.2%"),
    ("Tax withheld:", "$12,750.00"),
    ("Total tax liability:", "$12,266.40"),
    ("Filing date:", "March 15, 2026"),
    "Liabilities",
    ("Outstanding state tax:", "$640.00"),
]


def sample_return_pdf() -> bytes:
    """A one-page synthetic return. refund_amount, amount_due, due_date are absent on purpose."""
    return make_pdf([SAMPLE_RETURN_LINES])
