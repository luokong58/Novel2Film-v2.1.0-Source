"""Version-specific outlines. Only offsets and display labels may change."""

from uuid import UUID, uuid5

from app.domain.novel import BLANKS
from app.repositories.chapters import ChapterRepository
from app.schemas.chapters import (
    ChapterInfo, Detect, Merge, Outline, OutlineChange, Reference, Rename, Resegment,
    Span, Split, VersionOutline, VersionScope,
)
from app.services.segmentation import DEFAULT_SIZE, MAX_CHAPTERS, detect_chapters, segment_ranges


class ChapterError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


def _missing():
    return ChapterError(404, "REFERENCE_NOT_FOUND", "在此项目和原文版本中找不到对应记录。")


def _invalid(message: str):
    return ChapterError(422, "INVALID_CHAPTER_CHANGE", message)


def _check_outline(outline: Outline, length: int) -> None:
    invalid = ChapterError(503, "OUTLINE_INCOMPLETE", "章节与正文范围不一致，请检查数据库副本。")
    cursor = 0
    for chapter in outline.chapters:
        if chapter.start != cursor or not chapter.segments:
            raise invalid
        for part in chapter.segments:
            if part.start != cursor or not 0 < part.end - cursor <= outline.segment_size:
                raise invalid
            cursor = part.end
        if cursor != chapter.end:
            raise invalid
    if cursor != length:
        raise invalid


def _build(version: UUID, text: str, starts: list[tuple[int, str]], size: int,
           revision: int, limited: bool) -> Outline:
    chapters = []
    for i, (start, title) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
        # Titles, ordinal numbers and parent chapter IDs do not identify text.
        segments = [
            Span(id=uuid5(version, f"segment:{a}:{b}"), start=a, end=b)
            for a, b in segment_ranges(text, start, end, size)
        ]
        chapters.append(ChapterInfo(id=uuid5(version, f"chapter:{start}:{end}"), title=title,
                                    start=start, end=end, segments=segments))
    plan = Outline(revision=revision, segment_size=size, limited=limited, chapters=chapters)
    _check_outline(plan, len(text))
    return plan


def automatic_outline(version: UUID, text: str, *, size: int = DEFAULT_SIZE, revision: int = 1) -> Outline:
    headings, limited = detect_chapters(text)
    return _build(version, text, headings, size, revision, limited)


def _change(version: UUID, text: str, old: Outline, command: OutlineChange) -> Outline:
    revision = old.revision + 1
    size = old.segment_size
    if isinstance(command, Detect):
        return automatic_outline(version, text, size=size, revision=revision)

    starts = [(c.start, c.title) for c in old.chapters]
    if isinstance(command, Resegment):
        size = command.segment_size
    else:
        i = next((i for i, c in enumerate(old.chapters) if c.id == command.chapter_id), None)
        if i is None:
            raise _missing()
        chapter = old.chapters[i]
        if isinstance(command, Rename):
            starts[i] = (chapter.start, command.title)
        elif isinstance(command, Merge):
            if i + 1 == len(starts):
                raise _invalid("已是最后一章，无法向后合并。")
            starts.pop(i + 1)
        elif isinstance(command, Split):
            if len(starts) >= MAX_CHAPTERS:
                raise _invalid("章节数量已达上限，请先合并。")
            offset = command.offset
            if not chapter.start < offset < chapter.end:
                raise _invalid("请在本章正文中间选择拆分位置。")
            if text[offset - 1:offset + 1] == "\r\n":
                raise _invalid("不能在同一个换行符中间拆分。")
            if not text[chapter.start:offset].strip(BLANKS) or not text[offset:chapter.end].strip(BLANKS):
                raise _invalid("拆分后的两章都需要包含有效文字。")
            starts.insert(i + 1, (offset, command.title))
    return _build(version, text, starts, size, revision, old.limited)


class ChapterService:
    def __init__(self, repository: ChapterRepository):
        self.repo = repository

    def outline(self, project: UUID, novel: UUID, version: UUID, *,
                initialize: bool = False, command: OutlineChange | None = None) -> VersionOutline:
        write = initialize or command is not None
        with self.repo.transaction(write=write):
            row = self.repo.version(project, novel, version, body=write)
            if row is None:
                raise _missing()
            scope = VersionScope.model_validate(row)
            plan = self.repo.load(version)
            if plan.revision:
                _check_outline(plan, scope.character_count)
            if initialize and not plan.revision:
                plan = automatic_outline(version, row["content"])
                self.repo.save(version, plan)
            if command is not None:
                if not scope.is_current:
                    raise ChapterError(409, "HISTORICAL_VERSION", "历史版本只读，请重新打开当前原文。")
                if command.expected_revision != plan.revision:
                    raise ChapterError(409, "OUTLINE_CONFLICT", "章节目录已变化，请重新加载后再修改。")
                updated = _change(version, row["content"], plan, command)
                self.repo.save(version, updated, plan)
                plan = updated
            return VersionOutline(**scope.model_dump(), revision=plan.revision, segment_size=plan.segment_size,
                                  limited=plan.limited, chapters=plan.chapters)

    def reference(self, project: UUID, novel: UUID, version: UUID, ref: UUID) -> Reference:
        row = self.repo.reference(project, novel, version, ref)
        if row is None:
            raise _missing()
        if len(row["content"]) != row["end"] - row["start"]:
            raise ChapterError(503, "OUTLINE_INCOMPLETE", "引用范围超出版本正文，请检查数据库副本。")
        return Reference(project_id=project, novel_id=novel, version_id=version, **row)
