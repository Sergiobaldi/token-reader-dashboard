# Estado - Token Reader Dashboard (v2)

## Estado
v2 implementada y probada localmente (Windows, Python/FastAPI + UI web estática + widget Windows).

## Qué incluye v2
- Fuente **OpenBot (local DB, solo lectura)**: endpoint `/api/openbot-usage` lee `C:\Users\sergi\.local\share\opencode\opencode.db` (o `OPENBOT_DB_PATH`) en modo `file:...?mode=ro`, solo columnas `id, model, agent, cost, tokens_input, tokens_output, tokens_reasoning, tokens_cache_read, tokens_cache_write, time_created` de `session_v2`. Parsea `model` JSON, agrupa por día/modelo/proveedor, devuelve totales, cache separada, coste (0 = no price data), sesiones recientes y `last_updated`. Nunca escribe en la BD.
- Fuente **Files (CSV/JSON)** se mantiene (upload o ruta local dentro de la carpeta del proyecto).
- UI web en inglés más rica: switch OpenBot/Files, tarjetas (total/input/output/cache read/sesiones/coste), tendencia 7/30 días, desglose por modelo, tabla de sesiones recientes, filtros fecha/modelo/proveedor, Refresh, aviso "runs locally, no data sent anywhere". Botón "Download Windows widget" al latest release.
- Widget flotante Windows (`widget.py`, tkinter, always-on-top): hoy, mini barras 7 días, top model, últimas 3 sesiones, hora de actualización, Refresh y auto-refresh ~30s. Compilado a `TokenReaderWidget.exe` (PyInstaller onefile).

## Cómo ejecutar
Web:
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Widget (desde código): `python widget.py` (con el venv activo). Exe: `dist\TokenReaderWidget.exe` / `codigo\TokenReaderWidget.exe`.

## Prueba real / evidencia
Ejecutado en esta máquina (Windows, Python 3.12.10, venv del proyecto):

1) Tests automatizados (parser + API + lector OpenBot con SQLite temporal): `.\.venv\Scripts\python -m pytest -q`
- Resultado: `27 passed, 1 warning in 0.82s` (warning deprecación starlette/anyio, no funcional).

2) Prueba real `/api/openbot-usage` contra la BD local real (read-only):
- Resultado resumido: status 200, sessions=30, input=6106783, output=654903, reasoning=603535, cache_read=117727587, cache_write=0, total=125092808, cost=0.0, has_price_data=False, models=5, top_model=opencode/deepseek-v4.1-flash-free, last_updated=2026-12-20T17:28:16-04:00.
- Comparación con la referencia medida antes (30 sesiones, input 6,067,753, output 626,337, cache read 115,628,387, cost 0.0): mismas 30 sesiones y cost 0.0; los totales subieron ligeramente porque hubo actividad reciente (last_updated 2026-12-20), coherente con el mismo origen de datos.

3) Seguridad (repro verificador anterior, sigue corregido): `POST /api/load-path` con `{"path":".."}` => 400 `Access denied: only paths inside the project folder are allowed (...)`.

4) Widget exe: compilado con PyInstaller (`TokenReaderWidget.exe`, ~18.2 MB) en `codigo/dist/TokenReaderWidget.exe` y copiado a `codigo/TokenReaderWidget.exe`. Lee la misma BD read-only (mismo lector).

## Archivos clave
- `codigo/app/openbot_db.py` (lector BD read-only + agregación)
- `codigo/app/main.py` (API, incluye `/api/openbot-usage`)
- `codigo/static/index.html`, `codigo/static/app.js`, `codigo/static/styles.css` (UI v2)
- `codigo/widget.py` (widget flotante)
- `codigo/tests/test_openbot_db.py` (tests con BD temporal)
- `codigo/README.md`, `codigo/.env.example`

## Limitaciones
- Coste 0 / "no price data" en modelos gratis; cache read domina el total (se muestra separado).
- El lector solo lee columnas de estadísticas de `session_v2`; no escribe ni expone otras columnas.
- Carga por ruta de archivos restringida a la carpeta del proyecto (seguridad); límite 5000 registros por carga.
