from fastapi import APIRouter, Request, Header
from starlette.concurrency import run_in_threadpool
from urllib.parse import unquote
from app.api.novels import ProjectId, Service
from app.services.documents import import_document, LIMIT, ChapterError

router = APIRouter()


@router.post("/projects/{project_id}/documents/{action}")
async def upload(
    project_id: ProjectId,
    service: Service,
    action: str,
    request: Request,
    x_file_name: str = Header(),
    x_title: str = Header(""),
    x_preview_token: str = Header(""),
):
    name = unquote(x_file_name)
    kind = name.split(".")[-1].lower()
    if (
        "." not in name
        or any(x in name for x in "/\\\0")
        or kind not in ("docx","pdf")
        or action not in ("preview", "confirm")
    ):
        raise ChapterError(422, "FORMAT", "请选择支持的文档。")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > LIMIT:
            raise ChapterError(413, "SIZE", "文件超过 4 MiB。")
        data.extend(chunk)
    return await run_in_threadpool(
        import_document,
        service,
        project_id,
        bytes(data),
        kind,
        unquote(x_title) if action == "confirm" else "预览",
        x_preview_token if action == "confirm" else None,
    )
