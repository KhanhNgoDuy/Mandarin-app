import pytest
from app import dictionary as d


def words(s):
    return [s[a:b] for a, b in d.segment(s)]


@pytest.mark.parametrize("s,expected", [
    ("台灣的捷運很方便", ["台灣", "的", "捷運", "很", "方便"]),
    ("你為什麼不坐？", ["你", "為什麼", "不", "坐", "？"]),
    ("听起来不远", ["听", "起来", "不", "远"]),
])
def test_segment(s, expected):
    assert words(s) == expected


def test_segment_covers_everything():
    s = "V- 起來 7-11！"
    assert "".join(words(s)) == s and words("") == []


def test_hanviet_follows_pinyin():
    hv = {e["pinyin"]: e["hanviet"].split("/")[0] for e in d.entries("行")}
    assert hv["xíng"] == "hành" and hv["háng"] == "hàng"
    assert d.entries("銀行")[0]["hanviet"] == "ngân hàng"


def test_simplified_uses_traditional_hanviet():
    e = d.entries("学习")[0]
    assert (e["trad"], e["hanviet"], e["pinyin"]) == ("學習", "học tập", "xué xí")


def test_common_reading_first():
    assert d.entries("說")[0]["pinyin"] == "shuō"
    assert d.entries("了")[0]["pinyin"] == "le"


def test_taiwan_note_kept():
    assert any("lè sè" in x for x in d.entries("垃圾")[0]["defs"])


@pytest.mark.parametrize("a,b", [("lu:4", "lǜ"), ("xue2", "xué"), ("hui4", "huì"), ("liu2", "liú"), ("Tai2", "Tái"), ("ma5", "ma"), ("r5", "r")])
def test_tones(a, b):
    assert d.tone_marks(a) == b


def test_glued_pinyin_in_definitions():
    assert d._marks_in_defs("回來[hui2lai5]") == "回來[huí lai]"


def test_lookup_modes():
    assert d.lookup("「超商」")["kind"] == "word"
    s = d.lookup("白小姐笑起來\n很美。")
    assert s["kind"] == "sentence" and "起來" in [t["text"] for t in s["tokens"]]
    assert d.lookup("???")["kind"] == "sentence"
