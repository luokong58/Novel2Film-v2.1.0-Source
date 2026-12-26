"""All version lookups are scoped by both project and novel."""

from uuid import UUID

from fastapi import APIRouter

from app.api.novels import Scope, Service
from app.schemas.novel import NovelDetail
from app.schemas.project import ErrorResponse
from app.schemas.versions import EditVersion, VersionBase, VersionComparison, VersionDetail, VersionSummary

router = APIRouter(prefix="/novel/{novel_id}/versions", tags=["Versions"], responses={
    code: {"model": ErrorResponse} for code in (404, 409, 422, 503)
})


@router.get("")
def history(novel_id: UUID, scope: Scope, service: Service) -> list[VersionSummary]:
    return service.history(scope, novel_id)


@router.post("", status_code=201)
def edit(novel_id: UUID, scope: Scope, data: EditVersion, service: Service) -> NovelDetail:
    return service.edit(scope, novel_id, data)


@router.get("/compare")
def compare(novel_id: UUID, scope: Scope, from_id: UUID, to_id: UUID,
            service: Service) -> VersionComparison:
    return service.compare(scope, novel_id, from_id, to_id)


@router.get("/{version_id}")
def version(novel_id: UUID, version_id: UUID, scope: Scope, service: Service) -> VersionDetail:
    return service.version(scope, novel_id, version_id)


@router.post("/{version_id}/restore", status_code=201)
def restore(novel_id: UUID, version_id: UUID, scope: Scope, data: VersionBase,
            service: Service) -> NovelDetail:
    return service.restore(scope, novel_id, data.expected_version_id, version_id)
