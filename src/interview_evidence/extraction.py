from dataclasses import dataclass

from sqlalchemy.orm import Session

from interview_evidence.chunking import questions_by_turn
from interview_evidence.embeddings import Embedder
from interview_evidence.llm import LlmProvider, Passage, ProposedQuote
from interview_evidence.models import RubricSkill, Transcript, TranscriptChunk
from interview_evidence.quotes import find_quote, whole_sentences
from interview_evidence.retrieval import find_chunks


@dataclass(frozen=True, order=True)
class Evidence:
    """Whole sentences the candidate really said: `turn.text[start_char:end_char]`."""

    turn_position: int
    start_char: int
    end_char: int
    text: str


@dataclass(frozen=True)
class SkillEvidence:
    # In the order it was said. Empty means the model found nothing that could be verified.
    evidence: list[Evidence]
    # Kept so that a model that invents quotes is noticed. Never show these as evidence.
    rejected: list[ProposedQuote]


def extract_evidence(
    session: Session,
    transcript: Transcript,
    skill: RubricSkill,
    embedder: Embedder,
    llm: LlmProvider,
) -> SkillEvidence:
    """Collect verified quotes about one skill. The model proposes, and this code decides."""
    questions = questions_by_turn(transcript)
    chunks = dict(enumerate(find_chunks(session, transcript, skill, embedder), start=1))
    passages = [
        Passage(number=number, text=chunk.text, question=questions[chunk.turn.position])
        for number, chunk in chunks.items()
    ]
    proposed = llm.propose_evidence(skill.name, skill.description, passages)

    # A set, because neighbouring chunks share sentences and can give the same quote twice.
    evidence: set[Evidence] = set()
    rejected = []
    for quote in proposed.quotes:
        chunk = chunks.get(quote.passage)
        verified = verify(chunk, quote.quote) if chunk else None
        if verified:
            evidence.add(verified)
        else:
            rejected.append(quote)
    return SkillEvidence(sorted(evidence), rejected)


def verify(chunk: TranscriptChunk, quote: str) -> Evidence | None:
    text = chunk.turn.text
    span = find_quote(text, quote, within=(chunk.start_char, chunk.end_char))
    if span is None:
        return None
    start, end = whole_sentences(text, span)
    return Evidence(chunk.turn.position, start, end, text[start:end])
