import random

import pytest

from app.services.segmentation import MAX_CHAPTERS, detect_chapters, segment_ranges


@pytest.mark.parametrize("heading", [
    "第一章 星夜", "第１２回：风雪", "第〇三章", "第二卷浮灯", "第九十九节 纸船",
    "Chapter 2: Water", "CHAPTER XIV", "Chapter One", "Part III — West", "Epilogue",
    "01. 雨夜", "２、风起", "一、渡口", "03", "序章", "尾声", "番外（上）",
])
def test_headings(heading):
    text = " \r\n　" + heading + "  \n故事。\r\n第二幕 归来\r后文"
    assert detect_chapters(text) == ([(0, heading), (text.index("第二幕"), "第二幕 归来")], False)


def test_preamble_duplicate_titles_and_mixed_endings():
    text = "题记 🌊\r\n第一章\n甲\r第一章\u2028乙\u2029  第三章  园\n丙"
    starts, limited = detect_chapters(text)
    assert not limited
    assert starts == [(0, "卷首"), (text.index("第一章"), "第一章"),
                      (text.rindex("第一章"), "第一章"), (text.index("  第"), "第三章  园")]
    points = [a for a, _ in starts] + [len(text)]
    assert "".join(text[a:b] for a, b in zip(points, points[1:])) == text


@pytest.mark.parametrize("text", [
    "正文里出现第一章\n另一行", "3.14 是一个数。", "序曲还没结束", "Chapter house",
    "第一章里，她说了再见。", "章节\n\n　没有题目", "第九章" + "长" * 128,
])
def test_unheaded_story(text):
    assert detect_chapters(text) == ([(0, "全文")], False)


def test_many_matches_have_bounded_fallback():
    assert detect_chapters("第1章\n" * (MAX_CHAPTERS + 1)) == ([(0, "全文")], True)


@pytest.mark.parametrize("snippet,cut", [("海海海海海\n云。云云云", 6), ("川川川川川。川川川川川", 6),
                                         ("云云云云云云云云云\r\n光", 9), ("梦" * 15, 10)])
def test_priorities(snippet, cut):
    assert next(segment_ranges(snippet, 0, len(snippet), 10)) == (0, cut)


def test_long_text_never_crosses_chapter_or_changes_text():
    text = "第十章\r\n" + "林" * 350_000 + "\n第二十章\n尾声。"
    start = 5
    end = text.index("第二十章")
    spans = list(segment_ranges(text, start, end, 2000))
    assert len(spans) > 170
    assert all(0 < b - a <= 2000 for a, b in spans)
    assert "".join(text[a:b] for a, b in spans) == text[start:end]


def test_random_lossless_breaks():
    r = random.Random(606)
    for _ in range(100):
        text = "".join(r.choices("甲𠮷 b。😉\u0301\t\r\n\r\n", k=500))
        size = r.randint(2, 120)
        pieces = list(segment_ranges(text, 0, len(text), size))
        assert "".join(text[a:b] for a, b in pieces) == text
        assert all(0 < b - a <= size and text[b-1:b+1] != "\r\n" for a, b in pieces)
