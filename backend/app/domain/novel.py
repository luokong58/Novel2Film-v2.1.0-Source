"""Original text and human revisions. Generated artifacts never belong here."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    DDL, Boolean, CheckConstraint, ForeignKey, Index, String, Text,
    UniqueConstraint, Uuid, event, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.project import Base, UTCDateTime, utc_now

TITLE_LIMIT = 100
# SQLite trim() normally only recognises ASCII spaces. Include full-width and
# other Unicode whitespace plus BOM and zero-width space without altering text.
BLANKS = (" \t\r\n\v\f\x1c\x1d\x1e\x1f\x85\xa0\u1680\u2000\u2001\u2002\u2003"
          "\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u200b\u2028\u2029"
          "\u202f\u205f\u3000\ufeff")
_SQL_BLANKS = "char(" + ",".join(str(ord(c)) for c in BLANKS) + ")"


class NovelSource(Base):
    __tablename__ = "novel_sources"
    __table_args__ = (
        CheckConstraint(f"length(title) BETWEEN 1 AND {TITLE_LIMIT}"),
        CheckConstraint(f"length(trim(title, {_SQL_BLANKS})) > 0"),
        CheckConstraint("length(trim(source_type)) BETWEEN 1 AND 16"),
        Index("ix_sources_project_updated", "project_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(TITLE_LIMIT))
    source_type: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), onupdate=utc_now)


class NovelVersion(Base):
    __tablename__ = "novel_versions"
    __table_args__ = (
        UniqueConstraint("novel_source_id", "version_number", name="uq_source_version"),
        Index("uq_current_version", "novel_source_id", unique=True, sqlite_where=text("is_current = 1")),
        CheckConstraint("version_number >= 1 AND typeof(version_number) = 'integer'"),
        CheckConstraint(f"length(trim(content, {_SQL_BLANKS})) > 0 AND instr(content, char(0)) = 0"),
        CheckConstraint("character_count = length(content)"),
        CheckConstraint("length(content_hash) = 64 AND content_hash NOT GLOB '*[^0-9a-f]*'"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    novel_source_id: Mapped[UUID] = mapped_column(ForeignKey("novel_sources.id", ondelete="CASCADE"))
    version_number: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    character_count: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    is_current: Mapped[bool] = mapped_column(Boolean(create_constraint=True))


# A revision may lose its current flag, but its text and provenance never change.
event.listen(NovelVersion.__table__, "after_create", DDL("""
    CREATE TRIGGER immutable_novel_version
    BEFORE UPDATE OF id, novel_source_id, version_number, content,
                     content_hash, character_count, created_at ON novel_versions
    BEGIN SELECT RAISE(ABORT, 'Novel version is immutable'); END
""").execute_if(dialect="sqlite"))


class NovelRevision(Base):
    """Optional metadata for appended versions. Existing rows need no backfill."""

    __tablename__ = "novel_revisions"
    __table_args__ = (
        CheckConstraint("length(note) BETWEEN 1 AND 200"),
        CheckConstraint("restored_from_number IS NULL OR restored_from_number >= 1"),
    )

    version_id: Mapped[UUID] = mapped_column(ForeignKey("novel_versions.id", ondelete="CASCADE"),
                                            primary_key=True)
    note: Mapped[str] = mapped_column(String(200))
    restored_from_number: Mapped[int | None]


event.listen(NovelRevision.__table__, "after_create", DDL("""
    CREATE TRIGGER immutable_novel_revision BEFORE UPDATE ON novel_revisions
    BEGIN SELECT RAISE(ABORT, 'Novel revision is immutable'); END
""").execute_if(dialect="sqlite"))

# Version numbers are unique within each novel. A restore must cite an older
# version of that same novel, with matching original text.
event.listen(NovelRevision.__table__, "after_create", DDL("""
    CREATE TRIGGER valid_restore BEFORE INSERT ON novel_revisions
    WHEN NEW.restored_from_number IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM novel_versions AS v JOIN novel_versions AS old_v
          ON old_v.novel_source_id = v.novel_source_id
         AND old_v.version_number = NEW.restored_from_number
         AND old_v.version_number < v.version_number
         AND old_v.content = v.content
        WHERE v.id = NEW.version_id
    )
    BEGIN SELECT RAISE(ABORT, 'Invalid restore source'); END
""").execute_if(dialect="sqlite"))
