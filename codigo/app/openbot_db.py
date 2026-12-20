from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_OPENBOT_DB_PATH = r"C:\Users\sergi\.local\share\opencode\opencode.db"
ENV_DB_PATH = "OPENBOT_DB_PATH"


@dataclass
class OpenBotSession:
    id: str
    model_id: str
    provider: str
    agent: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    total_tokens: int
    cost: float
    created_at: str  # ISO local datetime
    date: str  # YYYY-MM-DD local

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OpenBotMessage:
    id: str
    session_id: str
    model_id: str
    provider: str
    agent: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    total_tokens: int
    cost: float
    created_at: str  # ISO local datetime
    date: str  # YYYY-MM-DD local
    hour_key: str  # YYYY-MM-DD HH:00 local
    minute_key: str  # YYYY-MM-DD HH:MM local

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def get_db_path() -> Path:
    raw = os.getenv(ENV_DB_PATH, "").strip() or DEFAULT_OPENBOT_DB_PATH
    expanded = os.path.expandvars(os.path.expanduser(raw))
    return Path(expanded)


def parse_model(value: Any) -> tuple[str, str]:
    """Return (model_id, provider). Never raises."""
    if value is None:
        return ("unknown", "unknown")
    if isinstance(value, dict):
        model_id = str(value.get("id") or value.get("model") or "unknown").strip() or "unknown"
        provider = str(value.get("providerID") or value.get("provider") or "unknown").strip() or "unknown"
        return (model_id, provider)
    s = str(value).strip()
    if not s:
        return ("unknown", "unknown")
    if s.startswith("{"):
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                return parse_model(obj)
        except Exception:
            pass
    # plain string like "openai/gpt-4o" or just "gpt-4o"
    if "/" in s:
        provider, model_id = s.split("/", 1)
        return (model_id.strip() or "unknown", provider.strip() or "unknown")
    return (s, "unknown")


def _to_int(value: Any) -> int:
    try:
        if value is None or value == "":
            return 0
        return int(value)
    except Exception:
        try:
            return int(float(value))
        except Exception:
            return 0


def _to_float(value: Any) -> float:
    try:
        if value is None or value == "":
            return 0.0
        return float(value)
    except Exception:
        return 0.0


def _ms_to_local_dt(ms: Any) -> datetime | None:
    try:
        n = int(ms)
    except Exception:
        return None
    if n <= 0:
        return None
    # epoch milliseconds
    if n > 10_000_000_000:
        seconds = n / 1000.0
    else:
        seconds = float(n)
    try:
        return datetime.fromtimestamp(seconds, tz=timezone.utc).astimezone()
    except Exception:
        return None


def _ms_to_local(ms: Any) -> tuple[str, str]:
    """Return (iso_local_datetime, yyyy-mm-dd local)."""
    dt = _ms_to_local_dt(ms)
    if dt is None:
        return ("unknown", "unknown")
    return (dt.isoformat(timespec="seconds"), dt.date().isoformat())


def _connect_readonly(resolved: Path) -> sqlite3.Connection:
    uri = f"file:{resolved.as_posix()}?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True, timeout=5)
    except sqlite3.Error as e:
        raise ValueError(f"Could not open OpenBot database (read-only): {e}")
    con.row_factory = sqlite3.Row
    return con


def _resolve_db_path(db_path: Path | None = None) -> Path:
    path = (db_path or get_db_path()).expanduser()
    try:
        resolved = path.resolve()
    except Exception:
        resolved = path
    if not resolved.exists():
        raise FileNotFoundError(
            f"OpenBot database not found at: {resolved}. "
            f"Set {ENV_DB_PATH} to the correct opencode.db path."
        )
    return resolved


