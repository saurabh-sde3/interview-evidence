from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from interview_evidence.chunking import MAX_CHUNK_CHARS, split_sentences
from interview_evidence.embeddings import content_words
from interview_evidence.schemas import RubricLevel


class Passage(BaseModel):
    """Something the candidate said, as shown to the model."""

    model_config = ConfigDict(frozen=True)

    # A small number, because models copy long ids less reliably.
    number: int
    text: str
    # The question before the answer. It explains the answer but is not evidence.
    question: str | None = None


class ProposedQuote(BaseModel):
    """A quote that the model says is in a passage. It is unproven until it has been checked."""

    model_config = ConfigDict(extra="forbid")

    passage: int = Field(description="The number of the passage that contains the quote.")
    quote: str = Field(description="Words copied exactly from the text of that passage.")


class ProposedEvidence(BaseModel):
    """The structured answer every model must give. Its JSON schema can be sent to the model."""

    model_config = ConfigDict(extra="forbid")

    quotes: list[ProposedQuote] = Field(
        description="Quotes that show how strong or weak the candidate is in the skill. "
        "Empty if there are none."
    )


class ProposedRating(BaseModel):
    """The score a model suggests for one skill. It is unproven until it has been checked.

    There is no free-text reason on purpose. We could not check one, so people see the rubric's own
    description of the score and the candidate's own words instead.
    """

    model_config = ConfigDict(extra="forbid")

    score: int | None = Field(
        description="The score of the rubric level that fits the quotes best. "
        "Null if the quotes do not say enough to choose a level."
    )
    quotes: list[int] = Field(
        description="The numbers of the quotes that support this score, counted from 1. "
        "Empty if there is no score."
    )


class LlmProvider(Protocol):
    """The tasks we need from a language model.

    It has one method per task instead of a general "complete this prompt", so each provider owns
    its prompts and the rest of the code never depends on how a certain model is called.
    """

    # Saved with results, so it stays clear which model produced them.
    model: str

    def propose_evidence(
        self, skill_name: str, skill_description: str, passages: Sequence[Passage]
    ) -> ProposedEvidence: ...

    def propose_rating(
        self, skill_name: str, levels: Sequence[RubricLevel], quotes: Sequence[str]
    ) -> ProposedRating: ...


class FakeLlm:
    """Works offline and for free, and always gives the same answer for the same input.

    It picks sentences that share words with the skill, and the level that shares most words with
    them. It does not understand them, so use it for local work and tests, not for judging a real
    interview.
    """

    model = "fake-word-match-v1"

    def propose_evidence(
        self, skill_name: str, skill_description: str, passages: Sequence[Passage]
    ) -> ProposedEvidence:
        name = set(content_words(skill_name))
        description = set(content_words(skill_description)) | name

        def is_about_skill(text: str) -> bool:
            words = set(content_words(text))
            # Descriptions hold everyday words like "explains", so one shared word is too little.
            return bool(words & name) or len(words & description) >= 2

        quotes = []
        for passage in passages:
            sentences = [
                passage.text[start:end]
                for start, end in split_sentences(passage.text, MAX_CHUNK_CHARS)
            ]
            matches = [sentence for sentence in sentences if is_about_skill(sentence)]
            if not matches and passage.question and is_about_skill(passage.question):
                # "Yes, for two years" answers the question without repeating its words.
                matches = sentences[:1]
            quotes += [ProposedQuote(passage=passage.number, quote=quote) for quote in matches]
        return ProposedEvidence(quotes=quotes)

    def propose_rating(
        self, skill_name: str, levels: Sequence[RubricLevel], quotes: Sequence[str]
    ) -> ProposedRating:
        said = set(content_words(" ".join(quotes)))

        def shared_words(level: RubricLevel) -> int:
            return len(said & set(content_words(level.description)))

        # On a tie the lowest score wins, so the fake never gives credit without a reason.
        best = max(levels, key=lambda level: (shared_words(level), -level.score))
        if not shared_words(best):
            return ProposedRating(score=None, quotes=[])
        return ProposedRating(score=best.score, quotes=list(range(1, len(quotes) + 1)))
