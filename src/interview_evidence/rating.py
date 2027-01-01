from collections.abc import Sequence
from dataclasses import dataclass

from interview_evidence.extraction import Evidence
from interview_evidence.llm import LlmProvider
from interview_evidence.models import RubricSkill
from interview_evidence.schemas import RubricLevel


class InvalidRatingError(RuntimeError):
    """The model gave a rating that the rubric or the evidence does not allow."""


@dataclass(frozen=True)
class Rating:
    score: int
    # The quotes the score is based on. There is always at least one.
    evidence: list[Evidence]


def rate_skill(skill: RubricSkill, evidence: Sequence[Evidence], llm: LlmProvider) -> Rating | None:
    """Suggest a score for one skill, using only quotes that were already verified.

    None means the quotes do not say enough to choose a level.

    A bad answer raises an error instead of being corrected. Moving a score to the nearest level
    would be a guess that looks like a rating.
    """
    if not evidence:
        raise ValueError("A skill cannot be rated without evidence.")
    levels = [RubricLevel.model_validate(level) for level in skill.levels]
    proposed = llm.propose_rating(skill.name, levels, [item.text for item in evidence])

    if proposed.score is None:
        return None
    if proposed.score not in {level.score for level in levels}:
        raise InvalidRatingError(f"The rubric has no level with score {proposed.score}.")
    if not proposed.quotes:
        raise InvalidRatingError("The rating does not point to any quote.")
    if not all(1 <= number <= len(evidence) for number in proposed.quotes):
        raise InvalidRatingError("The rating points to a quote that does not exist.")
    return Rating(proposed.score, [evidence[number - 1] for number in sorted(set(proposed.quotes))])
