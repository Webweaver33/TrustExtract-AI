# TrustExtract AI

**A staged Python prototype for structured extraction from financial documents, with source evidence preserved alongside each extracted claim.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-green)](https://docs.pydantic.dev/)
[![Project stage](https://img.shields.io/badge/Project%20stage-Stage%204-orange)](#development-status)

> **Current scope:** Stage 4 — PDF/DOCX ingestion and structured LLM extraction. Evidence verification, confidence scoring, human review, audit persistence, and the dashboard are planned, not implemented in this repository snapshot.

## Why this project?

Financial-document extraction needs more than a plausible JSON response. A system should preserve where a value came from, reject malformed output, and make it possible to verify claims before anyone relies on them. TrustExtract AI is being developed in stages toward that goal.

## Implemented capabilities

- Ingests text-based **PDF** and **DOCX** files.
- Validates supported extensions, file signatures, file size, and page limits.
- Extracts page-level text and document metadata, including a SHA-256 digest.
- Flags scanned pages, low-text pages, and garbled text; OCR is not included.
- Extracts structured claims using strict Pydantic models and a defined field registry.
- Preserves quoted evidence and page references with extracted claims.
- Records omitted scalar fields as missing rather than asking the model to guess.
- Supports a deterministic mock provider by default, with fault injection for development.
- Includes optional OpenAI and Anthropic provider adapters.
- Includes automated tests for ingestion, parsing, schemas, configuration, providers, and extraction.

## Current extraction flow

```mermaid
flowchart TD
    A[PDF or DOCX] --> B[Input validation]
    B --> C[Text and page extraction]
    C --> D[Document metadata and warnings]
    D --> E[Mock / OpenAI / Anthropic provider]
    E --> F[JSON parsing]
    F --> G[Pydantic schema validation]
    G --> H[Structured claims + quoted evidence]
    H --> I[Verification is a planned next stage]
```

The evidence quote is carried with each claim, but **the current implementation does not independently prove that the quote supports the extracted value**.

## Repository structure

```text
trustextract-ai/
├── data/
│   ├── eval_cases/
│   ├── sample_outputs/
│   └── synthetic/
├── docs/
│   ├── architecture.md
│   ├── limitations.md
│   └── roadmap.md
├── scripts/
│   ├── inspect_document.py
│   └── run_extraction.py
├── src/trustextract/
│   ├── extraction/     # provider interface, prompts, parsing, extractor
│   ├── ingestion/      # PDF/DOCX loading and text extraction
│   ├── schemas/        # field registry and strict claim models
│   ├── audit/          # reserved for a future stage
│   ├── evaluation/     # reserved for a future stage
│   ├── review/         # reserved for a future stage
│   ├── scoring/        # reserved for a future stage
│   ├── ui/             # reserved for a future stage
│   └── verification/   # reserved for a future stage
├── tests/
├── .env.example
├── pyproject.toml
├── requirements.txt
├── requirements-llm.txt
└── SETUP_WINDOWS.md
```

## Quick start (Windows / VS Code)

Use Python 3.11 or newer. Open the repository folder in VS Code and run these commands in PowerShell from the directory containing `requirements.txt`:

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
```

If PowerShell blocks activation, run this for the current user and reopen the terminal:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

The default provider is `mock`; it needs no API key and makes no external LLM request.

## Run it

Inspect a document:

```powershell
python scripts\inspect_document.py "C:\path\to\document.pdf"
python scripts\inspect_document.py "C:\path\to\document.docx" --full
```

Run structured extraction:

```powershell
python scripts\run_extraction.py "C:\path\to\document.pdf"
```

Simulate extraction faults in mock mode:

```powershell
python scripts\run_extraction.py "C:\path\to\document.pdf" --faults altered_amount,invented_deduction
```

Run tests:

```powershell
python -m pytest -q
```

Install all packages in `requirements.txt` before running the full suite. The dependency smoke test imports Streamlit as well as the document-processing libraries.

## Optional live LLM providers

Install the provider SDKs:

```powershell
python -m pip install -r requirements-llm.txt
```

Then edit your **local** `.env` file and set `LLM_PROVIDER=openai` or `LLM_PROVIDER=anthropic`, along with the matching API key. API calls may incur charges. Never hardcode credentials or commit `.env`.

## Development status

| Stage | Scope | Status |
|---|---|---|
| 2 | Configuration and structured extraction foundations | Complete |
| 3 | PDF/DOCX ingestion | Complete |
| 4 | Structured claim extraction and provider abstraction | Complete |
| 5 | Evidence verification and hallucination detection | Planned |
| 6 | Confidence scoring and human-in-the-loop review | Planned |
| 7 | Audit trail, evaluation workflow, and dashboard | Planned |

See [`docs/roadmap.md`](docs/roadmap.md) for the planned sequence.

## Limitations and safe use

- Claims are **not yet verified** against source evidence.
- Confidence scoring and automatic approval are not implemented.
- Human review, persistent audit records, and a Streamlit application are not implemented.
- OCR and image-only/scanned-document extraction are not supported.
- DOCX page numbers are based on explicit page breaks and may differ from Word's rendered pagination.
- Only PDF and DOCX are supported; spreadsheets and legacy `.doc` files are not supported.

This is a development prototype, **not** a production financial, tax, legal, or compliance system. Do not use its output to make consequential decisions.

## Security and privacy

Use synthetic or properly anonymized documents during development. Financial documents can contain sensitive personal or business information. When a live provider is selected, document content is sent to that provider; review its privacy, retention, and data-processing terms before use. See [`SECURITY.md`](SECURITY.md).

## Contributing

Bug reports, focused improvements, and tests are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request.

## License

No license has been selected for this repository yet. Until a license is added, do not assume that the code is available for reuse, redistribution, or commercial use.
