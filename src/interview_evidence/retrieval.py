from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from interview_evidence.embeddings import Embedder
from interview_evidence.models import RubricSkill, Transcript, TranscriptChunk, TranscriptTurn

MAX_CHUNKS_PER_SKILL = 8


class NotIndexedError(RuntimeError):
    """The transcript has no chunks made with this embedding model."""


def find_chunks(
    session: Session,
    transcript: Transcript,
    skill: RubricSkill,
    embedder: Embedder,
    limit: int = MAX_CHUNKS_PER_SKILL,
) -> list[TranscriptChunk]:
    """The candidate's words most likely to be about a skill, closest first.

    These are only places to look. There is no minimum similarity, because a good cut-off differs
    per embedding model and a wrong one would silently hide evidence.
    """
    [vector] = embedder.embed([f"{skill.name}\n{skill.description}"])
    chunks = session.scalars(
        select(TranscriptChunk)
        .join(TranscriptChunk.turn)
        .options(contains_eager(TranscriptChunk.turn))
        .where(
            TranscriptTurn.transcript_id == transcript.id,
            TranscriptChunk.embedding_model == embedder.model,
        )
        .order_by(
            TranscriptChunk.embedding.cosine_distance(vector),
            # Equal distances are common for unrelated text. Keep the result repeatable.
            TranscriptTurn.position,
            TranscriptChunk.start_char,
        )
        .limit(limit)
    ).all()
    if not chunks:
        # An indexed transcript always has chunks. Returning nothing here would make every skill
        # look "not covered" when the real problem is a missing step.
        raise NotIndexedError("Index this transcript with the current embedding model first.")
    return list(chunks)
