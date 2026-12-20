from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app


client = TestClient(app)


def test_health():
    r = client.get('/api/health')
    assert r.status_code == 200
    assert r.json()['ok'] is True


def test_load_path_and_summary(tmp_path, monkeypatch):
    # Allow tmp_path as root for this test (path safety is tested separately).
    monkeypatch.setattr(main_module, "ALLOWED_ROOT", tmp_path.resolve())
    p = tmp_path / 'usage.csv'
    p.write_text('date,model,prompt_tokens,completion_tokens,cost\n2026-12-01,gpt-4o,10,5,0.01\n2026-12-02,gpt-4o,1,2,0.02\n', encoding='utf-8')
    r = client.post('/api/load-path', json={'path': str(p)})
    assert r.status_code == 200
    data = r.json()
    assert data['ok'] is True
    assert data['summary']['totals']['total_tokens'] == 18
    assert data['summary']['totals']['cost'] == 0.03
    assert len(data['records']) == 2
    assert data['truncated'] is False
    assert data['total_records'] == 2


def test_load_path_rejects_outside_project():
    # Repro from verifier: '..' resolved outside the project codigo folder.
    r = client.post('/api/load-path', json={'path': '..'})
    assert r.status_code == 400
    detail = r.json()['detail']
    assert 'Access denied' in detail
    assert 'project folder' in detail


def test_load_path_rejects_absolute_outside_project(tmp_path):
    outside = tmp_path / 'outside.csv'
    outside.write_text('date,model,total_tokens\n2026-12-01,a,1\n', encoding='utf-8')
    r = client.post('/api/load-path', json={'path': str(outside)})
    assert r.status_code == 400
    assert 'Access denied' in r.json()['detail']


def test_upload_json():
    content = b'[{"date":"2026-12-01","model":"m","input_tokens":2,"output_tokens":3}]'
    r = client.post('/api/upload', files={'file': ('usage.json', content, 'application/json')})
    assert r.status_code == 200
    data = r.json()
    assert data['summary']['totals']['total_tokens'] == 5


def test_upload_rejects_too_many_records():
    # Over MAX_TOTAL_RECORDS should be rejected with clear error (no inconsistent truncation).
    import json
    rows = [{"date": "2026-12-01", "model": "m", "total_tokens": 1} for _ in range(5001)]
    content = json.dumps(rows).encode('utf-8')
    r = client.post('/api/upload', files={'file': ('big.json', content, 'application/json')})
    assert r.status_code == 400
    assert 'Too many records' in r.json()['detail']


def test_bad_path_returns_404_inside_project(monkeypatch, tmp_path):
    monkeypatch.setattr(main_module, "ALLOWED_ROOT", tmp_path.resolve())
    r = client.post('/api/load-path', json={'path': str(tmp_path / 'missing.csv')})
    assert r.status_code == 404


def test_bad_upload_returns_400():
    r = client.post('/api/upload', files={'file': ('usage.txt', b'hello', 'text/plain')})
    assert r.status_code == 400
