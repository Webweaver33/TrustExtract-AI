"""Shared page construction: cleaning plus quality flags."""

from typing import Iterable

from .models import (
    FLAG_EXTRACTION_ERROR,
    FLAG_GARBLED,
    FLAG_LOW_TEXT,
    FLAG_NO_TEXT_LAYER,
    PageText,
)
from .text_utils import (
    GARBLED_RATIO_THRESHOLD,
    MIN_USABLE_CHARS,
    clean_text,
    count_meaningful_chars,
    garbled_ratio,
)


def build_page(page_number: int, raw_text: str, has_images: bool = False,
               extra_flags: Iterable[str] = ()) -> PageText:
    flags = list(extra_flags)
    text = clean_text(raw_text)
    if FLAG_EXTRACTION_ERROR in flags:
        return PageText(page_number=page_number, text=text, has_images=has_images, flags=flags)
    if garbled_ratio(text) > GARBLED_RATIO_THRESHOLD:
        flags.append(FLAG_GARBLED)
    elif count_meaningful_chars(text) < MIN_USABLE_CHARS:
        flags.append(FLAG_NO_TEXT_LAYER if has_images else FLAG_LOW_TEXT)
    return PageText(page_number=page_number, text=text, has_images=has_images, flags=flags)
