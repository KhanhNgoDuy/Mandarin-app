import pymupdf
import pytest
from fastapi.testclient import TestClient

from app import ocr, pages
from app.main import create_app

FONT = r"C:\Windows\Fonts\kaiu.ttf"
TEXT = ["白小姐笑起來很美。", "大部分的超商裡應該都有。", "听起来不远，谢谢！"]


def ch(c, x=0.1, y=0.1, s=0.99, g=None, old=None, h=0.02):
    d = {"c": c, "s": s, "x": x, "y": y, "w": 0.02, "h": h}
    return d | ({"g": g} if g else {}) | ({"old": old} if old else {})


def final(lines, votes={}, gfix={}, fixes=()):
    return pages.resolve(lines, votes, gfix, fixes)


def test_wrong_pdf_code_does_not_override_ocr():
    c = final([[ch("起", g="f#43", old="超")]], {"f#43": {"起": 9}})[0][0]
    assert c["c"] == "起" and not c["flag"] and c["alts"] == ["超"]


def test_majority_fixes_outlier_and_flags():
    c = final([[ch("超", s=0.7, g="f#43")]], {"f#43": {"起": 9, "超": 1}})[0][0]
    assert c["c"] == "起" and c["flag"] and "超" in c["alts"]


def test_weak_majority_only_flags():
    c = final([[ch("超", s=0.7, g="f#1")]], {"f#1": {"超": 1, "起": 1.5}})[0][0]
    assert c["c"] == "超" and c["flag"]


def test_sure_ocr_not_overridden_by_neighbour_votes():
    c = final([[ch("路", s=1.0, g="f#2")]], {"f#2": {"东": 9, "路": 1}})[0][0]
    assert c["c"] == "路" and not c["flag"]


def test_real_chao_shang_kept():
    assert final([[ch("超", g="f#7", old="超")]], {"f#7": {"超": 4}})[0][0]["c"] == "超"


def test_low_confidence_flag_only_for_han():
    r = final([[ch("起", s=0.4), ch("a", x=0.2, s=0.4)]])[0]
    assert r[0]["flag"] and not r[1]["flag"]


def test_manual_fix_wins_and_line_fix_changes_length():
    line = [ch("超", 0.1, g="f#1"), ch("商", 0.12)]
    fix = {"kind": "char", "x": 0.11, "y": 0.11, "text": "起"}
    assert final([line], {"f#1": {"超": 9}}, {"f#1": "趣"}, [fix])[0][0]["c"] == "起"
    r = final([line], fixes=[dict(fix, kind="line", text="起來了")])[0]
    assert "".join(c["c"] for c in r) == "起來了" and abs(r[-1]["x"] + r[-1]["w"] - 0.14) < 1e-9


def test_speaker_column_joined_to_rows():
    col = [ch("安", 0.1, 0.10), ch("路", 0.1, 0.15)]
    rows = [[ch("同", 0.16, 0.10), ch("：", 0.18, 0.10)], [ch("人", 0.16, 0.15), ch("：", 0.18, 0.15)]]
    out = pages.split_columns([col] + rows)
    assert ["".join(c["c"] for c in l) for l in out] == ["安同：", "路人："]


def test_restore_spaces():
    line = [(c, 1, 0, 0, 1, 1) for c in "Howdo你好"]
    assert "".join(c[0] for c in ocr.restore_spaces("How do 你 好", line)) == "How do 你好"
    assert ocr.restore_spaces("khác hẳn", line) == line
    mixed = ocr.restore_spaces("看 and 走 .", [(c, 1, 0, 0, 1, 1) for c in "看and走."])
    assert [c[0] for c in mixed] == ["看", " a", "n", "d ", "走", " ."]


