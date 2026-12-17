"""Orchestrates one extraction: prompt -> provider -> strict parse -> claims."""

from typing import List, Optional, Set, Tuple

from ..exceptions import ExtractionError, SchemaValidationError
from ..ingestion.models import IngestedDocument
from ..logging_setup import get_logger
from ..schemas.fields import SCALAR_FIELDS
from ..schemas.models import ExtractedClaim, ExtractionResult, LLMClaim
from .base import LLMProvider
from .parsing import parse_llm_response
from .prompts import SYSTEM_PROMPT, build_user_prompt

logger = get_logger(__name__)

DEFAULT_MAX_DOC_CHARS = 300_000


class Extractor:
    def __init__(self, provider: LLMProvider, max_retries: int = 1,
                 max_doc_chars: int = DEFAULT_MAX_DOC_CHARS):
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        self.provider = provider
        self.max_retries = max_retries
        self.max_doc_chars = max_doc_chars

    def extract(self, doc: IngestedDocument) -> ExtractionResult:
        document_text = doc.text_for_llm()
        if len(document_text) > self.max_doc_chars:
            raise ExtractionError(
                f"The document text ({len(document_text)} characters) exceeds the "
                f"single-pass limit of {self.max_doc_chars}."
            )

        correction: Optional[str] = None
        attempts = 0
        while True:
            attempts += 1
            user_prompt = build_user_prompt(document_text, correction)
            raw = self.provider.complete(SYSTEM_PROMPT, user_prompt)
            try:
                valid, rejected = parse_llm_response(raw)
                break
            except SchemaValidationError as exc:
                logger.warning("Attempt %d returned an invalid reply: %s", attempts, exc)
                if attempts > self.max_retries:
                    raise SchemaValidationError(
                        f"The model's reply was invalid after {attempts} attempt(s): {exc}"
                    ) from exc
                correction = str(exc)

        claims, omitted = self._finalize(valid)
        logger.info("Extraction by %s: %d claim(s), %d rejected, %d omitted field(s)",
                    self.provider.name, len(claims), len(rejected), len(omitted))
        return ExtractionResult(
            provider=self.provider.name,
            model=self.provider.model,
            attempts=attempts,
            claims=claims,
            rejected=rejected,
            omitted_fields=omitted,
            raw_response=raw,
        )

    @staticmethod
    def _finalize(valid: List[LLMClaim]) -> Tuple[List[ExtractedClaim], List[str]]:
        seen: Set[tuple] = set()
        unique: List[LLMClaim] = []
        for claim in valid:
            key = (claim.field, claim.item_label, claim.value,
                   claim.evidence.quote if claim.evidence else None,
                   claim.evidence.page if claim.evidence else None)
            if key not in seen:
                seen.add(key)
                unique.append(claim)

        present = {c.field for c in unique}
        omitted = [s.name for s in SCALAR_FIELDS if s.name not in present]

        claims: List[ExtractedClaim] = []
        for claim in unique:
            claims.append(ExtractedClaim(claim_id=f"C{len(claims) + 1:03d}", **claim.model_dump()))
        # A field the model never mentioned is recorded as an explicit "missing" claim.
        for name in omitted:
            claims.append(ExtractedClaim(claim_id=f"C{len(claims) + 1:03d}", field=name,
                                         item_label=None, value=None, evidence=None))
        return claims, omitted
