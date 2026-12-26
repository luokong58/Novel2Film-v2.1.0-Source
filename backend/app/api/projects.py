from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status

from app.api.session import DbSession
from app.domain.project import Project
from app.repositories.projects import ProjectRepository
from app.schemas.project import ErrorResponse, ProjectCreate, ProjectRead, ProjectUpdate
from app.services.projects import ProjectNotFound, ProjectService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)


def project_service(session: DbSession) -> ProjectService:
    return ProjectService(ProjectRepository(session))


Service = Annotated[ProjectService, Depends(project_service)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ProjectRead)
def create_project(data: ProjectCreate, service: Service) -> Project:
    return service.create(data)


@router.get("", response_model=list[ProjectRead])
def list_projects(service: Service) -> list[Project]:
    return service.list_all()


@router.get("/{project_id}", response_model=ProjectRead, responses={404: {"model": ErrorResponse}})
def get_project(project_id: UUID, service: Service) -> Project:
    return service.get(project_id)


@router.patch("/{project_id}", response_model=ProjectRead, responses={404: {"model": ErrorResponse}})
def update_project(project_id: UUID, data: ProjectUpdate, service: Service) -> Project:
    return service.update(project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT,
               responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}})
def delete_project(
    project_id: UUID, service: Service,
    confirmed_count: Annotated[int, Header(alias="X-Confirm-Novel-Count", ge=0)] = 0,
    scope: Annotated[UUID | None, Header(alias="X-Project-ID")] = None,
    media_count: Annotated[int, Header(alias="X-Confirm-Media-Count", ge=0)] = 0,
) -> Response:
    if (scope is not None or confirmed_count or media_count) and scope != project_id:
        raise ProjectNotFound
    service.delete(project_id, confirmed_count, media_count)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
