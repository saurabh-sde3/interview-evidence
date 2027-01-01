from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from interview_evidence.models import RubricSkill, Scorecard, ScorecardSkill


class ReviewError(ValueError):
    """The review step is not allowed. The message is safe to show to the user."""


def review_skill(
    session: Session, item: ScorecardSkill, score: int | None, note: str | None = None
) -> None:
    """Save a person's decision on one skill. The caller decides when to commit.

    Agreeing with the draft also has to be said, by passing the same score. A score of None means
    the person decided that the skill cannot be rated.
    """
    lock_draft(session, item.scorecard)
    if score is not None and score not in {level["score"] for level in item.rubric_skill.levels}:
        raise ReviewError(f"The rubric has no level with score {score}.")
    note = (note or "").strip() or None
    if score != item.draft_score and note is None:
        raise ReviewError("Add a note that says why the score differs from the draft.")
    item.final_score = score
    item.note = note
    item.reviewed_at = datetime.now(UTC)
    session.flush()


def finalize_scorecard(session: Session, scorecard: Scorecard) -> None:
    """Approve a scorecard, after which it cannot change. The caller decides when to commit."""
    lock_draft(session, scorecard)
    unreviewed = session.scalars(
        select(RubricSkill.name)
        .join(ScorecardSkill, ScorecardSkill.rubric_skill_id == RubricSkill.id)
        .where(ScorecardSkill.scorecard_id == scorecard.id, ScorecardSkill.reviewed_at.is_(None))
        .order_by(ScorecardSkill.position)
    ).all()
    if unreviewed:
        raise ReviewError(f"Review these skills first: {', '.join(unreviewed)}.")
    scorecard.finalized_at = datetime.now(UTC)
    session.flush()


def lock_draft(session: Session, scorecard: Scorecard) -> None:
    """Make sure the scorecard is still a draft, and stays one until this transaction ends.

    Without the lock, a review could be saved just after someone else finalized the scorecard.
    """
    session.refresh(scorecard, ["finalized_at"], with_for_update=True)
    if scorecard.finalized_at is not None:
        raise ReviewError("This scorecard is final and cannot be changed.")
