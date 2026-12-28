"""Dữ liệu nét chữ (hanzi-writer-data), lưu trên máy."""
import sqlite3
import zlib
from contextlib import closing
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "strokes.db"


def ready():
    return DB.exists()


def get(ch):
    """JSON (bytes) của một chữ, None nếu không có."""
    if not ready():
        return None
    with closing(sqlite3.connect(DB)) as db:
        row = db.execute("SELECT data FROM strokes WHERE ch=?", (ch,)).fetchone()
    return zlib.decompress(row[0]) if row else None
