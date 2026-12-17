# Current limitations

This page is intentionally explicit about what the current Stage 4 snapshot does and does not do.

## Supported inputs

- Text-based PDF files.
- DOCX files.
- File validation includes supported extensions, file signatures, size limits, and page limits.

## Unsupported inputs and cases

- Scanned or image-only PDFs that require OCR.
- Image files, spreadsheets, legacy `.doc` files, and plain-text files as direct inputs.
- Password-protected or malformed documents.
- Reliable Word-rendered page numbering for DOCX files; page numbering follows explicit page breaks and may differ from Word's layout.

## Extraction and trust limitations

- A structured response passing Pydantic validation is not proof that the extracted value is correct.
- Evidence quotes and page references are retained but are not independently verified in this stage.
- Confidence scoring, automatic approval, human review, and audit persistence are not implemented.
- The UI package is only a placeholder in this snapshot; a Streamlit workflow is not implemented.
- The mock provider is useful for deterministic development and tests, not for measuring real-world LLM accuracy.

## Operational and privacy considerations

- Live provider calls send document content to the selected external provider.
- API use may incur charges and is subject to provider availability, terms, and data-handling policies.
- Use synthetic or anonymized documents while developing and testing.
- Do not use this prototype to make financial, tax, legal, lending, compliance, or other consequential decisions.
