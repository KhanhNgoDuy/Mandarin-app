"""File nghe đi kèm sách: tìm file trong thư mục và nối với số track in trên trang (ví dụ 09-01)."""
import re
from pathlib import Path

EXTS = (".mp3", ".m4a", ".wav", ".ogg")
# Bảng tra từ cuối sách ghi dạng 11-2-22, nên không nhận số có thêm gạch ở hai đầu.
LABEL = re.compile(r"(?<![\d\-–—])(\d{2})\s?[-–—]\s?(\d{1,2})(?![\d\-–—])")


def files(book_path, folder=None):
    """{khóa: file}. Mặc định tìm cạnh file PDF và trong các thư mục con trực tiếp."""
    root = Path(folder or Path(book_path).parent)
    found = [p for ext in EXTS for pattern in ("*", "*/*") for p in root.glob(pattern + ext)]
    order = lambda p: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.relative_to(root).as_posix())]
    return {p.relative_to(root).as_posix(): p for p in sorted(found, key=order)}


def labels(lines, keys):
    """Số track in trên trang có file tương ứng. Tên phải trùng hẳn: giáo trình ghi 01-01, sách bài tập ghi 01-1."""
    by_name = {}
    for k in keys:
        by_name.setdefault(Path(k).stem, k)
    out = []
    for n, line in enumerate(lines):
        owner = [c for c in line for _ in c["c"]]
        for m in LABEL.finditer("".join(c["c"] for c in line)):
            name = f"{m[1]}-{m[2]}"
            if name in by_name:
                cells = owner[m.start():m.end()]
                x, y = min(c["x"] for c in cells), min(c["y"] for c in cells)
                out.append({"key": by_name[name], "name": name, "line": n, "x": x, "y": y,
                            "w": max(c["x"] + c["w"] for c in cells) - x, "h": max(c["y"] + c["h"] for c in cells) - y})
    return out
