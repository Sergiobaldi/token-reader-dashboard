from __future__ import annotations

import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

SUPPORTED_EXTS = {".json", ".csv"}
MAX_FOLDER_FILES = 200
MAX_TOTAL_RECORDS = 5000
MAX_FOLDER_BYTES = 20 * 1024 * 1024  # 20 MB total when loading a folder


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        s = value.strip().replace(",", "").replace("$", "").replace("USD", "").strip()
        if s == "":
            return None
        # handle parentheses negatives like (1.2)
        if s.startswith("(") and s.endswith(")"):
            s = "-" + s[1:-1].strip()
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _to_int(value: Any) -> int | None:
    n = _to_float(value)
    if n is None:
        return None
    return int(n)


def _pick(row: dict[str, Any], *keys: str) -> Any:
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    for key in keys:
        if key in lower:
            return lower[key]
    return None


def _parse_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # unix seconds or ms
        n = float(value)
        if n > 10_000_000_000:
            n = n / 1000.0
        try:
            return datetime.utcfromtimestamp(n).date().isoformat()
        except Exception:
            return None
    s = str(value).strip()
    if not s:
        return None
    # common formats
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%m/%d/%Y",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(s.replace("Z", "+00:00") if False else s, fmt).date().isoformat()
        except Exception:
            pass
    # ISO-ish fallback
    try:
        cleaned = s.replace("Z", "+00:00")
        return datetime.fromisoformat(cleaned).date().isoformat()
    except Exception:
        # keep original as label if it at least looks like a date-ish string
        if len(s) >= 8:
            return s[:10]
        return None


@dataclass
class UsageRecord:
    date: str | None
    model: str
    provider: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cost: float | None
    requests: int
    source: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_record(row: dict[str, Any], source: str = "") -> UsageRecord:
    date = _parse_date(_pick(row, "date", "day", "timestamp", "created_at", "time", "usage_date"))
    model = _pick(row, "model", "model_name", "deployment", "engine")
    provider = _pick(row, "provider", "vendor", "source_provider", "service")
    prompt = _to_int(_pick(row, "prompt_tokens", "input_tokens", "prompt", "input", "tokens_in"))
    completion = _to_int(_pick(row, "completion_tokens", "output_tokens", "completion", "output", "tokens_out"))
    total = _to_int(_pick(row, "total_tokens", "total", "tokens", "token_count"))
    cost = _to_float(_pick(row, "cost", "total_cost", "usd_cost", "price", "amount"))
    requests = _to_int(_pick(row, "requests", "request_count", "count", "calls")) or 1

    if total is None and prompt is not None and completion is not None:
        total = prompt + completion
    # if only total is known, leave prompt/completion as None (graceful)

    model_s = str(model).strip() if model not in (None, "") else "unknown"
    provider_s = str(provider).strip() if provider not in (None, "") else "unknown"
    if model_s == "unknown" and provider_s != "unknown":
        model_s = provider_s

    return UsageRecord(
        date=date,
        model=model_s,
        provider=provider_s,
        prompt_tokens=prompt,
        completion_tokens=completion,
        total_tokens=total,
        cost=cost,
        requests=requests if requests > 0 else 1,
        source=source,
    )


