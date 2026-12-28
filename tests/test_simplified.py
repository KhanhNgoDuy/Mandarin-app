import numpy as np

from app import dictionary, simplified


def page(*rows, x=0.1, top=0.1, step=0.04):
    return [[{"c": c, "x": x + i * 0.02, "y": top + n * step, "w": 0.02, "h": 0.02} for i, c in enumerate(r)] for n, r in enumerate(rows)]


def test_headed_block_includes_ambiguous_lines():
    lines = page("東健：聽說泰國的廟很多。", "課文簡體字版 Text in Simplified Characters", "美玲：好啊！", "东健：我哪里也没去，忙着搬家。",
                 "美玲：好，再见。", "課文英譯 Text in English", "Meiling: Over spring break")
    assert simplified.find(lines) == [(1, 5)]


def test_continuation_without_heading_starts_after_page_header():
    lines = page("當代中文課程2", "美玲：好啊！", "东健：泰国的海边怎么样？", "美玲：没问题。", "課文英譯 Text in English", top=0.05)
    assert simplified.find(lines) == [(1, 4)]


def test_one_last_line_before_english():
    assert simplified.find(page("東健", "东健：没问题。", "課文英譯 Text in English")) == [(1, 2)]


def test_traditional_page_and_stray_ocr_errors_kept():
    lines = page("東健：我哪裡也沒去，忙着搬家。", "美玲：好啊！", "東健：這個城市很漂亮，是吗？", "後面還有一個。")
    assert simplified.find(lines) == []


def test_ocr_slip_inside_block_does_not_split_it():
    lines = page("課文簡體字版", "这个学期，马丁都是张老师的学生。", "大家吃過", "说看不出来李东健会做。", "課文英譯")
    assert simplified.find(lines) == [(0, 4)]


def test_cut_reaches_blank_rows_around_frame():
    lines = page("東健。", "课文没说", "东健没说", "課文英譯", step=0.2)
    gray = np.full((1000, 700), 255, np.uint8)
    gray[270:280, 50:600] = gray[560:570, 50:600] = gray[270:570, 50] = gray[270:570, 600] = 0  # khung viền của khối
    y0, y1 = simplified.cut(gray, lines, 1, 3)
    assert 0.12 < y0 < 0.27 and 0.57 < y1 < 0.7


def test_no_cut_when_something_sits_beside():
    lines = page("课文没说", "东健没说", step=0.2)
    gray = np.full((1000, 700), 255, np.uint8)
    gray[80:340, 400:650] = 90  # hình bên phải
    assert simplified.cut(gray, lines, 0, 2) is None
    aside = page("課文", x=0.7, top=0.2)
    assert simplified.cut(np.full((1000, 700), 255, np.uint8), lines + aside, 0, 2) is None


def test_definitions_show_traditional_only():
    assert dictionary._marks_in_defs("xem 開金|开金[kai1 jin1]/(萬|万[wan4])") == "xem 開金[kāi jīn]/(萬[wàn])"
