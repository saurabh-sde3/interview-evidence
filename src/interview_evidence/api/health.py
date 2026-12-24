import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from interview_evidence import __version__

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


class LiveResponse(BaseModel):
    status: str
    version: str


class ReadyResponse(BaseModel):
    status: str


@router.get("/live")
def live() -> LiveResponse:
    """The process is up. Checks no dependencies, so an outage elsewhere never restarts the app."""
    return LiveResponse(status="ok", version=__version__)


@router.get("/ready", responses={503: {"description": "The database is not reachable"}})
def ready(request: Request) -> ReadyResponse:
    """The app can do its work. A load balancer should stop sending traffic while this fails."""
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.warning("Readiness check failed: %s", type(error).__name__)
        raise HTTPException(status_code=503, detail="database unavailable") from error
    return ReadyResponse(status="ok")
