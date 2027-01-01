import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from interview_evidence.embeddings import FakeEmbedder
from interview_evidence.indexing import index_transcript
from interview_evidence.llm import FakeLlm, ProposedEvidence, ProposedQuote, ProposedRating
from interview_evidence.models import Scorecard, ScorecardQuote, ScorecardSkill
from interview_evidence.rubrics import create_rubric
from interview_evidence.schemas import RubricCreate, SkillStatus, TranscriptCreate
from interview_evidence.scorecards import create_scorecard, draft_skills
from interview_evidence.transcripts import CandidateError, create_transcript, mark_candidate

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


class FirstQuoteLlm(FakeLlm):
    """Bases every rating on the first quote only."""

    model = "first-quote"

    def propose_rating(self, skill_name, levels, quotes):
        return ProposedRating(score=3, quotes=[1])


def save_scorecard(session, transcript, rubric, llm=None):
    return create_scorecard(session, transcript, rubric, FakeEmbedder(), llm or FakeLlm())


def test_a_saved_scorecard_can_be_read_back(session, transcript, rubric):
    scorecard_id = save_scorecard(session, transcript, rubric, FirstQuoteLlm()).id
    session.commit()
    session.expunge_all()

    saved = session.get(Scorecard, scorecard_id)

    assert (saved.llm_model, saved.embedding_model) == ("first-quote", FakeEmbedder.model)
    assert [item.rubric_skill.name for item in saved.skills] == ["Terraform", "Kafka", "Redis"]
    terraform, kafka, _ = saved.skills
    assert (terraform.draft_status, terraform.draft_score) == (SkillStatus.NOT_COVERED, None)
    assert (kafka.draft_status, kafka.draft_score) == (SkillStatus.RATED, 3)
    # The quote that the score is not based on is kept, and can be told apart.
    assert [(quote.text, quote.supports_score) for quote in kafka.quotes] == [
        ("We ran Kafka consumers in production.", True),
        ("Kafka was fun.", False),
    ]


def test_invented_quotes_are_counted_but_not_saved(session, transcript, rubric):
    scorecard = save_scorecard(session, transcript, rubric, InventingLlm())

    assert [item.rejected_quotes for item in scorecard.skills] == [1, 1, 1]
    assert session.scalar(select(func.count()).select_from(ScorecardQuote)) == 0


def test_deleting_a_transcript_deletes_its_scorecards(session, transcript, rubric):
    save_scorecard(session, transcript, rubric)
    session.delete(transcript)
    session.flush()

    for table in (Scorecard, ScorecardSkill, ScorecardQuote):
        assert session.scalar(select(func.count()).select_from(table)) == 0


def test_a_rubric_in_use_cannot_be_deleted(session, transcript, rubric):
    save_scorecard(session, transcript, rubric)
    session.delete(rubric)

    with pytest.raises(IntegrityError, match="violates"):
        session.flush()


def test_the_candidate_cannot_change_after_a_scorecard(session, transcript, rubric):
    save_scorecard(session, transcript, rubric)

    mark_candidate(session, transcript, "Candidate")  # Nothing changes, so this is fine.
    with pytest.raises(CandidateError, match="cannot change"):
        mark_candidate(session, transcript, "Interviewer")
    assert transcript.candidate_speaker == "Candidate"
