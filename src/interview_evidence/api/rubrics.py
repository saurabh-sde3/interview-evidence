import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from interview_evidence.api.deps import Limit, Offset, SessionDep, get_or_404
from interview_evidence.models import Rubric
from interview_evidence.rubrics import create_rubric
from interview_evidence.schemas import RubricCreate, RubricLevel

router = APIRouter(prefix="/rubrics", tags=["rubrics"])


class RubricSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime


class RubricSkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    levels: list[RubricLevel]


class RubricOut(RubricSummary):
    skills: list[RubricSkillOut]


@router.post("", status_code=201, response_model=RubricOut)
def create(data: RubricCreate, session: SessionDep) -> Rubric:
    rubric = create_rubric(session, data)
    session.commit()
    return rubric


@router.get("", response_model=list[RubricSummary])
def list_newest(session: SessionDep, limit: Limit = 50, offset: Offset = 0) -> list[Rubric]:
    """Rubrics without their skills, newest first."""
    # The id breaks ties, so a rubric is never skipped or repeated between pages.
    query = select(Rubric).order_by(Rubric.created_at.desc(), Rubric.id)
    return list(session.scalars(query.limit(limit).offset(offset)))


@router.get("/{rubric_id}", response_model=RubricOut)
def read(rubric_id: uuid.UUID, session: SessionDep) -> Rubric:
    return get_or_404(session, Rubric, rubric_id)


@router.delete("/{rubric_id}", status_code=204, responses={409: {"description": "In use"}})
def delete(rubric_id: uuid.UUID, session: SessionDep) -> None:
    session.delete(get_or_404(session, Rubric, rubric_id))
    try:
        session.commit()
    except IntegrityError as error:
        # Asking the database first would leave a gap in which a new scorecard could appear.
        raise HTTPException(status_code=409, detail="A scorecard uses this rubric.") from error
