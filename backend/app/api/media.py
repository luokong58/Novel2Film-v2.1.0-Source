from uuid import UUID
from urllib.parse import unquote
from fastapi import APIRouter, Header, Request, Response
from starlette.concurrency import run_in_threadpool
from app.api.novels import ProjectId
from app.api.session import DbSession
from app.services import media
from app.services.chapters import ChapterError
from app.services.media_codec import VIDEO_LIMIT, MIME_EXT, tools_ready

router = APIRouter(tags=["Media"])
path = "/projects/{project_id}/media"


@router.get("/media/capabilities")
def capabilities():
    return {"ffmpeg": tools_ready()}


@router.get(path)
def list_assets(project_id: ProjectId, session: DbSession, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return media.list_media(session, project_id)


@router.post(path, status_code=201)
async def upload(project_id: ProjectId, session: DbSession, request: Request,
                 x_media_title: str = Header(), x_media_kind: str = Header()):
    data = bytearray()
    from app.services.media_codec import IMAGE_KINDS, IMAGE_LIMIT
    limit = IMAGE_LIMIT if x_media_kind in IMAGE_KINDS else VIDEO_LIMIT
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise ChapterError(413, "MEDIA_SIZE", "素材超过文件大小限制")
        data.extend(chunk)
    return await run_in_threadpool(media.upload, session, project_id, x_media_kind,
                                   unquote(x_media_title), bytes(data))


@router.get(path + "/{asset_id}/content")
def content(project_id: ProjectId, asset_id: UUID, session: DbSession):
    item, data = media.read_media(session, project_id, asset_id)
    return Response(data, media_type=item["mime"], headers={
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'attachment; filename="media-{asset_id}{MIME_EXT[item["mime"]]}"',
    })


@router.delete(path + "/{asset_id}", status_code=204)
def delete(project_id: ProjectId, asset_id: UUID, session: DbSession):
    media.delete_media(session, project_id, asset_id)
    return Response(status_code=204)
