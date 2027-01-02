import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import AliasPath, BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from interview_evidence.api.deps import (
    EmbedderDep,
    Limit,
    LlmDep,
    Offset,
    SessionDep,
    get_or_404,
)
from interview_evidence.indexing import ensure_indexed
from interview_evidence.models import Rubric, Scorecard, ScorecardQuote, ScorecardSkill, Transcript
from interview_evidence.reviews import finalize_scorecard, review_skill
from interview_evidence.schemas import ReviewNote, SkillStatus
from interview_evidence.scorecards import create_scorecard

router = APIRouter(prefix="/scorecards", tags=["scorecards"])

# Loads a whole scorecard in a few queries instead of one more per skill and per quote.
DETAILS = (
    selectinload(Scorecard.skills).options(
        joinedload(ScorecardSkill.rubric_skill),
        selectinload(ScorecardSkill.quotes).joinedload(ScorecardQuote.turn),
    ),
)


class ScorecardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transcript_id: uuid.UUID
    rubric_id: uuid.UUID


class SkillReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required, so "cannot be rated" has to be said with null and never happens by leaving it out.
    score: int | None
    note: ReviewNote | None = None


class QuoteOut(BaseModel):
    """The candidate's own words, and where to find them in the transcript."""

    model_config = ConfigDict(from_attributes=True)

    text: str
    speaker: str | None = Field(validation_alias=AliasPath("turn", "speaker"))
    start_ms: int | None = Field(validation_alias=AliasPath("turn", "start_ms"))
    turn_position: int = Field(validation_alias=AliasPath("turn", "position"))
    start_char: int
    end_char: int
    supports_score: bool


class ScorecardSkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str = Field(validation_alias=AliasPath("rubric_skill", "name"))
    draft_status: SkillStatus
    draft_score: int | None
    rejected_quotes: int
    final_score: int | None
    note: str | None
    # Empty until a person has decided, also when the decision is that there is no score.
    reviewed_at: datetime | None
    quotes: list[QuoteOut]


class ScorecardSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transcript_id: uuid.UUID
    rubric_id: uuid.UUID
    llm_model: str
    embedding_model: str
    created_at: datetime
    finalized_at: datetime | None


class ScorecardOut(ScorecardSummary):
    skills: list[ScorecardSkillOut]


@router.post(
    "",
    status_code=201,
    response_model=ScorecardOut,
    responses={
        409: {"description": "It is not known yet who the candidate is"},
        502: {"description": "The model gave an unusable answer"},
    },
)
def draft(
    data: ScorecardCreate, session: SessionDep, embedder: EmbedderDep, llm: LlmDep
) -> Scorecard:
    """Draft a scorecard for a transcript. Nothing is saved if any step fails."""
    # Locked, so nobody can mark another candidate while this one's words are being rated.
    transcript = get_or_404(session, Transcript, data.transcript_id, lock=True)
    rubric = get_or_404(session, Rubric, data.rubric_id)
    ensure_indexed(session, transcript, embedder)
    scorecard = create_scorecard(session, transcript, rubric, embedder, llm)
    session.commit()
    return get_or_404(session, Scorecard, scorecard.id, options=DETAILS)


@router.get("", response_model=list[ScorecardSummary])
def list_newest(
    session: SessionDep,
    transcript_id: uuid.UUID | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[Scorecard]:
    """Scorecards without their skills, newest first."""
    query = select(Scorecard).order_by(Scorecard.created_at.desc(), Scorecard.id)
    if transcript_id is not None:
        query = query.where(Scorecard.transcript_id == transcript_id)
    return list(session.scalars(query.limit(limit).offset(offset)))


@router.get("/{scorecard_id}", response_model=ScorecardOut)
def read(scorecard_id: uuid.UUID, session: SessionDep) -> Scorecard:
    return get_or_404(session, Scorecard, scorecard_id, options=DETAILS)


@router.put(
    "/{scorecard_id}/skills/{skill_id}/review",
    response_model=ScorecardSkillOut,
    responses={409: {"description": "The scorecard is final, or the decision is not allowed"}},
)
def review(
    scorecard_id: uuid.UUID, skill_id: uuid.UUID, data: SkillReview, session: SessionDep
) -> ScorecardSkill:
    """Save a person's decision on one skill. Sending it again replaces the earlier decision."""
    item = get_or_404(session, ScorecardSkill, skill_id)
    if item.scorecard_id != scorecard_id:
        raise HTTPException(status_code=404, detail="ScorecardSkill not found")
    review_skill(session, item, data.score, data.note)
    session.commit()
    return item


@router.post(
    "/{scorecard_id}/finalize",
    response_model=ScorecardOut,
    responses={409: {"description": "Already final, or some skills are not reviewed yet"}},
)
def finalize(scorecard_id: uuid.UUID, session: SessionDep) -> Scorecard:
    """Approve the scorecard. After this it cannot be changed."""
    finalize_scorecard(session, get_or_404(session, Scorecard, scorecard_id))
    session.commit()
    return get_or_404(session, Scorecard, scorecard_id, options=DETAILS)
