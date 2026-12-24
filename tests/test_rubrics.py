import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from interview_evidence.models import Rubric, RubricSkill
from interview_evidence.rubrics import create_rubric
from interview_evidence.schemas import RubricCreate

LEVELS = [
    {"score": 3, "description": "Explains trade-offs with an example from real work"},
    {"score": 1, "description": "Cannot describe the basics"},
]


def skill(name="API design", levels=LEVELS):
    return {"name": name, "description": "Designs clear and stable APIs", "levels": levels}


def rubric(*skills):
    return {"title": "Backend engineer", "skills": list(skills)}


def test_levels_are_sorted_by_score():
    data = RubricCreate.model_validate(rubric(skill()))

    assert [level.score for level in data.skills[0].levels] == [1, 3]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (rubric(), "at least 1 item"),
        (rubric(skill(name="   ")), "at least 1 character"),
        (rubric(skill("SQL"), skill(" sql ")), "skill names must be unique"),
        (rubric(skill(levels=LEVELS[:1])), "at least 2 items"),
        (rubric(skill(levels=[LEVELS[0], LEVELS[0]])), "different score"),
        (rubric(skill() | {"wieght": 2}), "Extra inputs are not permitted"),
    ],
)
def test_invalid_rubrics_are_rejected(payload, message):
    with pytest.raises(ValidationError, match=message):
        RubricCreate.model_validate(payload)


def test_saved_rubric_keeps_skill_order_and_levels(session):
    data = RubricCreate.model_validate(rubric(skill("SQL"), skill("API design"), skill("Caching")))
    rubric_id = create_rubric(session, data).id
    session.commit()
    session.expunge_all()

    saved = session.get(Rubric, rubric_id)

    assert saved.title == "Backend engineer"
    assert saved.created_at.tzinfo is not None
    assert [item.name for item in saved.skills] == ["SQL", "API design", "Caching"]
    assert [level["score"] for level in saved.skills[0].levels] == [1, 3]


def test_database_also_blocks_duplicate_skill_names(session):
    saved = create_rubric(session, RubricCreate.model_validate(rubric(skill("SQL"))))
    saved.skills.append(RubricSkill(position=1, name="sql", description="Again", levels=[]))

    with pytest.raises(IntegrityError, match="uq_rubric_skills_rubric_id_name"):
        session.flush()


def test_deleting_a_rubric_deletes_its_skills(session):
    saved = create_rubric(session, RubricCreate.model_validate(rubric(skill())))
    session.delete(saved)
    session.flush()

    assert session.scalar(select(func.count()).select_from(RubricSkill)) == 0
