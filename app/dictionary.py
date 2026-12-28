"""Tra từ, âm Hán Việt và tách từ; hoàn toàn offline."""
import math
import re
import sqlite3
import threading
from functools import lru_cache
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "dict.db"
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
PAIR = re.compile(r"([^\s|/\[\](),;:，；]+)\|[^\s|/\[\](),;:，；]+")
MAX_WORD = 10
# Dị thể thường gặp ở sách Đài Loan mà bảng Hán Việt có thể chỉ ghi một dạng.
VARIANTS = {}
for pair in ("台臺", "為爲", "裡裏", "說説", "麼麽", "床牀", "群羣", "峰峯", "線綫", "衛衞", "啟啓", "汙污", "著着", "喫吃", "腳脚", "夠够", "溫温", "戶户", "內内", "產産", "眾衆", "鄰隣", "踴踊"):
    VARIANTS[pair[0]], VARIANTS[pair[1]] = pair[1], pair[0]
_local = threading.local()


def _db():
    if not hasattr(_local, "db"):
        _local.db = sqlite3.connect(DB)
    return _local.db


def is_han(ch):
    return bool(HAN.match(ch))


MARKS = {"a": "āáǎà", "e": "ēéěè", "i": "īíǐì", "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ"}


def tone_syllable(syl):
    m = re.fullmatch(r"([A-Za-z:üÜ]+)([1-5])", syl)
    if not m:
        return syl
    s, tone = m[1].replace("u:", "ü").replace("U:", "Ü").replace("v", "ü"), int(m[2])
    if tone == 5:
        return s
    low = s.lower()
    if "a" in low:
        i = low.index("a")
    elif "e" in low:
        i = low.index("e")
    elif "ou" in low:
        i = low.index("o")
    else:
        i = max((k for k, c in enumerate(low) if c in MARKS), default=-1)
    if i < 0:
        return s
    mark = MARKS[low[i]][tone - 1]
    return s[:i] + (mark.upper() if s[i].isupper() else mark) + s[i + 1:]


def tone_marks(pinyin):
    return " ".join(tone_syllable(s) for s in pinyin.split())


def _marks_in_defs(text):
    text = PAIR.sub(r"\1", text)  # 回來|回来 → 回來: chỉ học Phồn thể
    return re.sub(r"\[([A-Za-z0-9: ]+)\]", lambda m: "[" + tone_marks(re.sub(r"(?<=[1-5])(?=[A-Za-z])", " ", m[1])) + "]", text)


@lru_cache(20000)
def _hv_rows(ch):
    rows = _db().execute("SELECT reading, pinyin FROM hanviet WHERE char=?", (ch,)).fetchall()
    if not rows and ch in VARIANTS:
        rows = _db().execute("SELECT reading, pinyin FROM hanviet WHERE char=?", (VARIANTS[ch],)).fetchall()
    return rows


def hanviet_char(trad, pinyin=None):
    """Các âm Hán Việt của một chữ Phồn thể, ưu tiên âm khớp pinyin."""
    rows = _hv_rows(trad)
    if not rows:
        return []
    if pinyin:
        p = pinyin.lower()
        base = p.rstrip("12345")
        for match in (lambda q: q == p, lambda q: q == "*", lambda q: q.rstrip("12345") == base):
            hit = [r for r, q in rows if match(q)]
            if hit:
                return hit[0].split("/")
    return list(dict.fromkeys(x for r, _ in rows for x in r.split("/")))


def hanviet_word(trad, pinyin):
    syl = pinyin.split()
    if len(syl) != len(trad):
        syl = [None] * len(trad)
    parts = [(hanviet_char(c, s) or ["?"])[0] if is_han(c) else c for c, s in zip(trad, syl)]
    return "" if all(p == "?" for p in parts) else " ".join(parts)


