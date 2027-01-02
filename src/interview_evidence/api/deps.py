import uuid
from collections.abc import Iterator, Sequence
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy.orm.interfaces import ORMOption

from interview_evidence.db import Base
from interview_evidence.embeddings import Embedder
from interview_evidence.llm import LlmProvider


def get_session(request: Request) -> Iterator[Session]:
    """One session per request. Anything that was not committed is rolled back.

    Each endpoint commits by itself. Code after the yield can run when the response has already been
    sent, so a commit here could fail after the client was told that everything was saved.
    """
    with Session(request.app.state.engine) as session:
        yield session


def get_embedder(request: Request) -> Embedder:
    return request.app.state.embedder


def get_llm(request: Request) -> LlmProvider:
    return request.app.state.llm


SessionDep = Annotated[Session, Depends(get_session)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
LlmDep = Annotated[LlmProvider, Depends(get_llm)]
Limit = Annotated[int, Query(ge=1, le=100)]
# The limit is the Postgres bigint maximum.
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]


def get_or_404[T: Base](
    session: Session,
    model: type[T],
    item_id: uuid.UUID,
    *,
    options: Sequence[ORMOption] = (),
    lock: bool = False,
) -> T:
    """Load one row. With a lock, other requests that lock it wait until this one is done."""
    item = session.get(model, item_id, options=options, with_for_update=lock or None)
    if item is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} not found")
    return item
