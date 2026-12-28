import time

import numpy as np
import pytest

from app import ocr

IMG = np.full((60, 200, 3), 255, np.uint8)


def fake_serve(conn, use_gpu):
    """Thay model thật: ảnh toàn 1 = chết ngay khi chạy GPU, toàn 2 = báo lỗi."""
    while True:
        try:
            image = conn.recv()
        except (EOFError, OSError):
            return
        if image[0, 0, 0] == 1 and use_gpu:
            return
        conn.send((None, None, "hỏng") if image[0, 0, 0] == 2 else ([["ok"]], "gpu" if use_gpu else "cpu", None))


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setattr(ocr, "_serve", fake_serve)
    monkeypatch.setattr(ocr, "GPU", "0")
    w = ocr.Worker(idle=1.5)
    yield w
    w._stop()


def test_starts_on_demand_stops_when_idle_and_comes_back(worker):
    assert worker.proc is None
    assert worker.recognize(IMG) == [["ok"]]
    first = worker.proc
    time.sleep(1)
    worker.recognize(IMG)  # còn đang dùng: tính giờ lại, vẫn cùng tiến trình
    time.sleep(1)
    assert worker.proc is first and first.is_alive()
    time.sleep(1.5)
    assert worker.proc is None and first.exitcode == 0
    assert worker.recognize(IMG) == [["ok"]] and worker.proc.pid != first.pid


def test_crash_retries_on_cpu(worker):
    assert worker.recognize(np.ones_like(IMG)) == [["ok"]] and worker.device == "cpu"


def test_error_is_reported_and_worker_survives(worker):
    with pytest.raises(RuntimeError, match="hỏng"):
        worker.recognize(IMG * 0 + 2)
    assert worker.recognize(IMG) == [["ok"]]
