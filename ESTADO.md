# Estado - Token Reader Dashboard

## Estado
MVP completado y funcionando localmente (Windows, Python/FastAPI + UI web estática).

## Qué funciona
- Carga de uso de tokens desde archivo local `.json` o `.csv` (subida o ruta local).
- Carga desde una carpeta local (lee todos los `.json`/`.csv` dentro, con límites de seguridad/tamaño).
- Campos aceptados (nombres comunes): date/timestamp, model, provider, prompt/input tokens, completion/output tokens, total_tokens, cost, requests.
- Manejo de faltantes: calcula `total_tokens` cuando hay prompt+completion; muestra `unknown` cuando falta.
- Dashboard: totales (tokens/requests/costo cuando existe), desglose por modelo, tendencia diaria (gráfica) y tabla de registros.
- Filtros por modelo y rango de fechas; exportar resumen (JSON) y registros filtrados (CSV).
- Errores claros para ruta/archivo inválido, formato no soportado o archivo vacío.
- Sin secretos en código/logs. Sin red para el flujo principal (lee archivos locales). Sin GPU.

## Correcciones aplicadas (verificación)
- `/api/load-path` ahora solo permite rutas dentro de la carpeta del proyecto (`codigo/`); rutas fuera (p. ej. `..`) se rechazan con 400 y mensaje claro. `TOKEN_DATA_PATH` se prellena solo si apunta dentro del proyecto.
- Consistencia de totales/filtros/export: se aplica un límite de carga (5000 registros por carga) y se rechaza con error claro si se supera; así el resumen, la tabla, filtros y export usan el mismo conjunto (sin truncado silencioso).
- Carpeta: tope de 200 archivos y 20 MB totales al cargar carpeta.
- Parseo de costo acepta valores tipo `$1.25`; filtro de fecha excluye registros con fecha `unknown` cuando hay rango.

## Cómo ejecutar (Windows PowerShell)
```powershell
cd C:\Users\sergi\OpenBot\Shared\proyectos\token-reader-dashboard\codigo
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Abrir: http://127.0.0.1:8000

Opcional: copiar `.env.example` a `.env` y definir `TOKEN_DATA_PATH` para precargar una ruta local (debe estar dentro de la carpeta del proyecto).

## Prueba real / evidencia
Ejecutado en esta máquina (Windows, Python 3.12.10) dentro de la carpeta del proyecto:

1) Tests automatizados (parseo/agregación/API + seguridad/límites):
- Comando: `.\.venv\Scripts\python -m pytest -q`
- Resultado: `21 passed, 1 warning in 0.76s` (warning de deprecación de dependencia starlette/anyio, no funcional)

2) Prueba real de parseo con los datos de ejemplo:
- Comando: carga `sample_data/usage.csv` con el parser y agrega.
- Resultado: `csv_records=8 total_tokens=23400 requests=35 cost=0.1218 models=['gpt-4o-mini','claude-3-5-sonnet','gpt-4o','local-llm']`

3) Prueba real de la app (servidor local + API):
- Comando: iniciar `uvicorn` en `127.0.0.1:8765` y consultar `/api/health` y `/api/load-path` (cargando `sample_data/usage.csv`).
- Resultado: health `{"ok":true,"service":"token-reader-dashboard"}`; load-path `records=8 total_tokens=23400 cost=0.1218 source=...\sample_data\usage.csv`

4) Repro de seguridad (verificador, corregido): `POST /api/load-path` con `{"path":".."}` 
- Resultado: `status=400 body={"detail":"Access denied: only paths inside the project folder are allowed (C:\\Users\\sergi\\OpenBot\\Shared\\proyectos\\token-reader-dashboard\\codigo). Move/copy the file into the project folder or use Upload."}`

## Archivos clave
- Código/API: `codigo/app/main.py`, `codigo/app/parser.py`
- UI: `codigo/static/index.html`, `codigo/static/app.js`, `codigo/static/styles.css`
- Datos de ejemplo: `codigo/sample_data/usage.csv`, `codigo/sample_data/usage.json`
- Tests: `codigo/tests/test_parser.py`, `codigo/tests/test_api.py`
- Docs/config: `codigo/README.md`, `codigo/.env.example`, `codigo/requirements.txt`

## Limitaciones conocidas
- Límite de subida 10 MB y límite de carga 5000 registros por carga (para mantener consistencia de totales/filtros/export).
- Carga por ruta local restringida a la carpeta del proyecto `codigo/` (seguridad); para archivos externos usar Upload o copiar el archivo dentro del proyecto.
- No hay autenticación (pensado para uso local en 127.0.0.1).
