"""Read and revise the outline of a specific manuscript version."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.novels import Scope
from app.api.session import DbSession
from app.repositories.chapters import ChapterRepository
from app.schemas.chapters import OutlineChange, Reference, VersionOutline
from app.schemas.project import ErrorResponse
from app.services.chapters import ChapterService

router = APIRouter(prefix="/novel/{novel_id}/versions/{version_id}", tags=["Chapters"], responses={
    status: {"model": ErrorResponse} for status in (404, 409, 422, 503)
})


def chapter_service(session: DbSession, response: Response) -> ChapterService:
    response.headers["Cache-Control"] = "no-store"
    return ChapterService(ChapterRepository(session))


Service = Annotated[ChapterService, Depends(chapter_service)]


@router.get("/chapters")
def chapters(novel_id: UUID, version_id: UUID, scope: Scope, service: Service) -> VersionOutline:
    return service.outline(scope, novel_id, version_id)


@router.post("/chapters")
def initialize(novel_id: UUID, version_id: UUID, scope: Scope, service: Service) -> VersionOutline:
    """Build missing indexes for legacy versions without replacing an existing outline."""
    return service.outline(scope, novel_id, version_id, initialize=True)


@router.patch("/chapters")
def change(novel_id: UUID, version_id: UUID, command: OutlineChange,
           scope: Scope, service: Service) -> VersionOutline:
    return service.outline(scope, novel_id, version_id, command=command)


@router.get("/references/{ref_id}")
def reference(novel_id: UUID, version_id: UUID, ref_id: UUID, scope: Scope, service: Service) -> Reference:
    return service.reference(scope, novel_id, version_id, ref_id)
