from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.domain.novel import TITLE_LIMIT
from app.domain.project import DESCRIPTION_LIMIT, NAME_LIMIT
from app.schemas.project import ErrorInfo, ErrorResponse
from app.services.chapters import ChapterError
from app.services.novels import NovelNotFound, VersionConflict
from app.services.projects import ProjectContentsChanged, ProjectNotFound
from app.services.txt import TxtError


def error_response(status: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorInfo(code=code, message=message))
    return JSONResponse(status_code=status, content=body.model_dump(), headers={"Cache-Control": "no-store"})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ChapterError)
    async def chapter_failure(request: Request, exc: ChapterError) -> JSONResponse:
        return error_response(exc.status, exc.code, str(exc))

    @app.exception_handler(TxtError)
    async def invalid_txt(request: Request, exc: TxtError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(ProjectNotFound)
    async def missing_project(request: Request, exc: ProjectNotFound) -> JSONResponse:
        return error_response(404, "PROJECT_NOT_FOUND", "项目不存在，请返回项目首页。")

    @app.exception_handler(NovelNotFound)
    async def missing_novel(request: Request, exc: NovelNotFound) -> JSONResponse:
        return error_response(404, "NOVEL_NOT_FOUND", "当前项目中找不到这部小说。")

    @app.exception_handler(VersionConflict)
    async def stale_version(request: Request, exc: VersionConflict) -> JSONResponse:
        return error_response(409, "VERSION_CONFLICT", "当前版本已变化或目标已是当前版本，请核对最新版本后再操作。")

    @app.exception_handler(ProjectContentsChanged)
    async def changed(request: Request, exc: ProjectContentsChanged) -> JSONResponse:
        return error_response(409, "PROJECT_CONTENTS_CHANGED", "项目内容数量已变化，或存在未结束的视频任务，请核对后重新确认删除。")

    @app.exception_handler(SQLAlchemyError)
    async def database_failure(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return error_response(503, "DATABASE_UNAVAILABLE", "项目数据库暂时不可用，请检查后重试。")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Map known fields only. Never echo request data, SQL or local paths.
        first = exc.errors()[0]
        if first["type"] == "extra_forbidden":
            return error_response(422, "INVALID_REQUEST", "请求包含此操作不允许的字段。")
        location = tuple(first["loc"])
        if location == ("path", "project_id"):
            return error_response(422, "INVALID_PROJECT_ID", "项目编号格式无效，请检查链接。")
        if location == ("path", "novel_id"):
            return error_response(422, "INVALID_NOVEL_ID", "小说编号格式无效。")
        if location and location[0] == "header" and str(location[-1]).lower() == "x-project-id":
            return error_response(422, "INVALID_PROJECT_SCOPE", "请通过 X-Project-ID 提供有效的当前项目编号。")
        if location and location[0] == "header" and str(location[-1]).lower() == "x-text-encoding":
            return error_response(422, "INVALID_TXT_ENCODING", "请选择支持的文本编码。")
        if location in (("path", "version_id"), ("query", "from_id"), ("query", "to_id"),
                        ("body", "expected_version_id")):
            return error_response(422, "INVALID_VERSION_ID", "请提供有效的版本编号。")
        if location == ("path", "ref_id"):
            return error_response(422, "INVALID_REFERENCE_ID", "请提供有效的章节或分段编号。")
        if request.url.path.endswith("/chapters") and location and location[0] == "body":
            messages = {
                "title": "章名应为 1–120 个字符的单行文字。",
                "offset": "请选择有效的拆分位置。",
                "segment_size": "每段上限应为 200–8000 之间的整数。",
                "expected_revision": "请先读取最新的章节目录。",
                "chapter_id": "请提供有效的章节编号。",
            }
            message = messages.get(location[-1], "章节操作或参数无效。")
            return error_response(422, "INVALID_CHAPTER_CHANGE", message)
        if location == ("body", "note"):
            return error_response(422, "INVALID_VERSION_NOTE", "版本说明限 1–200 个有效字符，或留空不传。")
        if location == ("body", "title"):
            return error_response(422, "INVALID_NOVEL_TITLE", f"请输入 1–{TITLE_LIMIT} 个字符的有效小说名称。")
        if location == ("body", "content"):
            return error_response(422, "INVALID_NOVEL_CONTENT", "请输入有效的小说正文，不能全为空白或包含空字符。")
        if location == ("body", "source_type"):
            return error_response(422, "INVALID_SOURCE_TYPE", "此接口仅支持直接粘贴，请通过 TXT 预览和确认接口导入文件。")
        if location == ("body", "name"):
            return error_response(
                422, "INVALID_PROJECT_NAME",
                f"请输入 1–{NAME_LIMIT} 个字符的项目名称，不能全为空白或包含控制字符。",
            )
        if location == ("body", "description"):
            return error_response(
                422, "INVALID_DESCRIPTION",
                f"项目描述须为有效文本，最多 {DESCRIPTION_LIMIT} 个字符，可留空。",
            )
        if location == ("body",) and any(error.get("type") == "value_error" for error in exc.errors()):
            return error_response(422, "INVALID_REQUEST", "更新请求至少需要提供一个有效字段。")
        return error_response(422, "INVALID_REQUEST", "请求格式或字段不正确，请检查后重试。")
