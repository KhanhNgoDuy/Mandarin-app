"""API + giao diện. Chỉ phục vụ trên 127.0.0.1."""
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import audio, dictionary, gemini, ime, ocr, pages, settings, share, strokes
from .store import Store, schedule

STATIC = Path(__file__).parent / "static"
PICK = {"files": "'\\n'.join(f.askopenfilenames(title='Chọn file PDF (giữ Ctrl để chọn nhiều)', filetypes=[('PDF', '*.pdf')]))",
        "folder": "f.askdirectory(title='Chọn thư mục chứa PDF')",
        "audio": "f.askdirectory(title='Chọn thư mục chứa file nghe')"}
PICKER = ("import tkinter as t, tkinter.filedialog as f, sys; r=t.Tk(); r.withdraw(); r.attributes('-topmost',1);"
          "sys.stdout.reconfigure(encoding='utf-8'); print(%s)")


class AddBooks(BaseModel):
    paths: list[str] = Field(min_length=1)  # file PDF và/hoặc thư mục


class AudioFolder(BaseModel):
    folder: str = Field(min_length=1, max_length=1000)


class Position(BaseModel):
    page: int


class Lookup(BaseModel):
    text: str = Field(max_length=2000)


class Fix(BaseModel):
    kind: Literal["char", "line"]
    x: float
    y: float
    text: str = Field(min_length=1, max_length=500)
    everywhere: bool = False


