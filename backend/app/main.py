from app.api.studio import router as studio
from app.api.media import router as media
from app.api.video import router as video
import logging
from app.api.documents import router as documents
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.api.chapters import router as chapters_router
from app.api.errors import install_error_handlers
from app.api.health import router as health_router
from app.api.novels import router as novels_router
from app.api.projects import router as projects_router
from app.api.txt import router as txt_router
from app.api.versions import router as versions_router
from app.core.database import DatabaseSchema, database_path, open_database


def create_app(db_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = open_database(db_path or database_path())
        app.state.engine = engine
        app.state.schema = DatabaseSchema(engine)
        try:
            try:
                app.state.schema.ensure_ready()
            except SQLAlchemyError:
                logging.getLogger(__name__).warning(
                    "Project storage unavailable at startup. Will retry on project access."
                )
            yield
        finally:
            engine.dispose()

    application = FastAPI(title="Novel2Film", version="2.1.0", lifespan=lifespan)
    install_error_handlers(application)
    application.include_router(studio, prefix="/api")
    application.include_router(media, prefix="/api")
    application.include_router(video, prefix="/api")
    application.include_router(documents, prefix="/api")
    application.include_router(health_router, prefix="/api", tags=["Health"])
    application.include_router(projects_router, prefix="/api")
    application.include_router(novels_router, prefix="/api")
    application.include_router(txt_router, prefix="/api")
    application.include_router(versions_router, prefix="/api")
    application.include_router(chapters_router, prefix="/api")
    return application


app = create_app()
