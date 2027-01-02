import uuid

import pytest

from interview_evidence.api.transcripts import MAX_SOURCE_SIZE
from interview_evidence.models import Rubric, Scorecard
from interview_evidence.schemas import MAX_TURNS

TEXT = "[00:00:05] Interviewer: Have you used Kafka?\n[00:00:09] Candidate: Yes, in production."


def paste(api, text=TEXT, source_format="text", title="Round 1"):
    body = {"title": title, "source_format": source_format, "text": text}
    return api.post("/transcripts", json=body)


def upload(api, content, source_format="text", title="Round 1"):
    return api.post(
        "/transcripts/upload",
        data={"title": title, "source_format": source_format},
        files={"file": ("interview.txt", content)},
    )


def test_a_pasted_transcript_can_be_read_back(api):
    created = paste(api)
    assert created.status_code == 201

    read = api.get(f"/transcripts/{created.json()['id']}")

    assert read.json() == created.json()
    assert read.json()["speakers"] == ["Interviewer", "Candidate"]
    assert read.json()["candidate_speaker"] is None
    assert read.json()["turns"][1] == {
        "position": 1,
        "speaker": "Candidate",
        "start_ms": 9000,
        "end_ms": None,
        "text": "Yes, in production.",
    }


def test_an_uploaded_file_gives_the_same_turns_as_pasting(api):
    uploaded = upload(api, TEXT.encode("utf-8-sig"))

    assert uploaded.status_code == 201
    assert uploaded.json()["turns"] == paste(api).json()["turns"]


def test_a_file_in_another_encoding_is_refused(api):
    response = upload(api, "Candidate: I worked in a café.".encode("latin-1"))

    assert response.status_code == 422
    assert "not UTF-8" in response.json()["detail"]


def test_a_file_that_is_too_large_is_refused(api):
    assert upload(api, b"a" * (MAX_SOURCE_SIZE + 1)).status_code == 413


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("  \n ", "notes are empty"),
        ("Candidate: a\0b", "not a text file"),
        ("- note\n" * (MAX_TURNS + 1), "more than 20000 turns"),
    ],
)
def test_unreadable_text_is_refused_with_a_reason(api, text, message):
    response = paste(api, text, source_format="notes")

    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert api.get("/transcripts").json() == []


def test_validation_errors_do_not_repeat_the_interview(api):
    response = api.post("/transcripts", json={"text": TEXT, "source_format": "text"})

    assert response.status_code == 422
    assert response.json()["detail"] == [
        {"type": "missing", "loc": ["body", "title"], "msg": "Field required"}
    ]


def test_the_list_leaves_out_the_text(api):
    paste(api)

    [item] = api.get("/transcripts").json()

    assert item["title"] == "Round 1"
    assert "turns" not in item


def test_the_candidate_can_be_marked(api):
    url = f"/transcripts/{paste(api).json()['id']}"

    response = api.put(f"{url}/candidate", json={"speaker": "Candidate"})

    assert response.status_code == 200
    assert api.get(url).json()["candidate_speaker"] == "Candidate"


def test_someone_who_did_not_speak_cannot_be_the_candidate(api):
    url = f"/transcripts/{paste(api).json()['id']}"

    response = api.put(f"{url}/candidate", json={"speaker": "Nobody"})

    assert response.status_code == 409
    assert response.json() == {"detail": "This speaker is not in the transcript."}


def test_deleting_a_transcript_also_deletes_its_scorecards(api, session):
    transcript_id = paste(api).json()["id"]
    scorecard = Scorecard(
        transcript_id=uuid.UUID(transcript_id),
        rubric=Rubric(title="Backend engineer"),
        llm_model="test",
        embedding_model="test",
    )
    session.add(scorecard)
    session.commit()
    scorecard_id = scorecard.id

    assert api.delete(f"/transcripts/{transcript_id}").status_code == 204
    assert api.get(f"/transcripts/{transcript_id}").status_code == 404
    session.expire_all()
    assert session.get(Scorecard, scorecard_id) is None


def test_an_unknown_transcript_is_not_found(api):
    url = f"/transcripts/{uuid.uuid4()}"

    assert api.get(url).status_code == 404
    assert api.delete(url).status_code == 404
    assert api.put(f"{url}/candidate", json={"speaker": "Candidate"}).status_code == 404
