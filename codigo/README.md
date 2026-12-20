# Token Reader Dashboard

Local MVP dashboard (English UI) that reads LLM/AI token usage from JSON/CSV files or a local folder and shows totals, model breakdown, a time trend, and records.

## What it does
- Reads token usage from a **CSV or JSON** file you upload, or from a **local file/folder path** inside the project folder (security restriction). For files elsewhere, use Upload or copy the file into the project folder.
- Accepts common field names: `date`/`timestamp`, `model`, `provider`, `prompt_tokens`/`input_tokens`, `completion_tokens`/`output_tokens`, `total_tokens`, `cost`, `requests`.
- Handles missing fields gracefully: computes `total_tokens` when prompt + completion are present; shows `unknown` when a value is missing.
- Dashboard: totals (tokens/requests/cost when available), breakdown by model, daily trend chart, and records table.
- Filters by model and date range; export filtered summary (JSON) or records (CSV).
- No secrets in code/logs. No network required for the core file-reading flow.

## Project layout
- `app/` - FastAPI backend (parsing + aggregation + API)
- `static/` - web UI
- `sample_data/` - sample CSV/JSON usage files
- `tests/` - parsing/aggregation/API tests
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
Copy `.env.example` to `.env` and set a default path to prefill in the UI:
```powershell
Copy-Item .env.example .env
# then edit .env, for example:
# TOKEN_DATA_PATH=C:\Users\you\Downloads\token-usage.csv
```
`TOKEN_DATA_PATH` is only a local file/folder path; no API keys are used.

## Run
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open: http://127.0.0.1:8000

## How to use
1. Enter a local file or folder path (for example `sample_data\usage.csv` or the full folder path) and click **Load path**, or upload a `.json`/`.csv` file.
2. Review totals, model breakdown, trend, and the records table.
3. Filter by model/date range and export if needed.

## Sample data
- `sample_data/usage.csv`
- `sample_data/usage.json`

## Tests
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

## Notes / limits
- Upload size limit is 10 MB. Path loading is restricted to files/folders inside the project folder (codigo/) for safety; copy external files in or use Upload.
- Folder loading reads every .json/.csv file inside the selected folder (limits: 200 files, 20 MB total).
- Per-load record limit is 5000 records so totals, filters, table and export stay consistent (split very large exports into smaller files).
- Cost is shown as "unknown" when the data has no cost field.
- The app binds to localhost and reads local files only; it does not send data over the network.
