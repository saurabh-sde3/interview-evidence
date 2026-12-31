import pytest
from pydantic import ValidationError

from interview_evidence.llm import FakeLlm, Passage, ProposedEvidence


def propose(*passages, name="Kafka", description="Builds reliable event pipelines."):
    found = FakeLlm().propose_evidence(name, description, passages)
    return [(quote.passage, quote.quote) for quote in found.quotes]


def test_the_fake_quotes_only_the_sentences_about_the_skill():
    passages = [
        Passage(number=1, text="I joined in May. We ran Kafka in production. It went well."),
        Passage(number=2, text="I like small teams."),
        Passage(number=3, text="Our event pipelines had retries."),
    ]

    assert propose(*passages) == [
        (1, "We ran Kafka in production."),
        (3, "Our event pipelines had retries."),
    ]


def test_one_everyday_word_from_the_description_is_not_enough():
    assert propose(Passage(number=1, text="She is a reliable colleague.")) == []


def test_a_short_answer_is_found_through_its_question():
    passage = Passage(
        number=4, text="Yes, for two years. I liked it.", question="Have you used Kafka?"
    )

    # The question itself must never be returned as a quote.
    assert propose(passage) == [(4, "Yes, for two years.")]


def test_no_passages_give_no_quotes():
    assert propose() == []


@pytest.mark.parametrize(
    "answer",
    [
        "{}",
        '{"quotes": [{"quote": "I used Kafka."}]}',
        '{"quotes": [{"passage": "first", "quote": "I used Kafka."}]}',
        '{"quotes": [{"passage": 1, "quote": "I used Kafka.", "score": 5}]}',
        "Sure! Here are the quotes.",
    ],
)
def test_answers_with_the_wrong_structure_are_rejected(answer):
    with pytest.raises(ValidationError):
        ProposedEvidence.model_validate_json(answer)
