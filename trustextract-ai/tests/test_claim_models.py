import pytest
from pydantic import ValidationError

from trustextract.schemas import ExtractedClaim, LLMClaim

GOOD_EV = {"quote": "Gross income: $85,000.00", "page": 1}


def test_valid_scalar_claim():
    c = LLMClaim.model_validate({"field": "gross_income", "item_label": None,
                                 "value": " $85,000.00 ", "evidence": GOOD_EV})
    assert c.value == "$85,000.00"
    assert c.evidence.page == 1


def test_missing_value_is_allowed_without_evidence():
    c = LLMClaim.model_validate({"field": "refund_amount", "value": None, "evidence": None})
    assert c.value is None


def test_value_without_evidence_is_accepted_here_and_left_for_the_verifier():
    c = LLMClaim.model_validate({"field": "gross_income", "value": "$1.00"})
    assert c.evidence is None  # Stage 5 marks this UNSUPPORTED


def test_unknown_field_rejected():
    with pytest.raises(ValidationError) as exc:
        LLMClaim.model_validate({"field": "crypto_gains", "value": "$9"})
    assert "unknown field" in str(exc.value)


def test_extra_keys_rejected_at_claim_and_evidence_level():
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1", "confidence": 0.9})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "x", "page": 1, "note": "hi"}})


def test_no_type_coercion():
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": 85000})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "q", "page": "1"}})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "q", "page": True}})


def test_empty_strings_and_bad_pages_rejected():
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "   "})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "  ", "page": 1}})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "q", "page": 0}})


def test_oversized_values_rejected():
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "9" * 500})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1",
                                 "evidence": {"quote": "q" * 600, "page": 1}})


def test_list_fields_require_item_label_and_scalars_forbid_it():
    LLMClaim.model_validate({"field": "deductions", "item_label": "Student loan interest",
                             "value": "$2,500.00", "evidence": GOOD_EV})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "deductions", "value": "$2,500.00"})
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "item_label": "x", "value": "$1"})


def test_llm_cannot_supply_claim_id():
    with pytest.raises(ValidationError):
        LLMClaim.model_validate({"field": "gross_income", "value": "$1", "claim_id": "C999"})


def test_extracted_claim_properties():
    c = ExtractedClaim(claim_id="C001", field="gross_income", value=None)
    assert c.is_missing and c.spec.name == "gross_income"