def read_json_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in ("records", "data", "usage", "items", "rows"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            # maybe a dict of dates/models; flatten best-effort
            rows = [dict(v, _key=k) if isinstance(v, dict) else {"value": v, "_key": k} for k, v in data.items()]
    else:
        raise ValueError("JSON must be a list of records or an object containing a records list.")
    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        if isinstance(row, dict):
            out.append(row)
        else:
            raise ValueError(f"Record {i} is not an object.")
    return out


def read_csv_records(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except Exception:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        if not reader.fieldnames or all((not h or not h.strip()) for h in reader.fieldnames):
            raise ValueError("CSV file has no header row.")
        return [dict(row) for row in reader]


def load_records_from_path(path: Path, *, _depth: int = 0) -> list[UsageRecord]:
    if not path.exists():
        raise FileNotFoundError(f"Path not found: {path}")
    if path.is_dir():
        files = sorted([p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS])
        if not files:
            raise ValueError("No .json or .csv files found in the selected folder.")
        if len(files) > MAX_FOLDER_FILES:
            raise ValueError(f"Too many data files in folder ({len(files)}). Limit is {MAX_FOLDER_FILES} files.")
        total_bytes = sum(p.stat().st_size for p in files)
        if total_bytes > MAX_FOLDER_BYTES:
            raise ValueError(f"Folder data is too large ({total_bytes // (1024*1024)} MB). Limit is {MAX_FOLDER_BYTES // (1024*1024)} MB total.")
        records: list[UsageRecord] = []
        for fp in files:
            records.extend(load_records_from_path(fp, _depth=_depth + 1))
            if len(records) > MAX_TOTAL_RECORDS:
                raise ValueError(f"Too many records (>{MAX_TOTAL_RECORDS}). Use a smaller file/folder or split the data.")
        return records

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ValueError("Unsupported file type. Please provide a .json or .csv file.")

    if ext == ".json":
        rows = read_json_records(path)
    else:
        rows = read_csv_records(path)

    records = [normalize_record(row, source=str(path)) for row in rows]
    if len(records) > MAX_TOTAL_RECORDS:
        raise ValueError(f"Too many records ({len(records)}). Limit is {MAX_TOTAL_RECORDS} records per load; use a smaller file.")
    return records


def load_records_from_upload(filename: str, content: bytes) -> list[UsageRecord]:
    name = (filename or "upload").lower()
    if name.endswith(".json"):
        data = json.loads(content.decode("utf-8-sig"))
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = None
            for key in ("records", "data", "usage", "items", "rows"):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            if rows is None:
                rows = [dict(v, _key=k) if isinstance(v, dict) else {"value": v, "_key": k} for k, v in data.items()]
        else:
            raise ValueError("JSON must be a list of records or an object containing a records list.")
        if not isinstance(rows, list):
            raise ValueError("JSON records must be a list.")
        parsed = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"Record {i} is not an object.")
            parsed.append(normalize_record(row, source=filename or "upload.json"))
        records = parsed
    elif name.endswith(".csv"):
        text = content.decode("utf-8-sig")
        lines = text.splitlines()
        sample = "\n".join(lines[:5])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except Exception:
            dialect = csv.excel
        reader = csv.DictReader(lines, dialect=dialect)
        if not reader.fieldnames or all((not h or not h.strip()) for h in reader.fieldnames):
            raise ValueError("CSV file has no header row.")
        records = [normalize_record(dict(row), source=filename or "upload.csv") for row in reader]
    else:
        raise ValueError("Unsupported file type. Please upload a .json or .csv file.")

    if len(records) > MAX_TOTAL_RECORDS:
        raise ValueError(f"Too many records ({len(records)}). Limit is {MAX_TOTAL_RECORDS} records per load; use a smaller file.")
    return records


def aggregate(records: list[UsageRecord]) -> dict[str, Any]:
    total_prompt = sum(r.prompt_tokens for r in records if r.prompt_tokens is not None)
    total_completion = sum(r.completion_tokens for r in records if r.completion_tokens is not None)
    total_tokens = sum(r.total_tokens for r in records if r.total_tokens is not None)
    known_cost = [r.cost for r in records if r.cost is not None]
    total_cost = sum(known_cost) if known_cost else None
    total_requests = sum(r.requests for r in records)

    by_model: dict[str, dict[str, Any]] = {}
    by_day: dict[str, dict[str, Any]] = {}
    for r in records:
        m = by_model.setdefault(r.model, {"model": r.model, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0, "cost_known": False, "requests": 0})
        m["prompt_tokens"] += r.prompt_tokens or 0
        m["completion_tokens"] += r.completion_tokens or 0
        m["total_tokens"] += r.total_tokens or 0
        m["requests"] += r.requests
        if r.cost is not None:
            m["cost"] += r.cost
            m["cost_known"] = True

        day = r.date or "unknown"
        d = by_day.setdefault(day, {"date": day, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0, "cost_known": False, "requests": 0})
        d["prompt_tokens"] += r.prompt_tokens or 0
        d["completion_tokens"] += r.completion_tokens or 0
        d["total_tokens"] += r.total_tokens or 0
        d["requests"] += r.requests
        if r.cost is not None:
            d["cost"] += r.cost
            d["cost_known"] = True

    def finalize(group: dict[str, Any]) -> dict[str, Any]:
        return {
            **group,
            "cost": round(group["cost"], 6) if group["cost_known"] else None,
        }

    models = sorted((finalize(v) for v in by_model.values()), key=lambda x: x["total_tokens"], reverse=True)
    # sort days with unknown last
    def day_key(x: dict[str, Any]) -> tuple[int, str]:
        return (1, "") if x["date"] == "unknown" else (0, x["date"])
    days = sorted((finalize(v) for v in by_day.values()), key=day_key)

    return {
        "totals": {
            "records": len(records),
            "requests": total_requests,
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_tokens,
            "cost": round(total_cost, 6) if total_cost is not None else None,
            "cost_known": total_cost is not None,
        },
        "by_model": models,
        "by_day": days,
    }
