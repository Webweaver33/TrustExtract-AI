"""Layer 2 schemas and field registry."""

from .fields import (
    FIELD_REGISTRY,
    LIST_FIELDS,
    SCALAR_FIELDS,
    FieldSpec,
    FieldType,
    alias_index,
    get_field,
    is_known_field,
)
from .models import (
    Evidence,
    ExtractedClaim,
    ExtractionResult,
    LLMClaim,
    RejectedClaim,
)

__all__ = [
    "FIELD_REGISTRY", "LIST_FIELDS", "SCALAR_FIELDS", "FieldSpec", "FieldType",
    "alias_index", "get_field", "is_known_field",
    "Evidence", "ExtractedClaim", "ExtractionResult", "LLMClaim", "RejectedClaim",
]
