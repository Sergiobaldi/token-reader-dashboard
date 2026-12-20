import json
from pathlib import Path

import pytest

from app.parser import (
    MAX_FOLDER_FILES,
    MAX_TOTAL_RECORDS,
    aggregate,
    load_records_from_path,
    load_records_from_upload,
    normalize_record,
)


def test_normalize_computes_total_and_defaults():
    r = normalize_record({"date": "2026-12-01", "model": "gpt-4o", "prompt_tokens": 10, "completion_tokens": 5})
    assert r.total_tokens == 15
    assert r.provider == "unknown"
    assert r.requests == 1
    assert r.date == "2026-12-01"


def test_normalize_handles_missing_total():
    r = normalize_record({"model": "x", "prompt_tokens": 10})
    assert r.total_tokens is None
    assert r.completion_tokens is None


def test_normalize_accepts_alternate_names_and_timestamp():
    r = normalize_record({"timestamp": "2026-12-06T10:30:00Z", "model_name": "m", "input_tokens": "3", "output_tokens": "4", "total_cost": "0.1"})
    assert r.date == "2026-12-06"
    assert r.prompt_tokens == 3
    assert r.completion_tokens == 4
    assert r.total_tokens == 7
    assert r.cost == 0.1


def test_normalize_parses_cost_with_dollar_sign():
    r = normalize_record({"model": "m", "total_tokens": 10, "cost": "$1.25"})
    assert r.cost == 1.25


def test_load_csv(tmp_path: Path):
    p = tmp_path / "usage.csv"
    p.write_text("date,model,prompt_tokens,completion_tokens,cost\n2026-12-01,gpt-4o,10,5,0.01\n", encoding="utf-8")
    records = load_records_from_path(p)
    assert len(records) == 1
    assert records[0].total_tokens == 15
    assert records[0].cost == 0.01


def test_load_json_list(tmp_path: Path):
    p = tmp_path / "usage.json"
    p.write_text(json.dumps([{"date": "2026-12-01", "model": "a", "total_tokens": 100, "requests": 2}]), encoding="utf-8")
    records = load_records_from_path(p)
    assert len(records) == 1
    assert records[0].total_tokens == 100
    assert records[0].requests == 2


def test_load_folder_reads_supported_files(tmp_path: Path):
    (tmp_path / "a.csv").write_text("date,model,total_tokens\n2026-12-01,a,10\n", encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps([{"date": "2026-12-02", "model": "b", "total_tokens": 20}]), encoding="utf-8")
    (tmp_path / "note.txt").write_text("ignore", encoding="utf-8")
    records = load_records_from_path(tmp_path)
    assert len(records) == 2
    assert sum(r.total_tokens for r in records) == 30


def test_load_folder_rejects_too_many_files(tmp_path: Path):
    for i in range(MAX_FOLDER_FILES + 1):
        (tmp_path / f"f{i}.csv").write_text("date,model,total_tokens\n2026-12-01,a,1\n", encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load_records_from_path(tmp_path)
    assert "Too many data files" in str(e.value)


def test_load_folder_rejects_too_many_records(tmp_path: Path):
    # two files, combined over MAX_TOTAL_RECORDS
    rows = [{"date": "2026-12-01", "model": "m", "total_tokens": 1} for _ in range(MAX_TOTAL_RECORDS // 2 + 10)]
    (tmp_path / "a.json").write_text(json.dumps(rows), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load_records_from_path(tmp_path)
    assert "Too many records" in str(e.value)


def test_aggregate_groups_and_totals():
    rows = [
        normalize_record({"date": "2026-12-01", "model": "a", "prompt_tokens": 10, "completion_tokens": 5, "cost": 0.1, "requests": 2}),
        normalize_record({"date": "2026-12-01", "model": "b", "prompt_tokens": 3, "completion_tokens": 7, "cost": 0.2, "requests": 1}),
        normalize_record({"date": "2026-12-02", "model": "a", "total_tokens": 20, "requests": 1}),
    ]
    summary = aggregate(rows)
    assert summary["totals"]["records"] == 3
    assert summary["totals"]["requests"] == 4
    assert summary["totals"]["prompt_tokens"] == 13
    assert summary["totals"]["completion_tokens"] == 12
    assert summary["totals"]["total_tokens"] == 45
    assert summary["totals"]["cost"] == 0.3
    models = {m["model"]: m for m in summary["by_model"]}
    assert models["a"]["total_tokens"] == 35
    assert models["b"]["total_tokens"] == 10
    days = {d["date"]: d for d in summary["by_day"]}
    assert days["2026-12-01"]["total_tokens"] == 25
    assert days["2026-12-02"]["total_tokens"] == 20


def test_upload_csv():
    content = b"date,model,prompt_tokens,completion_tokens\n2026-12-01,gpt-4o,1,2\n"
    records = load_records_from_upload("usage.csv", content)
    assert len(records) == 1
    assert records[0].total_tokens == 3


def test_upload_rejects_too_many_records():
    rows = [{"date": "2026-12-01", "model": "m", "total_tokens": 1} for _ in range(MAX_TOTAL_RECORDS + 1)]
    content = json.dumps(rows).encode("utf-8")
    with pytest.raises(ValueError) as e:
        load_records_from_upload("big.json", content)
    assert "Too many records" in str(e.value)


def test_bad_extension_raises(tmp_path: Path):
    p = tmp_path / "usage.txt"
    p.write_text("x", encoding="utf-8")
    try:
        load_records_from_path(p)
        assert False, "expected ValueError"
    except ValueError as e:
        assert "Unsupported file type" in str(e)
