import io
import json
import shutil
import zipfile

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app import ocr, share
from app.main import create_app
from app.pages import file_stamp

TEXT = "他笑超來很美"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.setattr(ocr, "recognize", lambda image: [])


def line(y, text=TEXT):
    return [{"c": c, "s": 0.95, "x": 0.1 + i * 0.05, "y": y, "w": 0.05, "h": 0.03, "g": f"F#{ord(c)}"} for i, c in enumerate(text)]


def user(folder, pdf=None):
    folder.mkdir()
    c = TestClient(create_app(folder / "app.db"))
    if pdf:
        shutil.copy(pdf, folder / "ten-khac.pdf")
        add(c, folder / "ten-khac.pdf")
    return c


def add(c, path):
    return c.post("/api/books", json={"paths": [str(path)]}).json()["added"][0]


@pytest.fixture
def pdf(tmp_path):
    doc = pymupdf.open()
    for _ in range(3):
        doc.new_page()
    doc.save(tmp_path / "goc.pdf")
    return tmp_path / "goc.pdf"


@pytest.fixture
def sender(tmp_path, pdf):
    c = user(tmp_path / "a", pdf)
    s = c.app.state.store
    s.save_ocr(1, 1, [line(0.1), line(0.2)])
    s.save_ocr(1, 2, [line(0.1)])
    c.post("/api/books/1/pages/1/fix", json={"kind": "char", "x": 0.22, "y": 0.11, "text": "起"})
    c.post("/api/books/1/pages/1/fix", json={"kind": "char", "x": 0.22, "y": 0.21, "text": "起"})
    c.post("/api/vocab", json={"word": "起來", "pinyin": "qǐ lái", "meaning": "lên", "sentence": "câu", "book": 1, "page": 1})
    c.post("/api/review/1", json={"grade": "easy"})
    s.add_turn(None, {"kind": "ask", "question": "BIMAT", "selection": "", "context": ""}, "BIMAT", [], 1, 1)
    (tmp_path / "a" / "gemini.key").write_text("BIMAT-KEY")
    return c


def texts(c, page=1, book=1):
    return ["".join(x["c"] for x in l["chars"]) for l in c.get(f"/api/books/{book}/pages/{page}/text").json()["lines"]]


def load(c, data):
    return c.post("/api/share", content=data)


def test_share_to_empty_user(sender, tmp_path, pdf):
    data = sender.get("/api/share").content
    raw = zipfile.ZipFile(io.BytesIO(data)).read(share.NAME).decode()
    assert "BIMAT" not in raw and "ease" not in raw and "due" not in raw and str(tmp_path.name) not in raw
    b = user(tmp_path / "b", pdf)
    r = load(b, data).json()
    assert r == {"books": [{"title": "ten-khac", "pages": 2, "fixes": 2}], "missing": [], "words": 1}
    assert texts(b) == ["他笑起來很美"] * 2 and texts(b, 2) == [TEXT]
    assert b.app.state.store.votes(1, ["F#36229"]) == {"F#36229": {"超": 3}}
    v = b.get("/api/vocab").json()[0]
    assert (v["reps"], v["book"], v["page"]) == (0, 1, 1)
    again = load(b, data).json()  # nhập lại không tạo bản trùng
    assert again["books"][0] == {"title": "ten-khac", "pages": 0, "fixes": 0} and again["words"] == 0


def test_receiver_data_always_wins(sender, tmp_path, pdf):
    b = user(tmp_path / "b", pdf)
    s = b.app.state.store
    s.save_ocr(1, 1, [line(0.1, "我笑超來很美"), line(0.2)])
    b.post("/api/books/1/pages/1/fix", json={"kind": "char", "x": 0.23, "y": 0.12, "text": "趣"})
    b.post("/api/vocab", json={"word": "起來", "pinyin": "qǐ lái", "meaning": "của tôi"})
    b.post("/api/review/1", json={"grade": "good"})
    before = b.get("/api/vocab").json()
    r = load(b, sender.get("/api/share").content).json()
    assert r["books"][0]["pages"] == 1 and r["words"] == 0
    assert texts(b) == ["我笑趣來很美", "他笑起來很美"]
    assert b.get("/api/vocab").json() == before


def test_book_added_later(sender, tmp_path, pdf):
    data = sender.get("/api/share").content
    b = user(tmp_path / "b")
    r = load(b, data).json()
    assert r["missing"] == ["ten-khac"] and r["words"] == 1
    book = add(b, pdf)
    assert load(b, data).json()["books"][0]["pages"] == 2
    assert b.get("/api/vocab").json()[0]["book"] == book


def test_different_pdf_does_not_match(sender, tmp_path, pdf):
    data = sender.get("/api/share").content
    other = tmp_path / "khac.pdf"
    raw = bytearray(pdf.read_bytes())
    other.write_bytes(raw + b"\n")
    b = user(tmp_path / "b", other)
    assert load(b, data).json()["missing"] == ["ten-khac"]
    assert not b.app.state.store.done_pages(1)


def test_export_options(sender, tmp_path):
    raw = zipfile.ZipFile(io.BytesIO(sender.get("/api/share?words=false").content)).read(share.NAME)
    assert json.loads(raw)["words"] == [] and len(json.loads(raw)["books"]) == 1
    (tmp_path / "a" / "ten-khac.pdf").unlink()
    r = sender.get("/api/share")
    assert r.headers["x-skipped"] == "1" and len(share.read(r.content).words) == 1


def pack(**over):
    body = {"format": 1, "books": [], "words": [], **over}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(share.NAME, json.dumps(body))
    return buf.getvalue()


def test_bad_files_are_refused_and_change_nothing(sender, tmp_path, pdf):
    b = user(tmp_path / "b", pdf)
    good = json.loads(zipfile.ZipFile(io.BytesIO(sender.get("/api/share").content)).read(share.NAME))
    evil = json.loads(json.dumps(good["books"]))
    evil[0]["ocr"]["1"][0][0]["x"] = "0;background:url(//evil)"
    for data in (b"khong phai zip", pack(format=2), pack(books=evil), pack(words=[{"word": 1}])):
        r = load(b, data)
        assert r.status_code == 400 and "file" in r.json()["detail"].lower()
    assert b.get("/api/vocab").json() == [] and not b.app.state.store.done_pages(1)
    # trang ngoài sách bị bỏ, không làm hỏng phần còn lại
    good["books"][0]["ocr"]["99"] = good["books"][0]["ocr"]["1"]
    assert load(b, pack(**good)).json()["books"][0]["pages"] == 2
    assert b.post("/api/share", content=b"x", headers={"origin": "https://evil.example"}).status_code == 403
