"""Strict parsing of raw LLM text into validated claims."""

import json
import re
from typing import List, Tuple

from pydantic import ValidationError

from ..exceptions import SchemaValidationError
from ..schemas.models import LLMClaim, RejectedClaim

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n(.*?)\n?```$", re.DOTALL | re.IGNORECASE)


def _strip_fence(text: str) -> str:
    t = text.strip()
    m = _FENCE_RE.match(t)
    return m.group(1).strip() if m else t


def _describe(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "claim"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)


def parse_llm_response(text: str) -> Tuple[List[LLMClaim], List[RejectedClaim]]:
    """Return (valid claims, rejected claims).

    Structural problems (not JSON, wrong top-level shape) raise SchemaValidationError.
    A single bad claim is rejected on its own and does not discard the others.
    """
    if not isinstance(text, str) or not text.strip():
        raise SchemaValidationError("The model returned an empty reply.")
    try:
        payload = json.loads(_strip_fence(text))
    except json.JSONDecodeError as exc:
        raise SchemaValidationError(f"The reply is not valid JSON ({exc.msg}).") from exc

    if not isinstance(payload, dict):
        raise SchemaValidationError("The reply must be a JSON object.")
    extra = set(payload) - {"claims"}
    if extra:
        raise SchemaValidationError(f"Unexpected top-level keys: {sorted(extra)}.")
    items = payload.get("claims")
    if not isinstance(items, list):
        raise SchemaValidationError('The reply must contain a "claims" list.')

    valid: List[LLMClaim] = []
    rejected: List[RejectedClaim] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            rejected.append(RejectedClaim(index=index, reason="claim is not a JSON object", raw=item))
            continue
        try:
            valid.append(LLMClaim.model_validate(item))
        except ValidationError as exc:
            rejected.append(RejectedClaim(index=index, reason=_describe(exc), raw=item))
    return valid, rejected
