"""Layer 1: document ingestion."""

from .loader import DEFAULT_MAX_BYTES, DEFAULT_MAX_PAGES, SUPPORTED_EXTENSIONS, load_document
from .models import IngestedDocument, PageText

__all__ = [
    "load_document",
    "IngestedDocument",
    "PageText",
    "DEFAULT_MAX_BYTES",
    "DEFAULT_MAX_PAGES",
    "SUPPORTED_EXTENSIONS",
]
