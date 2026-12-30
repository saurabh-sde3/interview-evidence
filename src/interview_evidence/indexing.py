from sqlalchemy.orm import Session

from interview_evidence.chunking import chunk_transcript
from interview_evidence.embeddings import Embedder
from interview_evidence.models import Transcript, TranscriptChunk
from interview_evidence.transcripts import delete_chunks


def index_transcript(
    session: Session, transcript: Transcript, embedder: Embedder
) -> list[TranscriptChunk]:
    """Make the candidate's words searchable. The caller decides when to commit.

    Running it again replaces the old chunks, so it is safe to repeat after a failure.
    """
    chunks = chunk_transcript(transcript)
    vectors = embedder.embed([chunk.search_text for chunk in chunks])
    turns = {turn.position: turn for turn in transcript.turns}

    delete_chunks(session, transcript)
    saved = [
        TranscriptChunk(
            turn=turns[chunk.turn_position],
            start_char=chunk.start_char,
            end_char=chunk.end_char,
            embedding_model=embedder.model,
            embedding=vector,
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    session.add_all(saved)
    session.flush()
    return saved
