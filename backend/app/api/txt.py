"""Upload bytes in memory. A filename is display metadata, never a filesystem path."""

import re
from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Request
from starlette.requests import ClientDisconnect

from app.api.novels import ProjectId, Service
from app.schemas.novel import NovelSummary
from app.schemas.project import ErrorResponse
from app.schemas.txt import EncodingChoice, TxtEncoding, TxtPreview
from app.services.txt import TxtError, check_filename, check_size
from app.services.txt_import import TxtUpload

router = APIRouter(prefix="/projects/{project_id}/novel/txt", tags=["Novels"], responses={
    code: {"model": ErrorResponse} for code in (400, 404, 409, 413, 415, 422, 503)
})
# Using Request.stream avoids unbounded body buffering and multipart temporary files.
BINARY_BODY = {"requestBody": {"required": True, "content": {
    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
}}}


def _header_text(value: str) -> str:
    if value.isascii() and not re.search(r"%(?![a-fA-F0-9]{2})", value):
        try:
            return unquote(value, encoding="utf-8", errors="strict")
        except UnicodeDecodeError:
            pass
    raise TxtError("INVALID_TXT_HEADER", "文件名和小说名称须使用 UTF-8 百分号编码。")


async def read_upload(
    request: Request, filename: Annotated[str, Header(alias="X-File-Name")],
) -> TxtUpload:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/octet-stream":
        raise TxtError("INVALID_TXT_MEDIA", "请上传 TXT 文件的原始字节。", 415)
    name = _header_text(filename)
    check_filename(name)
    length = request.headers.get("content-length")
    if length is not None:
        if not re.fullmatch(r"[0-9]{1,20}", length):
            raise TxtError("INVALID_TXT_SIZE", "文件长度无效。", 400)
        check_size(int(length))

    data = bytearray()
    try:
        async for chunk in request.stream():
            check_size(len(data) + len(chunk))
            data.extend(chunk)
    except (ClientDisconnect, OSError):
        raise TxtError("TXT_READ_FAILED", "读取文件中断，请重新选择文件。", 400) from None
    if length is not None and int(length) != len(data):
        raise TxtError("TXT_READ_FAILED", "文件读取不完整，请重新选择文件。", 400)
    return TxtUpload(name, bytes(data))


Upload = Annotated[TxtUpload, Depends(read_upload)]


@router.post("/preview", openapi_extra=BINARY_BODY)
def preview_txt(
    project_id: ProjectId, service: Service, upload: Upload,
    encoding: Annotated[EncodingChoice, Header(alias="X-Text-Encoding")] = "auto",
) -> TxtPreview:
    service.require_project(project_id)
    return upload.preview(project_id, encoding)


@router.post("/confirm", status_code=201, openapi_extra=BINARY_BODY)
def confirm_txt(
    project_id: ProjectId, service: Service, upload: Upload,
    encoding: Annotated[TxtEncoding, Header(alias="X-Text-Encoding")],
    token: Annotated[str, Header(alias="X-Preview-Token")],
    title: Annotated[str, Header(alias="X-Novel-Title")],
) -> NovelSummary:
    return upload.confirm(service, project_id, encoding, token, _header_text(title))
