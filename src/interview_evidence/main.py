import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from interview_evidence import __version__
from interview_evidence.api import health, rubrics, scorecards, transcripts
from interview_evidence.api.errors import add_error_handlers
from interview_evidence.config import Settings, get_settings
from interview_evidence.db import build_engine
from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.llm import FakeLlm


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    engine = build_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    # The interactive docs stay off in production until the API has authentication.
    docs_url = None if settings.environment == "production" else "/docs"
    openapi_url = None if settings.environment == "production" else "/openapi.json"

    app = FastAPI(
        title="Interview Evidence",
        version=__version__,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.embedder = FakeEmbedder()
    app.state.llm = FakeLlm()
    app.include_router(health.router)
    app.include_router(rubrics.router)
    app.include_router(transcripts.router)
    app.include_router(scorecards.router)
    add_error_handlers(app)
    return app
