from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status

from app.api.session import DbSession
from app.repositories.novels import NovelRepository
from app.schemas.novel import NovelContent, NovelCreate, NovelDetail, NovelSummary
from app.schemas.project import ErrorResponse
from app.services.novels import NovelService
from app.services.projects import ProjectNotFound


def novel_service(session: DbSession, response: Response) -> NovelService:
    response.headers["Cache-Control"] = "no-store"
    return NovelService(NovelRepository(session))


Scope = Annotated[UUID, Header(alias="X-Project-ID", description="当前打开的项目 UUID")]
Service = Annotated[NovelService, Depends(novel_service)]


def scoped_project(project_id: UUID, scope: Scope) -> UUID:
    if project_id != scope:
        raise ProjectNotFound
    return project_id


ProjectId = Annotated[UUID, Depends(scoped_project)]
router = APIRouter(tags=["Novels"], responses={
    code: {"model": ErrorResponse} for code in (404, 422, 503)
})


@router.post("/projects/{project_id}/novel", status_code=status.HTTP_201_CREATED)
def create_novel(project_id: ProjectId, data: NovelCreate, service: Service) -> NovelSummary:
    return service.create(project_id, data)


@router.get("/projects/{project_id}/novel")
def list_novels(project_id: ProjectId, service: Service) -> list[NovelSummary]:
    return service.list_all(project_id)


@router.get("/novel/{novel_id}")
def get_novel(novel_id: UUID, scope: Scope, service: Service) -> NovelDetail:
    return service.get(scope, novel_id)


@router.get("/novel/{novel_id}/content", response_model=NovelContent)
def get_content(novel_id: UUID, scope: Scope, service: Service) -> NovelContent:
    return service.get(scope, novel_id)
