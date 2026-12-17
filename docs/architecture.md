# Architecture — current implementation

## Scope

This document describes the code currently present in the Stage 4 snapshot. It does not describe planned verification, scoring, review, audit, or UI functionality as if it already exists.

## Processing pipeline

1. **Configuration** — `config.py` loads and validates provider, model, timeout, logging, and file-limit settings from environment variables and the local `.env` file.
2. **Document ingestion** — `ingestion/loader.py` validates the extension, size, and file signature, then dispatches to the PDF or DOCX reader.
3. **Text and metadata** — ingestion returns page-level text, document metadata, a SHA-256 digest, page numbering information, and warnings for scanned, low-text, or garbled pages.
4. **Provider selection** — `extraction/factory.py` creates the mock, OpenAI, or Anthropic provider through a shared provider interface.
5. **Structured extraction** — the extractor sends document text to the selected provider and parses its response.
6. **Schema validation** — Pydantic models reject unknown fields and enforce strict types, field-registry membership, list-item labels, and evidence structure.
7. **Claim output** — accepted claims retain their evidence quote and page reference. Omitted scalar fields are represented explicitly as missing claims.

## Module map

| Module | Responsibility |
|---|---|
| `config.py` | Environment-backed settings and validation |
| `ingestion/` | PDF/DOCX loading, text extraction, page metadata, warnings |
| `schemas/fields.py` | Registry of supported scalar and list fields |
| `schemas/models.py` | Strict Pydantic models for evidence and claims |
| `extraction/base.py` | Common provider interface |
| `extraction/mock_provider.py` | Deterministic local provider and simulated faults |
| `extraction/api_providers.py` | Optional OpenAI and Anthropic adapters |
| `extraction/parsing.py` | JSON parsing and response validation |
| `extraction/extractor.py` | Extraction orchestration, retries, and claim finalization |
| `scripts/` | Command-line inspection and extraction entry points |

## Trust boundary and current gap

A schema-valid claim is not necessarily factually correct. The model may return a plausible value with an inaccurate or unrelated quote. The current Stage 4 code preserves the quote but does not independently compare the claim value with the source passage or establish semantic support. That is the central gap targeted by the planned Stage 5 verification work.

## Planned next layers

- Evidence matching and normalization for supported field types.
- Detection of unsupported or altered claims.
- Confidence and review routing only after verification behavior is defined and tested.
- Durable audit records and a user interface after the underlying decisions are reliable.
