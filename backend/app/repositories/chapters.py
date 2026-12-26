"""Scoped reads and atomic writes for chapter structures and durable references."""

from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.domain.chapters import Chapter, NovelOutline, TextSegment
from app.domain.novel import NovelSource, NovelVersion
from app.domain.project import utc_now
from app.schemas.chapters import ChapterInfo, Outline, Span


class ChapterRepository:
    def __init__(self, session: Session):
        self.session = session

    @contextmanager
    def transaction(self, *, write: bool):
        with self.session.begin():
            # SQLite's legacy driver does not begin on SELECT. Read one snapshot
            # and reserve the writer before checking both revision and current flag.
            self.session.connection().exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
            yield

    def version(self, project_id: UUID, novel_id: UUID, version_id: UUID, *, body: bool):
        stmt = select(
            NovelSource.project_id, NovelSource.id.label("novel_id"), NovelVersion.id.label("version_id"),
            NovelVersion.version_number, NovelVersion.is_current, NovelVersion.character_count,
        ).join_from(NovelSource, NovelVersion).where(
            NovelSource.project_id == project_id, NovelSource.id == novel_id, NovelVersion.id == version_id
        )
        if body:
            stmt = stmt.add_columns(NovelVersion.content)
        return self.session.execute(stmt).mappings().one_or_none()

    def load(self, version_id: UUID) -> Outline:
        meta = self.session.get(NovelOutline, version_id)
        if meta is None:
            return Outline()
        rows = self.session.execute(
            select(Chapter, TextSegment).join_from(Chapter, TextSegment)
            .where(Chapter.version_id == version_id, Chapter.active.is_(True), TextSegment.active.is_(True))
            .order_by(Chapter.start, TextSegment.start)
        )
        chapters = []
        for chapter, segment in rows:
            if not chapters or chapters[-1].id != chapter.id:
                chapters.append(ChapterInfo(id=chapter.id, title=chapter.title, start=chapter.start,
                                            end=chapter.end, segments=[]))
            chapters[-1].segments.append(Span(id=segment.id, start=segment.start, end=segment.end))
        return Outline(revision=meta.revision, segment_size=meta.segment_size, limited=meta.limited,
                       chapters=chapters)

    def reference(self, project_id: UUID, novel_id: UUID, version_id: UUID, ref_id: UUID):
        for model, kind in ((Chapter, "chapter"), (TextSegment, "segment")):
            row = self.session.execute(
                select(model.id, model.start, model.end, model.active,
                       func.substr(NovelVersion.content, model.start + 1, model.end - model.start).label("content"))
                .join_from(model, NovelVersion, model.version_id == NovelVersion.id)
                .join(NovelSource, NovelSource.id == NovelVersion.novel_source_id)
                .where(NovelSource.project_id == project_id, NovelSource.id == novel_id,
                       model.version_id == version_id, model.id == ref_id)
            ).mappings().one_or_none()
            if row:
                return dict(row, kind=kind)
        return None

    def save(self, version_id: UUID, plan: Outline, previous: Outline | None = None) -> None:
        """Use the caller's transaction, also for initial imports and version appends."""
        values = dict(revision=plan.revision, segment_size=plan.segment_size, limited=plan.limited,
                      updated_at=utc_now())
        if previous is None:
            self.session.execute(insert(NovelOutline).values(version_id=version_id, **values))
        else:
            self.session.execute(update(NovelOutline).where(NovelOutline.version_id == version_id).values(**values))

        old = previous.chapters if previous else []
        old_titles = {c.id: c.title for c in old}
        old_parents = {s.id: c.id for c in old for s in c.segments}
        # Retire superseded ranges before reusing their starting offsets. Keep
        # the rows so references issued before a split/merge remain resolvable.
        for model, ids in (
            (TextSegment, old_parents.keys() - {s.id for c in plan.chapters for s in c.segments}),
            (Chapter, old_titles.keys() - {c.id for c in plan.chapters}),
        ):
            retired = list(ids)
            for offset in range(0, len(retired), 500):
                self.session.execute(update(model).where(
                    model.version_id == version_id, model.id.in_(retired[offset:offset + 500])
                ).values(active=False), execution_options={"synchronize_session": False})

        chapters = [dict(id=c.id, version_id=version_id, title=c.title, start=c.start, end=c.end,
                         active=True) for c in plan.chapters if old_titles.get(c.id) != c.title]
        if chapters:
            stmt = insert(Chapter.__table__)
            self.session.execute(stmt.on_conflict_do_update(
                index_elements=["id"], set_={"title": stmt.excluded.title, "active": True}
            ), chapters)
        segments = [dict(id=s.id, version_id=version_id, chapter_id=c.id, start=s.start, end=s.end,
                         active=True) for c in plan.chapters for s in c.segments if old_parents.get(s.id) != c.id]
        if segments:
            stmt = insert(TextSegment.__table__)
            self.session.execute(stmt.on_conflict_do_update(
                index_elements=["id"], set_={"chapter_id": stmt.excluded.chapter_id, "active": True}
            ), segments)
