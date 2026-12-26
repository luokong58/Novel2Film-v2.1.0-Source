from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from app.domain.novel import NovelRevision, NovelSource, NovelVersion
from app.domain.project import Project
from app.repositories.chapters import ChapterRepository
from app.schemas.chapters import Outline


def _origin():
    return case(
        (NovelVersion.version_number == 1, "original"),
        (NovelRevision.restored_from_number.is_not(None), "restore"),
        else_="user_edit",
    ).label("origin")


def _versions(project_id: UUID, novel_id: UUID):
    fallback = case(
        (NovelVersion.version_number > 1, "用户编辑"),
        (NovelSource.source_type == "txt", "从 TXT 文件导入"),
        (NovelSource.source_type.in_(["docx","pdf"]), "从文档导入"),
        else_="直接粘贴原文",
    )
    return select(
        NovelSource.id.label("novel_id"), NovelSource.project_id, NovelSource.source_type,
        NovelVersion.id.label("version_id"), NovelVersion.version_number, NovelVersion.is_current,
        NovelVersion.created_at, NovelVersion.character_count, NovelVersion.content_hash,
        _origin(), NovelRevision.restored_from_number, func.coalesce(NovelRevision.note, fallback).label("note"),
    ).select_from(NovelSource).join(NovelVersion).outerjoin(NovelRevision).where(
        NovelSource.project_id == project_id, NovelSource.id == novel_id
    )


def _current(project_id: UUID, *, include_content: bool = False):
    # List queries must not load manuscripts, even into the ORM identity map.
    statement = select(
        NovelSource.id, NovelSource.project_id, NovelSource.title, NovelSource.source_type,
        NovelSource.created_at, NovelSource.updated_at, NovelVersion.id.label("version_id"),
        NovelVersion.version_number.label("current_version"), NovelVersion.character_count, _origin(),
    ).select_from(NovelSource).join(NovelVersion).outerjoin(NovelRevision).where(
        NovelSource.project_id == project_id, NovelVersion.is_current.is_(True)
    )
    if include_content:
        statement = statement.add_columns(NovelVersion.content, NovelVersion.content_hash)
    return statement


class NovelRepository:
    def __init__(self, session: Session):
        self.session = session

    def project_exists(self, project_id: UUID) -> bool:
        return self.session.get(Project, project_id) is not None

    def list_current(self, project_id: UUID) -> list[Mapping[str, Any]]:
        query = _current(project_id).order_by(NovelSource.updated_at.desc(), NovelSource.id)
        return list(self.session.execute(query).mappings())

    def get_current(self, project_id: UUID, novel_id: UUID) -> Mapping[str, Any] | None:
        query = _current(project_id, include_content=True).where(NovelSource.id == novel_id)
        return self.session.execute(query).mappings().one_or_none()

    def list_versions(self, project_id: UUID, novel_id: UUID) -> list[Mapping[str, Any]]:
        query = _versions(project_id, novel_id).order_by(NovelVersion.version_number.desc())
        return list(self.session.execute(query).mappings())

    def get_version(self, project_id: UUID, novel_id: UUID, version_id: UUID) -> Mapping[str, Any] | None:
        query = _versions(project_id, novel_id).add_columns(NovelVersion.content).where(
            NovelVersion.id == version_id
        )
        return self.session.execute(query).mappings().one_or_none()

    def revision_transaction(self):
        return self.session.begin()

    def _touch_project(self, project_id: UUID, now: datetime) -> bool:
        result = self.session.execute(
            update(Project).where(Project.id == project_id).values(updated_at=now)
        )
        return result.rowcount == 1

    def add_first(self, source: NovelSource, version: NovelVersion, plan: Outline) -> bool:
        with self.session.begin():
            if not self._touch_project(source.project_id, source.created_at):
                return False
            self.session.add(source)
            self.session.flush()
            version.novel_source_id = source.id
            self.session.add(version)
            self.session.flush()
            ChapterRepository(self.session).save(version.id, plan)
        return True

    def append(self, project_id: UUID, novel_id: UUID, expected_id: UUID,
               version: NovelVersion, note: str, restored_from: int | None, plan: Outline) -> bool:
        """Within revision_transaction, claim exactly the version the editor opened."""
        owned = select(NovelSource.id).where(
            NovelSource.id == novel_id, NovelSource.project_id == project_id
        )
        previous = self.session.scalar(
            update(NovelVersion)
            .where(NovelVersion.novel_source_id.in_(owned), NovelVersion.id == expected_id,
                   NovelVersion.is_current.is_(True))
            .values(is_current=False).returning(NovelVersion.version_number)
        )
        if previous is None:
            return False
        version.novel_source_id = novel_id
        version.version_number = previous + 1
        self.session.add(version)
        self.session.flush()
        self.session.add(NovelRevision(version_id=version.id, note=note, restored_from_number=restored_from))
        self.session.flush()
        self.session.execute(
            update(NovelSource).where(NovelSource.id == novel_id, NovelSource.project_id == project_id)
            .values(updated_at=version.created_at)
        )
        ChapterRepository(self.session).save(version.id, plan)
        self._touch_project(project_id, version.created_at)
        return True
