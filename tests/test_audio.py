import pymupdf
import pytest
from fastapi.testclient import TestClient

from app import audio
from app.main import create_app


def line(text, x=0.3, y=0.2):
    return [{"c": c, "s": 1, "x": x + i * 0.01, "y": y, "w": 0.01, "h": 0.02} for i, c in enumerate(text)]


def test_labels():
    keys = ["SBT/01-1.mp3", "SGK/01-01.mp3", "SGK/09-05.mp3", "SGK/11-02.mp3"]
    found = audio.labels([line("01-01"), line("01-1"), line("09-05英譯 p.229"), line("09 – 05"), line("09-06")], keys)
    assert [(t["key"], t["line"]) for t in found] == [
        ("SGK/01-01.mp3", 0), ("SBT/01-1.mp3", 1), ("SGK/09-05.mp3", 2), ("SGK/09-05.mp3", 3)]
    assert found[2]["w"] == pytest.approx(0.05)
    # Bảng tra từ, số trang, giá tiền, năm: không phải track.
    assert not audio.labels([line("11-02-22"), line("3-11-02"), line("2011-02"), line("11-023"), line("212")], keys)


def test_files_and_api(tmp_path):
    book = tmp_path / "sach"
    (book / "nghe").mkdir(parents=True)
    (tmp_path / "khac").mkdir()
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(book / "a.pdf")
    for f in ("nghe/01-10.mp3", "nghe/01-2.mp3", "nghe/doc.txt", "../bi-mat.mp3"):
        (book / f).write_bytes(b"0123456789")
    (tmp_path / "khac" / "05-01.MP3").write_bytes(b"x")
    c = TestClient(create_app(tmp_path / "a.db"))
    bid = c.post("/api/books", json={"paths": [str(book / "a.pdf")]}).json()["added"][0]
    url = f"/api/books/{bid}/audio"
    assert c.get(url).json()["keys"] == ["nghe/01-2.mp3", "nghe/01-10.mp3"]
    r = c.get(url + "/file", params={"key": "nghe/01-2.mp3"}, headers={"Range": "bytes=2-4"})
    assert (r.status_code, r.content, r.headers["content-type"]) == (206, b"234", "audio/mpeg")
    for bad in ("../bi-mat.mp3", "nghe/doc.txt", str(tmp_path / "bi-mat.mp3")):
        assert c.get(url + "/file", params={"key": bad}).status_code == 404
    assert c.post(url, json={"folder": str(tmp_path / "khong-co")}).status_code == 400
    assert c.post(url, json={"folder": str(tmp_path / "khac")}).json()["keys"] == ["05-01.MP3"]
