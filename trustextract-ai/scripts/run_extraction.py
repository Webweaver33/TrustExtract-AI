"""Run ingestion + extraction on a file and print the claims.

Usage (mock mode, no API key needed):
    python scripts\run_extraction.py path\to\file.pdf
    python scripts\run_extraction.py path\to\file.pdf --faults altered_amount,invented_deduction
"""

import argparse
import sys

from trustextract.config import load_settings
from trustextract.exceptions import TrustExtractError
from trustextract.extraction import KNOWN_FAULTS, Extractor, create_provider
from trustextract.ingestion import load_document


def main() -> int:
    parser = argparse.ArgumentParser(description="Run structured extraction (no verification yet).")
    parser.add_argument("path")
    parser.add_argument("--faults", default="",
                        help="comma-separated mock faults. Valid: " + ", ".join(KNOWN_FAULTS))
    args = parser.parse_args()
    faults = [f.strip() for f in args.faults.split(",") if f.strip()]

    try:
        settings = load_settings()
        doc = load_document(args.path)
        result = Extractor(create_provider(settings, faults)).extract(doc)
    except TrustExtractError as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        return 1

    print(f"Provider: {result.provider} ({result.model}), attempts: {result.attempts}")
    print(f"{'ID':<5} {'FIELD':<20} {'ITEM':<26} {'VALUE':<16} PAGE  QUOTE")
    for c in result.claims:
        ev = c.evidence
        print(f"{c.claim_id:<5} {c.field:<20} {(c.item_label or ''):<26} "
              f"{(c.value if c.value is not None else '(missing)'):<16} "
              f"{(ev.page if ev else '-'):<5} {(ev.quote if ev else '-')}")
    for r in result.rejected:
        print(f"REJECTED claim #{r.index}: {r.reason}")
    if result.omitted_fields:
        print(f"Omitted by model (recorded as missing): {result.omitted_fields}")
    print("\nNOTE: claims are NOT verified yet. Verification arrives in Stage 5.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
