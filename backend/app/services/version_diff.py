"""Lossless line diff with bounded matching work and a linear fallback."""

from difflib import SequenceMatcher

from app.schemas.versions import DiffBlock

# Bound the cost of repeated-line comparisons and the number of DOM nodes.
MAX_LINE_PAIRS = 2_000_000
MAX_BLOCKS = 1200
MAX_LINES = 20_000
MAX_LINE_LENGTH = 8192
LINE_ENDINGS = "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def _block(before: str, after: str) -> DiffBlock:
    if before == after:
        return DiffBlock(kind="equal", before=before, after=after)
    if not before:
        return DiffBlock(kind="insert", before="", after=after)
    if not after:
        return DiffBlock(kind="delete", before=before, after="")
    return DiffBlock(kind="replace", before=before, after=after)


def _coarse(a: str, b: str) -> list[DiffBlock]:
    """Retain common edges even for very large or single-line documents."""
    start = end = 0
    limit = min(len(a), len(b))
    while start < limit and a[start] == b[start]:
        start += 1
    while end < limit - start and a[-1 - end] == b[-1 - end]:
        end += 1
    return [block for block in (
        _block(a[:start], b[:start]),
        _block(a[start:len(a) - end], b[start:len(b) - end]),
        _block(a[len(a) - end:], b[len(b) - end:]),
    ) if block.before or block.after]


def compare_text(a: str, b: str) -> tuple[list[DiffBlock], bool]:
    if a == b:
        return [_block(a, b)], False
    # Count splitlines boundaries before allocating potentially millions of line objects.
    if any(sum(t.count(c) for c in LINE_ENDINGS) > MAX_LINES for t in (a, b)):
        return _coarse(a, b), True
    left, right = a.splitlines(keepends=True), b.splitlines(keepends=True)
    start = end = 0
    limit = min(len(left), len(right))
    while start < limit and left[start] == right[start]:
        start += 1
    while end < limit - start and left[-1 - end] == right[-1 - end]:
        end += 1
    x, y = left[start:len(left) - end], right[start:len(right) - end]
    if len(x) * len(y) > MAX_LINE_PAIRS:
        return _coarse(a, b), True
    if any(len(line) > MAX_LINE_LENGTH for lines in (x, y) for line in lines):
        return _coarse(a, b), True
    blocks = []
    if start:
        blocks.append(_block("".join(left[:start]), "".join(right[:start])))
    for _, i, j, m, n in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        blocks.append(_block("".join(x[i:j]), "".join(y[m:n])))
        if len(blocks) > MAX_BLOCKS:
            return _coarse(a, b), True
    if end:
        blocks.append(_block("".join(left[-end:]), "".join(right[-end:])))
    return blocks, False
