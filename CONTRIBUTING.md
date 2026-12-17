# Contributing

Thanks for your interest in TrustExtract AI. Contributions should keep the project's central goal in view: extracted claims must be traceable to source material, and the system must not imply that unverified output is trustworthy.

## Before opening a change

1. Open an issue for a substantial feature or design change so the scope can be discussed.
2. Keep pull requests focused and explain the problem they solve.
3. Do not add real financial documents, API keys, personal data, or production secrets to the repository.

## Development setup

Follow [`SETUP_WINDOWS.md`](SETUP_WINDOWS.md) or the setup instructions in the README. Use Python 3.11 or newer and install the project in editable mode.

## Tests

Run the full suite before submitting:

```powershell
python -m pytest -q
```

Add tests for new behavior, malformed input, and failure paths. For extraction or verification changes, include cases where the model output is incorrect or unsupported—not only successful examples.

## Pull request checklist

- [ ] The change has a clear, narrow purpose.
- [ ] Tests were added or updated.
- [ ] Existing tests pass locally, or any failure is explained.
- [ ] Documentation reflects the actual implementation.
- [ ] No `.env`, API keys, private documents, generated audit data, or virtual environments are included.
- [ ] Claims about verification, accuracy, or production readiness are supported by tests and evidence.
