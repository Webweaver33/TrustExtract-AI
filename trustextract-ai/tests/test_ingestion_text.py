from trustextract.exceptions import (
    DocumentError,
    DocumentTooLargeError,
)
from trustextract.ingestion.models import (
    FLAG_EXTRACTION_ERROR,
    FLAG_GARBLED,
    FLAG_LOW_TEXT,
    FLAG_NO_TEXT_LAYER,
)
from trustextract.ingestion.pages import build_page
from trustextract.ingestion.text_utils import (
    clean_text,
    count_meaningful_chars,
    garbled_ratio,
)


def test_clean_text_normalizes_whitespace_but_keeps_content():
    raw = "Line one  \r\nLine\u00a0two\x00\r\n\r\n\r\n\r\nLine three\u200b"
    assert clean_text(raw) == "Line one\nLine two\n\nLine three"


def test_clean_text_never_alters_numbers_or_symbols():
    raw = "Tax: $1,234.50 (12.5%) \u20b912,34,567"
    assert clean_text(raw) == raw


def test_clean_text_empty():
    assert clean_text("") == ""
    assert clean_text(None) == ""


def test_count_and_garbled_ratio():
    assert count_meaningful_chars(" a b\n c ") == 3
    assert garbled_ratio("") == 0.0
    assert garbled_ratio("abcd\ufffd") == 0.2
    assert garbled_ratio("ab\ue001") > 0.3  # private-use chars count as junk


def test_build_page_flags():
    ok = build_page(1, "Gross income: $85,000.00 for the year")
    assert ok.flags == [] and ok.is_usable

    blank = build_page(2, "hi")
    assert blank.flags == [FLAG_LOW_TEXT] and not blank.is_usable

    scanned = build_page(3, "", has_images=True)
    assert scanned.flags == [FLAG_NO_TEXT_LAYER]

    garbled = build_page(4, "\ufffd" * 5 + "abcdefghijklmnopqrstuvwxyz")
    assert garbled.flags == [FLAG_GARBLED] and not garbled.is_usable

    err = build_page(5, "", False, [FLAG_EXTRACTION_ERROR])
    assert err.flags == [FLAG_EXTRACTION_ERROR]


def test_new_exception_hierarchy():
    assert issubclass(DocumentTooLargeError, DocumentError)
