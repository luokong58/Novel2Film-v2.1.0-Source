from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import check_database
from app.schemas.health import DatabaseUnavailable, Health

router = APIRouter()
NO_CACHE = {"Cache-Control": "no-store"}


@router.get(
    "/health",
    response_model=Health,
    responses={503: {"model": DatabaseUnavailable}},
)
def health(request: Request, response: Response) -> Health | JSONResponse:
    """Check the local API and SQLite without modifying application data."""
    try:
        check_database(request.app.state.engine)
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=DatabaseUnavailable().model_dump(),
            headers=NO_CACHE,
        )
    response.headers.update(NO_CACHE)
    return Health()
