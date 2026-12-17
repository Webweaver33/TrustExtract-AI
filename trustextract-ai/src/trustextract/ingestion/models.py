"""Data models produced by document ingestion."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .text_utils import MIN_USABLE_CHARS, count_meaningful_chars

FLAG_NO_TEXT_LAYER = "no_text_layer"      # images present, no text (likely scanned)
FLAG_LOW_TEXT = "low_text"                # almost no text (blank page)
FLAG_GARBLED = "garbled_text"             # broken font encoding / junk characters
FLAG_EXTRACTION_ERROR = "extraction_error"

UNUSABLE_FLAGS = frozenset({FLAG_GARBLED, FLAG_EXTRACTION_ERROR})


class PageText(BaseModel):
    """Text of one page (PDF page, or a DOCX 'page' split on explicit breaks)."""

    model_config = ConfigDict(extra="forbid")

    page_number: int = Field(ge=1)
    text: str
    has_images: bool = False
    flags: List[str] = Field(default_factory=list)

    @property
    def char_count(self) -> int:
        return count_meaningful_chars(self.text)

    @property
    def is_usable(self) -> bool:
        return self.char_count >= MIN_USABLE_CHARS and not (set(self.flags) & UNUSABLE_FLAGS)


class IngestedDocument(BaseModel):
    """A parsed document with per-page text and quality information."""

    model_config = ConfigDict(extra="forbid")

    filename: str
    file_format: Literal["pdf", "docx"]
    sha256: str
    size_bytes: int
    page_numbering: Literal["physical", "explicit_breaks", "single_page"]
    pages: List[PageText]
    warnings: List[str] = Field(default_factory=list)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def total_chars(self) -> int:
        return sum(p.char_count for p in self.pages)

    @property
    def unusable_pages(self) -> List[int]:
        return [p.page_number for p in self.pages if not p.is_usable]

    @property
    def text_quality(self) -> float:
        """Share of pages with usable text (0 to 1). Feeds the confidence score later."""
        if not self.pages:
            return 0.0
        return round(sum(1 for p in self.pages if p.is_usable) / len(self.pages), 4)

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)

    def get_page(self, page_number: int) -> Optional[PageText]:
        for page in self.pages:
            if page.page_number == page_number:
                return page
        return None

    def text_for_llm(self) -> str:
        """Text with explicit page markers, so the model can cite page numbers."""
        return "\n\n".join(f"[[PAGE {p.page_number}]]\n{p.text}" for p in self.pages)

    def summary(self) -> Dict[str, Any]:
        """Metadata only (no document text), safe for audit logs."""
        return {
            "filename": self.filename,
            "file_format": self.file_format,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "page_count": self.page_count,
            "page_numbering": self.page_numbering,
            "text_quality": self.text_quality,
            "unusable_pages": self.unusable_pages,
            "page_flags": {str(p.page_number): p.flags for p in self.pages if p.flags},
            "warnings": list(self.warnings),
        }
