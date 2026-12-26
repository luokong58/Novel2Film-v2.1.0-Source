from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.domain.novel import NovelSource
from app.domain.media import MediaAsset
from app.domain.video import VideoTask
from app.domain.project import Project


class ProjectRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, project: Project) -> Project:
        with self.session.begin():
            self.session.add(project)
        return project

    def list_all(self) -> list[Project]:
        statement = select(Project).order_by(
            Project.updated_at.desc(), Project.created_at.desc(), Project.id
        )
        return list(self.session.scalars(statement))

    def get(self, project_id: UUID) -> Project | None:
        return self.session.get(Project, project_id)

    def save(self, project: Project) -> Project:
        try:
            self.session.add(project)
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return project

    def delete(self, project_id: UUID, confirmed_count: int, media_count: int = 0) -> bool:
        # One conditional DELETE also protects against imports made after confirmation.
        count = select(func.count()).select_from(NovelSource).where(
            NovelSource.project_id == project_id
        ).scalar_subquery()
        assets = select(func.count()).select_from(MediaAsset).where(
            MediaAsset.project_id == project_id
        ).scalar_subquery()
        active = select(func.count()).select_from(VideoTask).where(
            VideoTask.project_id == project_id, VideoTask.status.in_(("running","remote_queued","remote_running","unknown"))
        ).scalar_subquery()
        try:
            result = self.session.execute(
                delete(Project).where(Project.id == project_id, count == confirmed_count, assets == media_count, active == 0)
                .execution_options(synchronize_session=False)
            )
            self.session.commit()
            return result.rowcount == 1
        except Exception:
            self.session.rollback()
            raise
