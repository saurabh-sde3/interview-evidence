import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from interview_evidence.api.deps import get_llm, get_session
from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.llm import FakeLlm, ProposedRating
from interview_evidence.main import create_app
from interview_evidence.models import Transcript

LEVELS = [
    {"score": 1, "description": "Has never used it"},
    {"score": 3, "description": "Has run it in production"},
]
TEXT = """[00:00:05] Interviewer: Have you run Kafka in production?
[00:00:09] Candidate: We ran Kafka consumers in production.
[00:00:30] Interviewer: And Redis?
[00:00:33] Candidate: I like Redis."""


def add_rubric(api, names=("Terraform", "Kafka", "Redis")):
    skills = [{"name": name, "description": "Hands-on.", "levels": LEVELS} for name in names]
    return api.post("/rubrics", json={"title": "Backend engineer", "skills": skills}).json()["id"]


def add_transcript(api, candidate="Candidate"):
    body = {"title": "Round 1", "source_format": "text", "text": TEXT}
    transcript_id = api.post("/transcripts", json=body).json()["id"]
    if candidate:
        api.put(f"/transcripts/{transcript_id}/candidate", json={"speaker": candidate})
    return transcript_id


def draft(api, transcript_id, rubric_id):
    return api.post("/scorecards", json={"transcript_id": transcript_id, "rubric_id": rubric_id})


def test_a_scorecard_shows_the_quote_behind_every_rating(api):
    response = draft(api, add_transcript(api), add_rubric(api))

    assert response.status_code == 201
    terraform, kafka, redis = response.json()["skills"]
    assert (terraform["name"], terraform["draft_status"]) == ("Terraform", "not_covered")
    assert (terraform["draft_score"], terraform["quotes"]) == (None, [])
    assert (kafka["name"], kafka["draft_status"], kafka["draft_score"]) == ("Kafka", "rated", 3)
    assert kafka["quotes"] == [
        {
            "text": "We ran Kafka consumers in production.",
            "speaker": "Candidate",
            "start_ms": 9000,
            "turn_position": 1,
            "start_char": 0,
            "end_char": 37,
            "supports_score": True,
        }
    ]
    assert (redis["draft_status"], redis["draft_score"]) == ("unclear", None)


def test_a_saved_scorecard_can_be_read_back(api):
    created = draft(api, add_transcript(api), add_rubric(api)).json()

    assert api.get(f"/scorecards/{created['id']}").json() == created


def test_reading_takes_as_many_queries_for_many_skills_as_for_few(api, connection):
    transcript_id = add_transcript(api)
    few = draft(api, transcript_id, add_rubric(api, ["Kafka"])).json()["id"]
    many = draft(api, transcript_id, add_rubric(api, ["Kafka", "Redis", "Production"])).json()["id"]

    def count_selects(scorecard_id):
        statements = []

        def record(_conn, _cursor, statement, *_):
            if statement.startswith("SELECT"):
                statements.append(statement)

        event.listen(connection, "before_cursor_execute", record)
        assert api.get(f"/scorecards/{scorecard_id}").status_code == 200
        event.remove(connection, "before_cursor_execute", record)
        return len(statements)

    assert count_selects(few) == count_selects(many) > 0


def test_scorecards_can_be_listed_for_one_transcript(api):
    rubric_id = add_rubric(api)
    first, second = add_transcript(api), add_transcript(api)
    scorecard_id = draft(api, first, rubric_id).json()["id"]
    draft(api, second, rubric_id)

    assert len(api.get("/scorecards").json()) == 2
    [item] = api.get("/scorecards", params={"transcript_id": first}).json()
    assert item["id"] == scorecard_id


def test_nothing_is_drafted_until_the_candidate_is_known(api):
    response = draft(api, add_transcript(api, candidate=None), add_rubric(api))

    assert response.status_code == 409
    assert response.json() == {"detail": "Mark which speaker is the candidate first."}


def test_the_transcript_and_rubric_must_exist(api):
    unknown = str(uuid.uuid4())

    assert draft(api, unknown, add_rubric(api)).json() == {"detail": "Transcript not found"}
    assert draft(api, add_transcript(api), unknown).json() == {"detail": "Rubric not found"}
    assert api.get(f"/scorecards/{unknown}").status_code == 404


class WrongScoreLlm(FakeLlm):
    def propose_rating(self, skill_name, levels, quotes):
        return ProposedRating(score=9, quotes=[1])


def test_an_unusable_model_answer_saves_nothing(api):
    api.app.dependency_overrides[get_llm] = WrongScoreLlm
    response = draft(api, add_transcript(api), add_rubric(api))

    assert response.status_code == 502
    assert "unusable answer" in response.json()["detail"]
    assert api.get("/scorecards").json() == []


def test_a_transcript_is_embedded_only_once(api, monkeypatch):
    embedded = []
    embed = FakeEmbedder.embed

    def record(self, texts):
        embedded.extend(texts)
        return embed(self, texts)

    monkeypatch.setattr(FakeEmbedder, "embed", record)
    transcript_id, rubric_id = add_transcript(api), add_rubric(api)
    draft(api, transcript_id, rubric_id)
    draft(api, transcript_id, rubric_id)

    assert sum("Kafka consumers" in text for text in embedded) == 1


@pytest.fixture
def impatient_api(settings, migrated_engine) -> Iterator[TestClient]:
    """A client with real transactions, which gives up at once when a row is locked."""

    def session() -> Iterator[Session]:
        with Session(migrated_engine) as session:
            session.execute(text("SET LOCAL lock_timeout = '100ms'"))
            yield session

    app = create_app(settings)
    app.dependency_overrides[get_session] = session
    with TestClient(app) as client:
        yield client


def test_drafting_and_changing_the_candidate_wait_for_each_other(impatient_api, migrated_engine):
    transcript_id, rubric_id = add_transcript(impatient_api), add_rubric(impatient_api)
    try:
        with Session(migrated_engine) as other:
            other.get(Transcript, uuid.UUID(transcript_id), with_for_update=True)
            with pytest.raises(OperationalError, match="lock timeout"):
                draft(impatient_api, transcript_id, rubric_id)
            with pytest.raises(OperationalError, match="lock timeout"):
                impatient_api.put(
                    f"/transcripts/{transcript_id}/candidate", json={"speaker": "Interviewer"}
                )
    finally:
        # These rows were really committed, unlike in the other tests.
        impatient_api.delete(f"/transcripts/{transcript_id}")
        impatient_api.delete(f"/rubrics/{rubric_id}")
