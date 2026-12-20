# Token Reader Dashboard

Local dashboard (English UI) that shows LLM/AI token usage from two sources:
- **OpenBot (local DB, read-only):** reads your real OpenBot session stats from the local `opencode.db`.
- **Files (CSV/JSON):** loads token usage exports you upload or point to (inside the project folder).

Everything runs locally. No data is sent anywhere. No secrets in code/logs.

## What it does
- **OpenBot source:** reads only selected columns from `session_v2` in OpenBot's local SQLite DB (`C:\Users\sergi\.local\share\opencode\opencode.db` by default) in **read-only** mode. Shows totals (input/output/reasoning/cache read/write), sessions, cost (or "no price data"), 7/30-day trend, model/provider breakdown, recent sessions, and filters.
- **Files source:** reads token usage from a **CSV or JSON** file you upload, or from a **local file/folder path** inside the project folder (security restriction). Accepts common field names (`date`/`timestamp`, `model`, `provider`, `prompt_tokens`/`input_tokens`, `completion_tokens`/`output_tokens`, `total_tokens`, `cost`, `requests`).
- Handles missing fields gracefully (computes totals when possible; shows `unknown` / `no price data`).
- Filters by date range/model (and provider for OpenBot); export filtered summary (JSON) or records/sessions (CSV).
- Includes a **Windows floating widget** (`TokenReaderWidget.exe`) that shows today tokens, 7-day mini chart, top model, last 3 sessions, and auto-refreshes every ~30s.

## Project layout
- `app/openbot_db.py` - OpenBot DB reader (read-only) + aggregation
- `app/parser.py` - CSV/JSON parsing + aggregation (file source)
- `app/main.py` - FastAPI API
- `static/` - web UI
- `widget.py` - Windows floating widget (tkinter)
- `sample_data/` - sample CSV/JSON usage files
- `tests/` - parser/API/OpenBot-reader tests
- `.env.example` - optional config

## Requirements
- Windows
- Python 3.11+ (3.12 recommended)

## Setup (Windows PowerShell)
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configure (optional)
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
- `OPENBOT_DB_PATH` - path to OpenBot `opencode.db` (default: `C:\Users\sergi\.local\share\opencode\opencode.db`). Read-only.
- `TOKEN_DATA_PATH` - default file/folder path for Files source (must be inside the project folder).
- `WIDGET_RELEASE_URL` - link used by the "Download Windows widget" button.

No API keys are used.

## Run the web dashboard
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open: http://127.0.0.1:8000

Use the **OpenBot (local DB)** source to see real OpenBot usage, or switch to **Files** to load CSV/JSON.

## Run the Windows floating widget
The widget reads the same local OpenBot DB (read-only) and shows a small always-on-top window (today tokens, total tokens, 7-day mini chart, top model, last 3 sessions, last refresh time). It auto-refreshes every 30 seconds.

UI stack: `customtkinter` (modern dark UI), `CTkTable` (recent sessions table), `pywinstyles` (optional Windows 11 dark/rounded title bar; degrades safely).

Run from source:
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python widget.py
```

Build the single-file exe (PyInstaller):
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TokenReaderWidget --collect-all customtkinter --collect-all CTkTable widget.py
```
Output: `dist\TokenReaderWidget.exe` (also copied to `codigo\TokenReaderWidget.exe` for release).

## Sample data
- `sample_data/usage.csv`
- `sample_data/usage.json`

## Tests
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```
Tests include the OpenBot DB reader using a temporary SQLite DB (the real DB is never modified).

## Notes / limits
- OpenBot DB is opened **read-only** (`mode=ro`). The dashboard never writes to it.
- Cost can show **no price data** for free/local models (cost 0). Cache-read tokens can dominate totals.
- Upload size limit is 10 MB. Path loading is restricted to files/folders inside the project folder (`codigo/`) for safety; copy external files in or use Upload.
- Folder loading reads every `.json`/`.csv` file inside the selected folder (limits: 200 files, 20 MB total).
- Per-load record limit is 5000 records so totals, filters, table and export stay consistent (split very large exports into smaller files).
- The app binds to localhost and reads local files only; it does not send data over the network.
