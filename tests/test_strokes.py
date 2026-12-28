import json

from app import strokes


def test_traditional_characters_have_strokes():
    for ch, n in (("起", 10), ("臺", 14), ("學", 16)):
        assert len(json.loads(strokes.get(ch))["strokes"]) == n


def test_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    with TestClient(create_app(tmp_path / "t.db")) as c:
        assert c.get("/api/strokes/來").json()["medians"]
        assert c.get("/api/strokes/嚐").status_code == 404
        monkeypatch.setattr(strokes, "DB", tmp_path / "none.db")
        r = c.get("/api/strokes/來")
        assert r.status_code == 404 and "run.bat" in r.json()["detail"]
