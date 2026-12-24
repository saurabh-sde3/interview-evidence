from sqlalchemy.orm import Session

from interview_evidence.models import Rubric, RubricSkill
from interview_evidence.schemas import RubricCreate


def create_rubric(session: Session, data: RubricCreate) -> Rubric:
    """Add a rubric to the session. The caller decides when to commit."""
    rubric = Rubric(
        title=data.title,
        skills=[
            RubricSkill(
                position=position,
                name=skill.name,
                description=skill.description,
                levels=[level.model_dump() for level in skill.levels],
            )
            for position, skill in enumerate(data.skills)
        ],
    )
    session.add(rubric)
    session.flush()
    return rubric
