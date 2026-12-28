"""Ảnh trang, OCR và đối chiếu theo hình chữ (font + mã hình trong PDF)."""
import heapq
import itertools
import logging
import re
import threading
from collections import OrderedDict
from concurrent.futures import Future
from pathlib import Path

import numpy as np
import pymupdf

from . import dictionary, ocr

DPI = 200
LOW_CONFIDENCE = 0.6
# OCR chắc hơn mức này thì phiếu trái ý thường do khớp nhầm hình của chữ bên cạnh.
SURE = 0.9
MIN_VOTES = 3
MAJORITY = 0.7
WATERMARK = re.compile(r"dailoan\.vn|Tocfl", re.I)
log = logging.getLogger("mandarin.pages")
_pdf_lock = threading.Lock()
_docs = OrderedDict()


def file_stamp(path):
    st = Path(path).stat()
    return f"{st.st_size}-{st.st_mtime_ns}"


def page_count(path):
    with _pdf_lock, pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("Không phải PDF đọc được (hoặc có mật khẩu)")
        return len(doc)


def _page(path, number):
    """Gọi khi đang giữ _pdf_lock. File chỉ được mở để đọc, không bao giờ lưu."""
    if path not in _docs:
        _docs[path] = pymupdf.open(path)
        while len(_docs) > 2:
            _docs.popitem(last=False)[1].close()
    _docs.move_to_end(path)
    return _docs[path][number - 1]


def render_jpeg(path, number, width):
    with _pdf_lock:
        page = _page(path, number)
        zoom = width / page.rect.width
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("jpeg", jpg_quality=88)


def _load(path, number):
    with _pdf_lock:
        page = _page(path, number)
        pix = page.get_pixmap(dpi=DPI, alpha=False)
        image = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3)[:, :, ::-1].copy()
        w, h, glyphs = page.rect.width, page.rect.height, []
        if not page.rotation:
            for span in page.get_texttrace():
                for code, gid, _, (x0, y0, x1, y1) in span["chars"]:
                    ch = chr(code) if code > 32 else ""
                    if dictionary.is_han(ch) or ch == "\ufffd":
                        glyphs.append((f"{span['font']}#{gid}", ch, x0 / w, y0 / h, x1 / w, y1 / h))
        return image, glyphs


def split_columns(lines):
    """OCR hay gộp cột tên người nói thành một 'dòng' dọc: tách ra rồi ghép về đúng hàng."""
    rows, singles = [], []
    for line in lines:
        ys = [(c["y"] + c["h"] / 2) for c in line]
        size = sum(c["h"] for c in line) / len(line)
        if len(line) > 1 and max(ys) - min(ys) > 0.8 * size and _is_vertical(line):
            singles += [[c] for c in line]
        elif len(line) == 1 and dictionary.is_han(line[0]["c"]):
            singles.append(line)
        else:
            rows.append(line)
    for s in singles:
        c, best = s[0], None
        cy = c["y"] + c["h"] / 2
        for row in rows:
            f = row[0]
            gap = f["x"] - (c["x"] + c["w"])
            if abs(f["y"] + f["h"] / 2 - cy) < 0.45 * max(f["h"], c["h"]) and -0.2 * c["w"] < gap < 4 * max(c["w"], f["w"]):
                if best is None or gap < best[0]:
                    best = (gap, row)
        if best:
            best[1].insert(0, c)
        else:
            rows.append(s)
    return sorted(rows, key=lambda r: (round(r[0]["y"] + r[0]["h"] / 2, 2), r[0]["x"]))


def _is_vertical(line):
    xs = [c["x"] + c["w"] / 2 for c in line]
    return max(xs) - min(xs) < 0.8 * max(c["w"] for c in line)


def attach_glyphs(lines, glyphs):
    """Gắn mã hình cho mỗi chữ Hán OCR được, khi khớp vị trí một-một."""
    for line in lines:
        for c in line:
            if not dictionary.is_han(c["c"]):
                continue
            cx, cy, best = c["x"] + c["w"] / 2, c["y"] + c["h"] / 2, None
            for g in glyphs:
                _, _, x0, y0, x1, y1 = g
                if x0 <= cx <= x1 and y0 <= cy <= y1:
                    d = abs((x0 + x1) / 2 - cx) / max(x1 - x0, 1e-6)
                    # Lệch quá 1/3 chữ thì có thể là chữ bên cạnh: bỏ, không bỏ phiếu bừa.
                    if d < 0.33 and (best is None or d < best[0]):
                        best = (d, g)
            if best:
                c["g"], c["old"] = best[1][0], best[1][1]