@lru_cache(5000)
def _entries(word):
    rows = _db().execute(
        "SELECT trad, simp, pinyin, defs FROM entries WHERE trad=?1 "
        "UNION ALL SELECT trad, simp, pinyin, defs FROM entries WHERE simp=?1 AND trad<>?1", (word,)).fetchall()
    if not rows and any(c in VARIANTS for c in word):
        alt = "".join(VARIANTS.get(c, c) for c in word)
        rows = _db().execute("SELECT trad, simp, pinyin, defs FROM entries WHERE trad=?", (alt,)).fetchall()
    out = []
    for trad, simp, pinyin, defs in rows:
        hv = ("/".join(hanviet_char(trad, pinyin)) if len(trad) == 1 else hanviet_word(trad, pinyin))
        out.append({"trad": trad, "simp": simp, "pinyin": tone_marks(pinyin), "hanviet": hv,
                    "defs": [_marks_in_defs(d) for d in defs.split("/") if d]})
    # Xếp sau: họ/tên riêng (pinyin viết hoa), "biến thể của...", chữ khác tự dạng.
    # Trong cùng nhóm, cách đọc nhiều nghĩa hơn thường là cách đọc phổ biến hơn.
    out.sort(key=lambda e: (e["pinyin"][:1].isupper(), bool(e["defs"]) and "biến thể" in e["defs"][0].lower(),
                            e["trad"] != word, not any("trợ từ" in d for d in e["defs"]), -len(e["defs"])))
    return out


def entries(word):
    return [dict(e) for e in _entries(word)]


_words = None
_words_lock = threading.Lock()


def _vocab():
    """từ -> log xác suất. Phồn và Giản dùng chung tần suất: dữ liệu gốc thiếu 台灣, 為什麼."""
    global _words
    with _words_lock:
        if _words is None:
            db = sqlite3.connect(DB)
            freq = dict(db.execute("SELECT word, n FROM freq"))
            total = sum(freq.values())
            words = {}
            for trad, simp in db.execute("SELECT trad, simp FROM entries"):
                if len(trad) > MAX_WORD or not HAN.search(trad):
                    continue
                n = max(freq.get(trad, 0), freq.get(simp, 0), 3 if len(trad) > 1 else 1)
                for w in (trad, simp):
                    words[w] = max(words.get(w, 0), n)
            db.close()
            _words = {w: math.log(n / total) for w, n in words.items()}
    return _words


def segment(text):
    """Trả về [(đầu, cuối)] phủ kín chuỗi; phần không phải chữ Hán được gom lại."""
    vocab, out, i = _vocab(), [], 0
    while i < len(text):
        j = i
        if not is_han(text[i]):
            while j < len(text) and not is_han(text[j]):
                j += 1
            out.append((i, j))
        else:
            while j < len(text) and is_han(text[j]):
                j += 1
            out += [(i + a, i + b) for a, b in _segment_han(text[i:j], vocab)]
        i = j
    return out


def _segment_han(s, vocab):
    n = len(s)
    best = [(0.0, 0)] + [(-math.inf, 0)] * n
    for i in range(n):
        for j in range(i + 1, min(n, i + MAX_WORD) + 1):
            p = vocab.get(s[i:j])
            if p is None:
                if j > i + 1:
                    continue
                p = -20.0
            if best[i][0] + p > best[j][0]:
                best[j] = (best[i][0] + p, i)
    out, j = [], n
    while j:
        out.append((best[j][1], j))
        j = best[j][1]
    return out[::-1]


def lookup(text):
    text = re.sub(r"\s+", "", text) if HAN.search(text) else text.strip()
    core = text.strip("，。？！、；：「」『』（）()!?,.:;…—“”\"' ")
    found = entries(core) if core else []
    if found or (core and len(core) == 1):
        chars = [_char_info(c) for c in core if is_han(c)] if len(core) > 1 else []
        return {"kind": "word", "text": core, "entries": found, "chars": chars}
    tokens = []
    for a, b in segment(text):
        w = text[a:b]
        tokens.append({"text": w, "entries": entries(w) if HAN.search(w) else [], "han": bool(HAN.search(w))})
    return {"kind": "sentence", "text": text, "tokens": tokens}


def _char_info(c):
    e = entries(c)
    return {"text": c, "hanviet": "/".join(dict.fromkeys(x["hanviet"] for x in e if x["hanviet"])),
            "defs": e[0]["defs"][:3] if e else []}
