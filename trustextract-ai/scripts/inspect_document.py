"""Try the ingestion layer on any PDF/DOCX.

Usage:
    python scripts/inspect_document.py path\to\file.pdf
    python scripts/inspect_document.py path\to\file.docx --full
"""

import argparse
import sys

from trustextract.exceptions import TrustExtractError
from trustextract.ingestion import load_document


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect how TrustExtract reads a document.")
    parser.add_argument("path")
    parser.add_argument("--full", action="store_true", help="print all text, not a preview")
    parser.add_argument("--preview-lines", type=int, default=5)
    args = parser.parse_args()

    try:
        doc = load_document(args.path)
    except TrustExtractError as exc:
        print(f"REJECTED: {type(exc).__name__}: {exc}")
        return 1

    print(f"File:        {doc.filename} ({doc.file_format}, {doc.size_bytes} bytes)")
    print(f"SHA-256:     {doc.sha256}")
    print(f"Pages:       {doc.page_count} (numbering: {doc.page_numbering})")
    print(f"Text quality:{doc.text_quality:.2f}")
    for w in doc.warnings:
        print(f"WARNING:     {w}")
    for page in doc.pages:
        flags = ",".join(page.flags) or "ok"
        print(f"\n--- Page {page.page_number} | {page.char_count} chars | {flags} ---")
        lines = page.text.splitlines()
        shown = lines if args.full else lines[: args.preview_lines]
        print("\n".join(shown))
        if not args.full and len(lines) > len(shown):
            print(f"... ({len(lines) - len(shown)} more lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