def read_openbot_sessions(db_path: Path | None = None) -> list[OpenBotSession]:
    resolved = _resolve_db_path(db_path)
    con = _connect_readonly(resolved)
    try:
        cur = con.cursor()
        # Only selected columns. No other columns, no secrets.
        cur.execute(
            """
            SELECT id, model, agent, cost,
                   tokens_input, tokens_output, tokens_reasoning,
                   tokens_cache_read, tokens_cache_write, time_created
            FROM session_v2
            ORDER BY time_created DESC
            """
        )
        rows = cur.fetchall()
    except sqlite3.Error as e:
        msg = str(e)
        if "no such table" in msg.lower():
            raise ValueError("OpenBot database is missing the session_v2 table. Is OpenBot installed and up to date?")
        raise ValueError(f"Could not read OpenBot usage data: {e}")
    finally:
        con.close()

    sessions: list[OpenBotSession] = []
    for row in rows:
        model_id, provider = parse_model(row["model"])
        agent = str(row["agent"]).strip() if row["agent"] not in (None, "") else "unknown"
        input_tokens = _to_int(row["tokens_input"])
        output_tokens = _to_int(row["tokens_output"])
        reasoning_tokens = _to_int(row["tokens_reasoning"])
        cache_read = _to_int(row["tokens_cache_read"])
        cache_write = _to_int(row["tokens_cache_write"])
        total = input_tokens + output_tokens + reasoning_tokens + cache_read + cache_write
        cost = _to_float(row["cost"])
        created_at, date = _ms_to_local(row["time_created"])
        sessions.append(
            OpenBotSession(
                id=str(row["id"]),
                model_id=model_id,
                provider=provider,
                agent=agent,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                reasoning_tokens=reasoning_tokens,
                cache_read_tokens=cache_read,
                cache_write_tokens=cache_write,
                total_tokens=total,
                cost=cost,
                created_at=created_at,
                date=date,
            )
        )
    return sessions


