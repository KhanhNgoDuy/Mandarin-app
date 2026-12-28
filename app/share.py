"""Xuất / nhập gói chia sẻ: chữ đã quét, chữ đã sửa, danh sách từ.
Không bao giờ gồm lịch ôn, hội thoại Gemini hay API key. Sách được nhận ra theo nội dung file PDF."""
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationError

from .pages import file_stamp

NAME = "du-lieu.json"
MAX_FILE, MAX_JSON = 100 * 2**20, 600 * 2**20
Unit = Annotated[float, Field(ge=-0.5, le=1.5, allow_inf_nan=False)]


class ShareError(Exception):
    pass


# File nhập do người khác gửi: chỉ nhận đúng các trường và kiểu dưới đây.
class Cell(BaseModel):
    c: str = Field(min_length=1, max_length=40)
    s: Unit
    x: Unit
    y: Unit
    w: Unit
    h: Unit
    g: str | None = Field(None, max_length=300)
    old: str | None = Field(None, max_length=40)


class SharedFix(BaseModel):
    page: int
    kind: Literal["char", "line"]
    x: Unit
    y: Unit
    text: str = Field(min_length=1, max_length=500)


class SharedBook(BaseModel):
    title: str = Field(max_length=500)
    size: int
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    ocr: dict[int, list[Annotated[list[Cell], Field(min_length=1)]]]
    fixes: list[SharedFix]
    glyph_fixes: dict[str, Annotated[str, Field(min_length=1, max_length=1)]]


class SharedWord(BaseModel):
    word: str = Field(min_length=1, max_length=200)
    pinyin: str = Field(max_length=500)
    hanviet: str = Field(max_length=500)
    meaning: str = Field(max_length=5000)
    sentence: str = Field(max_length=5000)
    book: int | None = None  # vị trí trong danh sách books của gói
    page: int | None = None


class Package(BaseModel):
    format: Literal[1]
    books: list[SharedBook] = Field(max_length=5000)
    words: list[SharedWord] = Field(max_length=200000)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def export(store, words=True):
    """Trả về (nội dung zip, tên các sách phải bỏ qua)."""
    books, index, skipped = [], {}, []
    for b in store.all("SELECT * FROM books ORDER BY id"):
        ocr = {r["page"]: json.loads(r["lines"]) for r in store.all("SELECT page, lines FROM ocr WHERE book=? ORDER BY page", b["id"])}
        fixes = store.all("SELECT page, kind, x, y, text FROM fixes WHERE book=? ORDER BY id", b["id"])
        glyphs = {r["glyph"]: r["ch"] for r in store.all("SELECT glyph, ch FROM glyph_fixes WHERE book=?", b["id"])}
        used = words and store.one("SELECT 1 FROM vocab WHERE book=? LIMIT 1", b["id"])
        if not (ocr or fixes or glyphs or used):
            continue
        # File đã dời đi hoặc đã đổi thì không biết chắc chữ đã quét thuộc file nào.
        if not Path(b["path"]).exists() or file_stamp(b["path"]) != b["stamp"]:
            skipped.append(b["title"])
            continue
        index[b["id"]] = len(books)
        books.append({"title": b["title"], "size": Path(b["path"]).stat().st_size, "sha256": sha256(b["path"]),
                      "ocr": ocr, "fixes": fixes, "glyph_fixes": glyphs})
    vocab = []
    if words:
        for v in store.all("SELECT word, pinyin, hanviet, meaning, sentence, book, page FROM vocab ORDER BY id"):
            v["book"] = index.get(v["book"])
            vocab.append(v)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(NAME, json.dumps({"format": 1, "books": books, "words": vocab}, ensure_ascii=False, separators=(",", ":")))
    return buf.getvalue(), skipped


def read(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z, z.open(NAME) as f:
            raw = f.read(MAX_JSON + 1)
    except Exception:
        raise ShareError("Đây không phải file chia sẻ của app này, hoặc file bị hỏng.") from None
    if len(raw) > MAX_JSON:
        raise ShareError("File chia sẻ quá lớn.")
    try:
        return Package.model_validate_json(raw)
    except ValidationError:
        raise ShareError("File chia sẻ bị hỏng hoặc tạo bởi phiên bản app khác.") from None


def merge(store, package):
    """Gộp vào dữ liệu đang có; mọi thứ của người nhận được giữ nguyên. Nhập lại nhiều lần không tạo bản trùng."""
    local = [b for b in store.all("SELECT * FROM books ORDER BY id")
             if Path(b["path"]).exists() and file_stamp(b["path"]) == b["stamp"]]
    hashes = {}

    def matches(shared):
        found = []
        for b in local:
            if Path(b["path"]).stat().st_size == shared.size:
                h = hashes.get(b["id"]) or hashes.setdefault(b["id"], sha256(b["path"]))
                if h == shared.sha256:
                    found.append(b)
        return found

    targets = [matches(b) for b in package.books]  # đọc file trước, không giữ khóa CSDL lúc đọc
    result = {"books": [], "missing": [], "words": 0}
    now = time.time()
    with store.lock, store.db:  # lỗi giữa chừng thì hoàn tác tất cả
        db = store.db
        for shared, found in zip(package.books, targets):
            if not found:
                result["missing"].append(shared.title)
            for b in found:
                have = {r[0] for r in db.execute("SELECT page FROM ocr WHERE book=?", (b["id"],))}
                pages = [p for p in shared.ocr if 1 <= p <= b["pages"] and p not in have]
                for p in pages:
                    store.put_ocr(b["id"], p, [[c.model_dump(exclude_none=True) for c in line] for line in shared.ocr[p]])
                old = {tuple(r) for r in db.execute("SELECT page, kind, x, y, text FROM fixes WHERE book=?", (b["id"],))}
                new = [f for f in ((f.page, f.kind, f.x, f.y, f.text) for f in shared.fixes)
                       if f not in old and 1 <= f[0] <= b["pages"]]
                # id nhỏ hơn mọi bản sửa sẵn có: áp dụng trước, nên bản sửa của người nhận luôn thắng.
                first = min(0, db.execute("SELECT MIN(id) FROM fixes").fetchone()[0] or 0) - len(new)
                db.executemany("INSERT INTO fixes(id,book,page,kind,x,y,text) VALUES(?,?,?,?,?,?,?)",
                               [(first + i, b["id"], *f) for i, f in enumerate(new)])
                glyphs = db.executemany("INSERT OR IGNORE INTO glyph_fixes VALUES(?,?,?)",
                                        [(b["id"], g, ch) for g, ch in shared.glyph_fixes.items()]).rowcount
                result["books"].append({"title": b["title"], "pages": len(pages), "fixes": len(new) + max(glyphs, 0)})
        for w in package.words:
            found = targets[w.book] if w.book is not None and 0 <= w.book < len(targets) else []
            book = found[0] if found and w.page and 1 <= w.page <= found[0]["pages"] else None
            place = (book["id"], w.page) if book else (None, None)
            result["words"] += db.execute(
                "INSERT OR IGNORE INTO vocab(word,pinyin,hanviet,meaning,sentence,book,page,created,due) VALUES(?,?,?,?,?,?,?,?,?)",
                (w.word, w.pinyin, w.hanviet, w.meaning, w.sentence, *place, now, now)).rowcount
            if book:  # lần nhập trước chưa có sách: giờ nối từ với sách
                db.execute("UPDATE vocab SET book=?, page=? WHERE word=? AND pinyin=? AND sentence=? AND book IS NULL",
                           (*place, w.word, w.pinyin, w.sentence))
    return result
