"""Pure, lossless chapter detection and splitting. All offsets count Unicode code points."""

import re
from collections.abc import Iterator

MAX_CHAPTERS = 5000
DEFAULT_SIZE = 2000
TITLE_LIMIT = 120
MIN_SIZE, MAX_SIZE = 200, 8000

# Keep the original matches' positions. Only the displayed titles are cleaned up.
_LINES = re.compile(r"[^\r\n\u2028\u2029]+")
_CHINESE = re.compile(r"第\s*[〇零一二两三四五六七八九十百千万壹贰叁肆伍陆柒捌玖拾佰仟\d]+\s*[章节回卷部篇集幕]")
_SPECIAL = re.compile(r"(?:序章|楔子|序言|引子|前言|尾声|终章|后记|番外|序|prologue|epilogue)(?:$|[\s:：·—\-（(])", re.I)
_ENGLISH = re.compile(
    r"(?:chapter|part|book)\s+(?:\d+|[ivxlcdm]+|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"(?=$|[\s.:：·—\-])", re.I,
)
_NUMBER = re.compile(r"(?:\d{1,4}|[一二三四五六七八九十百]+)(?:[、．.](?!\d)|\s+|$)")
_BREAK = re.compile(r"\r\n|[\r\n\u2028\u2029]")
_SENTENCE = re.compile(r"[。！？!?；;…]|[.](?=\s)")
_SPACE = re.compile(r"[ \t　]")


def detect_chapters(text: str) -> tuple[list[tuple[int, str]], bool]:
    """Return starts/titles and whether excessive matches forced a single chapter."""
    headings: list[tuple[int, str]] = []
    for line in _LINES.finditer(text):
        if line.end() - line.start() > TITLE_LIMIT + 32:
            continue
        title = line.group().strip()
        if not title or len(title) > TITLE_LIMIT or title.endswith(("。", "！", "？", "!", "?")):
            continue
        if not any(rule.match(title) for rule in (_CHINESE, _SPECIAL, _ENGLISH, _NUMBER)):
            continue
        start = line.start()
        if not headings and start:
            if text[:start].strip():
                headings.append((0, "卷首"))
            else:
                start = 0
        headings.append((start, title))
        if len(headings) > MAX_CHAPTERS:
            # Never reject a valid manuscript or discard text because of the detector.
            return [(0, "全文")], True
    return headings or [(0, "全文")], False


def segment_ranges(text: str, start: int, end: int, size: int) -> Iterator[tuple[int, int]]:
    """Prefer natural boundaries in the latter half of each window, then hard wrap."""
    if not (0 <= start < end <= len(text)) or size < 2:
        raise ValueError("Invalid segment bounds")
    while end - start > size:
        stop = start + size
        if text[stop - 1:stop + 1] == "\r\n":
            stop -= 1
        cut = stop
        for pattern in (_BREAK, _SENTENCE, _SPACE):
            last = None
            for match in pattern.finditer(text, start + size // 2, stop):
                last = match.end()
            if last is not None:
                cut = last
                break
        yield start, cut
        start = cut
    yield start, end