class Undo(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float
    glyphs: list[str] = []


class Word(BaseModel):
    word: str
    pinyin: str = ""
    hanviet: str = ""
    meaning: str = ""
    sentence: str = ""
    book: int | None = None
    page: int | None = None


class Key(BaseModel):
    key: str = Field(max_length=500)


class Translate(BaseModel):
    sentence: str = Field(min_length=1, max_length=2000)
    context: str = Field("", max_length=8000)
    book: int | None = None
    page: int | None = None
    saved_only: bool = False  # chỉ xem bản đã lưu, không gọi mạng


class Ask(BaseModel):
    chat: int | None = None
    question: str = Field(min_length=1, max_length=4000)
    selection: str = Field("", max_length=2000)
    context: str = Field("", max_length=8000)
    book: int | None = None
    page: int | None = None


class CheckModel(BaseModel):
    model: str = Field(pattern=settings.MODEL_NAME)


class TryModel(BaseModel):
    model: str = Field(pattern=settings.MODEL_NAME)
    thinking: settings.Thinking


class Grade(BaseModel):
    grade: Literal["again", "hard", "good", "easy"]


def create_app(db_path):
    app = FastAPI(title="Mandarin App")
    store = Store(db_path)
    scanner = pages.Scanner(store)
    app.state.store, app.state.scanner = store, scanner
    app.state.settings = settings.load(store)

    def config():
        return app.state.settings

    ocr.worker.idle = config().ocr.idle
    key = gemini.KeyFile(Path(db_path).with_name("gemini.key"))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # Trang web khác mở trong trình duyệt không được phép gọi API này.
        origin = request.headers.get("origin")
        if request.method != "GET" and origin and origin != f"http://{request.headers.get('host')}":
            return JSONResponse({"detail": "Bị chặn"}, 403)
        response = await call_next(request)
        if not request.url.path.endswith("/image"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(gemini.GeminiError)
    def gemini_failed(request, e):
        return JSONResponse({"detail": str(e)}, e.status)

    def book_or_404(book_id, page=None):
        book = store.one("SELECT * FROM books WHERE id=?", book_id)
        if not book or (page is not None and not 1 <= page <= book["pages"]):
            raise HTTPException(404, "Không có sách hoặc trang này")
        if not Path(book["path"]).exists():
            raise HTTPException(410, f"Không thấy file: {book['path']}")
        return book

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/books")
    def books():
        return store.all("SELECT id, title, pages, last_page, path FROM books ORDER BY id")

    @app.post("/api/pick/{kind}")
    def pick(kind: Literal["files", "folder", "audio"]):
        r = subprocess.run([sys.executable, "-c", PICKER % PICK[kind]], capture_output=True, encoding="utf-8")
        if r.returncode:
            raise HTTPException(500, "Không mở được cửa sổ chọn file.")
        return {"paths": r.stdout.strip().splitlines()}

    @app.post("/api/books")
    def add_books(body: AddBooks):
        files, ids, skipped = [], [], []
        for target in (Path(p.strip().strip('"')) for p in body.paths):
            if target.is_dir():
                files += target.glob("*.pdf")
            elif target.suffix.lower() == ".pdf" and target.is_file():
                files.append(target)
            else:
                raise HTTPException(400, f"Không tìm thấy thư mục hoặc file PDF này: {target}")
        files = sorted(dict.fromkeys(files), key=lambda p: [int(t) if t.isdigit() else t.lower() for t in
                                                            re.split(r"(\d+)", p.stem)])
        for f in files:
            try:
                ids.append(store.add_book(str(f), f.stem, pages.page_count(str(f)), pages.file_stamp(f)))
            except Exception as e:
                skipped.append(f"{f.name}: {e}")
        return {"added": ids, "skipped": skipped}

    @app.post("/api/books/{book_id}/position")
    def position(book_id: int, body: Position):
        book_or_404(book_id, body.page)
        store.run("UPDATE books SET last_page=? WHERE id=?", body.page, book_id)
        return {"ok": True}

    def audio_files(book):
        row = store.one("SELECT folder FROM audio WHERE book=?", book["id"])
        return audio.files(book["path"], row and row["folder"])

    @app.get("/api/books/{book_id}/audio")
    def audio_list(book_id: int):
        return {"keys": list(audio_files(book_or_404(book_id)))}

    @app.post("/api/books/{book_id}/audio")
    def audio_folder(book_id: int, body: AudioFolder):
        book_or_404(book_id)
        if not Path(body.folder).is_dir():
            raise HTTPException(400, "Không tìm thấy thư mục này")
        store.run("INSERT OR REPLACE INTO audio VALUES(?,?)", book_id, body.folder)
        return audio_list(book_id)

    @app.get("/api/books/{book_id}/audio/file")
    def audio_file(book_id: int, key: str):
        found = audio_files(book_or_404(book_id)).get(key)  # chỉ phát file có trong danh sách
        if not found:
            raise HTTPException(404, "Không thấy file nghe này")
        return FileResponse(found)

    @app.get("/api/books/{book_id}/ratios")
    def ratios(book_id: int):
        return pages.page_ratios(book_or_404(book_id)["path"])

    @app.get("/api/books/{book_id}/pages/{page}/image")
    def image(book_id: int, page: int, w: int = 1600):
        book = book_or_404(book_id, page)
        data = pages.render_jpeg(book["path"], page, max(400, min(w, 3200)))
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})

    def page_payload(book, page):
        book_id = book["id"]
        raw = store.load_ocr(book_id, page)
        glyphs = {c["g"] for line in raw for c in line if c.get("g")}
        gfix = {r["glyph"]: r["ch"] for r in store.all("SELECT glyph, ch FROM glyph_fixes WHERE book=?", book_id)}
        fixes = store.all("SELECT * FROM fixes WHERE book=? AND page=? ORDER BY id", book_id, page)
        lines = pages.resolve(raw, store.votes(book_id, glyphs), gfix, fixes)
        marks, cuts = pages.mark_simplified(book["path"], page, lines)
        out = []
        for n, line in enumerate(lines):
            # Mỗi ô có thể chứa nhiều ký tự (hiếm): vị trí từ tính theo ô.
            owner = [i for i, c in enumerate(line) for _ in c["c"]]
            words = [(owner[a], owner[b - 1] + 1) for a, b in dictionary.segment("".join(c["c"] for c in line))]
            out.append({"chars": line, "words": words} | ({"cut": marks[n]} if n in marks else {}))
        return {"lines": out, "cuts": cuts, "tracks": audio.labels(lines, audio_files(book)), "device": ocr.device()}

    @app.get("/api/books/{book_id}/pages/{page}/text")
    def text(book_id: int, page: int):
        book = book_or_404(book_id, page)
        if store.load_ocr(book_id, page) is None:
            try:
                scanner.request(book, page, 0).result(timeout=180)
            except Exception as e:
                raise HTTPException(500, f"Không nhận được chữ: {e}")
        done = store.done_pages(book_id)
        for n in range(page + 1, min(page + config().ocr.ahead, book["pages"]) + 1):
            if n not in done:
                scanner.request(book, n, 1)
        return page_payload(book, page)

    @app.post("/api/books/{book_id}/scan")
    def scan_all(book_id: int):
        book, done = book_or_404(book_id), store.done_pages(book_id)
        for n in range(1, book["pages"] + 1):
            if n not in done:
                scanner.request(book, n, 5)
        return progress(book_id)

    @app.delete("/api/books/{book_id}/scan")
    def stop_scan(book_id: int):
        scanner.cancel_background(book_id)
        return progress(book_id)

    @app.get("/api/books/{book_id}/scan")
    def progress(book_id: int):
        return {"done": len(store.done_pages(book_id)), "pending": scanner.pending(book_id),
                "scanning": scanner.scanning(book_id), "device": ocr.device()}

    @app.post("/api/books/{book_id}/pages/{page}/fix")
    def fix(book_id: int, page: int, body: Fix):
        book = book_or_404(book_id, page)
        if store.load_ocr(book_id, page) is None:
            raise HTTPException(409, "Trang chưa được nhận chữ")
        text = body.text.strip()
        if not text or (body.kind == "char" and len(text) != 1):
            raise HTTPException(400, "Cần đúng một chữ")
        glyph = None
        if body.kind == "char" and body.everywhere:
            for line in store.load_ocr(book_id, page):
                for c in line:
                    if c["x"] <= body.x <= c["x"] + c["w"] and c["y"] <= body.y <= c["y"] + c["h"]:
                        glyph = c.get("g")
        if glyph:
            store.run("INSERT OR REPLACE INTO glyph_fixes VALUES(?,?,?)", book_id, glyph, text)
        store.run("INSERT INTO fixes(book,page,kind,x,y,text) VALUES(?,?,?,?,?,?)",
                  book_id, page, body.kind, body.x, body.y, text)
        return page_payload(book, page)

    @app.post("/api/books/{book_id}/pages/{page}/undo")
    def undo(book_id: int, page: int, body: Undo):
        book = book_or_404(book_id, page)
        if store.load_ocr(book_id, page) is None:
            raise HTTPException(409, "Trang chưa được nhận chữ")
        store.run("DELETE FROM fixes WHERE book=? AND page=? AND x BETWEEN ? AND ? AND y BETWEEN ? AND ?",
                  book_id, page, body.x0, body.x1, body.y0, body.y1)
        for g in body.glyphs:
            store.run("DELETE FROM glyph_fixes WHERE book=? AND glyph=?", book_id, g)
        return page_payload(book, page)

    @app.post("/api/lookup")
    def lookup(body: Lookup):
        return dictionary.lookup(body.text)

    @app.get("/api/suggest")
    def suggest(q: str = Query(max_length=80)):
        return ime.suggest(q)

    @app.get("/api/strokes/{ch}")
    def stroke_data(ch: str):
        data = strokes.get(ch)
        if data:
            return Response(data, media_type="application/json")
        raise HTTPException(404, f"Chưa có dữ liệu nét của chữ 「{ch}」" if strokes.ready() else
                            "Chưa tải dữ liệu nét chữ. Hãy bật mạng rồi mở lại run.bat.")

    def chat_view(chat):
        keep = ("kind", "question", "selection", "answer")
        return {**chat, "turns": [{k: t[k] for k in keep} for t in chat["turns"]]}

    def run_turn(chat, turn, book, page):
        answer, steps = gemini.ask(key.get(), (chat["turns"] if chat else []) + [turn],
                                   (config().gemini.translate_model, config().gemini.translate_thinking),
                                   (config().gemini.ask_model, config().gemini.ask_thinking),
                                   config().gemini.patience, config().gemini.history)
        saved = store.add_turn(chat["id"] if chat else None, turn, answer, steps, book, page)
        if not saved:
            raise HTTPException(404, "Hội thoại này đã bị xóa")
        return chat_view(saved)

    @app.get("/api/gemini")
    def gemini_state():
        return {"ready": bool(key.get()), "model": config().gemini.ask_model}

    @app.post("/api/gemini")
    def set_key(body: Key):
        value = body.key.strip()
        gemini.check_key(value)
        key.set(value)
        return gemini_state()

    @app.delete("/api/gemini")
    def clear_key():
        key.clear()
        return gemini_state()

    @app.get("/api/gemini/models")
    def models():
        return gemini.list_models(key.get())

    @app.post("/api/gemini/check")
    def check_model(body: CheckModel):
        return {"state": gemini.check_model(key.get(), body.model)}

    @app.post("/api/gemini/try")
    def try_model(body: TryModel):
        start, sample = time.time(), {"kind": "translate", "question": "", "selection": "我哪裡也沒去，忙著搬家。", "context": ""}
        choice = (body.model, body.thinking)
        answer, _ = gemini.ask(key.get(), [sample], choice, choice, patience=90)
        return {"answer": answer, "seconds": round(time.time() - start, 1)}

    def parsed(kind, data):
        try:
            return settings.parse(kind, data)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/settings")
    def get_settings():
        return {"values": config(), "defaults": settings.Settings()}

    @app.put("/api/settings")
    def set_settings(body: dict):
        new = parsed(settings.Settings, body)
        settings.save(store, new)
        app.state.settings, ocr.worker.idle = new, new.ocr.idle
        return get_settings()

    @app.post("/api/settings/preview")
    def preview(body: dict):
        """Số ngày giữa các lần ôn nếu một từ mới luôn được chọn cùng một mức."""
        steps, out = parsed(settings.Review, body).model_dump(), {}
        for grade in ("hard", "good", "easy"):
            ease, interval, reps, out[grade] = 2.5, 0, 0, []
            for _ in range(5):
                ease, interval, reps, _wait = schedule(ease, interval, reps, grade, steps)
                out[grade].append(interval)
        return out

    @app.post("/api/translate")
    def translate(body: Translate):
        sentence = body.sentence.strip()
        if not sentence:
            raise HTTPException(400, "Chưa chọn câu nào")
        saved = store.translated(sentence, body.book)
        if saved or body.saved_only:
            return chat_view(saved) if saved else None
        turn = {"kind": "translate", "question": "", "selection": sentence, "context": body.context.strip()}
        return run_turn(None, turn, body.book, body.page)

    @app.post("/api/ask")
    def ask(body: Ask):
        if not body.question.strip():
            raise HTTPException(400, "Chưa nhập câu hỏi")
        chat = store.chat(body.chat) if body.chat else None
        if body.chat and not chat:
            raise HTTPException(404, "Hội thoại này đã bị xóa")
        turn = {"kind": "ask", "question": body.question.strip(), "selection": body.selection.strip(),
                "context": body.context.strip()}
        return run_turn(chat, turn, body.book, body.page)

    @app.get("/api/chats")
    def chats():
        return store.all("SELECT c.id, c.title, c.page, b.title book_title FROM chats c "
                         "LEFT JOIN books b ON b.id=c.book ORDER BY c.updated DESC, c.id DESC LIMIT 200")

    @app.get("/api/chats/{cid}")
    def chat(cid: int):
        found = store.chat(cid)
        if not found:
            raise HTTPException(404, "Không có hội thoại này")
        return chat_view(found)

    @app.delete("/api/chats/{cid}")
    def delete_chat(cid: int):
        store.delete_chat(cid)
        return {"ok": True}

    @app.get("/api/vocab")
    def vocab():
        return store.all("SELECT v.*, b.title FROM vocab v LEFT JOIN books b ON b.id=v.book ORDER BY v.id DESC")

    @app.post("/api/vocab")
    def add_vocab(body: Word):
        return store.add_vocab(**body.model_dump())

    @app.delete("/api/vocab/{vid}")
    def delete_vocab(vid: int):
        store.run("DELETE FROM vocab WHERE id=?", vid)
        return {"ok": True}

    @app.get("/api/vocab.csv")
    def export(book: int | None = None):
        return Response(store.vocab_csv(book), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="tu-vung.csv"'})

    @app.get("/api/share")
    def export_share(words: bool = True):
        data, skipped = share.export(store, words)
        return Response(data, media_type="application/zip", headers={
            "Content-Disposition": 'attachment; filename="chia-se.zip"', "X-Skipped": str(len(skipped))})

    @app.post("/api/share")
    async def import_share(request: Request):
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > share.MAX_FILE:
                raise HTTPException(413, "File chia sẻ quá lớn.")
        try:
            return await run_in_threadpool(lambda: share.merge(store, share.read(bytes(data))))
        except share.ShareError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/review")
    def due():
        now = time.time()
        return {"cards": store.all("SELECT v.*, b.title FROM vocab v LEFT JOIN books b ON b.id=v.book "
                                   "WHERE v.due<=? ORDER BY v.due LIMIT 100", now),
                # Từ chưa đến hạn, để ôn thêm: khó trước, đã thuộc sau.
                "extra": store.all("SELECT v.*, b.title FROM vocab v LEFT JOIN books b ON b.id=v.book "
                                   "WHERE v.due>? ORDER BY v.ease, v.interval, v.due", now),
                "again": config().review.again,
                "next": store.one("SELECT MIN(due) t FROM vocab WHERE due>?", now)["t"]}

    @app.post("/api/review/{vid}")
    def review(vid: int, body: Grade):
        card = store.review(vid, body.grade, config().review.model_dump())
        if not card:
            raise HTTPException(404, "Không có từ này")
        return card

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
