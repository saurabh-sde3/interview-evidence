from dataclasses import dataclass

from sqlalchemy.orm import Session

from interview_evidence.embeddings import Embedder
from interview_evidence.extraction import Evidence, extract_evidence
from interview_evidence.llm import LlmProvider
from interview_evidence.models import (
    Rubric,
    RubricSkill,
    Scorecard,
    ScorecardQuote,
    ScorecardSkill,
    Transcript,
)
from interview_evidence.rating import Rating, rate_skill
from interview_evidence.schemas import SkillStatus


@dataclass(frozen=True)
class SkillDraft:
    skill: RubricSkill
    rating: Rating | None
    # Every verified quote, also those the rating is not based on. They may speak against it.
    evidence: list[Evidence]
    rejected_quotes: int

    @property
    def status(self) -> SkillStatus:
        return SkillStatus.of(self.rating.score if self.rating else None, bool(self.evidence))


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


def create_scorecard(
    session: Session,
    transcript: Transcript,
    rubric: Rubric,
    embedder: Embedder,
    llm: LlmProvider,
) -> Scorecard:
    """Draft a scorecard and add it to the session. The caller decides when to commit."""
    drafts = draft_skills(session, transcript, rubric, embedder, llm)
    turns = {turn.position: turn for turn in transcript.turns}
    scorecard = Scorecard(
        transcript=transcript,
        rubric=rubric,
        llm_model=llm.model,
        embedding_model=embedder.model,
        skills=[
            ScorecardSkill(
                rubric_skill=draft.skill,
                position=position,
                draft_score=draft.rating.score if draft.rating else None,
                rejected_quotes=draft.rejected_quotes,
                quotes=[
                    ScorecardQuote(
                        position=number,
                        turn=turns[item.turn_position],
                        start_char=item.start_char,
                        end_char=item.end_char,
                        supports_score=draft.rating is not None and item in draft.rating.evidence,
                    )
                    for number, item in enumerate(draft.evidence)
                ],
            )
            for position, draft in enumerate(drafts)
        ],
    )
    session.add(scorecard)
    session.flush()
    return scorecard
