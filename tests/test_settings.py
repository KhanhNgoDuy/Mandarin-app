import pytest
from fastapi.testclient import TestClient

from app import gemini, ocr, settings
from app.main import create_app
from app.store import STEPS, Store, schedule


@pytest.fixture
def c(tmp_path):
    before = ocr.worker.idle
    yield TestClient(create_app(tmp_path / "a.db"))
    ocr.worker.idle = before


def test_defaults_match_old_schedule(c):
    assert c.get("/api/settings").json()["values"]["review"] == STEPS
    assert c.post("/api/settings/preview", json=STEPS).json()["good"] == [1, 6, 15, 38, 95]


def test_saved_settings_are_used_and_survive_restart(c, tmp_path, monkeypatch):
    v = c.get("/api/settings").json()["values"]
    v["review"] |= {"again": 3, "good1": 2, "easy1": 7, "easy2": 9}
    v["gemini"] |= {"translate_model": "gemini-x", "translate_thinking": "low", "patience": 20, "history": 5}
    v["ocr"] |= {"idle": 45, "ahead": 0}
    assert c.put("/api/settings", json=v).json()["values"] == v
    assert ocr.worker.idle == 45
    c2 = TestClient(create_app(tmp_path / "a.db"))
    assert c2.get("/api/settings").json()["values"] == v
    w = [c2.post("/api/vocab", json={"word": x}).json()["id"] for x in "ab"]
    assert c2.post(f"/api/review/{w[0]}", json={"grade": "good"}).json()["interval"] == 2
    again = c2.post(f"/api/review/{w[1]}", json={"grade": "again"}).json()
    assert 170 < again["due"] - again["created"] < 190
    seen = []
    monkeypatch.setattr(gemini, "ask", lambda key, turns, *a: seen.append(a) or ("ok", []))
    c2.post("/api/translate", json={"sentence": "你好"})
    assert seen == [(("gemini-x", "low"), (gemini.MODEL, "low"), 20, 5)]


@pytest.mark.parametrize("group, change, text", [
    ("review", {"good1": 9}, "tăng dần"), ("review", {"hard2": 1, "hard1": 1, "good1": 4, "good2": 3}, "ngắn hơn"),
    ("review", {"again": 0}, "again"), ("gemini", {"ask_model": "../../x"}, "ask_model"), ("gemini", {"ask_thinking": "max"}, "ask_thinking")])
def test_bad_values_are_refused(c, group, change, text):
    v = c.get("/api/settings").json()["values"]
    v[group] |= change
    r = c.put("/api/settings", json=v)
    assert r.status_code == 400 and text in r.json()["detail"]
    assert c.get("/api/settings").json()["values"] != v


def test_damaged_group_falls_back_alone(tmp_path):
    s = Store(tmp_path / "a.db")
    s.run("INSERT INTO settings VALUES('review', 'hỏng'), ('ocr', '{\"idle\": 30, \"ahead\": 1}')")
    got = settings.load(s)
    assert got.review == settings.Review() and got.ocr.idle == 30


def test_spread_and_longest():
    slow = STEPS | {"spread": 50, "longest": 20}
    assert schedule(2.5, 10, 3, "good", slow)[1] == 18 and schedule(2.5, 15, 3, "good", slow)[1] == 20


def test_model_list_only_has_text_models(monkeypatch):
    names = ["gemini-helium", "gemini-3.5-flash-lite", "gemini-nano-banana-3", "gemini-2.5-flash-preview-tts", "gemma-3", "gemini-embedding-001"]
    monkeypatch.setattr(gemini, "_call", lambda *a: {"models": [{"name": "models/" + n} for n in names]})
    assert gemini.list_models("k") == ["gemini-3.5-flash-lite", "gemini-helium"]


def test_zero_spread_repeats_at_a_fixed_interval(c):
    fixed = STEPS | {"spread": 0, "hard1": 1, "good1": 2, "easy1": 3}  # Dễ = 3 dù "lần hai" của Được đang là 6
    assert c.post("/api/settings/preview", json=fixed).json() == {"hard": [1] * 5, "good": [2] * 5, "easy": [3] * 5}
    assert schedule(2.5, 95, 5, "easy", fixed)[1] == 3  # từ đã giãn xa cũng về chu kỳ cố định
    assert schedule(2.5, 3, 2, "again", fixed)[1:3] == (0, 0)
    assert c.post("/api/settings/preview", json=fixed | {"good1": 9}).status_code == 400
    assert c.post("/api/settings/preview", json=STEPS | {"spread": -1}).status_code == 400
