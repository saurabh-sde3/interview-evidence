import uuid

import pytest

LEVELS = [
    {"score": 1, "description": "Has never used it"},
    {"score": 3, "description": "Has run it in production"},
]


@pytest.fixture
def scorecard(api):
    """A draft with a score of 3 for Kafka and "not covered" for Redis."""
    skills = [
        {"name": name, "description": "Hands-on.", "levels": LEVELS} for name in ("Kafka", "Redis")
    ]
    rubric = api.post("/rubrics", json={"title": "Backend engineer", "skills": skills}).json()
    notes = {"title": "Round 1", "source_format": "notes", "text": "- Ran Kafka in production"}
    transcript = api.post("/transcripts", json=notes).json()
    ids = {"transcript_id": transcript["id"], "rubric_id": rubric["id"]}
    return api.post("/scorecards", json=ids).json()


def review(api, scorecard, number, **decision):
    skill_id = scorecard["skills"][number]["id"]
    return api.put(f"/scorecards/{scorecard['id']}/skills/{skill_id}/review", json=decision)


def finalize(api, scorecard):
    return api.post(f"/scorecards/{scorecard['id']}/finalize")


def test_a_draft_has_no_decisions(scorecard):
    assert scorecard["finalized_at"] is None
    assert [skill["draft_score"] for skill in scorecard["skills"]] == [3, None]
    for skill in scorecard["skills"]:
        assert (skill["final_score"], skill["note"], skill["reviewed_at"]) == (None, None, None)


def test_a_reviewed_scorecard_can_be_finalized(api, scorecard):
    changed = review(api, scorecard, 0, score=1, note="Only a demo.")
    assert changed.status_code == 200
    assert (changed.json()["draft_score"], changed.json()["final_score"]) == (3, 1)
    assert review(api, scorecard, 1, score=None, note="").status_code == 200

    final = finalize(api, scorecard)

    assert final.status_code == 200
    assert final.json()["finalized_at"] is not None
    assert [skill["final_score"] for skill in final.json()["skills"]] == [1, None]
    assert api.get(f"/scorecards/{scorecard['id']}").json() == final.json()


def test_a_scorecard_with_open_skills_cannot_be_finalized(api, scorecard):
    review(api, scorecard, 0, score=3)

    response = finalize(api, scorecard)

    assert response.status_code == 409
    assert response.json() == {"detail": "Review these skills first: Redis."}


def test_a_final_scorecard_cannot_change(api, scorecard):
    review(api, scorecard, 0, score=3)
    review(api, scorecard, 1, score=None)
    finalize(api, scorecard)

    for response in (review(api, scorecard, 0, score=1, note="Oops."), finalize(api, scorecard)):
        assert response.status_code == 409
        assert "is final" in response.json()["detail"]


@pytest.mark.parametrize(
    ("decision", "status"),
    [
        ({"score": 1}, 409),  # Differs from the draft without a note.
        ({"score": 2, "note": "In between."}, 409),  # Not a level in the rubric.
        ({"note": "Forgot the score."}, 422),
        ({"score": 1, "note": "a\0b"}, 422),
    ],
)
def test_a_decision_that_is_not_allowed_is_not_saved(api, scorecard, decision, status):
    assert review(api, scorecard, 0, **decision).status_code == status
    assert api.get(f"/scorecards/{scorecard['id']}").json() == scorecard


def test_a_skill_is_only_found_under_its_own_scorecard(api, scorecard):
    other = scorecard | {"id": str(uuid.uuid4())}

    assert review(api, other, 0, score=3).status_code == 404
    assert finalize(api, other).status_code == 404
    assert api.get(f"/scorecards/{scorecard['id']}").json() == scorecard
