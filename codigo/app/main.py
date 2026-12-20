from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .openbot_db import ENV_DB_PATH, build_openbot_response, get_db_path
from .parser import MAX_TOTAL_RECORDS, aggregate, load_records_from_path, load_records_from_upload

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DATA_PATH = os.getenv("TOKEN_DATA_PATH", "").strip()
ALLOWED_ROOT = BASE_DIR.resolve()
WIDGET_RELEASE_URL = os.getenv(
    "WIDGET_RELEASE_URL",
    "https://github.com/Sergiobaldi/token-reader-dashboard/releases/latest",
).strip()

app = FastAPI(title="Token Reader Dashboard", version="2.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1", "http://localhost"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PathRequest(BaseModel):
    path: str


def _is_under_allowed_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(ALLOWED_ROOT)
        return True
    except Exception:
        return False


def _resolve_user_path(raw: str) -> Path:
    if not raw or not raw.strip():
        raise HTTPException(status_code=400, detail="Please provide a file or folder path.")
    # expand ~ and env vars but never expose secrets; just resolve path
    expanded = os.path.expandvars(os.path.expanduser(raw.strip()))
    path = Path(expanded)
    # allow absolute or relative; resolve for clarity
    try:
        resolved = path.resolve()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid path: {e}")

    if not _is_under_allowed_root(resolved):
        raise HTTPException(
            status_code=400,
            detail=(
                "Access denied: only paths inside the project folder are allowed "
                f"({ALLOWED_ROOT}). Move/copy the file into the project folder or use Upload."
            ),
        )
    return resolved


def _build_response(records: list[Any], source: str) -> dict[str, Any]:
    summary = aggregate(records)
    # records are capped at load time (MAX_TOTAL_RECORDS) so summary/filters/export stay consistent.
    rows = [r.to_dict() for r in records]
    return {
        "ok": True,
        "source": source,
        "summary": summary,
        "records": rows,
        "truncated": False,
        "total_records": len(records),
        "max_records": MAX_TOTAL_RECORDS,
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "token-reader-dashboard", "version": "2.2.0"}


@app.get("/api/config")
def config() -> dict[str, Any]:
    # Only expose the default path if it is within the allowed root (safe prefill).
    safe_default = ""
    if DEFAULT_DATA_PATH:
        try:
            resolved = Path(os.path.expandvars(os.path.expanduser(DEFAULT_DATA_PATH))).resolve()
            if _is_under_allowed_root(resolved):
                safe_default = DEFAULT_DATA_PATH
        except Exception:
            safe_default = ""
    return {
        "default_path": safe_default,
        "supported_formats": [".json", ".csv"],
        "notes": "Set TOKEN_DATA_PATH in .env to prefill a local file/folder path (must be inside the project folder).",
        "path_policy": "For security, /api/load-path only reads files/folders inside the project folder.",
        "openbot_db_env": ENV_DB_PATH,
        "openbot_db_configured": bool(os.getenv(ENV_DB_PATH, "").strip()) or get_db_path().exists(),
        "widget_release_url": WIDGET_RELEASE_URL,
    }


@app.get("/api/openbot-usage")
def openbot_usage() -> dict[str, Any]:
    try:
        return build_openbot_response(get_db_path())
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not read OpenBot usage: {e}")


@app.post("/api/load-path")
def load_path(req: PathRequest) -> dict[str, Any]:
    path = _resolve_user_path(req.path)
    try:
        records = load_records_from_path(path)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read file: {e}")
    return _build_response(records, source=str(path))


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> dict[str, Any]:
    filename = file.filename or "upload"
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    max_bytes = 10 * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="File is too large (max 10 MB for upload). Use a local path for bigger files.")
    try:
        records = load_records_from_upload(filename, content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {e}")
    return _build_response(records, source=f"upload:{filename}")


@app.get("/")
def index() -> FileResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=500, detail="UI not found.")
    return FileResponse(index_path)


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


