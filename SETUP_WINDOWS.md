# TrustExtract AI — Windows + VS Code setup

## 1. Prerequisites

- Python 3.11 or newer
- Git
- VS Code (recommended)

Open the cloned repository folder in VS Code. Open a PowerShell terminal with `Ctrl + `` and confirm Python is available:

```powershell
py --version
```

## 2. Create and activate a virtual environment

Run from the project root (the folder containing `requirements.txt`):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run this once for your current user, reopen the terminal, and activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

## 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

## 4. Configure the application

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Keep `LLM_PROVIDER=mock` for the first run. The mock provider requires no API key. Never commit `.env` or paste API keys into source files.

## 5. Run document inspection and extraction

```powershell
python scripts\inspect_document.py "C:\path\to\document.pdf"
python scripts\inspect_document.py "C:\path\to\document.docx" --full
python scripts\run_extraction.py "C:\path\to\document.pdf"
```

To test the mock provider's fault-injection path:

```powershell
python scripts\run_extraction.py "C:\path\to\document.pdf" --faults altered_amount,invented_deduction
```

Extracted claims are not independently verified in the current Stage 4 implementation.

## 6. Run the test suite

```powershell
python -m pytest -q
```

Install the complete `requirements.txt` first. The smoke test imports Streamlit, so the full test suite will fail if that dependency is missing.

## 7. Optional OpenAI / Anthropic provider setup

Install optional SDKs:

```powershell
python -m pip install -r requirements-llm.txt
```

Set `LLM_PROVIDER` to `openai` or `anthropic` in your local `.env` and add the corresponding API key. Check the selected provider's current model documentation before setting the model ID. Live API usage may incur charges.
