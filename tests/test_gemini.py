import json
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import gemini
from app.main import create_app

KEY = "AIza-test-key-123"


class Fake:
    """Đóng vai máy chủ Google: ghi lại yêu cầu, trả lời theo kịch bản."""
    def __init__(self):
        self.sent, self.fail = [], []

    def __call__(self, method, url, json=None, headers=None, timeout=None):
        self.sent.append((method, url, json, headers))
        if self.fail:
            f = self.fail.pop(0)
            if isinstance(f, Exception):
                raise f
            return httpx.Response(f[0], json=f[1])
        if method == "GET":
            return httpx.Response(200, json={"name": "models/x"})
        n = len([1 for s in self.sent if s[0] == "POST"])
        return httpx.Response(200, json={"status": "completed", "steps": [
            {"type": "thought", "signature": f"sig{n}"},
            {"type": "model_output", "content": [{"type": "text", "text": f"trả lời {n}"}]}]})

    @property
    def input(self):
        return self.sent[-1][2]["input"]


@pytest.fixture
def g(tmp_path, monkeypatch):
    fake = Fake()
    monkeypatch.setattr(gemini.httpx, "request", fake)
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    fake.db = tmp_path / "app.db"
    fake.c = TestClient(create_app(fake.db))
    return fake


def with_key(g):
    assert g.c.post("/api/gemini", json={"key": f" {KEY}\n"}).json()["ready"]
    return g.c


def test_key_stays_private(g):
    assert not g.c.get("/api/gemini").json()["ready"]
    assert g.c.post("/api/translate", json={"sentence": "你好"}).status_code == 401
    assert g.c.post("/api/gemini", json={"key": "khóa có dấu"}).status_code == 400
    assert not g.sent
    c = with_key(g)
    assert KEY not in c.get("/api/gemini").text
    c.post("/api/translate", json={"sentence": "你好"})
    assert KEY not in g.sent[-1][1] and KEY not in json.dumps(g.sent[-1][2])
    assert KEY.encode() not in b"".join(p.read_bytes() for p in g.db.parent.glob("app.db*"))
    assert not c.delete("/api/gemini").json()["ready"]


def test_bad_key_is_not_saved(g):
    g.fail = [(400, [{"error": {"message": "API key not valid.", "details": [{"reason": "API_KEY_INVALID"}]}}])]
    r = g.c.post("/api/gemini", json={"key": KEY})
    assert r.status_code == 401 and "không đúng" in r.json()["detail"]
    assert not g.c.get("/api/gemini").json()["ready"]


def test_translate_then_follow_up_keeps_context(g):
    c = with_key(g)
    t = {"sentence": "她笑起來很美。", "context": "trang A", "book": 1, "page": 10}
    assert c.post("/api/translate", json={**t, "saved_only": True}).json() is None
    chat = c.post("/api/translate", json=t).json()
    assert chat["turns"][0]["answer"] == "trả lời 1"
    body = g.sent[-1][2]
    assert body["model"] == gemini.FAST_MODEL and body["generation_config"] == {"thinking_level": "minimal"}
    assert body["store"] is False and "她笑起來很美。" in body["input"][0]["content"] and "trang A" in body["input"][0]["content"]
    # dịch lại câu cũ: lấy bản đã lưu, không gọi mạng
    n = len(g.sent)
    assert c.post("/api/translate", json=t).json()["id"] == chat["id"] and len(g.sent) == n
    # hỏi tiếp, kể cả sau khi mở lại app
    c2 = TestClient(create_app(g.db))
    again = c2.post("/api/ask", json={"chat": chat["id"], "question": "起來 là gì?", "context": "trang A"}).json()
    assert [x["answer"] for x in again["turns"]] == ["trả lời 1", "trả lời 2"]
    assert g.sent[-1][2]["model"] == gemini.MODEL
    assert [s["type"] for s in g.input] == ["user_input", "thought", "model_output", "user_input"]
    assert g.input[1] == {"type": "thought", "signature": "sig1"}
    assert g.input[3]["content"] == "起來 là gì?"  # trang không đổi nên không gửi lại
    c2.post("/api/ask", json={"chat": chat["id"], "question": "còn đây?", "context": "trang B", "selection": "超商"})
    assert "trang B" in g.input[-1]["content"] and "超商" in g.input[-1]["content"]
    # hội thoại mới không dính hội thoại cũ
    c2.post("/api/ask", json={"question": "chào"})
    assert g.input == [{"type": "user_input", "content": "chào"}]
    assert len(c2.get("/api/chats").json()) == 2
    c2.delete(f"/api/chats/{chat['id']}")
    assert c2.get(f"/api/chats/{chat['id']}").status_code == 404
    assert c2.post("/api/ask", json={"chat": chat["id"], "question": "x"}).status_code == 404


