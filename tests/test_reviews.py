import pytest
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError

from interview_evidence.models import Scorecard, ScorecardSkill
from interview_evidence.reviews import ReviewError, finalize_scorecard, review_skill
from interview_evidence.rubrics import create_rubric
from interview_evidence.schemas import RubricCreate, TranscriptCreate
from interview_evidence.transcripts import create_transcript

LEVELS = [
    {"score": 1, "description": "Has never used it"},
    {"score": 3, "description": "Has run it in production"},
]


@pytest.fixture
def scorecard(session):
    """A draft with a score of 3 for Kafka and none for Redis."""
    transcript = create_transcript(
        session, TranscriptCreate(title="Round 1", source_format="notes", turns=[{"text": "Hi."}])
    )
    skills = [
        {"name": name, "description": "Hands-on.", "levels": LEVELS} for name in ("Kafka", "Redis")
    ]
    rubric = create_rubric(session, RubricCreate(title="Backend engineer", skills=skills))
    scorecard = Scorecard(
        transcript=transcript,
        rubric=rubric,
        llm_model="test",
        embedding_model="test",
        skills=[
            ScorecardSkill(
                rubric_skill=skill, position=position, draft_score=score, rejected_quotes=0
            )
            for position, (skill, score) in enumerate(zip(rubric.skills, (3, None), strict=True))
        ],
    )
    session.add(scorecard)
    session.flush()
    return scorecard


def test_a_person_can_agree_with_the_draft_without_a_note(session, scorecard):
    kafka, redis = scorecard.skills
    review_skill(session, kafka, 3)
    review_skill(session, redis, None, "  ")
    session.expire_all()

    assert (kafka.final_score, kafka.note) == (3, None)
    assert (redis.final_score, redis.note) == (None, None)
    assert kafka.reviewed_at and redis.reviewed_at


def test_a_change_keeps_the_draft_score_next_to_it(session, scorecard):
    kafka, _ = scorecard.skills
    review_skill(session, kafka, 1, " Only read about it. ")
    session.expire_all()

    assert (kafka.draft_score, kafka.final_score) == (3, 1)
    assert kafka.note == "Only read about it."


@pytest.mark.parametrize("score", [1, None])
def test_a_change_needs_a_note(session, scorecard, score):
    kafka, _ = scorecard.skills

    with pytest.raises(ReviewError, match="Add a note"):
        review_skill(session, kafka, score, " ")
    assert kafka.reviewed_at is None


def test_a_person_can_only_use_scores_from_the_rubric(session, scorecard):
    with pytest.raises(ReviewError, match="no level with score 2"):
        review_skill(session, scorecard.skills[0], 2, "In between.")


def test_every_skill_must_be_reviewed_before_finalizing(session, scorecard):
    kafka, redis = scorecard.skills
    with pytest.raises(ReviewError, match="first: Kafka, Redis"):
        finalize_scorecard(session, scorecard)
    review_skill(session, kafka, 3)
    with pytest.raises(ReviewError, match="first: Redis"):
        finalize_scorecard(session, scorecard)
    assert scorecard.finalized_at is None

    review_skill(session, redis, None)
    finalize_scorecard(session, scorecard)
    assert scorecard.finalized_at is not None


def test_a_final_scorecard_cannot_change(session, scorecard):
    for item in scorecard.skills:
        review_skill(session, item, item.draft_score)
    finalize_scorecard(session, scorecard)

    with pytest.raises(ReviewError, match="is final"):
        review_skill(session, scorecard.skills[0], 1, "Changed my mind.")
    with pytest.raises(ReviewError, match="is final"):
        finalize_scorecard(session, scorecard)


def test_a_review_notices_that_someone_else_finalized(session, scorecard):
    # Changes the row without telling the loaded object, like another request would.
    session.execute(
        update(Scorecard).values(finalized_at=func.now()),
        execution_options={"synchronize_session": False},
    )
    assert scorecard.finalized_at is None

    with pytest.raises(ReviewError, match="is final"):
        review_skill(session, scorecard.skills[0], 3)


def test_the_database_refuses_a_decision_without_a_review(session, scorecard):
    scorecard.skills[0].final_score = 3

    with pytest.raises(IntegrityError, match="decision_has_review"):
        session.flush()
