import pytest

from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.indexing import index_transcript
from interview_evidence.llm import FakeLlm, ProposedEvidence, ProposedQuote
from interview_evidence.rubrics import create_rubric
from interview_evidence.schemas import RubricCreate, TranscriptCreate
from interview_evidence.scorecards import SkillStatus, draft_skills
from interview_evidence.transcripts import create_transcript, mark_candidate

LEVELS = [
    {"score": 1, "description": "Has never used it"},
    {"score": 3, "description": "Has run it in production"},
]
TURNS = [
    ("Interviewer", "Have you run Kafka in production?"),
    ("Candidate", "We ran Kafka consumers in production. Kafka was fun."),
    ("Interviewer", "And Redis?"),
    ("Candidate", "I like Redis."),
]


@pytest.fixture
def rubric(session):
    skills = [
        {"name": name, "description": "Hands-on experience.", "levels": LEVELS}
        for name in ("Terraform", "Kafka", "Redis")
    ]
    return create_rubric(session, RubricCreate(title="Backend engineer", skills=skills))


@pytest.fixture
def transcript(session):
    turns = [{"speaker": speaker, "text": text} for speaker, text in TURNS]
    transcript = create_transcript(
        session, TranscriptCreate(title="Round 1", source_format="text", turns=turns)
    )
    mark_candidate(session, transcript, "Candidate")
    index_transcript(session, transcript, FakeEmbedder())
    return transcript


class InventingLlm:
    """Makes up a quote for every skill. Being asked for a rating would be a bug."""

    model = "inventing"

    def propose_evidence(self, skill_name, skill_description, passages):
        return ProposedEvidence(quotes=[ProposedQuote(passage=1, quote="I am a great expert.")])

    def propose_rating(self, skill_name, levels, quotes):
        raise AssertionError("There is no evidence to rate.")


def test_every_skill_gets_a_result_in_rubric_order(session, transcript, rubric):
    drafts = draft_skills(session, transcript, rubric, FakeEmbedder(), FakeLlm())

    assert [(draft.skill.name, draft.status) for draft in drafts] == [
        ("Terraform", SkillStatus.NOT_COVERED),
        ("Kafka", SkillStatus.RATED),
        ("Redis", SkillStatus.UNCLEAR),
    ]
    assert [draft.rating.score if draft.rating else None for draft in drafts] == [None, 3, None]


def test_a_skill_with_only_invented_quotes_is_not_covered(session, transcript, rubric):
    drafts = draft_skills(session, transcript, rubric, FakeEmbedder(), InventingLlm())

    assert {draft.status for draft in drafts} == {SkillStatus.NOT_COVERED}
    assert all(draft.rating is None and draft.evidence == [] for draft in drafts)
    # The reviewer can still see that something went wrong.
    assert [draft.rejected_quotes for draft in drafts] == [1, 1, 1]