def test_long_chat_is_trimmed_but_keeps_first_turn():
    turns = [{"kind": "ask", "question": f"q{i}", "selection": "", "context": "", "steps": [{"type": "model_output", "n": i}]}
             for i in range(50)]
    sent = [s["content"] for s in gemini.build_input(turns) if s["type"] == "user_input"]
    assert len(sent) == gemini.KEEP and sent[0] == "q0" and sent[1] == "q31" and sent[-1] == "q49"


@pytest.mark.parametrize("fail, status, text", [
    ([httpx.ConnectError("x")], 502, "mạng"),
    ([httpx.ReadTimeout("x")], 504, "quá lâu"),
    ([(429, {"error": {"message": "quota"}})], 429, "hết lượt"),
    ([(503, {}), (503, {})], 502, "quá tải"),
    ([(200, {"status": "completed", "steps": []})], 502, "không đưa ra"),
])
def test_failures_are_explained_and_save_nothing(g, fail, status, text):
    c = with_key(g)
    g.fail = fail
    r = c.post("/api/ask", json={"question": "hi"})
    assert r.status_code == status and text in r.json()["detail"]
    assert c.get("/api/chats").json() == []


def test_retries_once_when_busy(g):
    c = with_key(g)
    g.fail = [(503, {})]
    assert c.post("/api/ask", json={"question": "hi"}).status_code == 200


def test_stuck_request_gets_a_backup():
    release, calls = threading.Event(), []

    def call(first, second):
        calls.append(1)
        r = first if len(calls) == 1 else second
        if r == "stuck":
            release.wait(5)
        if isinstance(r, Exception):
            raise r
        return r

    def run(first, second=None):
        calls.clear()
        return gemini._first(lambda: call(first, second), 0.05)

    start = time.time()
    assert run("ok") == "ok" and len(calls) == 1
    assert run("stuck", "backup") == "backup" and len(calls) == 2
    with pytest.raises(gemini.GeminiError):  # lỗi thật (sai key, hết lượt) báo ngay, không gửi lại
        run(gemini.GeminiError(429, "x"))
    assert len(calls) == 1 and time.time() - start < 2
    # Yêu cầu dự phòng lỗi thì vẫn chờ yêu cầu đầu.
    threading.Timer(0.3, release.set).start()
    assert run("stuck", gemini.GeminiError(429, "x")) == "stuck"


def test_model_check_tells_paid_only_from_busy(g):
    c = with_key(g)
    zero = {"error": {"message": "Rate limit exceeded for model x (limit: 0 input tokens per minute on Free Tier)."}}
    used = {"error": {"message": "Rate limit exceeded for model x (limit: 10 requests per minute on Free Tier)."}}
    check = lambda: c.post("/api/gemini/check", json={"model": "gemini-x"}).json()["state"]
    for fail, state in (([], "ok"), ([(429, zero)], "no"), ([(429, used)], "ok"), ([(404, {})], "no"),
                        ([(503, {}), (503, {})], "unknown"), ([httpx.ReadTimeout("x")], "unknown")):
        g.fail = list(fail)
        assert check() == state
    g.fail = [(429, zero)]
    assert "không dùng được model" in c.post("/api/ask", json={"question": "hi"}).json()["detail"]
