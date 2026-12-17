import json

import pytest

from trustextract.exceptions import SchemaValidationError
from trustextract.extraction import parse_llm_response

OK = {"field": "gross_income", "item_label": None, "value": "$85,000.00",
      "evidence": {"quote": "Gross income: $85,000.00", "page": 1}}


def dump(claims):
    return json.dumps({"claims": claims})


def test_valid_response():
    valid, rejected = parse_llm_response(dump([OK]))
    assert len(valid) == 1 and rejected == []


def test_json_fences_are_stripped():
    valid, _ = parse_llm_response("```json\n" + dump([OK]) + "\n```")
    assert len(valid) == 1
    valid, _ = parse_llm_response("```\n" + dump([OK]) + "\n```")
    assert len(valid) == 1


@pytest.mark.parametrize("text", ["", "   ", "not json at all", '{"claims": [',
                                  "Sure! Here you go: " + json.dumps({"claims": []})])
def test_non_json_raises(text):
    with pytest.raises(SchemaValidationError):
        parse_llm_response(text)


@pytest.mark.parametrize("payload", ['[]', '"hi"', '{"claims": "x"}', '{"data": []}',
                                     '{"claims": [], "extra": 1}'])
def test_wrong_top_level_shape_raises(payload):
    with pytest.raises(SchemaValidationError):
        parse_llm_response(payload)


def test_one_bad_claim_does_not_discard_the_others():
    bad_unknown = {"field": "crypto_gains", "value": "$9"}
    bad_type = {"field": "gross_income", "value": 123}
    valid, rejected = parse_llm_response(dump([OK, bad_unknown, "oops", bad_type]))
    assert len(valid) == 1
    assert [r.index for r in rejected] == [1, 2, 3]
    assert "unknown field" in rejected[0].reason
    assert "not a JSON object" in rejected[1].reason
    assert rejected[2].raw == bad_type
