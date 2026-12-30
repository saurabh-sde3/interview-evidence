import pytest

from interview_evidence.models import Transcript
from interview_evidence.schemas import TranscriptCreate
from interview_evidence.transcripts import (
    CandidateError,
    candidate_turns,
    create_transcript,
    list_speakers,
    mark_candidate,
)


def save(session, *turns, source_format="text"):
    turns = [{"speaker": speaker, "text": text} for speaker, text in turns]
    data = TranscriptCreate(title="Round 1", source_format=source_format, turns=turns)
    return create_transcript(session, data)


def test_only_the_marked_speaker_can_give_evidence(session):
    transcript = save(
        session,
        ("Interviewer", "Have you used Kafka?"),
        ("Candidate", "Only in a side project."),
        (None, "Kafka is great."),
        ("Candidate", "At work we used SQS."),
    )
    mark_candidate(session, transcript, "Candidate")
    transcript_id = transcript.id
    session.commit()
    session.expunge_all()

    saved = session.get(Transcript, transcript_id)

    assert [turn.text for turn in candidate_turns(saved)] == [
        "Only in a side project.",
        "At work we used SQS.",
    ]


def test_speakers_are_listed_once_in_speaking_order(session):
    transcript = save(session, ("Zed", "Hi."), (None, "Hm."), ("Amy", "Hello."), ("Zed", "So..."))

    assert list_speakers(transcript) == ["Zed", "Amy"]


def test_an_unknown_speaker_cannot_be_the_candidate(session):
    transcript = save(session, ("Candidate", "Hello."))

    with pytest.raises(CandidateError, match="not in the transcript"):
        mark_candidate(session, transcript, "candidate")
    assert transcript.candidate_speaker is None


@pytest.mark.parametrize(
    ("speaker", "message"),
    [("Candidate", "Mark which speaker"), (None, "does not say who spoke")],
)
def test_a_conversation_gives_no_evidence_until_the_candidate_is_known(session, speaker, message):
    transcript = save(session, (speaker, "I used Redis."))

    with pytest.raises(CandidateError, match=message):
        candidate_turns(transcript)


def test_every_note_can_be_used(session):
    transcript = save(session, (None, "SQL: strong"), (None, "No tests"), source_format="notes")

    assert [turn.text for turn in candidate_turns(transcript)] == ["SQL: strong", "No tests"]
