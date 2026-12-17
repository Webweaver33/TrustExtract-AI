"""Deterministic mock LLM.

It reads the document out of the prompt and extracts claims with simple rules
("Label: value" lines), then optionally injects faults. Same input always gives
the same output, so tests and evaluation are reproducible and cost nothing.

NOTE: measuring the verifier against this mock tells you how well the PIPELINE
catches known hallucination types. It says nothing about how often a real LLM
hallucinates.
"""

import json
import re
from typing import Dict, List, Sequence

from ..exceptions import ConfigurationError, ExtractionError
from ..schemas.fields import SCALAR_FIELDS, FieldType, alias_index
from .base import LLMProvider
from .prompts import extract_document_text

KNOWN_FAULTS = (
    "altered_amount",            # first money value off by one unit in its leading number
    "wrong_tax_rate",            # tax rate changed
    "altered_date",              # filing date changed
    "invented_deduction",        # a deduction that is not in the document
    "fabricated_term",           # a liability with an invented name
    "hallucinated_missing_value",  # fills a field the document does not contain
    "missing_evidence",          # first value loses its evidence
    "fabricated_quote",          # first value gets a quote that is not in the document
    "wrong_page",                # first value cites the wrong page
    "malformed_json",            # unparseable reply
    "extra_field",               # claim with an unexpected key
    "unknown_field",             # claim for a field outside the registry
    "numeric_value",             # value returned as a JSON number
    "fenced_json",               # valid JSON wrapped in ``` fences (should still parse)
)

_LINE_RE = re.compile(r"^(?P<label>[^:|]{2,60}?)\s*(?::|\||\s{3,})\s*(?P<value>\S.*)$")
_PAGE_RE = re.compile(r"^\[\[PAGE (\d+)\]\]$", re.MULTILINE)

# Heading -> list section it opens (None = a heading that closes any open section)
_HEADINGS = {
    "deductions": "deductions",
    "itemized deductions": "deductions",
    "liabilities": "liabilities",
    "other liabilities": "liabilities",
    "income": None,
    "income summary": None,
    "tax summary": None,
    "summary": None,
    "tax": None,
    "taxes": None,
    "payments": None,
    "filing information": None,
    "dates": None,
    "personal information": None,
}

_ALIASES = alias_index()


def _norm(text: str) -> str:
    return " ".join(text.lower().split()).rstrip(": ").strip()


def _split_pages(text: str) -> Dict[int, str]:
    parts = _PAGE_RE.split(text)
    pages: Dict[int, str] = {}
    # parts = [preamble, "1", text1, "2", text2, ...]
    for i in range(1, len(parts) - 1, 2):
        pages[int(parts[i])] = parts[i + 1]
    return pages


def _claim(field: str, value, quote, page, item_label=None) -> dict:
    evidence = None if value is None or quote is None else {"quote": quote, "page": page}
    return {"field": field, "item_label": item_label, "value": value, "evidence": evidence}


def _faithful_claims(pages: Dict[int, str]) -> List[dict]:
    scalar: Dict[str, List[dict]] = {}
    items: List[dict] = []
    for page_no, text in pages.items():
        section = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            heading = _norm(line)
            if heading in _HEADINGS:
                section = _HEADINGS[heading]
                continue
            m = _LINE_RE.match(line)
            if not m:
                continue
            label, value = m.group("label").strip(), m.group("value").strip()
            field = _ALIASES.get(_norm(label))
            if field:
                section = None
                scalar.setdefault(field, []).append(_claim(field, value, line, page_no))
            elif section:
                items.append(_claim(section, value, line, page_no, item_label=label))

    claims: List[dict] = []
    for spec in SCALAR_FIELDS:
        found = scalar.get(spec.name)
        claims += found if found else [_claim(spec.name, None, None, 1)]
    claims += [c for c in items if c["field"] == "deductions"]
    claims += [c for c in items if c["field"] == "liabilities"]
    return claims


def _alter_number(value: str) -> str:
    """Change the last digit of the first number in the string (9 becomes 8)."""
    m = re.search(r"\d+", value)
    if not m:
        return value + "1"
    digits = m.group(0)
    last = digits[-1]
    new_last = str(int(last) + 1) if last != "9" else "8"
    return value[:m.start()] + digits[:-1] + new_last + value[m.end():]


def _first(claims: List[dict], pred) -> dict:
    for c in claims:
        if pred(c):
            return c
    return {}


