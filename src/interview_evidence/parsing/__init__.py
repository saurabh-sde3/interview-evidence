from pydantic import ValidationError

from interview_evidence.parsing.common import TranscriptError
from interview_evidence.parsing.notes import parse_notes
from interview_evidence.parsing.plain_text import parse_plain_text
from interview_evidence.parsing.subtitles import TIMING, parse_srt, parse_vtt
from interview_evidence.schemas import TranscriptFormat, TurnCreate

__all__ = ["TranscriptError", "parse_transcript"]

PARSERS = {
    TranscriptFormat.TEXT: parse_plain_text,
    TranscriptFormat.VTT: parse_vtt,
    TranscriptFormat.SRT: parse_srt,
    TranscriptFormat.NOTES: parse_notes,
}


def parse_transcript(source: str, source_format: TranscriptFormat) -> list[TurnCreate]:
    """Turn the text of an uploaded file into turns, or raise TranscriptError with the reason.

    The caller names the format. Guessing it could mistake "SQL: strong" in notes for a speaker.
    """
    if "\0" in source:
        raise TranscriptError("This is not a text file.")
    is_subtitle_format = source_format in (TranscriptFormat.VTT, TranscriptFormat.SRT)
    if not is_subtitle_format and any(map(TIMING.fullmatch, source.splitlines())):
        raise TranscriptError("This looks like a subtitle file. Choose the vtt or srt format.")
    try:
        return PARSERS[source_format](source.removeprefix("\ufeff"))
    except ValidationError as error:
        # The original message repeats the interview text, which must not reach logs or responses.
        field = error.errors()[0]["loc"][:1]
        name = field[0] if field else "time"
        raise TranscriptError(f"A turn has an invalid or too long {name}.") from None
