# Estado - Token Reader Dashboard (v2.1)

## Estado
v2.1 implementada y probada localmente (Windows, Python/FastAPI + UI web estática + widget Windows moderno).

## Qué incluye v2.1 (cambio visual del widget)
- Widget flotante rediseñado (`widget.py`) con **CustomTkinter** (tema oscuro moderno, tarjetas redondeadas, Segoe UI), **CTkTable** (tabla real para últimas 3 sesiones) y **pywinstyles** (best-effort: barra de título oscura/esquinas Windows 11; degrada con try/except si no está soportado).
- Funcionalidad del widget mantenida: lee `opencode.db` **solo lectura** (`file:...?mode=ro`) vía `app.openbot_db.build_openbot_response`/`get_db_path` (sin lógica BD duplicada); muestra Today tokens, Total tokens, Top model, mini gráfico 7 días, últimas 3 sesiones, hora de última actualización; Refresh + auto-refresh 30s; always-on-top; Close; sin admin. Si la BD falla, muestra error claro sin cerrar.
- Dashboard web v2 se mantiene (OpenBot read-only + Files CSV/JSON).
- Versión subida a **2.1.0** (`app/main.py` FastAPI/health, README, ESTADO).

## Cómo ejecutar
Web:
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Widget (desde código): `python widget.py` (con el venv activo). Exe: `dist\TokenReaderWidget.exe` / `codigo\TokenReaderWidget.exe`.

Build exe (PyInstaller, incluye temas CustomTkinter/CTkTable):
```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TokenReaderWidget --collect-all customtkinter --collect-all CTkTable widget.py
```

## Prueba real / evidencia
Ejecutado en esta máquina (Windows, Python 3.12.10, venv del proyecto):

1) Tests automatizados: `.\.venv\Scripts\python -m pytest -q`
- Resultado: `27 passed, 1 warning` (deprecación starlette/anyio, no funcional).

2) Salud API: `/api/health` => `{"ok":true,"service":"token-reader-dashboard","version":"2.1.0"}`.

3) Prueba real `/api/openbot-usage` contra BD local real (read-only, sin escribir): status 200, sessions=30, input=6106783, output=654903, reasoning=603535, cache_read=117727587, cache_write=0, total=125092808, cost=0.0, has_price_data=False, top_model=opencode/deepseek-v4.1-flash-free.

4) Widget exe: compilado con PyInstaller (`--collect-all customtkinter --collect-all CTkTable`), exe en `codigo/TokenReaderWidget.exe` y `codigo/dist/TokenReaderWidget.exe`. Se verificó que arranca (proceso responde) y se cerró después.

## Archivos clave
- `codigo/widget.py` (widget v2.1, CustomTkinter + CTkTable + pywinstyles)
- `codigo/app/openbot_db.py` (lector BD read-only + agregación)
- `codigo/app/main.py` (API v2.1)
- `codigo/static/` (UI web)
- `codigo/tests/` (tests)
- `codigo/README.md`, `codigo/requirements.txt`

## Limitaciones
- Coste 0 / "no price data" en modelos gratis; cache read domina el total (se muestra separado).
- El lector solo lee columnas de estadísticas de `session_v2`; no escribe ni expone otras columnas.
- Estilos pywinstyles (dark/rounded) son best-effort y dependen de Windows 11; en otros casos el widget funciona con el tema CustomTkinter.
- Carga por ruta de archivos restringida a la carpeta del proyecto (seguridad); límite 5000 registros por carga.
