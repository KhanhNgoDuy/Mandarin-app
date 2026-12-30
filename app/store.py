"""SQLite: sách, OCR đã lưu, phiếu theo hình chữ, bản sửa, từ vựng, lịch ôn."""
import csv
import io
import json
import sqlite3
import threading
import time
from pathlib import Path

DAY = 86400
SCHEMA = """
CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY, path TEXT UNIQUE, title TEXT, pages INTEGER,
    stamp TEXT, last_page INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS ocr(book INTEGER, page INTEGER, lines TEXT, PRIMARY KEY(book, page));
CREATE TABLE IF NOT EXISTS votes(book INTEGER, glyph TEXT, page INTEGER, ch TEXT, n INTEGER,
    PRIMARY KEY(book, glyph, page, ch)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS fixes(id INTEGER PRIMARY KEY, book INTEGER, page INTEGER, kind TEXT,
    x REAL, y REAL, text TEXT);
CREATE TABLE IF NOT EXISTS glyph_fixes(book INTEGER, glyph TEXT, ch TEXT, PRIMARY KEY(book, glyph));
CREATE TABLE IF NOT EXISTS vocab(id INTEGER PRIMARY KEY, word TEXT, pinyin TEXT, hanviet TEXT, meaning TEXT,
    sentence TEXT, book INTEGER, page INTEGER, created REAL, ease REAL DEFAULT 2.5, interval REAL DEFAULT 0,
    reps INTEGER DEFAULT 0, due REAL, UNIQUE(word, pinyin));
CREATE TABLE IF NOT EXISTS audio(book INTEGER PRIMARY KEY, folder TEXT);
CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY, title TEXT, sentence TEXT, book INTEGER, page INTEGER, updated REAL);
CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY, chat INTEGER, kind TEXT, question TEXT, selection TEXT,
    context TEXT, answer TEXT, steps TEXT, created REAL);
CREATE INDEX IF NOT EXISTS turns_chat ON turns(chat);
"""


STEPS = {"again": 10, "hard1": 1, "good1": 1, "easy1": 4, "hard2": 3, "good2": 6, "easy2": 8, "spread": 100, "longest": 3650}


