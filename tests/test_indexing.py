import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.indexing import index_transcript
from interview_evidence.models import TranscriptChunk
from interview_evidence.schemas import TranscriptCreate
from interview_evidence.transcripts import create_transcript, mark_candidate

TURNS = [
    ("Interviewer", "How did you make the search page faster?"),
    ("Candidate", "I added a Postgres index after reading the query plan."),
    ("Interviewer", "Have you used Kafka?"),
    ("Candidate", "Yes, for two years."),
]


@pytest.fixture
def transcript(session):
    turns = [{"speaker": speaker, "text": text} for speaker, text in TURNS]
    saved = create_transcript(
        session, TranscriptCreate(title="Round 1", source_format="text", turns=turns)
    )
    mark_candidate(session, saved, "Candidate")
    return saved


def stored_chunks(session):
    return session.scalars(select(TranscriptChunk)).all()


def closest_text(session, query):
    [vector] = FakeEmbedder().embed([query])
    distance = TranscriptChunk.embedding.cosine_distance(vector)
    return session.scalars(select(TranscriptChunk).order_by(distance).limit(1)).one().text


def test_the_database_finds_the_closest_answer(session, transcript):
    index_transcript(session, transcript, FakeEmbedder())
    session.expire_all()

    assert closest_text(session, "Postgres query tuning") == TURNS[1][1]
    # The answer never says "Kafka". It is found through the question before it.
    assert closest_text(session, "Kafka") == TURNS[3][1]


def test_indexing_again_replaces_the_chunks(session, transcript):
    first = {chunk.id for chunk in index_transcript(session, transcript, FakeEmbedder())}
    second = {chunk.id for chunk in index_transcript(session, transcript, FakeEmbedder())}

    assert len(first) == 2
    assert {chunk.id for chunk in stored_chunks(session)} == second
    assert first.isdisjoint(second)


def test_choosing_another_candidate_removes_the_old_chunks(session, transcript):
    index_transcript(session, transcript, FakeEmbedder())

    mark_candidate(session, transcript, "Candidate")
    assert len(stored_chunks(session)) == 2

    mark_candidate(session, transcript, "Interviewer")
    assert stored_chunks(session) == []


def test_indexing_leaves_other_transcripts_alone(session, transcript):
    index_transcript(session, transcript, FakeEmbedder())
    notes = create_transcript(
        session,
        TranscriptCreate(title="Notes", source_format="notes", turns=[{"text": "SQL: strong"}]),
    )
    index_transcript(session, notes, FakeEmbedder())
    index_transcript(session, notes, FakeEmbedder())

    assert len(stored_chunks(session)) == 3


def test_deleting_a_transcript_deletes_its_chunks(session, transcript):
    index_transcript(session, transcript, FakeEmbedder())
    session.delete(transcript)
    session.flush()

    assert stored_chunks(session) == []


def test_database_rejects_an_empty_range(session, transcript):
    [vector] = FakeEmbedder().embed(["Redis"])
    session.add(
        TranscriptChunk(
            turn=transcript.turns[1],
            start_char=5,
            end_char=5,
            embedding_model="test",
            embedding=vector,
        )
    )
    with pytest.raises(IntegrityError, match="valid_range"):
        session.flush()
