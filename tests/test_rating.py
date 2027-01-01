import pytest

from interview_evidence.extraction import Evidence
from interview_evidence.llm import FakeLlm, ProposedRating
from interview_evidence.models import RubricSkill
from interview_evidence.rating import InvalidRatingError, rate_skill

KAFKA = RubricSkill(
    name="Kafka",
    description="Builds event pipelines.",
    levels=[
        {"score": 1, "description": "Has never used it"},
        {"score": 3, "description": "Has run consumers in production"},
        {"score": 5, "description": "Explains partitions, ordering and rebalancing"},
    ],
)


def quotes(*texts):
    return [Evidence(position, 0, len(text), text) for position, text in enumerate(texts)]


EVIDENCE = quotes("We ran consumers in production.", "I liked it.", "Ordering was hard.")


class ScriptedLlm:
    model = "scripted"

    def __init__(self, score, numbers):
        self.answer = ProposedRating(score=score, quotes=numbers)

    def propose_rating(self, skill_name, levels, quotes):
        self.seen = (skill_name, levels, quotes)
        return self.answer


def test_a_rating_keeps_only_the_quotes_it_is_based_on():
    rating = rate_skill(KAFKA, EVIDENCE, ScriptedLlm(3, [3, 1, 3]))

    assert rating.score == 3
    assert rating.evidence == [EVIDENCE[0], EVIDENCE[2]]


def test_the_model_sees_the_levels_and_the_verified_quotes():
    llm = ScriptedLlm(3, [1])
    rate_skill(KAFKA, EVIDENCE, llm)

    name, levels, texts = llm.seen
    assert name == "Kafka"
    assert [level.score for level in levels] == [1, 3, 5]
    assert texts == [item.text for item in EVIDENCE]


@pytest.mark.parametrize(
    ("score", "numbers", "message"),
    [
        (4, [1], "no level with score 4"),
        (3, [], "does not point to any quote"),
        (3, [1, 4], "does not exist"),
        (3, [0], "does not exist"),
        (3, [-1], "does not exist"),
    ],
)
def test_ratings_without_a_basis_are_refused(score, numbers, message):
    with pytest.raises(InvalidRatingError, match=message):
        rate_skill(KAFKA, EVIDENCE, ScriptedLlm(score, numbers))


def test_the_model_may_say_that_the_quotes_are_not_enough():
    assert rate_skill(KAFKA, EVIDENCE, ScriptedLlm(None, [])) is None


def test_a_skill_without_evidence_is_never_sent_to_the_model():
    llm = ScriptedLlm(3, [1])

    with pytest.raises(ValueError, match="without evidence"):
        rate_skill(KAFKA, [], llm)
    assert not hasattr(llm, "seen")


@pytest.mark.parametrize(
    ("said", "score"),
    [
        ("We ran consumers in production.", 3),
        ("I can explain ordering and partitions.", 5),
        ("It was fine.", None),
    ],
)
def test_the_fake_picks_the_level_with_most_shared_words(said, score):
    rating = rate_skill(KAFKA, quotes(said), FakeLlm())

    assert (rating.score if rating else None) == score
