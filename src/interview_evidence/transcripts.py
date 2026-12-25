from sqlalchemy.orm import Session

from interview_evidence.models import Transcript, TranscriptTurn
from interview_evidence.schemas import TranscriptCreate


def create_transcript(session: Session, data: TranscriptCreate) -> Transcript:
    """Add a transcript to the session. The caller decides when to commit."""
    transcript = Transcript(
        title=data.title,
        source_format=data.source_format.value,
        turns=[
            TranscriptTurn(position=position, **turn.model_dump())
            for position, turn in enumerate(data.turns)
        ],
    )
    session.add(transcript)
    session.flush()
    return transcript
