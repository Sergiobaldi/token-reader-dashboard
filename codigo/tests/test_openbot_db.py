import json
import sqlite3
from pathlib import Path

from app.openbot_db import aggregate_openbot, build_openbot_response, parse_model, read_openbot_sessions


def _make_db(path: Path) -> Path:
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.execute(
        """
        CREATE TABLE session_v2 (
            id TEXT,
            title TEXT,
            model TEXT,
            agent TEXT,
            cost REAL,
            tokens_input INTEGER,
            tokens_output INTEGER,
            tokens_reasoning INTEGER,
            tokens_cache_read INTEGER,
            tokens_cache_write INTEGER,
            time_created INTEGER,
            time_updated INTEGER
        )
        """
    )
    rows = [
        ("s1", "t1", '{"id":"big-pickle","providerID":"opencode"}', "agent-a", 0.0, 100, 20, 5, 1000, 0, 1767225600000, 1767225600000),  # 2026-01-01 UTC
        ("s2", "t2", '{"id":"gpt-4o","providerID":"openai"}', "agent-b", 0.25, 200, 50, 0, 10, 2, 1767312000000, 1767312000000),      # 2026-01-02 UTC
        ("s3", "t3", "plain-model", None, 0.0, 5, 1, 0, 0, 0, 0, 0),
    ]
    cur.executemany(
        """
        INSERT INTO session_v2 (id,title,model,agent,cost,tokens_input,tokens_output,tokens_reasoning,tokens_cache_read,tokens_cache_write,time_created,time_updated)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        rows,
    )
    con.commit()
    con.close()
    return path


def test_parse_model_json():
    assert parse_model('{"id":"big-pickle","providerID":"opencode"}') == ("big-pickle", "opencode")


def test_parse_model_plain_and_unknown():
    assert parse_model("gpt-4o") == ("gpt-4o", "unknown")
    assert parse_model("openai/gpt-4o") == ("gpt-4o", "openai")
    assert parse_model(None) == ("unknown", "unknown")


def test_read_openbot_sessions_from_temp_db(tmp_path: Path):
    db = _make_db(tmp_path / "opencode.db")
    sessions = read_openbot_sessions(db)
    assert len(sessions) == 3
    # ordered desc by time_created
    assert sessions[0].id == "s2"
    assert sessions[0].model_id == "gpt-4o"
    assert sessions[0].provider == "openai"
    assert sessions[0].total_tokens == 262
    assert sessions[1].id == "s1"
    assert sessions[1].cache_read_tokens == 1000
    assert sessions[2].date == "unknown"


def test_aggregate_openbot_sessions(tmp_path: Path):
    db = _make_db(tmp_path / "opencode.db")
    sessions = read_openbot_sessions(db)
    summary = aggregate_openbot(sessions)
    totals = summary["totals"]
    assert totals["sessions"] == 3
    assert totals["input_tokens"] == 305
    assert totals["output_tokens"] == 71
    assert totals["reasoning_tokens"] == 5
    assert totals["cache_read_tokens"] == 1010
    assert totals["cache_write_tokens"] == 2
    assert totals["total_tokens"] == 1393
    assert totals["cost"] == 0.25
    assert totals["has_price_data"] is True
    labels = [m["label"] for m in summary["by_model"]]
    assert "opencode/big-pickle" in labels
    assert "openai/gpt-4o" in labels


def test_build_openbot_response(tmp_path: Path):
    db = _make_db(tmp_path / "opencode.db")
    data = build_openbot_response(db, limit_recent=2)
    assert data["ok"] is True
    assert data["total_sessions"] == 3
    assert len(data["recent_sessions"]) == 2
    assert data["summary"]["totals"]["cache_read_tokens"] == 1010
    assert data["privacy_note"]
