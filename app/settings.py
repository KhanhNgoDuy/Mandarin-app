"""Cài đặt chỉnh được trong app, lưu ở app.db. Thiếu hoặc hỏng mục nào thì dùng mặc định của mục đó."""
import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from . import gemini, ocr

Days = Field(ge=1, le=365)
MODEL_NAME = r"^[a-z0-9][a-z0-9.\-]{2,80}$"
Thinking = Literal["minimal", "low", "medium", "high"]


class Review(BaseModel):
    again: int = Field(10, ge=1, le=1440)  # phút
    hard1: int = Days
    good1: int = Days
    easy1: int = Days
    hard2: int = Days
    good2: int = Days
    easy2: int = Days
    spread: int = Field(100, ge=0, le=200)  # %, độ giãn kể từ lần thứ ba; 0 là chu kỳ cố định
    longest: int = Field(3650, ge=1, le=3650)  # ngày

    @model_validator(mode="before")
    @classmethod
    def fill(cls, data):
        return {"hard1": 1, "good1": 1, "easy1": 4, "hard2": 3, "good2": 6, "easy2": 8} | dict(data)

    @model_validator(mode="after")
    def ordered(self):
        fixed = self.spread == 0  # chu kỳ cố định không dùng số ngày của lần hai
        if not (self.hard1 <= self.good1 <= self.easy1 and (fixed or self.hard2 <= self.good2 <= self.easy2)):
            raise ValueError("Số ngày phải tăng dần: Khó ≤ Được ≤ Dễ.")
        if not fixed and (self.hard1 > self.hard2 or self.good1 > self.good2 or self.easy1 > self.easy2):
            raise ValueError("Lần hai không được ngắn hơn lần đầu.")
        return self


class Gemini(BaseModel):
    tier: Literal["free", "paid"] = "free"  # loại API key, chỉ để lọc danh sách model
    translate_model: str = Field(gemini.FAST_MODEL, pattern=MODEL_NAME)
    translate_thinking: Thinking = "minimal"
    ask_model: str = Field(gemini.MODEL, pattern=MODEL_NAME)
    ask_thinking: Thinking = "low"
    patience: int = Field(gemini.PATIENCE, ge=3, le=60)  # giây
    history: int = Field(gemini.KEEP, ge=2, le=50)  # lượt


class Ocr(BaseModel):
    idle: int = Field(max(10, min(3600, round(ocr.IDLE))), ge=10, le=3600)  # giây
    ahead: int = Field(3, ge=0, le=20)  # trang


class Settings(BaseModel):
    review: Review = Field(default_factory=Review)
    gemini: Gemini = Field(default_factory=Gemini)
    ocr: Ocr = Field(default_factory=Ocr)


def load(store):
    saved, good = {r["name"]: r["value"] for r in store.all("SELECT name, value FROM settings")}, {}
    for name, field in Settings.model_fields.items():
        try:
            good[name] = field.annotation.model_validate(json.loads(saved[name]))
        except (KeyError, ValueError):
            pass
    return Settings(**good)


def save(store, settings):
    with store.lock, store.db:
        store.db.executemany("INSERT OR REPLACE INTO settings VALUES(?,?)",
                             [(k, json.dumps(v)) for k, v in settings.model_dump().items()])


def parse(kind, data):
    """Đọc giá trị gửi từ giao diện; sai thì báo ValueError với lời giải thích đọc được."""
    try:
        return kind.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        if first["type"] == "value_error":
            raise ValueError(str(first["ctx"]["error"])) from None
        raise ValueError(f"Giá trị không hợp lệ ở mục {'.'.join(map(str, first['loc']))}.") from None
