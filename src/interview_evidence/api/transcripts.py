import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from interview_evidence.api.deps import Limit, Offset, SessionDep, get_or_404
from interview_evidence.models import Transcript
from interview_evidence.parsing import TranscriptError
from interview_evidence.schemas import Title, TranscriptFormat
from interview_evidence.transcripts import import_transcript, list_speakers, mark_candidate

# A two-hour interview is usually well below 200 KB of text.
MAX_SOURCE_SIZE = 2_000_000

router = APIRouter(prefix="/transcripts", tags=["transcripts"])


class TranscriptPaste(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    source_format: TranscriptFormat
    text: str = Field(max_length=MAX_SOURCE_SIZE)


class CandidateChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speaker: str


class TranscriptSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_format: TranscriptFormat
    candidate_speaker: str | None
    created_at: datetime


class TurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    speaker: str | None
    start_ms: int | None
    end_ms: int | None
    text: str


class TranscriptOut(TranscriptSummary):
    # The labels to choose the candidate from.
    speakers: list[str]
    turns: list[TurnOut]

    @classmethod
    def of(cls, transcript: Transcript) -> "TranscriptOut":
        return cls(
            **TranscriptSummary.model_validate(transcript).model_dump(),
            speakers=list_speakers(transcript),
            turns=[TurnOut.model_validate(turn) for turn in transcript.turns],
        )


@router.post("", status_code=201)
def paste(data: TranscriptPaste, session: SessionDep) -> TranscriptOut:
    """Save a transcript that was pasted as text."""
    transcript = import_transcript(session, data.title, data.text, data.source_format)
    session.commit()
    return TranscriptOut.of(transcript)


@router.post("/upload", status_code=201, responses={413: {"description": "The file is too large"}})
def upload(
    file: UploadFile,
    title: Annotated[Title, Form()],
    source_format: Annotated[TranscriptFormat, Form()],
    session: SessionDep,
) -> TranscriptOut:
    """Save a transcript from a UTF-8 text file."""
    content = file.file.read(MAX_SOURCE_SIZE + 1)
    if len(content) > MAX_SOURCE_SIZE:
        raise HTTPException(status_code=413, detail="The file is larger than 2 MB.")
    try:
        source = content.decode("utf-8")
    except UnicodeDecodeError:
        # Trying other encodings could silently change words, and then quotes would be wrong.
        raise TranscriptError("The file is not UTF-8 text. Save it as UTF-8 first.") from None
    transcript = import_transcript(session, title, source, source_format)
    session.commit()
    return TranscriptOut.of(transcript)


@router.get("", response_model=list[TranscriptSummary])
def list_newest(session: SessionDep, limit: Limit = 50, offset: Offset = 0) -> list[Transcript]:
    """Transcripts without their text, newest first."""
    query = select(Transcript).order_by(Transcript.created_at.desc(), Transcript.id)
    return list(session.scalars(query.limit(limit).offset(offset)))


@router.get("/{transcript_id}")
def read(transcript_id: uuid.UUID, session: SessionDep) -> TranscriptOut:
    return TranscriptOut.of(get_or_404(session, Transcript, transcript_id))


@router.put(
    "/{transcript_id}/candidate",
    response_model=TranscriptSummary,
    responses={409: {"description": "Not a speaker, or a scorecard already depends on it"}},
)
def choose_candidate(
    transcript_id: uuid.UUID, choice: CandidateChoice, session: SessionDep
) -> Transcript:
    """Mark the speaker whose words may be used as evidence."""
    transcript = get_or_404(session, Transcript, transcript_id, lock=True)
    mark_candidate(session, transcript, choice.speaker)
    session.commit()
    return transcript


@router.delete("/{transcript_id}", status_code=204)
def delete(transcript_id: uuid.UUID, session: SessionDep) -> None:
    """Delete a transcript and everything made from it, including its scorecards."""
    session.delete(get_or_404(session, Transcript, transcript_id))
    session.commit()
