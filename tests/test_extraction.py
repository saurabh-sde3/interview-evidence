import pytest

from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.extraction import extract_evidence
from interview_evidence.indexing import index_transcript
from interview_evidence.llm import FakeLlm, ProposedEvidence, ProposedQuote
from interview_evidence.models import RubricSkill
from interview_evidence.schemas import TranscriptCreate
from interview_evidence.transcripts import create_transcript, mark_candidate

KAFKA = RubricSkill(name="Kafka", description="Builds event pipelines.")
LONG_ANSWER = " ".join(f"Point {number} is about caching." for number in range(60))
TURNS = [
    ("Interviewer", "Have you used Kafka?"),
    ("Candidate", "Yes, for two years."),
    ("Interviewer", "And Kafka Streams?"),
    ("Candidate", "I have never used Kafka Streams. We wrote plain consumers."),
]


class ScriptedLlm:
    """Gives fixed quotes, each for the passage that contains `where`."""

    model = "scripted"

    def __init__(self, *quotes):
        self.quotes = quotes
        self.passages = []

    def propose_evidence(self, skill_name, skill_description, passages):
        self.passages = passages
        return ProposedEvidence(
            quotes=[
                ProposedQuote(passage=passage.number, quote=quote)
                for where, quote in self.quotes
                for passage in passages
                if where in passage.text
            ]
        )


def save_transcript(session, turns):
    data = [{"speaker": speaker, "text": text} for speaker, text in turns]
    transcript = create_transcript(
        session, TranscriptCreate(title="Round 1", source_format="text", turns=data)
    )
    mark_candidate(session, transcript, "Candidate")
    index_transcript(session, transcript, FakeEmbedder())
    return transcript


@pytest.fixture
def transcript(session):
    return save_transcript(session, TURNS)


def extract(session, transcript, llm, skill=KAFKA):
    return extract_evidence(session, transcript, skill, FakeEmbedder(), llm)


def test_the_offline_fakes_work_from_start_to_end(session, transcript):
    result = extract(session, transcript, FakeLlm())

    assert [(item.turn_position, item.text) for item in result.evidence] == [
        (1, "Yes, for two years."),
        (3, "I have never used Kafka Streams."),
    ]
    assert result.rejected == []


def test_evidence_points_to_its_place_in_the_transcript(session, transcript):
    result = extract(session, transcript, ScriptedLlm(("plain", "wrote PLAIN consumers")))

    [item] = result.evidence
    assert item.text == "We wrote plain consumers."
    assert transcript.turns[item.turn_position].text[item.start_char : item.end_char] == item.text


def test_a_quote_cannot_drop_the_word_never(session, transcript):
    result = extract(session, transcript, ScriptedLlm(("never", "used Kafka Streams")))

    assert [item.text for item in result.evidence] == ["I have never used Kafka Streams."]


@pytest.mark.parametrize(
    "quote",
    [
        "I led the Kafka team.",  # Invented.
        "Have you used Kafka?",  # Said by the interviewer.
        "We wrote plain consumers.",  # Real, but from another passage.
    ],
)
def test_quotes_that_fail_the_check_are_kept_apart(session, transcript, quote):
    result = extract(session, transcript, ScriptedLlm(("two years", quote)))

    assert result.evidence == []
    assert [rejected.quote for rejected in result.rejected] == [quote]


def test_an_unknown_passage_number_is_rejected(session, transcript):
    class WrongNumber:
        model = "wrong-number"

        def propose_evidence(self, skill_name, skill_description, passages):
            return ProposedEvidence(quotes=[ProposedQuote(passage=99, quote="Yes")])

    result = extract(session, transcript, WrongNumber())

    assert result.evidence == []
    assert len(result.rejected) == 1


def test_the_model_sees_the_question_apart_from_the_answer(session, transcript):
    llm = ScriptedLlm()
    extract(session, transcript, llm)

    assert {(passage.text, passage.question) for passage in llm.passages} == {
        (TURNS[1][1], TURNS[0][1]),
        (TURNS[3][1], TURNS[2][1]),
    }


def test_a_sentence_shared_by_two_chunks_is_counted_once(session):
    transcript = save_transcript(session, [("Candidate", LONG_ANSWER)])
    first, second = index_transcript(session, transcript, FakeEmbedder())[:2]
    shared = LONG_ANSWER[second.start_char : first.end_char]
    assert shared

    llm = ScriptedLlm((shared, shared))
    result = extract(session, transcript, llm)

    assert sum(shared in passage.text for passage in llm.passages) == 2
    assert [item.text for item in result.evidence] == [shared]


def test_a_skill_that_never_came_up_has_no_evidence(session, transcript):
    skill = RubricSkill(name="Terraform", description="Manages cloud infrastructure as code.")
    result = extract(session, transcript, FakeLlm(), skill)

    assert result.evidence == []
    assert result.rejected == []
