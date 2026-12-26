"""Single-port local production server; only explicit frontend routes are served."""
import os
from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Scope
from app.api.errors import error_response
from app.main import create_app

DIST=Path(__file__).resolve().parents[2]/"frontend"/"dist"


class FrontendAssets(StaticFiles):
    def file_response(
        self,
        full_path: os.PathLike,
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        # Windows MIME associations can identify JavaScript modules as text/plain.
        types = {
            ".js": "text/javascript; charset=utf-8",
            ".mjs": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".svg": "image/svg+xml",
        }
        content_type = types.get(Path(full_path).suffix.lower())
        if isinstance(response, FileResponse) and content_type:
            response.headers["content-type"] = content_type
        return response


def create_desktop(db_path=None,dist=DIST):
    dist=Path(dist)
    if not (dist/"index.html").is_file() or not (dist/"assets").is_dir():
        raise RuntimeError("尚未构建前端：在 frontend 运行 npm.cmd ci 和 npm.cmd run build")
    app=create_app(db_path)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost"])
    @app.middleware("http")
    async def local_origin(request:Request,call_next):
        origin=request.headers.get("origin")
        if request.method not in ("GET","HEAD","OPTIONS") and origin is not None and origin != str(request.base_url).rstrip("/"):
            return error_response(403,"LOCAL_ORIGIN","只接受当前本地页面发起的写入请求")
        return await call_next(request)
    @app.get("/",include_in_schema=False)
    @app.get("/projects/{project_id}",include_in_schema=False)
    @app.get("/projects/{project_id}/",include_in_schema=False)
    def page(project_id:str=""):
        return FileResponse(dist/"index.html", media_type="text/html", headers={"Cache-Control":"no-store"})
    @app.get("/logo.svg",include_in_schema=False)
    def logo():
        return FileResponse(dist/"logo.svg",media_type="image/svg+xml")
    app.mount("/assets",FrontendAssets(directory=dist/"assets"),name="frontend-assets")
    return app
