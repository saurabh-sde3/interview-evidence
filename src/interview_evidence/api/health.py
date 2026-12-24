from fastapi import APIRouter
from pydantic import BaseModel

from interview_evidence import __version__

router = APIRouter(prefix="/health", tags=["health"])


class LiveResponse(BaseModel):
    status: str
    version: str


@router.get("/live")
def live() -> LiveResponse:
    """The process is up. Checks no dependencies, so an outage elsewhere never restarts the app."""
    return LiveResponse(status="ok", version=__version__)
