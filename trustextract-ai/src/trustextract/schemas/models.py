"""Strict Pydantic models for LLM output.

Strictness rules:
- unknown keys are rejected (extra="forbid")
- value/quote/page must have the exact JSON type (no number->string coercion)
- the field name must exist in the registry
- list fields need an item_label; scalar fields must not have one
- value=None means "not present in the document" (never a guess)
"""

from typing import Any, List, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

from .fields import FieldSpec, get_field, is_known_field

MAX_QUOTE_CHARS = 500
MAX_VALUE_CHARS = 200
MAX_LABEL_CHARS = 200


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote: StrictStr = Field(max_length=MAX_QUOTE_CHARS)
    page: StrictInt = Field(ge=1)

    @field_validator("quote")
    @classmethod
    def _quote_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("quote must not be empty")
        return v


class LLMClaim(BaseModel):
    """One claim exactly as the LLM must return it."""

    model_config = ConfigDict(extra="forbid")

    field: StrictStr
    item_label: Optional[StrictStr] = Field(default=None, max_length=MAX_LABEL_CHARS)
    value: Optional[StrictStr] = Field(default=None, max_length=MAX_VALUE_CHARS)
    evidence: Optional[Evidence] = None

    @field_validator("field")
    @classmethod
    def _known_field(cls, v: str) -> str:
        if not is_known_field(v):
            raise ValueError(f"unknown field '{v}'")
        return v

    @field_validator("value", "item_label")
    @classmethod
    def _strip_not_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("must not be an empty string (use null for missing)")
        return v

    @model_validator(mode="after")
    def _list_vs_scalar(self) -> "LLMClaim":
        spec = get_field(self.field)
        if spec.is_list and self.item_label is None:
            raise ValueError(f"'{self.field}' claims require an item_label")
        if not spec.is_list and self.item_label is not None:
            raise ValueError(f"'{self.field}' is a scalar field and must not have an item_label")
        return self


class ExtractedClaim(LLMClaim):
    """A validated claim with a stable ID assigned by our code (never by the LLM)."""

    claim_id: str

    @property
    def spec(self) -> FieldSpec:
        return get_field(self.field)

    @property
    def is_missing(self) -> bool:
        """True when the model says the document does not contain this field."""
        return self.value is None


class RejectedClaim(BaseModel):
    """A claim that failed schema validation. Kept for the audit trail, never used."""

    model_config = ConfigDict(extra="forbid")

    index: int
    reason: str
    raw: Any = None


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    attempts: int
    claims: List[ExtractedClaim]
    rejected: List[RejectedClaim] = Field(default_factory=list)
    omitted_fields: List[str] = Field(default_factory=list)
    raw_response: str = ""
