# Token Reader Dashboard (project requirement)

## Goal
Build a local MVP dashboard (English name/UI) that reads and shows **LLM/AI token usage** (prompt, completion, total tokens), with simple cost/volume insights. Project folder name: `token-reader-dashboard`.

## Must-have (MVP)
- Runs locally on Windows (Python preferred for consistency with previous projects). Simple web UI in English.
- **Read token data** from at least:
  - A JSON or CSV file the user selects/provides (columns/fields like date, model/provider, prompt_tokens, completion_tokens, total_tokens, cost optional).
  - A configurable local folder/file path to watch or load (so it can "read" tokens from logs/exports).
- Dashboard shows: totals (tokens/requests/cost when available), breakdown by model, and a time trend (chart) + a table of records.
- Handles missing fields gracefully (compute total when prompt+completion present; show "unknown" when not).
- No secrets in code or logs. If any API key is ever supported, read from env var only and document it; do not hardcode.
- Basic validation and clear errors for bad files/paths.
- README with setup/run steps (Windows), and a small sample data file.

## Nice-to-have (only if cheap)
- Filter by date range/model.
- Export summary as CSV/JSON.

## Constraints / quality
- Keep it simple and reliable (MVP first). Use the GTX 1650 only if actually needed (likely not needed).
- No network required for core file-reading flow.
- Tests for the parsing/aggregation logic.
- Do not delete or modify data outside this project folder.

## Deliverables
- Code in `C:/Users/sergi/OpenBot/Shared/proyectos/token-reader-dashboard/codigo/`
- `README.md`, `.env.example` (if env vars used), tests, and `ESTADO.md` (what works, how to run, real test evidence).
- A real local run/test proof (screenshots or command evidence described in ESTADO.md).
