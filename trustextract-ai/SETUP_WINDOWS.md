# Stage 2 setup (Windows + VS Code)

1. Unzip, then in VS Code: File > Open Folder > `trustextract-ai`
2. Open a terminal (Ctrl+`) and check Python (3.11+ needed):
   ```powershell
   py --version
   ```
3. Create and activate the virtual environment:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   If activation is blocked:
   `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
4. Install:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   pip install -e .
   ```
5. Create your env file (leave LLM_PROVIDER=mock):
   ```powershell
   Copy-Item .env.example .env
   ```
6. Test:
   ```powershell
   pytest
   ```
Optional, real API mode only: `pip install -r requirements-llm.txt`

---

# Stage 3 additions (document ingestion)

Run from the project folder (the one containing `requirements.txt`), with `(.venv)` active:

```powershell
python -m pip install -r requirements.txt
python -m pytest
```
Expected: `59 passed`.

Try the ingestion layer on your own file:

```powershell
python scripts\inspect_document.py "C:\path\to\your\file.pdf"
python scripts\inspect_document.py "C:\path\to\your\file.docx" --full
```

---

# Stage 4 additions (structured extraction)

```powershell
python -m pytest
```
Expected: `128 passed`.

Run extraction on a file in mock mode (no API key needed):

```powershell
python scripts\run_extraction.py "C:\path\to\file.pdf"
python scripts\run_extraction.py "C:\path\to\file.pdf" --faults altered_amount,invented_deduction
```
Claims are NOT verified yet (that is Stage 5).

Real API mode is optional: `pip install -r requirements-llm.txt`, then set
`LLM_PROVIDER` and the matching API key in `.env`.