def schedule(ease, interval, reps, grade, steps=STEPS):
    """SM-2 với 4 mức; steps: các mốc thời gian trong Cài đặt. Trả về (ease, interval theo ngày, reps, số giây tới lần ôn kế)."""
    if grade == "again":
        return max(1.3, ease - 0.2), 0, 0, steps["again"] * 60
    if reps == 0 or steps["spread"] == 0:  # độ giãn 0: chu kỳ cố định, lần nào cũng như lần đầu
        interval = steps[grade + "1"]
    elif reps == 1:
        interval = steps[grade + "2"]
    else:
        grow = {"hard": 1.2, "good": ease, "easy": ease * 1.3}[grade]
        interval = max(interval + 1, interval * (1 + (grow - 1) * steps["spread"] / 100))
    ease = max(1.3, ease + {"hard": -0.15, "good": 0, "easy": 0.15}[grade])
    interval = min(round(interval), steps["longest"])
    return ease, interval, reps + 1, interval * DAY


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=DELETE")  # mọi dữ liệu nằm gọn trong app.db, chép một file là đủ
        self.db.executescript(SCHEMA)

    def all(self, sql, *args):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql, *args):
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def run(self, sql, *args):
        with self.lock, self.db:
            return self.db.execute(sql, args)

    # --- sách ---
    def add_book(self, path, title, pages, stamp):
        with self.lock:
            old = self.one("SELECT * FROM books WHERE path=?", path)
            if old:
                if old["stamp"] != stamp:  # file đã đổi: OCR cũ không còn đúng, bản sửa tay vẫn giữ
                    for t in ("ocr", "votes", "glyph_fixes"):
                        self.run(f"DELETE FROM {t} WHERE book=?", old["id"])
                    self.run("UPDATE books SET stamp=?, pages=? WHERE id=?", stamp, pages, old["id"])
                return old["id"]
            return self.run("INSERT INTO books(path,title,pages,stamp) VALUES(?,?,?,?)",
                            path, title, pages, stamp).lastrowid

    # --- OCR ---
    def save_ocr(self, book, page, lines):
        with self.lock, self.db:
            self.put_ocr(book, page, lines)

    def put_ocr(self, book, page, lines):
        """Ghi một trang; nơi gọi giữ khóa và giao dịch."""
        votes = {}
        for line in lines:
            for c in line:
                if c.get("g"):
                    votes[c["g"], c["c"]] = votes.get((c["g"], c["c"]), 0) + 1
        self.db.execute("INSERT OR REPLACE INTO ocr VALUES(?,?,?)", (book, page, json.dumps(lines, ensure_ascii=False)))
        self.db.execute("DELETE FROM votes WHERE book=? AND page=?", (book, page))
        self.db.executemany("INSERT INTO votes VALUES(?,?,?,?,?)",
                            [(book, g, page, ch, n) for (g, ch), n in votes.items()])

    def load_ocr(self, book, page):
        row = self.one("SELECT lines FROM ocr WHERE book=? AND page=?", book, page)
        return json.loads(row["lines"]) if row else None

    def done_pages(self, book):
        return {r["page"] for r in self.all("SELECT page FROM ocr WHERE book=?", book)}

    def votes(self, book, glyphs):
        out, glyphs = {}, list(glyphs)
        for i in range(0, len(glyphs), 500):
            part = glyphs[i:i + 500]
            for r in self.all(f"SELECT glyph, ch, SUM(n) n FROM votes WHERE book=? AND glyph IN "
                              f"({','.join('?' * len(part))}) GROUP BY glyph, ch", book, *part):
                out.setdefault(r["glyph"], {})[r["ch"]] = r["n"]
        return out

    # --- hỏi đáp Gemini ---
    def chat(self, cid):
        chat = self.one("SELECT c.*, b.title book_title FROM chats c LEFT JOIN books b ON b.id=c.book WHERE c.id=?", cid)
        if chat:
            chat["turns"] = self.all("SELECT * FROM turns WHERE chat=? ORDER BY id", cid)
            for t in chat["turns"]:
                t["steps"] = json.loads(t["steps"])
        return chat

    def translated(self, sentence, book):
        row = self.one("SELECT id FROM chats WHERE sentence=? AND book IS ? ORDER BY id DESC LIMIT 1", sentence, book)
        return self.chat(row["id"]) if row else None

    def add_turn(self, cid, turn, answer, steps, book, page):
        """Lưu một lượt đã có câu trả lời; cid=None thì mở hội thoại mới. Trả về None nếu hội thoại vừa bị xóa."""
        now = time.time()
        with self.lock, self.db:
            if cid is None:
                title = " ".join((turn["question"] or turn["selection"]).split())[:60]
                sentence = turn["selection"] if turn["kind"] == "translate" else ""
                cid = self.db.execute("INSERT INTO chats(title,sentence,book,page,updated) VALUES(?,?,?,?,?)",
                                      (title, sentence, book, page, now)).lastrowid
            elif not self.db.execute("UPDATE chats SET updated=? WHERE id=?", (now, cid)).rowcount:
                return None
            self.db.execute("INSERT INTO turns(chat,kind,question,selection,context,answer,steps,created) VALUES(?,?,?,?,?,?,?,?)",
                            (cid, turn["kind"], turn["question"], turn["selection"], turn["context"], answer,
                             json.dumps(steps, ensure_ascii=False), now))
        return self.chat(cid)

    def delete_chat(self, cid):
        with self.lock, self.db:
            self.db.execute("DELETE FROM turns WHERE chat=?", (cid,))
            self.db.execute("DELETE FROM chats WHERE id=?", (cid,))

    # --- từ vựng ---
    def add_vocab(self, word, pinyin, hanviet, meaning, sentence, book, page):
        now = time.time()
        with self.lock:
            self.run("INSERT OR IGNORE INTO vocab(word,pinyin,hanviet,meaning,sentence,book,page,created,due) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", word, pinyin, hanviet, meaning, sentence, book, page, now, now)
            return self.one("SELECT * FROM vocab WHERE word=? AND pinyin=?", word, pinyin)

    def review(self, vid, grade, steps=STEPS):
        with self.lock:
            v = self.one("SELECT * FROM vocab WHERE id=?", vid)
            if not v:
                return None
            if v["due"] > time.time() and grade != "again":
                # Ôn thêm khi chưa đến hạn: không dời lịch, chỉ ghi nhận từ khó để lần sau hiện trước.
                if grade == "hard":
                    self.run("UPDATE vocab SET ease=? WHERE id=?", max(1.3, v["ease"] - 0.15), vid)
                return self.one("SELECT * FROM vocab WHERE id=?", vid)
            ease, interval, reps, wait = schedule(v["ease"], v["interval"], v["reps"], grade, steps)
            self.run("UPDATE vocab SET ease=?, interval=?, reps=?, due=? WHERE id=?",
                     ease, interval, reps, time.time() + wait, vid)
            return self.one("SELECT * FROM vocab WHERE id=?", vid)

    def vocab_csv(self, book=None):
        buf = io.StringIO()
        w = csv.writer(buf)
        for v in self.all("SELECT v.*, b.title FROM vocab v LEFT JOIN books b ON b.id=v.book "
                          "WHERE ?1 IS NULL OR v.book=?1 ORDER BY v.id", book):
            source = f"{v['title']} tr.{v['page']}" if v["title"] else ""
            w.writerow([v["word"], v["pinyin"], v["hanviet"], v["meaning"], v["sentence"], source])
        return buf.getvalue().encode("utf-8-sig")
