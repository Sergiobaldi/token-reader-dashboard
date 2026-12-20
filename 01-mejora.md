# Token Reader Dashboard v2 - improvement requirement

User decisions (confirmed in chat):
- "Tokens I use" means **my OpenBot token consumption**, read from OpenBot's local data.
- Exe must be published as a **GitHub Release** in the private repo `Sergiobaldi/token-reader-dashboard`.
- New view must be a **floating desktop window** (small widget, always on top).

## Real data source found
- SQLite DB: `C:\Users\sergi\.local\share\opencode\opencode.db` (read only).
- Table `session_v2` columns:
  - `id`, `title`, `model` (JSON text like `{"id":"big-pickle","providerID":"opencode"}`), `agent`
  - `tokens_input`, `tokens_output`, `tokens_reasoning`, `tokens_cache_read`, `tokens_cache_write`
  - `cost` REAL, `time_created` INTEGER (epoch milliseconds), `time_updated`
- Observed totals (read only probe): 30 sessions, input 6,067,753, output 626,337, cache read 115,628,387, cache write 0, cost 0.0. Cache read dominates; free models report cost 0.
- Never write to that DB. Open with SQLite read-only URI. Never expose secrets, credentials or full DB content.

## v2 must have
1. **OpenBot source in the web dashboard**
   - New endpoint `/api/openbot-usage` that reads only the selected columns from the DB path, configured by env `OPENBOT_DB_PATH` (default to the path above).
   - Parse `model` JSON into provider/model id, fall back to raw text.
   - Convert epoch ms to local dates; group by day and model.
   - Return input, output, cache read, cache write, total, cost, sessions count, last updated, and recent sessions (short id, date, model, tokens, cost).
   - Clear error if DB missing/unreadable. Core file flow stays working.
2. **Richer UI (still English)**
   - Source switch: OpenBot (live local DB) / Files (existing CSV/JSON upload/path).
   - Top cards: total tokens (with cache separated), input, output, cache read, sessions, cost (or "no price data").
   - Big trend chart (last 7/30 days), model breakdown, recent sessions table.
   - Filters: date range, model, provider. Refresh button. Show "no price data" when cost is 0.
   - Keep "runs locally, no data sent anywhere" notice. For OpenBot source, say it reads local OpenBot stats only.
3. **Floating desktop widget (Windows exe)**
   - Small always-on-top window built with Python `tkinter` (no browser needed).
   - Shows: today tokens, 7-day mini bar chart, top model, last 3 sessions, last refresh time.
   - Refresh button plus auto-refresh (about 30 s) from the same DB reader.
   - Can be closed/minimized; no admin rights required.
   - Build with PyInstaller into a single exe named `TokenReaderWidget.exe`.
   - Add a "Download Windows widget" button/link in the web UI pointing to the latest GitHub release.
4. **GitHub Release**
   - Commit and push v2 changes to the private repo.
   - Create tag `v2.0.0` and a GitHub Release containing `TokenReaderWidget.exe` with short notes (English).
   - Do not make the repo public. Do not change repo visibility.

## Constraints
- No secrets in code, logs, or release notes.
- Read-only access to the OpenBot DB. No writes outside the project except the GitHub release.
- Keep tests for parsing/aggregation and add tests for the OpenBot DB reader with a temporary SQLite DB.
- Real test evidence required: web dashboard showing OpenBot stats, widget screenshot/log, and release URL.

## Deliverables
- Updated code in `codigo/` (backend, web UI, widget source, tests, README, ESTADO.md).
- Built exe in the project folder and uploaded to GitHub Release.
- Short report: what works, exact numbers seen, any limits, and release link.
