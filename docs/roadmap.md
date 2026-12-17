# Development roadmap

The roadmap is staged so that each trust-related layer can be tested before the next one is built.

## Completed in this repository snapshot

- [x] Stage 2 — configuration, provider abstraction foundations, structured schemas, and extraction foundations.
- [x] Stage 3 — PDF/DOCX ingestion, validation, page-level text, metadata, and warnings.
- [x] Stage 4 — structured LLM extraction, response parsing, strict Pydantic validation, mock fault injection, and optional provider adapters.

## Planned

- [ ] Stage 5 — evidence verification and hallucination detection.
  - Compare extracted values with source evidence.
  - Normalize supported numeric, percentage, date, and identifier values.
  - Detect invented, altered, unsupported, or mismatched claims.
  - Add positive and adversarial tests for verification behavior.
- [ ] Stage 6 — confidence scoring and human-in-the-loop review.
  - Define confidence from explicit verification signals rather than model self-reported confidence alone.
  - Route uncertain or unsupported claims for review.
  - Record reviewer decisions and reasons.
- [ ] Stage 7 — audit trail, evaluation workflow, and dashboard.
  - Persist document and claim processing events safely.
  - Build repeatable evaluation cases and metrics.
  - Add a user interface for document submission and review.

Roadmap items are proposals, not promises or implemented features. Update this file as the code changes.
