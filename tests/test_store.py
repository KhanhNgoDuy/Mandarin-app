import csv
import io
import time

from app.store import DAY, Store, schedule


def test_schedule():
    assert schedule(2.5, 0, 0, "good") == (2.5, 1, 1, DAY)
    assert schedule(2.5, 1, 1, "good")[1] == 6
    assert schedule(2.5, 6, 2, "good")[1] == 15
    assert schedule(2.5, 15, 3, "again") == (2.3, 0, 0, 600)
    assert schedule(1.3, 5, 3, "again")[0] == 1.3
    a, b, c = (schedule(2.5, 10, 4, g)[1] for g in ("hard", "good", "easy"))
    assert 10 < a < b < c


def test_vocab_csv_of_one_book(tmp_path):
    s = Store(tmp_path / "a.db")
    a, b = s.add_book("a.pdf", "A", 9, "1"), s.add_book("b.pdf", "B", 9, "1")
    s.add_vocab("起來", "", "", "", "", a, 1)
    s.add_vocab("漂亮", "", "", "", "", b, 1)
    one, both = s.vocab_csv(b).decode("utf-8-sig"), s.vocab_csv().decode("utf-8-sig")
    assert "漂亮" in one and "起來" not in one and "起來" in both and "漂亮" in both


def test_vocab_csv_and_review(tmp_path):
    s = Store(tmp_path / "a.db")
    b = s.add_book("x.pdf", "Bài 1", 5, "1")
    v = s.add_vocab("起來", "qǐ lai", "khởi lai", 'đứng, "dậy"', "笑起來很美。", b, 2)
    assert s.add_vocab("起來", "qǐ lai", "", "", "", b, 3)["id"] == v["id"]
    raw = s.vocab_csv()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))[0] == ["起來", "qǐ lai", "khởi lai", 'đứng, "dậy"', "笑起來很美。", "Bài 1 tr.2"]
    assert s.review(v["id"], "good")["due"] > time.time() + DAY - 60
    assert s.review(999, "good") is None


def test_changed_file_drops_ocr(tmp_path):
    s = Store(tmp_path / "a.db")
    b = s.add_book("x.pdf", "t", 5, "1")
    s.save_ocr(b, 1, [[{"c": "起", "g": "f#1"}]])
    assert s.votes(b, {"f#1"}) == {"f#1": {"起": 1}}
    s.save_ocr(b, 1, [[{"c": "超", "g": "f#1"}]])
    assert s.votes(b, {"f#1"}) == {"f#1": {"超": 1}}
    assert s.add_book("x.pdf", "t", 5, "2") == b and s.load_ocr(b, 1) is None