def _safe_json_obj(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return {}
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                return obj
        except Exception:
            return {}
    return {}


def read_openbot_messages(db_path: Path | None = None) -> list[OpenBotMessage]:
    """Read assistant message token stats only. Degrades to [] if table is missing."""
    resolved = _resolve_db_path(db_path)
    con = _connect_readonly(resolved)
    try:
        cur = con.cursor()
        # Only selected columns. Never read message content/text/parts.
        cur.execute(
            """
            SELECT id, session_id, type, time_created, data
            FROM session_message
            WHERE type = 'assistant'
            ORDER BY time_created ASC
            """
        )
        rows = cur.fetchall()
    except sqlite3.Error as e:
        msg = str(e).lower()
        if "no such table" in msg:
            return []
        raise ValueError(f"Could not read OpenBot message usage data: {e}")
    finally:
        con.close()

    messages: list[OpenBotMessage] = []
    for row in rows:
        data = _safe_json_obj(row["data"])
        # Parse only tokens/model/time/cost/agent.
        tokens = data.get("tokens") if isinstance(data.get("tokens"), dict) else {}
        cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
        model_obj = data.get("model")
        model_id, provider = parse_model(model_obj)
        agent = str(data.get("agent")).strip() if data.get("agent") not in (None, "") else "unknown"

        input_tokens = _to_int(tokens.get("input"))
        output_tokens = _to_int(tokens.get("output"))
        reasoning_tokens = _to_int(tokens.get("reasoning"))
        cache_read = _to_int(cache.get("read"))
        cache_write = _to_int(cache.get("write"))
        total = input_tokens + output_tokens + reasoning_tokens + cache_read + cache_write
        cost = _to_float(data.get("cost"))

        # Prefer message time.created/completed from data; fallback to time_created column.
        time_obj = data.get("time") if isinstance(data.get("time"), dict) else {}
        ts = time_obj.get("created") or time_obj.get("completed") or row["time_created"]
        dt = _ms_to_local_dt(ts)
        if dt is None:
            created_at, date, hour_key, minute_key = "unknown", "unknown", "unknown", "unknown"
        else:
            created_at = dt.isoformat(timespec="seconds")
            date = dt.date().isoformat()
            hour_key = dt.strftime("%Y-%m-%d %H:00")
            minute_key = dt.strftime("%Y-%m-%d %H:%M")

        messages.append(
            OpenBotMessage(
                id=str(row["id"]),
                session_id=str(row["session_id"] or ""),
                model_id=model_id,
                provider=provider,
                agent=agent,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                reasoning_tokens=reasoning_tokens,
                cache_read_tokens=cache_read,
                cache_write_tokens=cache_write,
                total_tokens=total,
                cost=cost,
                created_at=created_at,
                date=date,
                hour_key=hour_key,
                minute_key=minute_key,
            )
        )
    return messages

def aggregate_openbot(sessions: list[OpenBotSession]) -> dict[str, Any]:
    total_input = sum(s.input_tokens for s in sessions)
    total_output = sum(s.output_tokens for s in sessions)
    total_reasoning = sum(s.reasoning_tokens for s in sessions)
    total_cache_read = sum(s.cache_read_tokens for s in sessions)
    total_cache_write = sum(s.cache_write_tokens for s in sessions)
    total_tokens = sum(s.total_tokens for s in sessions)
    total_cost = sum(s.cost for s in sessions)
    has_price_data = any(s.cost > 0 for s in sessions)

    by_model: dict[str, dict[str, Any]] = {}
    by_day: dict[str, dict[str, Any]] = {}
    by_provider: dict[str, dict[str, Any]] = {}

    for s in sessions:
        model_key = f"{s.provider}/{s.model_id}" if s.provider != "unknown" else s.model_id
        m = by_model.setdefault(
            model_key,
            {
                "model": s.model_id,
                "provider": s.provider,
                "label": model_key,
                "sessions": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
            },
        )
        m["sessions"] += 1
        m["input_tokens"] += s.input_tokens
        m["output_tokens"] += s.output_tokens
        m["reasoning_tokens"] += s.reasoning_tokens
        m["cache_read_tokens"] += s.cache_read_tokens
        m["cache_write_tokens"] += s.cache_write_tokens
        m["total_tokens"] += s.total_tokens
        m["cost"] += s.cost

        p = by_provider.setdefault(s.provider, {"provider": s.provider, "sessions": 0, "total_tokens": 0, "cost": 0.0})
        p["sessions"] += 1
        p["total_tokens"] += s.total_tokens
        p["cost"] += s.cost

        day = s.date or "unknown"
        d = by_day.setdefault(
            day,
            {
                "date": day,
                "sessions": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "total_tokens": 0,
                "cost": 0.0,
            },
        )
        d["sessions"] += 1
        d["input_tokens"] += s.input_tokens
        d["output_tokens"] += s.output_tokens
        d["reasoning_tokens"] += s.reasoning_tokens
        d["cache_read_tokens"] += s.cache_read_tokens
        d["cache_write_tokens"] += s.cache_write_tokens
        d["total_tokens"] += s.total_tokens
        d["cost"] += s.cost

    def day_key(x: dict[str, Any]) -> tuple[int, str]:
        return (1, "") if x["date"] == "unknown" else (0, x["date"])

    models = sorted(by_model.values(), key=lambda x: x["total_tokens"], reverse=True)
    providers = sorted(by_provider.values(), key=lambda x: x["total_tokens"], reverse=True)
    days = sorted(by_day.values(), key=day_key)
    for group in models + providers + days:
        if "cost" in group:
            group["cost"] = round(group["cost"], 6)

    # last_updated based on most recent created_at
    last_updated = None
    for s in sessions:
        if s.created_at and s.created_at != "unknown":
            if last_updated is None or s.created_at > last_updated:
                last_updated = s.created_at

    return {
        "totals": {
            "sessions": len(sessions),
            "input_tokens": total_input,
            "output_tokens": total_output,
            "reasoning_tokens": total_reasoning,
            "cache_read_tokens": total_cache_read,
            "cache_write_tokens": total_cache_write,
            "total_tokens": total_tokens,
            "cost": round(total_cost, 6),
            "has_price_data": has_price_data,
        },
        "by_model": models,
        "by_provider": providers,
        "by_day": days,
        "last_updated": last_updated,
    }


def _empty_hour_bucket(hour: int) -> dict[str, Any]:
    return {
        "hour": hour,
        "label": f"{hour:02d}:00",
        "messages": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "total_tokens": 0,
        "cost": 0.0,
    }


def aggregate_messages(messages: list[OpenBotMessage], now: datetime | None = None) -> dict[str, Any]:
    now_local = (now or datetime.now().astimezone()).astimezone()
    today = now_local.date().isoformat()
    current_hour_key = now_local.strftime("%Y-%m-%d %H:00")
    current_minute_key = now_local.strftime("%Y-%m-%d %H:%M")

    by_hour_map: dict[int, dict[str, Any]] = {h: _empty_hour_bucket(h) for h in range(24)}
    by_minute_map: dict[str, dict[str, Any]] = {}
    for i in range(29, -1, -1):
        dt = now_local.replace(second=0, microsecond=0) - timedelta(minutes=i)
        key = dt.strftime("%Y-%m-%d %H:%M")
        by_minute_map[key] = {"minute_key": key, "label": dt.strftime("%H:%M"), "total_tokens": 0, "messages": 0}

    today_tokens = 0
    this_hour_tokens = 0
    this_minute_tokens = 0
    last_message: dict[str, Any] | None = None

    for m in messages:
        if m.date == today:
            today_tokens += m.total_tokens
            try:
                hour = int(m.hour_key.split(" ")[1].split(":")[0])
            except Exception:
                hour = None
            if hour is not None and 0 <= hour <= 23:
                b = by_hour_map[hour]
                b["messages"] += 1
                b["input_tokens"] += m.input_tokens
                b["output_tokens"] += m.output_tokens
                b["reasoning_tokens"] += m.reasoning_tokens
                b["cache_read_tokens"] += m.cache_read_tokens
                b["cache_write_tokens"] += m.cache_write_tokens
                b["total_tokens"] += m.total_tokens
                b["cost"] += m.cost

        if m.hour_key == current_hour_key:
            this_hour_tokens += m.total_tokens
        if m.minute_key == current_minute_key:
            this_minute_tokens += m.total_tokens
        if m.minute_key in by_minute_map:
            by_minute_map[m.minute_key]["total_tokens"] += m.total_tokens
            by_minute_map[m.minute_key]["messages"] += 1

        # messages are read ASC; last valid one wins
        if m.created_at != "unknown":
            last_message = {
                "created_at": m.created_at,
                "model": m.model_id,
                "provider": m.provider,
                "total_tokens": m.total_tokens,
                "input_tokens": m.input_tokens,
                "output_tokens": m.output_tokens,
                "cache_read_tokens": m.cache_read_tokens,
            }

    by_hour = [by_hour_map[h] for h in range(24)]
    for b in by_hour:
        b["cost"] = round(float(b["cost"]), 6)
    by_minute_last30 = list(by_minute_map.values())

    return {
        "by_hour": by_hour,
        "by_minute_last30": by_minute_last30,
        "live": {
            "today_tokens": today_tokens,
            "this_hour_tokens": this_hour_tokens,
            "this_minute_tokens": this_minute_tokens,
            "last_message": last_message,
            "last_minute_timestamp": current_minute_key,
            "updated_at": now_local.isoformat(timespec="seconds"),
        },
    }


def build_openbot_response(db_path: Path | None = None, limit_recent: int = 5000, now: datetime | None = None) -> dict[str, Any]:
    path = _resolve_db_path(db_path)
    sessions = read_openbot_sessions(path)
    summary = aggregate_openbot(sessions)
    session_dicts = [s.to_dict() for s in sessions]
    recent = session_dicts[:limit_recent]

    # Messages are optional (older DBs may lack session_message). Degrade gracefully.
    try:
        messages = read_openbot_messages(path)
        message_stats = aggregate_messages(messages, now=now)
        message_count = len(messages)
    except ValueError:
        # table missing handled inside read_openbot_messages; other read errors degrade safely
        message_stats = aggregate_messages([], now=now)
        message_count = 0

    return {
        "ok": True,
        "source": str(path),
        "source_kind": "openbot_db",
        "summary": summary,
        "sessions": session_dicts,
        "recent_sessions": recent,
        "total_sessions": len(sessions),
        "message_count": message_count,
        "by_hour": message_stats["by_hour"],
        "by_minute_last30": message_stats["by_minute_last30"],
        "live": message_stats["live"],
        "privacy_note": "Reads local OpenBot session stats only (read-only). No data is sent anywhere.",
    }
