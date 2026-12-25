import re

from interview_evidence.parsing.common import TranscriptError
from interview_evidence.schemas import TurnCreate

BULLET = re.compile(r"\s*(?:[-*•–]|\d{1,2}[.)])\s+(.*)")


def parse_notes(source: str) -> list[TurnCreate]:
    """Read free-form notes. Each paragraph or list item becomes a turn without a speaker.

    "SQL: strong" is a heading in notes, not a speaker, so names are never looked for.
    """
    notes: list[str] = []
    new_note = True
    for line in source.splitlines():
        bullet = BULLET.fullmatch(line)
        if not line.strip():
            new_note = True
        elif bullet or new_note:
            notes.append(bullet[1] if bullet else line.strip())
            new_note = False
        else:
            notes[-1] += "\n" + line.strip()

    turns = [TurnCreate(text=note) for note in notes if note.strip()]
    if not turns:
        raise TranscriptError("The notes are empty.")
    return turns
