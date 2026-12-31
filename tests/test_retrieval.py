import pytest

from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.indexing import index_transcript
from interview_evidence.models import RubricSkill
from interview_evidence.retrieval import NotIndexedError, find_chunks
from interview_evidence.schemas import TranscriptCreate
from interview_evidence.transcripts import create_transcript, mark_candidate

KAFKA = RubricSkill(name="Kafka", description="Builds event pipelines with Kafka.")
POSTGRES = RubricSkill(name="Postgres", description="Reads a query plan and picks an index.")


class OtherEmbedder(FakeEmbedder):
    model = "another-model"


def save_transcript(session, *turns, index=True):
    data = [{"speaker": speaker, "text": text} for speaker, text in turns]
    transcript = create_transcript(
        session, TranscriptCreate(title="Round 1", source_format="text", turns=data)
    )
    mark_candidate(session, transcript, "Candidate")
    if index:
        index_transcript(session, transcript, FakeEmbedder())
    return transcript


@pytest.fixture
def transcript(session):
    return save_transcript(
        session,
        ("Candidate", "I like working in small teams."),
        ("Interviewer", "Have you used Kafka?"),
        ("Candidate", "Yes, for two years."),
        ("Interviewer", "How did you make search faster?"),
        ("Candidate", "I read the query plan and added a Postgres index."),
    )


def texts(chunks):
    return [chunk.text for chunk in chunks]


def test_each_skill_gets_its_closest_answer_first(session, transcript):
    kafka = find_chunks(session, transcript, KAFKA, FakeEmbedder())
    postgres = find_chunks(session, transcript, POSTGRES, FakeEmbedder())

    assert texts(kafka)[0] == "Yes, for two years."
    assert texts(postgres)[0] == "I read the query plan and added a Postgres index."


def test_the_limit_keeps_the_closest_chunks(session, transcript):
    chunks = find_chunks(session, transcript, POSTGRES, FakeEmbedder(), limit=1)

    assert texts(chunks) == ["I read the query plan and added a Postgres index."]


def test_equal_distances_follow_the_transcript_order(session):
    answers = [f"Answer {word}." for word in ("one", "two", "three", "four")]
    transcript = save_transcript(session, *[("Candidate", answer) for answer in answers])

    assert texts(find_chunks(session, transcript, KAFKA, FakeEmbedder())) == answers


def test_other_transcripts_are_never_searched(session, transcript):
    save_transcript(session, ("Candidate", "Kafka Kafka Kafka event pipelines."))

    chunks = find_chunks(session, transcript, KAFKA, FakeEmbedder())

    assert {chunk.turn.transcript_id for chunk in chunks} == {transcript.id}


def test_a_transcript_that_is_not_indexed_is_an_error(session):
    transcript = save_transcript(session, ("Candidate", "I used Kafka."), index=False)

    with pytest.raises(NotIndexedError):
        find_chunks(session, transcript, KAFKA, FakeEmbedder())


def test_vectors_from_another_model_are_not_compared(session, transcript):
    with pytest.raises(NotIndexedError):
        find_chunks(session, transcript, KAFKA, OtherEmbedder())