def scan(path, number):
    image, glyphs = _load(path, number)
    h, w = image.shape[:2]
    lines = []
    for raw in ocr.recognize(image):
        line = [{"c": t, "s": round(s, 3), "x": x0 / w, "y": y0 / h, "w": (x1 - x0) / w, "h": (y1 - y0) / h}
                for t, s, x0, y0, x1, y1 in raw]
        if line[0]["y"] < 0.06 and WATERMARK.search("".join(c["c"] for c in line)):
            continue
        lines.append(line)
    lines = split_columns(lines)
    attach_glyphs(lines, glyphs)
    return lines


def resolve(lines, votes, glyph_fixes, fixes):
    """Chọn chữ cuối cùng: bản sửa tay > sửa theo hình > đa số theo hình > OCR."""
    out = []
    for line in lines:
        row = []
        for src in line:
            c = dict(src)
            alts, flag = [], dictionary.is_han(c["c"]) and c["s"] < LOW_CONFIDENCE
            tally = votes.get(c.get("g"), {})
            if tally:
                top = max(tally, key=tally.get)
                total = sum(tally.values())
                if top != c["c"] and c["s"] < SURE:
                    flag = True
                    alts.append(top)
                    if total >= MIN_VOTES and tally[top] / total >= MAJORITY:
                        alts.append(c["c"])
                        c["c"] = top
            if c.get("g") in glyph_fixes:
                c["c"], flag = glyph_fixes[c["g"]], False
            if c.get("old") and c["old"] != "\ufffd":
                alts.append(c["old"])
            c["alts"] = [a for a in dict.fromkeys(alts) if a != c["c"]]
            c["flag"] = bool(flag)
            c.pop("old", None)
            row.append(c)
        out.append(row)
    for f in fixes:
        _apply_fix(out, f)
    return out


def _apply_fix(lines, fix):
    x, y = fix["x"], fix["y"]
    for i, line in enumerate(lines):
        for c in line:
            if c["x"] <= x <= c["x"] + c["w"] and c["y"] <= y <= c["y"] + c["h"]:
                if fix["kind"] == "char":
                    c["c"], c["flag"], c["fixed"] = fix["text"], False, True
                else:
                    lines[i] = _retype(line, fix["text"])
                return


def _retype(line, text):
    text = "".join(text.split()) if dictionary.HAN.search(text) else text.strip()
    if len(text) == len(line):
        return [dict(c, c=t, flag=False, fixed=True) for c, t in zip(line, text)]
    x0, x1 = min(c["x"] for c in line), max(c["x"] + c["w"] for c in line)
    y0, y1 = min(c["y"] for c in line), max(c["y"] + c["h"] for c in line)
    weights = [0.5 if ord(t) < 0x250 else 1 for t in text]
    unit, x, out = (x1 - x0) / sum(weights), x0, []
    for t, k in zip(text, weights):
        out.append({"c": t, "s": 1, "x": x, "y": y0, "w": unit * k, "h": y1 - y0, "alts": [], "flag": False, "fixed": True})
        x += unit * k
    return out


class Scanner:
    """Một luồng OCR duy nhất; trang đang xem được ưu tiên hơn trang quét nền."""

    def __init__(self, store):
        self.store, self.heap, self.jobs = store, [], {}
        self.cond, self.order = threading.Condition(), itertools.count()
        threading.Thread(target=self._work, daemon=True).start()

    def request(self, book, page, priority=0):
        key = (book["id"], page)
        with self.cond:
            if key not in self.jobs:
                self.jobs[key] = Future()
            future = self.jobs[key]
            heapq.heappush(self.heap, (priority, next(self.order), key, book["path"], book["stamp"]))
            self.cond.notify()
            return future

    def pending(self, book_id):
        with self.cond:
            return sum(1 for b, _ in self.jobs if b == book_id)

    def scanning(self, book_id):
        with self.cond:
            return any(key[0] == book_id and p >= 5 for p, _, key, *_ in self.heap)

    def cancel_background(self, book_id):
        with self.cond:
            keep = []
            for item in self.heap:
                if item[2][0] == book_id and item[0] >= 5:
                    if not any(o[2] == item[2] and o[0] < 5 for o in self.heap):
                        future = self.jobs.pop(item[2], None)
                        if future:
                            future.cancel()
                else:
                    keep.append(item)
            self.heap = keep
            heapq.heapify(self.heap)

    def _work(self):
        while True:
            with self.cond:
                while not self.heap:
                    self.cond.wait()
                _, _, key, path, stamp = heapq.heappop(self.heap)
                future = self.jobs.get(key)
            if future is None or future.done():
                continue
            try:
                if self.store.load_ocr(*key) is None:
                    if file_stamp(path) != stamp:
                        raise RuntimeError("File PDF đã thay đổi, hãy thêm lại sách")
                    self.store.save_ocr(*key, scan(path, key[1]))
                error = None
            except Exception as e:
                log.exception("OCR lỗi ở %s", key)
                error = e
            with self.cond:
                self.jobs.pop(key, None)
            if not future.cancelled():
                future.set_exception(error) if error else future.set_result(True)
