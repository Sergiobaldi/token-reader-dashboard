# Token Reader Dashboard

English UI / Spanish docs. Reads LLM/AI token usage from uploaded CSV/JSON or a configured local path. Shows totals, model breakdown, daily trend, table, filters, and exports.

---

## What it does

- Reads token usage from **CSV/JSON files** you upload, or from a **local folder path** (`codigo/`).
- Shows **totals** (prompt + completion + cache), breakdown by **model**, **daily trend**, and a **table** of sessions.
- Includes **filters** (date range, model, provider) and **export** (CSV/JSON).
- **No secrets, no network** required for the core flow: everything runs locally.

## Quick start (3 steps)

1. Create a virtual environment (recommended):
   ```powershell
   python -m venv .venv
   . .venv\Scripts\activate
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run the dashboard:
   ```powershell
   $env:TOKEN_DATA_PATH="sample_data/usage.csv"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
4. Open your browser at `http://127.0.0.1:8000/`.

> **Tip:** The first run loads `sample_data/usage.csv` (8 records, 23 400 total tokens). Replace with your own file or copy it into `codigo/sample_data/`.

## Source options (switch in the web UI)

- **Files** – upload a CSV or JSON export, or point to a local folder inside `codigo/`.
- **OpenBot** – reads your local OpenBot statistics from the SQLite database at `C:\Users\sergi\.local\share\opencode\opencode.db` (read‑only). Shows today’s tokens, 7‑day trend, top model, recent sessions. Cost is shown as “no price data” because the models used are free.

## What it reads

From the OpenBot DB (`session_v2` table, read‑only):

| Column | Meaning |
|---|---|
| `tokens_input` | Prompt tokens |
| `tokens_output` | Completion tokens |
| `tokens_reasoning` | Reasoning tokens |
| `tokens_cache_read` | Cache‑read tokens |
| `tokens_cache_write` | Cache‑write tokens |
| `total_tokens` | `input + output + reasoning + cache_read + cache_write` |
| `cost` | Always 0 for free models → shown as “no price data” |
| `model` | JSON like `{"id":"deepseek-v4.1-flash-free","providerID":"opencode"}` |
| `time_created` | Epoch milliseconds (local date derived) |

**Limits (visible in the UI):** 5 000 records per load, 10 MB max upload, 200 files/20 MB per folder, localhost only, Windows widget only.

## Version

- **2.1.0** – stable: widget with CustomTkinter + CTkTable, Daily/Hourly/Live modes, GitHub Release `v2.1.0`.
- **2.2.0** – in development: added Hourly and Live modes, new selector, updated UI, GitHub Release `v2.2.0`.

> The repo is **private** by default; make it public only if you want others to see it.

## Download Windows widget

The executable `TokenReaderWidget.exe` is available in the latest GitHub Release. It runs as a small always‑on‑top window showing today’s tokens, a 7‑day mini bar chart, top model, last 3 sessions, Refresh and auto‑refresh (30 s). No admin rights required.

## License

No license declared in the repo. Do not assume any license; if you need one, add a `LICENSE` file or contact the owner.

## Privacy

All data stays on your machine. The web app and the widget read only local files or the local OpenBot database; nothing is sent anywhere unless you explicitly export a CSV/JSON.

---

*Built with Python, FastAPI, CustomTkinter, pywinstyles and SQLite. Runs locally, no external services needed for the core flow.*
