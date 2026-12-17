"""Project-wide exception hierarchy.

Every error raised deliberately by TrustExtract derives from TrustExtractError,
so callers (e.g. the UI) can catch one base class and show a clear message.
"""


class TrustExtractError(Exception):
    """Base class for all TrustExtract errors."""


class ConfigurationError(TrustExtractError):
    """Invalid or missing configuration (bad env var, missing API key)."""


class DocumentError(TrustExtractError):
    """Base class for document ingestion problems."""


class UnsupportedFormatError(DocumentError):
    """The file type is not supported (only PDF and DOCX are)."""


class MalformedDocumentError(DocumentError):
    """The file is corrupt, empty, encrypted, or cannot be parsed."""


class ScannedDocumentError(DocumentError):
    """The document has no usable text layer (likely scanned; OCR unsupported)."""


class ExtractionError(TrustExtractError):
    """The LLM call failed or returned unusable output."""


class SchemaValidationError(ExtractionError):
    """LLM output did not conform to the strict extraction schema."""


class ReviewError(TrustExtractError):
    """Invalid human review action."""


class DocumentTooLargeError(DocumentError):
    """The file exceeds the configured size or page limit."""
