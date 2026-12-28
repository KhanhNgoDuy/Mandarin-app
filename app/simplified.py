"""Tìm khối chữ Giản thể (bản in lại của bài Phồn thể) và chỗ cắt trên ảnh trang."""
import re
import sqlite3
from functools import lru_cache

import numpy as np

from . import dictionary

START = re.compile(r"[簡简][體体]字|in\s*Simplified", re.I)
END = re.compile(r"課文英譯|Text\s*in\s*English", re.I)
LATIN = re.compile(r"[A-Za-z]{3}")
HEADER = 0.08  # dải đầu trang: tên bài, không thuộc khối nào


@lru_cache(1)
def _sets():
    """(chữ chỉ có ở Giản thể, chữ chỉ có ở Phồn thể). Chữ dùng ở cả hai (后, 里, 只, 台...) không tính."""
    db = sqlite3.connect(dictionary.DB)
    trad, simp = set(), set()
    for t, s in db.execute("SELECT trad, simp FROM entries"):
        trad.update(t)
        simp.update(s)
    db.close()
    return simp - trad, trad - simp


def find(lines):
    """Trả về [(đầu, cuối)] theo chỉ số dòng. Xét cả khối, vì câu ngắn như 「好啊！」 giống nhau ở hai kiểu chữ."""
    only_s, only_t = _sets()
    text = ["".join(c["c"] for c in line) for line in lines]
    s = [sum(c in only_s for c in t) for t in text]
    t = [sum(c in only_t for c in x) for x in text]
    han = [bool(dictionary.HAN.search(x)) for x in text]
    top = [min(c["y"] for c in line) for line in lines]
    out, i = [], 0
    while i < len(lines):
        headed = bool(START.search(text[i]))
        if not headed and (s[i] <= t[i] or top[i] < HEADER):
            i += 1
            continue
        a, b, j = i, i + 1, i + 1
        while j < len(lines) and not END.search(text[j]) and not START.search(text[j]) and t[j] - s[j] < 2 and not LATIN.search(text[j]):
            j += 1
            # Dòng cuối phải chắc là của khối; một chữ Phồn thể lẻ ở giữa thường là OCR nhầm.
            if s[j - 1] > t[j - 1] or (han[j - 1] and not t[j - 1]):
                b = j
        ended = j < len(lines) and bool(END.search(text[j]))
        if not headed:
            floor = out[-1][1] if out else 0
            while a > floor and han[a - 1] and not t[a - 1] and top[a - 1] >= HEADER and not LATIN.search(text[a - 1]):
                a -= 1
            strong = sum(s[k] > t[k] for k in range(a, b))
            # Vài chữ Giản thể lẻ trong bài Phồn thể nhiều khả năng là OCR nhầm, không phải khối.
            if not ended and (strong < 2 or sum(s[a:b]) < 4):
                i = b
                continue
        out.append((a, b))
        i = b
    return out


def box(lines):
    cells = [c for line in lines for c in line]
    return (min(c["x"] for c in cells), min(c["y"] for c in cells),
            max(c["x"] + c["w"] for c in cells), max(c["y"] + c["h"] for c in cells))


def cut(gray, lines, a, b):
    """(y0, y1) của dải bỏ đi, nới tới khoảng trắng để gồm cả khung viền.
    None nếu có nội dung khác nằm ngang hàng: khi đó không cắt."""
    x0, y0, x1, y1 = box(lines[a:b])
    others = [box([line]) for k, line in enumerate(lines) if not a <= k < b]
    if any((o[1] + o[3]) / 2 > y0 and (o[1] + o[3]) / 2 < y1 for o in others):
        return None
    h, w = gray.shape
    upper = max([o[3] for o in others if (o[1] + o[3]) / 2 <= y0], default=0)
    lower = min([o[1] for o in others if (o[1] + o[3]) / 2 >= y1], default=1)
    ink = gray < 225
    blank = (gray < 240).sum(1) <= 1  # viền dọc của khung chỉ rộng 1-2 điểm ảnh
    size = (y1 - y0) / max(1, b - a)
    top = _blank(blank, int(y0 * h), max(0, int(upper * h)), -1)
    end = _blank(blank, int(y1 * h), min(h - 1, int(lower * h)), 1)
    top = max(upper, y0 - size * 0.3) if top is None else top / h
    end = min(lower, y1 + size * 0.3) if end is None else end / h
    # Hình nằm cạnh khối: nhiều hàng có nét ở ngoài khung chữ.
    part = ink[int(top * h):int(end * h)]
    side = np.concatenate([part[:, :int(max(0, x0 - 0.09) * w)], part[:, int(min(1, x1 + 0.09) * w):]], 1)
    if side.size and (side.sum(1) > w * 0.02).mean() > 0.15:
        return None
    return round(float(top), 5), round(float(end), 5)


def _blank(blank, start, stop, step, need=3):
    """Hàng trắng đầu tiên (đủ dày) tính từ mép chữ ra ngoài."""
    run = 0
    for y in range(start, stop, step):
        run = run + 1 if blank[y] else 0
        if run == need:
            return y
    return None
