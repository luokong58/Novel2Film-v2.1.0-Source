from fastapi import APIRouter
from app.api.session import DbSession
from app.providers.text import profile, NAMES

router = APIRouter()


@router.get("/settings/providers")
def providers():
    return [profile(n) for n in NAMES]


from app.api.novels import Scope
from app.pipeline.runner import state, execute, Command, ChapterRepository
from uuid import UUID
from fastapi import Response

path = "/novel/{novel}/versions/{version}/studio"


@router.get(path)
def read(
    project: Scope, novel: UUID, version: UUID, session: DbSession, response: Response
):
    response.headers["Cache-Control"] = "no-store"
    with ChapterRepository(session).transaction(write=False):
        return state(session, (project, novel, version))


@router.post(path)
def run(
    project: Scope, novel: UUID, version: UUID, session: DbSession, command: Command
):
    return execute(session, (project, novel, version), command)


from app.services.studio_export import ExportKind, build_document
from fastapi import Query
from typing import Annotated


@router.get(path + "/export/{kind}")
def export(
    project: Scope,
    novel: UUID,
    version: UUID,
    kind: ExportKind,
    session: DbSession,
    expected: Annotated[int, Query(ge=0)],
    revision: Annotated[int, Query(ge=1)],
    include_source: bool = False,
):
    content, filename, media_type = build_document(
        session, (project, novel, version), kind, expected, revision, include_source
    )
    return Response(
        content,
        media_type=media_type + "; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
