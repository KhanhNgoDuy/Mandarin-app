"""PP-OCRv6 medium qua RapidOCR. Chạy trên GPU (DirectML), lỗi thì về CPU."""
import logging
import multiprocessing
import os
import signal
import threading
import time
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent.parent / "data" / "models"
# MANDARIN_GPU=cpu để tắt GPU, hoặc số thứ tự GPU (mặc định 0).
GPU = os.environ.get("MANDARIN_GPU", "0")
IDLE = float(os.environ.get("MANDARIN_OCR_IDLE", "120"))  # giây không dùng thì tắt tiến trình OCR
log = logging.getLogger("mandarin.ocr")


# --- phía tiến trình OCR ---
def _create(use_gpu):
    from rapidocr import ModelType, OCRVersion, RapidOCR
    from rapidocr.inference_engine.onnxruntime import provider_config
    if use_gpu:
        # RapidOCR 3.10.1 đưa DictConfig vào onnxruntime, vốn chỉ nhận dict thường,
        # rồi âm thầm chạy CPU.
        provider_config.ProviderConfig.dml_ep_cfg = lambda self: {"device_id": int(GPU)}
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    engine = RapidOCR(params={
        "Global.model_root_dir": str(MODEL_DIR),
        "Global.log_level": "warning",
        "Global.use_cls": False,
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Det.model_type": ModelType.MEDIUM,
        "Rec.ocr_version": OCRVersion.PPOCRV6,
        "Rec.model_type": ModelType.MEDIUM,
        "EngineConfig.onnxruntime.use_dml": use_gpu,
    })
    # Nạp model ngay để tải sẵn và báo lỗi sớm.
    engine._load_det_model()
    engine._load_rec_model()
    providers = engine.text_rec.session.session.get_providers()
    return engine, "gpu" if providers[0].startswith("Dml") else "cpu"


def load(use_gpu=GPU != "cpu"):
    if use_gpu:
        try:
            return _create(True)
        except Exception:
            log.exception("Không dùng được GPU, chuyển sang CPU")
    return _create(False)


def _read(engine, image):
    result = engine(image, return_word_box=True, return_single_char_box=True)
    lines = []
    for text, words in zip(getattr(result, "txts", None) or (), getattr(result, "word_results", None) or ()):
        line = [(t, float(score), min(p[0] for p in box), min(p[1] for p in box), max(p[0] for p in box), max(p[1] for p in box))
                for t, score, box in words if t and t.strip() and box is not None]
        if line:
            lines.append(restore_spaces(text, line))
    return lines


def restore_spaces(text, line):
    """Toạ độ từng ký tự không kèm dấu cách; lấy lại từ chuỗi cả dòng, chỉ quanh chữ Latin."""
    if "".join(text.split()) != "".join("".join(c[0].split()) for c in line):
        return line
    # Dấu cách dính vào phía Latin, để ô chữ Hán luôn chỉ chứa đúng chữ Hán.
    out, pos, lead = [], 0, ""
    for i, c in enumerate(line):
        while text[pos].isspace():
            pos += 1
        pos += len(c[0])
        nxt = line[i + 1][0] if i + 1 < len(line) else ""
        ch, lead = lead + c[0], ""
        if nxt and pos < len(text) and text[pos].isspace():
            if ord(c[0][-1]) < 0x250:
                ch += " "
            elif ord(nxt[0]) < 0x250:
                lead = " "
        out.append((ch, *c[1:]))
    return out


def _serve(conn, use_gpu):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    engine = None
    while True:
        try:
            image = conn.recv()
        except (EOFError, OSError):  # app đã đóng hoặc hết giờ chờ
            return
        try:
            if engine is None:
                engine, device = load(use_gpu)
            try:
                lines = _read(engine, image)
            except Exception:
                if device != "gpu":
                    raise
                log.exception("GPU lỗi khi OCR, chuyển sang CPU")
                engine = None
                engine, device = load(False)
                lines = _read(engine, image)
            reply = (lines, device, None)
        except Exception as e:
            reply = (None, None, f"{type(e).__name__}: {e}")
        conn.send(reply)


# --- phía app ---
class Worker:
    """Model nằm ở tiến trình riêng: tắt tiến trình là cách chắc chắn để trả hết RAM và VRAM."""

    def __init__(self, idle=IDLE):
        self.idle, self.lock = idle, threading.Lock()
        self.proc = self.conn = self.timer = self.device = None
        self.used = 0.0

    def _start(self, use_gpu):
        ctx = multiprocessing.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_serve, args=(child, use_gpu), daemon=True)
        self.proc.start()
        child.close()

    def _stop(self):
        if self.proc is None:
            return
        self.conn.close()
        self.proc.join(3)
        if self.proc.is_alive():
            self.proc.kill()
            self.proc.join()
        self.proc = self.conn = None

    def _exchange(self, image):
        self.conn.send(image)
        return self.conn.recv()

    def recognize(self, image):
        with self.lock:
            try:
                if self.proc is None:
                    self._start(GPU != "cpu")
                try:
                    lines, device, error = self._exchange(image)
                except (EOFError, OSError):  # tiến trình chết giữa chừng (vd. lỗi driver): thử lại bằng CPU
                    log.error("Tiến trình OCR dừng đột ngột, thử lại bằng CPU")
                    self._stop()
                    self._start(False)
                    try:
                        lines, device, error = self._exchange(image)
                    except (EOFError, OSError):
                        self._stop()
                        raise RuntimeError("Bộ nhận chữ dừng đột ngột, có thể máy thiếu bộ nhớ") from None
                if error:
                    raise RuntimeError(error)
                self.device = device
                return lines
            finally:
                self.used = time.monotonic()
                if self.timer is None and self.proc is not None:
                    self._wait(self.idle)

    def _wait(self, seconds):
        self.timer = threading.Timer(seconds, self._release_if_idle)
        self.timer.daemon = True
        self.timer.start()

    def _release_if_idle(self):
        with self.lock:
            self.timer = None
            left = self.idle - (time.monotonic() - self.used)
            if left > 0.01:  # vừa được dùng: chờ nốt phần còn thiếu
                self._wait(left)
            else:
                self._stop()


worker = Worker()


def device():
    """GPU hay CPU ở lần nhận chữ gần nhất."""
    return worker.device


def recognize(image):
    """image: mảng BGR. Trả về [[(chữ, độ tin cậy, x0, y0, x1, y1), ...], ...]"""
    return worker.recognize(image)
