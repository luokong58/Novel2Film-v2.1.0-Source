"""Structure belongs to exactly one immutable manuscript version."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean, CheckConstraint, DDL, ForeignKey, ForeignKeyConstraint, Index,
    String, UniqueConstraint, Uuid, event, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.project import Base, UTCDateTime


class NovelOutline(Base):
    __tablename__ = "novel_outlines"
    __table_args__ = (
        CheckConstraint("revision > 0"),
        CheckConstraint("segment_size BETWEEN 200 AND 8000"),
    )

    version_id: Mapped[UUID] = mapped_column(ForeignKey("novel_versions.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[int]
    segment_size: Mapped[int]
    limited: Mapped[bool] = mapped_column(Boolean(create_constraint=True))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class _Span:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    start: Mapped[int]
    end: Mapped[int]
    active: Mapped[bool] = mapped_column(Boolean(create_constraint=True))


def span_constraints(name: str):
    return (
        CheckConstraint("typeof(start) = 'integer' AND typeof(end) = 'integer' AND start >= 0 AND end > start"),
        UniqueConstraint("version_id", "start", "end"),
        Index(f"uq_{name}_active_start", "version_id", "start", unique=True, sqlite_where=text("active=1")),
    )


class Chapter(_Span, Base):
    __tablename__ = "novel_chapters"
    __table_args__ = (
        *span_constraints("chapter"),
        UniqueConstraint("version_id", "id"),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 120"),
    )

    version_id: Mapped[UUID] = mapped_column(ForeignKey("novel_outlines.version_id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))


class TextSegment(_Span, Base):
    __tablename__ = "text_segments"
    __table_args__ = (
        *span_constraints("segment"),
        ForeignKeyConstraint(["version_id", "chapter_id"], ["novel_chapters.version_id", "novel_chapters.id"],
                             ondelete="CASCADE"),
        Index("ix_segment_chapter", "chapter_id"),
    )

    version_id: Mapped[UUID] = mapped_column(Uuid)
    chapter_id: Mapped[UUID] = mapped_column(Uuid)


# A retired ID must never point at new text. A surviving segment can change its
# parent chapter, but neither its version nor its interval can be changed.
for table in (Chapter.__table__, TextSegment.__table__):
    event.listen(table, "after_create", DDL(f"""
        CREATE TRIGGER immutable_{table.name}_span
        BEFORE UPDATE OF id, version_id, start, end ON {table.name}
        BEGIN SELECT RAISE(ABORT, 'Reference span is immutable'); END
    """).execute_if(dialect="sqlite"))

event.listen(Chapter.__table__, "after_create", DDL("""
    CREATE TRIGGER chapter_within_version BEFORE INSERT ON novel_chapters
    WHEN NEW.end > (SELECT character_count FROM novel_versions WHERE id=NEW.version_id)
    BEGIN SELECT RAISE(ABORT, 'Chapter outside version'); END
""").execute_if(dialect="sqlite"))

for name, action in (("insert", "INSERT"), ("move", "UPDATE OF chapter_id")):
    event.listen(TextSegment.__table__, "after_create", DDL(f"""
        CREATE TRIGGER segment_within_chapter_{name} BEFORE {action} ON text_segments
        WHEN NOT EXISTS (
            SELECT 1 FROM novel_chapters
            WHERE id=NEW.chapter_id AND version_id=NEW.version_id
              AND start <= NEW.start AND end >= NEW.end
        )
        BEGIN SELECT RAISE(ABORT, 'Segment outside chapter'); END
    """).execute_if(dialect="sqlite"))
