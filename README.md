# Token Reader Dashboard

Panel local (interfaz en inglés) para ver cuántos tokens de IA usas. Un "token" es una pieza pequeña de texto; los modelos de IA cuentan el consumo en tokens.

Está pensado para personas que usan OpenBot en Windows y quieren ver su consumo real sin enviar datos a ningún sitio.

## Qué hace

- **Fuente OpenBot (base de datos local, solo lectura):** lee las estadísticas reales de sesiones de OpenBot desde la base local `opencode.db` de tu equipo. No la modifica ni la borra.
- **Fuente Archivos (CSV/JSON):** carga exportaciones de uso de tokens que tú subes o que indicas con una ruta. Solo acepta archivos CSV o JSON con datos de uso (no se conecta a otros proveedores).
- **Widget de Windows:** una ventana pequeña que se queda siempre visible y muestra el uso (hoy, total, modelo principal, gráfico y últimas sesiones). Se actualiza sola.
- Todo corre en tu equipo (`localhost`, tu propia máquina). No se envían datos a internet.

## Inicio rápido (3 pasos)

> Estos pasos se ejecutan desde la carpeta `codigo/` del proyecto. Necesitas Windows y Python 3.11 o superior (recomendado 3.12).

1. **Crear el entorno e instalar dependencias** (PowerShell):
   ```powershell
   cd ruta\a\token-reader-dashboard\codigo
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
2. **Arrancar el panel:**
   ```powershell
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Abrir en el navegador:** http://127.0.0.1:8000  
   Elige la fuente **OpenBot (local DB)** para ver tu uso real, o **Files (CSV / JSON)** para cargar tus propios archivos.

## Configuración (opcional)

El programa lee la configuración desde **variables de entorno** (valores que se definen en la terminal antes de arrancar). No lee automáticamente el archivo `.env`.

- `OPENBOT_DB_PATH`: ruta del archivo `opencode.db` de OpenBot. Si no la defines, usa la ruta por defecto de esta instalación: `C:\Users\sergi\.local\share\opencode\opencode.db`. Esa ruta es de este equipo; en otro equipo debes ajustarla.
- `TOKEN_DATA_PATH`: ruta inicial para la fuente "Archivos" (debe estar dentro de la carpeta `codigo/`).
- `WIDGET_RELEASE_URL`: enlace que usa el botón "Download Windows widget".

Ejemplo en PowerShell (antes de arrancar):
```powershell
$env:OPENBOT_DB_PATH = "C:\Users\TU_USUARIO\.local\share\opencode\opencode.db"
```

El archivo `.env.example` es solo una plantilla de referencia. Si quieres usarlo, copia sus valores y defínelos como variables de entorno (o cárgalos en la terminal) antes de ejecutar el programa.

No se usan claves de API.

## Qué datos lee (fuente OpenBot)

Lee solo columnas de estadísticas de la tabla `session_v2` de `opencode.db`, en modo **solo lectura** (`mode=ro`, el programa no escribe).

| Dato | Detalle |
|---|---|
| Tabla | `session_v2` (y, cuando existe, mensajes de `session_message` para los modos por hora/en vivo del widget) |
| Columnas usadas | `id`, `model`, `agent`, `cost`, `tokens_input`, `tokens_output`, `tokens_reasoning`, `tokens_cache_read`, `tokens_cache_write`, `time_created` |
| Cálculo del total | `total = entrada + salida + razonamiento + caché leída + caché escrita` (por eso la caché leída puede dominar el total) |
| Coste | Si el modelo no reporta precio, el coste aparece como 0 / "no price data" (sin datos de precio) |

No expone otras columnas ni el contenido completo de la base de datos.

## Fuente "Archivos" (CSV/JSON propios)

- Acepta archivos `.csv` o `.json` que tú exportaste o preparaste.
- Reconoce nombres de columnas comunes: fecha (`date`/`timestamp`), modelo, proveedor, tokens de entrada/salida, total, coste y peticiones.
- Si faltan campos, el panel lo maneja: calcula el total cuando puede y muestra "unknown" o "no price data" cuando no hay dato.
- La carga por ruta solo permite archivos/carpetas dentro de la carpeta `codigo/` (medida de seguridad). Para un archivo externo, cópialo a la carpeta del proyecto o usa "Upload".

## Widget de Windows (ventana flotante)

Ventana pequeña, siempre visible, que lee la misma base local de OpenBot (solo lectura). No necesita navegador ni permisos de administrador.

- **Muestra:** tokens de hoy, tokens totales, modelo principal, gráfico (últimos 7 días / por horas / últimos 30 minutos según el modo) y últimas 3 sesiones.
- **Modos:** Diario, Por hora y En vivo (el modo En vivo se actualiza cada ~2 segundos; los otros cada ~30 segundos).
- **Tecnología (verificado en el código):** `customtkinter` (interfaz moderna), `CTkTable` (tabla), `pywinstyles` (estilo oscuro de ventana en Windows 11, opcional; si no está disponible, el widget funciona igual).

Ejecutar desde código:
```powershell
cd ruta\a\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python widget.py
```

Generar el ejecutable (`.exe`, archivo que se abre con doble clic) con PyInstaller:
```powershell
cd ruta\a\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TokenReaderWidget --collect-all customtkinter --collect-all CTkTable widget.py
```
Salida: `dist\TokenReaderWidget.exe` (también se copia a `codigo\TokenReaderWidget.exe`).

## Límites y notas importantes

| Límite | Valor |
|---|---|
| Registros máximos por carga | 5000 |
| Tamaño máximo por subida (Upload) | 10 MB |
| Carga de carpeta | hasta 200 archivos y 20 MB en total |
| Carga por ruta | solo dentro de la carpeta `codigo/` |
| Red | solo escucha en `127.0.0.1` (tu equipo); no envía datos fuera |
| Widget | solo Windows |

- El coste puede mostrarse como "no price data" en modelos gratis/locales (coste 0).
- Los tokens de caché leída pueden ser la mayor parte del total (se muestran por separado).
- La descarga del widget desde la interfaz apunta a un repositorio privado (`Sergiobaldi/token-reader-dashboard`). Ese enlace solo funciona para quien tenga acceso al repositorio.

## Estructura del proyecto

- `app/openbot_db.py`: lectura de la base de OpenBot (solo lectura) y cálculos.
- `app/parser.py`: lectura de CSV/JSON y cálculos (fuente Archivos).
- `app/main.py`: API (servicio local) con FastAPI.
- `static/`: interfaz web (HTML/CSS/JS).
- `widget.py`: widget de escritorio para Windows.
- `sample_data/`: archivos de ejemplo (`usage.csv`, `usage.json`).
- `tests/`: pruebas automáticas.
- `.env.example`: plantilla de configuración (referencia).

## Datos de ejemplo

- `sample_data/usage.csv`
- `sample_data/usage.json`

## Pruebas

```powershell
cd ruta\a\token-reader-dashboard\codigo
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

Las pruebas incluyen el lector de OpenBot usando una base SQLite temporal (la base real nunca se modifica).

## Versión actual (verificado en este repositorio)

- Versión en el código: **2.2.0** (`app/main.py`, endpoint `/api/health`).
- Última versión etiquetada en git: **v2.1.0** (también existe `v2.0.0`).
- Hay cambios locales sin confirmar relacionados con v2.2.0 (panel/widget). El archivo `ESTADO.md` de la raíz describe la v2.1.0 probada; conviene revisarlo cuando se cierre la v2.2.0.

## Licencia

No encontré un archivo de licencia en el repositorio al momento de redactar este README. No se asume ninguna licencia.
