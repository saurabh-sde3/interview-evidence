import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from interview_evidence.models import Transcript, TranscriptTurn
from interview_evidence.schemas import TranscriptCreate, TurnCreate
from interview_evidence.transcripts import create_transcript


def transcript(*turns):
    return TranscriptCreate(title="Backend round 1", source_format="text", turns=list(turns))


QUESTION = {"speaker": "Interviewer", "start_ms": 0, "end_ms": 4000, "text": "Why add an index?"}
ANSWER = {"speaker": "Candidate", "start_ms": 4000, "text": "To avoid a full table scan."}


@pytest.mark.parametrize(
    "times",
    [{"start_ms": 5000, "end_ms": 4000}, {"end_ms": 4000}, {"start_ms": -1}],
)
def test_impossible_times_are_rejected(times):
    with pytest.raises(ValidationError):
        TurnCreate(text="Hello", **times)


def test_transcript_needs_at_least_one_turn():
    with pytest.raises(ValidationError, match="at least 1 item"):
        transcript()


def test_saved_transcript_keeps_turn_order_and_details(session):
    unknown = {"text": "Someone spoke here."}
    transcript_id = create_transcript(session, transcript(QUESTION, ANSWER, unknown)).id
    session.commit()
    session.expunge_all()

    saved = session.get(Transcript, transcript_id)

    assert saved.source_format == "text"
    assert [(turn.speaker, turn.start_ms, turn.end_ms, turn.text) for turn in saved.turns] == [
        ("Interviewer", 0, 4000, "Why add an index?"),
        ("Candidate", 4000, None, "To avoid a full table scan."),
        (None, None, None, "Someone spoke here."),
    ]


@pytest.mark.parametrize(
    ("turn", "constraint"),
    [
        ({"position": 0}, "uq_transcript_turns_position"),
        ({"position": 1, "end_ms": 10}, "end_after_start"),
        ({"position": 1, "start_ms": 20, "end_ms": 10}, "end_after_start"),
        ({"position": 1, "start_ms": -1}, "start_not_negative"),
    ],
)
def test_database_also_blocks_invalid_turns(session, turn, constraint):
    saved = create_transcript(session, transcript(QUESTION))
    saved.turns.append(TranscriptTurn(text="Again", **turn))

    with pytest.raises(IntegrityError, match=constraint):
        session.flush()


def test_deleting_a_transcript_deletes_its_turns(session):
    saved = create_transcript(session, transcript(QUESTION, ANSWER))
    session.delete(saved)
    session.flush()

    assert session.scalar(select(func.count()).select_from(TranscriptTurn)) == 0
