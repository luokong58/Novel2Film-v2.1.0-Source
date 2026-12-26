from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid4

from app.domain.novel import NovelSource, NovelVersion
from app.domain.project import utc_now
from app.repositories.novels import NovelRepository
from app.schemas.novel import NovelCreate, NovelDetail, NovelSummary, TxtNovelCreate
from app.schemas.versions import EditVersion, VersionComparison, VersionDetail, VersionSummary
from app.services.chapters import automatic_outline, _build
from app.services.version_diff import compare_text
from app.services.projects import ProjectNotFound


class NovelNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


def _version(content: str, now: datetime) -> NovelVersion:
    return NovelVersion(
        id=uuid4(), content=content, character_count=len(content),
        content_hash=sha256(content.encode("utf-8")).hexdigest(),
        created_at=now, is_current=True,
    )


class NovelService:
    def __init__(self, repository: NovelRepository):
        self.repository = repository

    def create(self, project_id: UUID, data: NovelCreate | TxtNovelCreate, *, headings=None) -> NovelSummary:
        now = utc_now()
        source = NovelSource(project_id=project_id, title=data.title, source_type=data.source_type,
                             created_at=now, updated_at=now)
        version = _version(data.content, now)
        version.version_number = 1
        plan = automatic_outline(version.id, version.content) if headings is None else _build(version.id, version.content, headings[0], 2000, 1, headings[1])
        if not self.repository.add_first(source, version, plan):
            raise ProjectNotFound
        return NovelSummary(
            id=source.id, project_id=project_id, title=source.title, source_type=source.source_type,
            created_at=now, updated_at=now, version_id=version.id,
            current_version=version.version_number, character_count=version.character_count, origin="original",
        )

    def require_project(self, project_id: UUID) -> None:
        if not self.repository.project_exists(project_id):
            raise ProjectNotFound

    def list_all(self, project_id: UUID) -> list[NovelSummary]:
        self.require_project(project_id)
        return [NovelSummary.model_validate(row) for row in self.repository.list_current(project_id)]

    def get(self, project_id: UUID, novel_id: UUID) -> NovelDetail:
        row = self.repository.get_current(project_id, novel_id)
        if row is None:
            raise NovelNotFound
        return NovelDetail.model_validate(row)

    def history(self, project_id: UUID, novel_id: UUID) -> list[VersionSummary]:
        rows = self.repository.list_versions(project_id, novel_id)
        if not rows:
            raise NovelNotFound
        return [VersionSummary.model_validate(row) for row in rows]

    def version(self, project_id: UUID, novel_id: UUID, version_id: UUID) -> VersionDetail:
        row = self.repository.get_version(project_id, novel_id, version_id)
        if row is None:
            raise NovelNotFound
        return VersionDetail.model_validate(row)

    def compare(self, project_id: UUID, novel_id: UUID, from_id: UUID, to_id: UUID) -> VersionComparison:
        before = self.version(project_id, novel_id, from_id)
        after = self.version(project_id, novel_id, to_id)
        blocks, coarse = compare_text(before.content, after.content)
        return VersionComparison(project_id=project_id, novel_id=novel_id, from_id=from_id,
                                 to_id=to_id, blocks=blocks, coarse=coarse)

    def _append(self, project_id: UUID, novel_id: UUID, expected_id: UUID, content: str,
                note: str, restored_from: int | None = None) -> NovelDetail:
        version = _version(content, utc_now())
        plan = automatic_outline(version.id, version.content)
        if not self.repository.append(project_id, novel_id, expected_id, version, note, restored_from, plan):
            if self.repository.get_current(project_id, novel_id) is None:
                raise NovelNotFound
            raise VersionConflict
        # Capture this write's exact result before another writer can supersede it.
        return self.get(project_id, novel_id)

    def edit(self, project_id: UUID, novel_id: UUID, data: EditVersion) -> NovelDetail:
        with self.repository.revision_transaction():
            return self._append(project_id, novel_id, data.expected_version_id, data.content,
                                data.note or "用户编辑")

    def restore(self, project_id: UUID, novel_id: UUID, expected_id: UUID, version_id: UUID) -> NovelDetail:
        with self.repository.revision_transaction():
            target = self.version(project_id, novel_id, version_id)
            if target.is_current:
                raise VersionConflict
            return self._append(project_id, novel_id, expected_id, target.content,
                                f"恢复自 V{target.version_number}", target.version_number)

    def append_user_edit(self, project_id: UUID, novel_id: UUID, expected_id: UUID, content: str) -> UUID:
        """Preserve the original internal compare-and-swap contract."""
        try:
            data = EditVersion(expected_version_id=expected_id, content=content)
            return self.edit(project_id, novel_id, data).version_id
        except NovelNotFound:
            raise VersionConflict from None
