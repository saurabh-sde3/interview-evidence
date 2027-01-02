import uuid

import pytest

from interview_evidence.models import Rubric, Scorecard, Transcript

LEVELS = [
    {"score": 3, "description": "Has run it in production"},
    {"score": 1, "description": "Has never used it"},
]


def payload(title="Backend engineer", names=("Kafka", "API design")):
    skills = [{"name": name, "description": "Hands-on.", "levels": LEVELS} for name in names]
    return {"title": title, "skills": skills}


def test_a_created_rubric_can_be_read_back(api):
    created = api.post("/rubrics", json=payload())
    assert created.status_code == 201

    read = api.get(f"/rubrics/{created.json()['id']}")

    assert read.status_code == 200
    assert read.json() == created.json()
    assert [skill["name"] for skill in read.json()["skills"]] == ["Kafka", "API design"]
    assert [level["score"] for level in read.json()["skills"][0]["levels"]] == [1, 3]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (payload(names=["SQL", "sql"]), "skill names must be unique"),
        (payload(title="Back\0end"), "null character"),
    ],
)
def test_an_invalid_rubric_is_rejected_with_a_reason(api, body, message):
    response = api.post("/rubrics", json=body)

    assert response.status_code == 422
    assert message in response.text
    assert api.get("/rubrics").json() == []


def test_rubrics_are_listed_in_pages_without_overlap(api):
    ids = {api.post("/rubrics", json=payload(title)).json()["id"] for title in "ABC"}

    first = api.get("/rubrics", params={"limit": 2}).json()
    second = api.get("/rubrics", params={"limit": 2, "offset": 2}).json()

    assert (len(first), len(second)) == (2, 1)
    assert {rubric["id"] for rubric in first + second} == ids
    assert "skills" not in first[0]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_page_sizes_are_limited(api, params):
    assert api.get("/rubrics", params=params).status_code == 422


def test_an_unknown_rubric_is_not_found(api):
    for call in (api.get, api.delete):
        response = call(f"/rubrics/{uuid.uuid4()}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Rubric not found"}


def test_a_deleted_rubric_is_gone(api):
    url = f"/rubrics/{api.post('/rubrics', json=payload()).json()['id']}"

    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_a_rubric_in_use_is_kept(api, session):
    rubric_id = api.post("/rubrics", json=payload()).json()["id"]
    session.add(
        Scorecard(
            transcript=Transcript(title="Round 1", source_format="notes"),
            rubric=session.get(Rubric, uuid.UUID(rubric_id)),
            llm_model="test",
            embedding_model="test",
        )
    )
    session.commit()

    response = api.delete(f"/rubrics/{rubric_id}")

    assert response.status_code == 409
    assert response.json() == {"detail": "A scorecard uses this rubric."}
    assert api.get(f"/rubrics/{rubric_id}").status_code == 200
