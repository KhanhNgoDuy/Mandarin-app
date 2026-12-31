"""Gõ pinyin không dấu ra chữ Hán Phồn thể, như bộ gõ tiếng Trung; hoàn toàn offline."""
import heapq
import math
import re
import sqlite3
import threading
import unicodedata
from bisect import bisect_left

from . import dictionary

_index = None
_lock = threading.Lock()


def _load():
    """(danh sách (pinyin liền, có số thanh, từ, điểm) đã xếp, {pinyin liền: (từ hay gặp nhất, log xác suất)})"""
    global _index
    with _lock:
        if _index is None:
            vocab, rows, most = dictionary._vocab(), [], {}
            db = sqlite3.connect(dictionary.DB)
            for trad, pinyin, defs in db.execute("SELECT trad, pinyin, defs FROM entries"):
                if trad in vocab:
                    n = defs.count("/") + 1
                    most[trad] = max(most.get(trad, 0), n)
                    rows.append((trad, pinyin, n, "biến thể" in defs.split("/")[0].lower()))
            db.close()
            items, best = [], {}
            for trad, pinyin, n, variant in rows:
                toned = re.sub(r"[^a-z1-5]", "", pinyin.lower().replace("u:", "v"))
                key = re.sub(r"\d", "", toned)
                # Âm hiếm của chữ hay gặp (的 đọc dì), dị thể và tên riêng xếp sau.
                score = vocab[trad] + 2 * math.log(n / most[trad]) - 8 * variant - 3 * pinyin[:1].isupper()
                items.append((key, toned, trad, score))
                if key not in best or score > best[key][1]:
                    best[key] = (trad, score)
            items.sort()
            _index = items, best
    return _index


def clean(text):
    """Bỏ dấu thanh và dấu bộ gõ tiếng Việt chèn vào; ü và v là một. Giữ số thanh 1–5."""
    text = text.lower().replace("đ", "d").replace("ư", "w").replace("ơ", "o").replace("u:", "v")
    text = unicodedata.normalize("NFD", text).replace("u\u0308", "v")
    return re.sub(r"[^a-z1-5]", "", text)


def _sentence(key, best):
    """Ghép cả chuỗi pinyin thành các từ hay gặp nhất: woxihuanni → 我喜歡你."""
    way = [(0.0, "")] + [None] * len(key)
    for i in range(len(key)):
        if way[i]:
            for j in range(i + 1, min(len(key), i + 30) + 1):
                hit = best.get(key[i:j])
                if hit and (way[j] is None or way[i][0] + hit[1] > way[j][0]):
                    way[j] = (way[i][0] + hit[1], way[i][1] + hit[0])
    return way[-1][1] if way[-1] else ""


def suggest(text, limit=12):
    """text: pinyin, hoặc chữ Hán (thì gợi ý các từ bắt đầu bằng chữ đó)."""
    if dictionary.HAN.search(text):
        words = _starting_with(text.strip(), limit)
    else:
        items, best = _load()
        # Dấu cách và dấu nháy là ranh giới âm tiết: xi'an là 西安, không phải 先.
        typed = re.sub(r"(\d)-", r"\1", "-".join(filter(None, map(clean, re.split(r"[\s'’]+", text)))))
        key = re.sub(r"[\d-]", "", typed)
        if not key:
            return []
        found = items[bisect_left(items, (key,)):bisect_left(items, (key + "~",))]
        if typed != key:
            shape = re.compile("".join(c + r"\d?" if c.isalpha() else r"(?<=\d)" if c == "-" else c for c in typed))
            exact = [x for x in found if shape.match(x[1])]
            found = exact if exact or re.search(r"\d", typed) else found
        same = heapq.nlargest(limit * 2, (x for x in found if x[0] == key), key=lambda x: x[3])
        longer = heapq.nlargest(limit * 2, (x for x in found if x[0] != key), key=lambda x: x[3])
        joined = [] if same or re.search(r"\d", typed) else [_sentence(key, best)]
        words = [w for w in dict.fromkeys([x[2] for x in same] + joined + [x[2] for x in longer]) if w][:limit]
    return [_describe(w, None if dictionary.HAN.search(text) else key) for w in words]


def _starting_with(text, limit):
    vocab = dictionary._vocab()
    rows = dictionary._db().execute("SELECT DISTINCT trad FROM entries WHERE trad>=?1 AND trad<?2 "
                                    "UNION SELECT trad FROM entries WHERE simp>=?1 AND simp<?2", (text, text + "\U0010ffff"))
    return heapq.nlargest(limit, (r[0] for r in rows if r[0] in vocab), key=lambda w: (len(w) == len(text), vocab[w]))


def _describe(word, key):
    found = dictionary.entries(word)
    # Chữ nhiều âm: hiện đúng âm vừa gõ.
    e = next((x for x in found if key and clean(x["pinyin"]) == key), found[0] if found else None)
    return {"word": word, "pinyin": e["pinyin"] if e else "", "meaning": "; ".join(e["defs"][:2]) if e else ""}
