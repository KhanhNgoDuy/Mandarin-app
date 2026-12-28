"""Tải từ điển + model OCR (một lần) và dựng data/dict.db."""
import ast
import base64
import csv
import hashlib
import io
import sqlite3
import subprocess
import sys
import tarfile
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
RAW = "https://raw.githubusercontent.com/"
SOURCES = {
    "cvdict": RAW + "ph0ngp/CVDICT/c379d909e308343a247e51619f7839a2060a271c/CVDICT.u8",
    "hanviet": RAW + "ph0ngp/hanviet-pinyin-wordlist/b9923df92c8b55f013001390e37cddd35e986dc1/hanviet.csv",
    "freq": RAW + "fxsjy/jieba/67fa2e36e72f69d9134b8a1037b83fbb070b9775/extra_dict/dict.txt.big",
}

STROKES = ("https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz",
           "nbQwM+MaryGoq7pBMIZLCd3lFq03nXuJuwku1+6UbjL58uU+9OULVcMkoNvNuJSoIV7f1bbPRfD4D/LQa5S7qg==")


def fetch(url):
    with urllib.request.urlopen(url, timeout=90) as r:
        return r.read().decode("utf-8-sig")


def parse_entry(line):
    """'學習 学习 [xue2 xi2] /học/tìm hiểu/' -> (trad, simp, pinyin, defs)"""
    if not line.strip() or line.startswith("#"):
        return None
    head, _, rest = line.partition(" [")
    pinyin, _, defs = rest.partition("] /")
    parts = head.split(" ")
    if len(parts) != 2 or not defs:
        return None
    return parts[0], parts[1], pinyin, defs.strip().rstrip("/")


def build(texts, target):
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript("""
        CREATE TABLE entries(trad TEXT, simp TEXT, pinyin TEXT, defs TEXT);
        CREATE TABLE hanviet(char TEXT, reading TEXT, pinyin TEXT);
        CREATE TABLE freq(word TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID;
    """)
    entries = [e for e in map(parse_entry, texts["cvdict"].splitlines()) if e]
    db.executemany("INSERT INTO entries VALUES(?,?,?,?)", entries)
    hv = [(r["char"], "/".join(ast.literal_eval(r["hanviet"])), r["pinyin"])
          for r in csv.DictReader(io.StringIO(texts["hanviet"]))]
    db.executemany("INSERT INTO hanviet VALUES(?,?,?)", hv)
    words = {w for e in entries for w in e[:2]}
    freq = [(p[0], int(p[1])) for p in (l.split() for l in texts["freq"].splitlines())
            if len(p) > 1 and p[0] in words]
    db.executemany("INSERT OR REPLACE INTO freq VALUES(?,?)", freq)
    db.executescript("""
        CREATE INDEX i_trad ON entries(trad);
        CREATE INDEX i_simp ON entries(simp);
        CREATE INDEX i_hv ON hanviet(char);
    """)
    db.commit()
    db.close()
    tmp.replace(target)
    print(f"Từ điển: {len(entries)} mục, {len(hv)} âm Hán Việt, {len(freq)} tần suất")


def build_strokes(target):
    """Dữ liệu nét chữ (13 MB, giấy phép Arphic) -> strokes.db; đọc thẳng từ gói nén, không giải nén ra đĩa."""
    with urllib.request.urlopen(STROKES[0], timeout=90) as r:
        pack = r.read()
    if base64.b64encode(hashlib.sha512(pack).digest()).decode() != STROKES[1]:
        raise RuntimeError("Dữ liệu nét chữ tải về không đúng, hãy chạy lại.")
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE strokes(ch TEXT PRIMARY KEY, data BLOB)")
    n = 0
    with tarfile.open(fileobj=io.BytesIO(pack), mode="r:gz") as tar:
        for m in tar:
            name = Path(m.name)
            if name.suffix == ".json" and len(name.stem) == 1:
                db.execute("INSERT OR REPLACE INTO strokes VALUES(?,?)", (name.stem, zlib.compress(tar.extractfile(m).read(), 9)))
                n += 1
    db.commit()
    db.close()
    tmp.replace(target)
    print(f"Nét chữ: {n} chữ")


def use_directml():
    """rapidocr kéo theo gói onnxruntime (chỉ CPU), ghi đè lên onnxruntime-directml: gỡ ra và cài lại bản có GPU."""
    def pip(*args):
        subprocess.run([sys.executable, "-m", "pip", *args, "-q", "--disable-pip-version-check"], check=True)
    try:
        metadata.version("onnxruntime")
    except metadata.PackageNotFoundError:
        return
    wanted = "onnxruntime-directml==" + metadata.version("onnxruntime-directml")
    print("Đang cài phần hỗ trợ card đồ họa...", flush=True)
    pip("uninstall", "-y", "onnxruntime")
    pip("install", "--no-cache-dir", "--force-reinstall", "--no-deps", wanted)


def main():
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    if not (data / "dict.db").exists():
        print("Đang tải từ điển...")
        with ThreadPoolExecutor(3) as pool:
            texts = dict(zip(SOURCES, pool.map(fetch, SOURCES.values())))
        build(texts, data / "dict.db")
    if not (data / "strokes.db").exists():
        print("Đang tải dữ liệu nét chữ...")
        build_strokes(data / "strokes.db")
    if "--strokes" in sys.argv:
        return
    use_directml()
    from app.ocr import load
    print("Đang kiểm tra model OCR...")
    load()
    print("Sẵn sàng.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
