from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from interview_evidence.embeddings import Embedder
from interview_evidence.extraction import Evidence, extract_evidence
from interview_evidence.llm import LlmProvider
from interview_evidence.models import Rubric, RubricSkill, Transcript
from interview_evidence.rating import Rating, rate_skill


class SkillStatus(StrEnum):
    RATED = "rated"
    # The skill came up, but the quotes do not say enough to choose a level.
    UNCLEAR = "unclear"
    NOT_COVERED = "not_covered"


@dataclass(frozen=True)
class SkillDraft:
    skill: RubricSkill
    rating: Rating | None
    # Every verified quote, also those the rating is not based on. They may speak against it.
    evidence: list[Evidence]
    rejected_quotes: int

    @property
    def status(self) -> SkillStatus:
        # Worked out instead of stored, so it can never disagree with the evidence.
        if self.rating:
            return SkillStatus.RATED
        return SkillStatus.UNCLEAR if self.evidence else SkillStatus.NOT_COVERED


def draft_skills(
    session: Session,
    transcript: Transcript,
    rubric: Rubric,
    embedder: Embedder,
    llm: LlmProvider,
) -> list[SkillDraft]:
    """Draft a result for every skill in the rubric, in the rubric's order."""
    drafts = []
    for skill in rubric.skills:
        found = extract_evidence(session, transcript, skill, embedder, llm)
        # Without evidence the model is not even asked, so it has no chance to guess.
        rating = rate_skill(skill, found.evidence, llm) if found.evidence else None
        drafts.append(SkillDraft(skill, rating, found.evidence, len(found.rejected)))
    return drafts
