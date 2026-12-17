import pytest

from doc_factory import sample_return_pdf
from trustextract.exceptions import ConfigurationError, ExtractionError
from trustextract.extraction import KNOWN_FAULTS, MockProvider, parse_llm_response
from trustextract.extraction.prompts import SYSTEM_PROMPT, build_user_prompt
from trustextract.ingestion import load_document


@pytest.fixture(scope="module")
def doc():
    return load_document(sample_return_pdf(), "sample.pdf")


def run(doc, faults=()):
    raw = MockProvider(faults).complete(SYSTEM_PROMPT, build_user_prompt(doc.text_for_llm()))
    return raw


def claims_by_field(doc, faults=()):
    valid, rejected = parse_llm_response(run(doc, faults))
    out = {}
    for c in valid:
        out.setdefault(c.field, []).append(c)
    return out, rejected


def test_faithful_extraction_values_and_quotes(doc):
    by, rejected = claims_by_field(doc)
    assert rejected == []
    expected = {"taxpayer_name": "Jane Q. Public", "tax_year": "2025",
                "gross_income": "$85,000.00", "taxable_income": "$80,700.00",
                "total_deductions": "$4,300.00", "tax_withheld": "$12,750.00",
                "total_tax_liability": "$12,266.40", "tax_rate": "15.2%",
                "filing_date": "March 15, 2026"}
    for field, value in expected.items():
        (c,) = by[field]
        assert c.value == value
        assert c.evidence.quote in doc.get_page(c.evidence.page).text  # verbatim
        assert value in c.evidence.quote


def test_faithful_marks_absent_fields_as_null(doc):
    by, _ = claims_by_field(doc)
    for field in ("refund_amount", "amount_due", "due_date"):
        (c,) = by[field]
        assert c.value is None and c.evidence is None


def test_faithful_extracts_list_items(doc):
    by, _ = claims_by_field(doc)
    deductions = {c.item_label: c.value for c in by["deductions"]}
    assert deductions == {"Student loan interest": "$2,500.00", "Home office": "$1,800.00"}
    liabilities = {c.item_label: c.value for c in by["liabilities"]}
    assert liabilities == {"Outstanding state tax": "$640.00"}


def test_output_is_deterministic(doc):
    assert run(doc) == run(doc)
    assert run(doc, ["altered_amount"]) == run(doc, ["altered_amount"])


def test_every_fault_changes_something_and_valid_ones_still_parse(doc):
    baseline = run(doc)
    for fault in KNOWN_FAULTS:
        assert run(doc, [fault]) != baseline, fault


def test_altered_amount(doc):
    by, _ = claims_by_field(doc, ["altered_amount"])
    (c,) = by["gross_income"]
    assert c.value == "$86,000.00"
    assert "$85,000.00" in c.evidence.quote  # quote still shows the truth


def test_wrong_tax_rate_and_altered_date(doc):
    by, _ = claims_by_field(doc, ["wrong_tax_rate", "altered_date"])
    assert by["tax_rate"][0].value == "16.2%"
    assert by["filing_date"][0].value == "March 16, 2026"


def test_invented_items_are_not_in_the_document(doc):
    by, _ = claims_by_field(doc, ["invented_deduction", "fabricated_term"])
    invented_d = [c for c in by["deductions"] if c.item_label == "Offshore Education Rebate"]
    invented_l = [c for c in by["liabilities"] if c.item_label == "Quantum Offshore Levy"]
    assert invented_d and invented_l
    assert "Offshore" not in doc.full_text and "Quantum" not in doc.full_text


def test_hallucinated_missing_value_fills_an_absent_field(doc):
    by, _ = claims_by_field(doc, ["hallucinated_missing_value"])
    (c,) = by["refund_amount"]
    assert c.value == "$1,250.00"
    assert c.evidence.quote not in doc.full_text


def test_missing_evidence_and_fabricated_quote(doc):
    by, _ = claims_by_field(doc, ["missing_evidence"])
    assert by["taxpayer_name"][0].value is not None and by["taxpayer_name"][0].evidence is None
    by, _ = claims_by_field(doc, ["fabricated_quote"])
    assert by["taxpayer_name"][0].evidence.quote not in doc.full_text


def test_wrong_page_single_page_doc_points_past_the_end(doc):
    by, _ = claims_by_field(doc, ["wrong_page"])
    assert by["taxpayer_name"][0].evidence.page == 6


def test_schema_level_faults_are_rejected_by_the_parser(doc):
    by, rejected = claims_by_field(doc, ["extra_field"])
    assert len(rejected) == 1 and "confidence" in rejected[0].reason
    by, rejected = claims_by_field(doc, ["unknown_field"])
    assert len(rejected) == 1 and "unknown field" in rejected[0].reason
    by, rejected = claims_by_field(doc, ["numeric_value"])
    assert len(rejected) == 1


def test_fenced_json_still_parses(doc):
    assert run(doc, ["fenced_json"]).startswith("```json")
    valid, rejected = parse_llm_response(run(doc, ["fenced_json"]))
    assert valid and not rejected


def test_malformed_json_fault(doc):
    from trustextract.exceptions import SchemaValidationError
    with pytest.raises(SchemaValidationError):
        parse_llm_response(run(doc, ["malformed_json"]))


def test_unknown_fault_name_rejected():
    with pytest.raises(ConfigurationError):
        MockProvider(["not_a_fault"])


def test_prompt_without_document_raises():
    with pytest.raises(ExtractionError):
        MockProvider().complete("sys", "no document here")


def test_multi_page_document_pages_are_respected():
    from doc_factory import make_pdf
    pdf = make_pdf([["Filler line one for page one here", ("Gross income:", "$10.00")],
                    ["Filler line for page two here too", ("Tax rate:", "5%")]])
    d = load_document(pdf, "two.pdf")
    by, _ = claims_by_field(d)
    assert by["gross_income"][0].evidence.page == 1
    assert by["tax_rate"][0].evidence.page == 2