def make_pdf(path, scanned):
    doc = pymupdf.open()
    page = doc.new_page()
    y = 100
    for i, t in enumerate(TEXT):
        page.insert_text((60, y), t, fontname="F" if i < 2 else "S", fontfile=FONT if i < 2 else r"C:\Windows\Fonts\simsun.ttc", fontsize=22)
        y += 50
    pix = page.get_pixmap(dpi=200)
    out = pymupdf.open()
    p = out.new_page()
    p.insert_image(p.rect, pixmap=pix)
    if not scanned:  # lớp chữ ẩn cố ý sai: 起 -> 超
        p.insert_text((60, 100), TEXT[0].replace("起", "超"), fontname="F", fontfile=FONT, fontsize=22, render_mode=3)
    out.save(path)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("books")
    make_pdf(d / "scan.pdf", True)
    make_pdf(d / "wrong.pdf", False)
    c = TestClient(create_app(d / "app.db"))
    assert c.post("/api/books", json={"paths": [str(d)]}).json() == {"added": [1, 2], "skipped": []}
    return c


def lines(payload):
    return ["".join(c["c"] for c in l["chars"]) for l in payload["lines"]]


@pytest.mark.parametrize("book", [1, 2])
def test_ocr_end_to_end(client, book):
    r = client.get(f"/api/books/{book}/pages/1/text")
    assert r.status_code == 200, r.text
    assert lines(r.json()) == TEXT


def test_fix_survives_rescan(client):
    p = client.get("/api/books/2/pages/1/text").json()
    c = p["lines"][0]["chars"][4]
    assert c["c"] == "起"
    at = {"x": c["x"] + c["w"] / 2, "y": c["y"] + c["h"] / 2}
    r = client.post("/api/books/2/pages/1/fix", json={"kind": "char", "text": "趣", **at}).json()
    assert "趣" in lines(r)[0]
    client.app.state.store.run("DELETE FROM ocr")
    again = client.get("/api/books/2/pages/1/text").json()
    assert "趣" in lines(again)[0]
    r = client.post("/api/books/2/pages/1/undo", json={"x0": 0, "y0": 0, "x1": 1, "y1": 1}).json()
    assert lines(r)[0] == TEXT[0]


def test_add_single_files(client, tmp_path):
    make_pdf(tmp_path / "a.pdf", False)
    make_pdf(tmp_path / "b.pdf", False)
    # hộp thoại của Windows trả về đường dẫn dùng dấu /
    r = client.post("/api/books", json={"paths": [(tmp_path / "b.pdf").as_posix()]}).json()
    assert len(r["added"]) == 1 and not r["skipped"]
    assert [b["title"] for b in client.get("/api/books").json()] == ["scan", "wrong", "b"]
    # thêm lại qua thư mục không tạo bản trùng
    both = client.post("/api/books", json={"paths": [str(tmp_path)]}).json()["added"]
    assert len(both) == 2 and r["added"][0] in both
    assert len(client.get("/api/books").json()) == 4


def test_guards(client):
    assert client.get("/api/books/1/pages/9/text").status_code == 404
    assert client.post("/api/books", json={"paths": ["Z:/khong-co"]}).status_code == 400
    assert client.post("/api/lookup", json={"text": "行"}, headers={"origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/books", headers={"host": "evil.example"}).status_code == 400


def test_page_ratios(client):
    assert client.get("/api/books/1/ratios").json() == [round(842 / 595, 5)]


def test_newest_viewed_page_first_and_old_ones_dropped(monkeypatch):
    import threading
    gate, seen = threading.Event(), []

    class Store:
        def load_ocr(self, book, page):
            gate.wait(5)
            seen.append(page)
            return []

    scanner = pages.Scanner(Store())
    book = {"id": 1, "path": "x", "stamp": "s"}
    first = scanner.request(book, 1, 0)
    while scanner.heap:  # chờ luồng nhận trang 1
        pass
    background = scanner.request(book, 50, 5)
    viewed = {n: scanner.request(book, n, 0) for n in range(2, 12)}
    gate.set()
    background.result(5), first.result(5)
    assert seen == [1, 11, 10, 9, 8, 7, 6, 50]
    assert all(viewed[n].cancelled() for n in range(2, 6))
    assert not scanner.jobs
