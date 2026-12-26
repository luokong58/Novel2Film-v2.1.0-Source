from uuid import UUID

from app.domain.project import Project, utc_now
from app.repositories.projects import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectNotFound(Exception):
    pass


class ProjectContentsChanged(Exception):
    pass


class ProjectService:
    def __init__(self, repository: ProjectRepository):
        self.repository = repository

    def create(self, data: ProjectCreate) -> Project:
        now = utc_now()
        return self.repository.add(Project(
            name=data.name, description=data.description, created_at=now, updated_at=now
        ))

    def list_all(self) -> list[Project]:
        return self.repository.list_all()

    def get(self, project_id: UUID) -> Project:
        project = self.repository.get(project_id)
        if project is None:
            raise ProjectNotFound
        return project

    def update(self, project_id: UUID, data: ProjectUpdate) -> Project:
        project = self.get(project_id)
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(project, field, value)
        project.updated_at = utc_now()
        return self.repository.save(project)

    def delete(self, project_id: UUID, confirmed_count: int = 0, media_count: int = 0) -> None:
        self.get(project_id)
        if not self.repository.delete(project_id, confirmed_count, media_count):
            raise ProjectContentsChanged