_PLACEHOLDERS = {
    FieldType.MONEY: "$1,250.00",
    FieldType.PERCENT: "12.5%",
    FieldType.DATE: "April 15, 2026",
    FieldType.TEXT: "Alex Morgan",
    FieldType.IDENTIFIER: "2024",
}


def _apply_fault(fault: str, claims: List[dict], n_pages: int) -> None:
    spec_by_name = {s.name: s for s in SCALAR_FIELDS}
    non_null = lambda c: c.get("value") is not None  # noqa: E731

    if fault == "altered_amount":
        c = _first(claims, lambda c: non_null(c) and c["field"] in spec_by_name
                   and spec_by_name[c["field"]].ftype is FieldType.MONEY)
        if c:
            c["value"] = _alter_number(c["value"])
    elif fault == "wrong_tax_rate":
        c = _first(claims, lambda c: non_null(c) and c["field"] == "tax_rate")
        if c:
            c["value"] = _alter_number(c["value"])
    elif fault == "altered_date":
        c = _first(claims, lambda c: non_null(c) and c["field"] == "filing_date")
        if c:
            c["value"] = _alter_number(c["value"])
    elif fault == "invented_deduction":
        claims.append(_claim("deductions", "$4,200.00",
                             "Offshore Education Rebate: $4,200.00", 1,
                             item_label="Offshore Education Rebate"))
    elif fault == "fabricated_term":
        claims.append(_claim("liabilities", "$1,150.00",
                             "Quantum Offshore Levy: $1,150.00", 1,
                             item_label="Quantum Offshore Levy"))
    elif fault == "hallucinated_missing_value":
        c = _first(claims, lambda c: c["field"] in spec_by_name and c["value"] is None)
        if c:
            spec = spec_by_name[c["field"]]
            value = _PLACEHOLDERS[spec.ftype]
            c["value"] = value
            c["evidence"] = {"quote": f"{spec.label}: {value}", "page": 1}
    elif fault == "missing_evidence":
        c = _first(claims, non_null)
        if c:
            c["evidence"] = None
    elif fault == "fabricated_quote":
        c = _first(claims, non_null)
        if c:
            c["evidence"] = {"quote": "As summarised in the annual statement of account",
                             "page": c["evidence"]["page"] if c["evidence"] else 1}
    elif fault == "wrong_page":
        c = _first(claims, lambda c: non_null(c) and c["evidence"])
        if c:
            page = c["evidence"]["page"]
            c["evidence"]["page"] = (page % n_pages) + 1 if n_pages > 1 else page + 5
    elif fault == "extra_field":
        c = _first(claims, non_null)
        if c:
            c["confidence"] = 0.99
    elif fault == "unknown_field":
        claims.append({"field": "crypto_gains", "item_label": None, "value": "$9,000.00",
                       "evidence": {"quote": "Crypto gains: $9,000.00", "page": 1}})
    elif fault == "numeric_value":
        c = _first(claims, lambda c: non_null(c) and c["field"] in spec_by_name
                   and spec_by_name[c["field"]].ftype is FieldType.MONEY)
        if c:
            digits = re.sub(r"[^\d.]", "", c["value"])
            c["value"] = float(digits) if digits else 0.0


class MockProvider(LLMProvider):
    name = "mock"
    model = "mock-deterministic"

    def __init__(self, faults: Sequence[str] = ()):
        faults = tuple(faults)
        unknown = [f for f in faults if f not in KNOWN_FAULTS]
        if unknown:
            raise ConfigurationError(
                f"Unknown mock fault(s) {unknown}. Valid faults: {list(KNOWN_FAULTS)}"
            )
        self.faults = faults

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        text = extract_document_text(user_prompt)
        if text is None:
            raise ExtractionError("Mock provider could not find the document in the prompt.")
        if "malformed_json" in self.faults:
            return 'Here is the extracted data: {"claims": [ {field: gross_income, value: 85000'

        pages = _split_pages(text)
        claims = _faithful_claims(pages)
        for fault in self.faults:
            if fault not in ("fenced_json", "malformed_json"):
                _apply_fault(fault, claims, n_pages=max(len(pages), 1))

        out = json.dumps({"claims": claims}, ensure_ascii=False)
        if "fenced_json" in self.faults:
            out = "```json\n" + out + "\n```"
        return out
