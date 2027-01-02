from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from interview_evidence.models import Scorecard, Transcript, TranscriptChunk, TranscriptTurn
from interview_evidence.parsing import TranscriptError, parse_transcript
from interview_evidence.schemas import MAX_TURNS, TranscriptCreate, TranscriptFormat


class CandidateError(ValueError):
    """The candidate's words cannot be told apart. The message is safe to show to the user."""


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


def import_transcript(
    session: Session, title: str, source: str, source_format: TranscriptFormat
) -> Transcript:
    """Parse the text of a transcript and add it to the session, or raise TranscriptError."""
    turns = parse_transcript(source, source_format)
    if len(turns) > MAX_TURNS:
        raise TranscriptError(f"The transcript has more than {MAX_TURNS} turns.")
    return create_transcript(
        session, TranscriptCreate(title=title, source_format=source_format, turns=turns)
    )


def list_speakers(transcript: Transcript) -> list[str]:
    """The speaker labels in a transcript, in the order they first speak."""
    return list(dict.fromkeys(turn.speaker for turn in transcript.turns if turn.speaker))


def mark_candidate(session: Session, transcript: Transcript, speaker: str) -> None:
    """Save which speaker is the candidate. The caller decides when to commit."""
    if speaker not in list_speakers(transcript):
        raise CandidateError("This speaker is not in the transcript.")
    if speaker != transcript.candidate_speaker:
        scorecards = select(Scorecard.id).where(Scorecard.transcript_id == transcript.id)
        if session.scalar(scorecards.limit(1)):
            # Its quotes would suddenly be someone else's words.
            raise CandidateError("The candidate cannot change once there is a scorecard.")
        # The old chunks hold someone else's words, so they must not be found any more.
        delete_chunks(session, transcript)
    transcript.candidate_speaker = speaker
    session.flush()


def delete_chunks(session: Session, transcript: Transcript) -> None:
    turn_ids = select(TranscriptTurn.id).where(TranscriptTurn.transcript_id == transcript.id)
    session.execute(delete(TranscriptChunk).where(TranscriptChunk.turn_id.in_(turn_ids)))


def candidate_turns(transcript: Transcript) -> list[TranscriptTurn]:
    """The only turns that may be used as evidence.

    Turns without a speaker are left out of a conversation, because they could be a question.
    """
    if transcript.source_format == TranscriptFormat.NOTES:
        return list(transcript.turns)
    if transcript.candidate_speaker is None:
        if not list_speakers(transcript):
            raise CandidateError("This transcript does not say who spoke. Add speaker names to it.")
        raise CandidateError("Mark which speaker is the candidate first.")
    return [turn for turn in transcript.turns if turn.speaker == transcript.candidate_speaker]
