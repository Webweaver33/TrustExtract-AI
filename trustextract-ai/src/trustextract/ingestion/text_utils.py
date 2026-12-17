"""Small, dependency-free text helpers used by all document readers."""

from __future__ import annotations

import re

# A page needs at least this many non-whitespace characters to count as usable.
MIN_USABLE_CHARS = 20
# If more than this share of characters is replacement/private-use junk,
# the page is treated as garbled (broken font encoding).
GARBLED_RATIO_THRESHOLD = 0.02

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TRAILING_WS_RE = re.compile(r"[ \t]+\n")
_BLANK_RUN_RE = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """Light, meaning-preserving cleanup.

    Deliberately does NOT change digits, punctuation, currency symbols or case:
    evidence quotes must stay as close to the source as possible.
    """
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    text = _CONTROL_RE.sub("", text)
    text = _TRAILING_WS_RE.sub("\n", text)
    text = _BLANK_RUN_RE.sub("\n\n", text)
    return text.strip()


def count_meaningful_chars(text: str) -> int:
    return sum(1 for ch in text if not ch.isspace())


def garbled_ratio(text: str) -> float:
    total = count_meaningful_chars(text)
    if total == 0:
        return 0.0
    bad = sum(1 for ch in text if ch == "\ufffd" or "\ue000" <= ch <= "\uf8ff")
    return bad / total
