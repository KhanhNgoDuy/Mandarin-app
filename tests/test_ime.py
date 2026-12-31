import pytest

from app import ime


def words(q):
    return [x["word"] for x in ime.suggest(q)]


@pytest.mark.parametrize("typed, word", [
    ("hanzi", "漢字"), ("han zi", "漢字"), ("HànZì", "漢字"), ("han4zi4", "漢字"), ("piaoliang", "漂亮"), ("nv", "女"), ("nü", "女"),
    ("lvse", "綠色"), ("wo", "我"), ("ươ", "我"), ("xi'an", "西安"), ("taiwan", "台灣"), ("jiaozi", "餃子"), ("nar", "哪兒"), ("qilai", "起來")])
def test_typing_pinyin(typed, word):
    assert word in words(typed)[:3]


def test_common_reading_first():
    assert words("de")[0] == "的" and "的" not in words("di")[:3] and "女" not in words("ru")[:5]
    assert next(x for x in ime.suggest("zhang") if x["word"] == "長")["pinyin"] == "zhǎng"


def test_unfinished_word_and_sentence():
    assert "漢字" in words("hanz")
    assert words("woxihuanni")[0] == "我喜歡你" == words("wo xihuan ni")[0]
    assert words("xian")[0] != "西安"
    assert words("xqzk") == [] and words("...") == [] and words("") == []


def test_tone_numbers_narrow_the_list():
    assert "買" in words("mai3") and "賣" not in words("mai3") and "賣" in words("mai4")


def test_han_text_suggests_longer_words():
    got = words("起")
    assert got[0] == "起" and "起來" in got and all(w.startswith("起") for w in got)
    assert "漢字" in words("汉字")
