import re
from dataclasses import dataclass

from interview_evidence.parsing.common import (
    TIMESTAMP,
    TranscriptError,
    is_role,
    is_speaker_name,
    split_speaker,
    to_ms,
)
from interview_evidence.schemas import TurnCreate

BRACKETED = rf"[\[(]({TIMESTAMP})[\])]"
# "[00:12] Name: words", "[00:12] words" and "00:12 Name: words"
TIME_FIRST = re.compile(rf"\s*(?:{BRACKETED}|({TIMESTAMP})(?=\s))\s*(?:-\s+)?(.*)")
# "Name (00:12): words" and "Name [00:12] words"
NAME_THEN_TIME = re.compile(rf"\s*([^:\[\n]{{1,60}}?)\s*{BRACKETED}\s*:?\s*(.*)")
# "Name  00:12" alone on a line, with the words on the lines below
HEADER = re.compile(rf"\s*([^:\n]{{1,60}}?)\s+({TIMESTAMP})\s*")


@dataclass
class Start:
    """The first line of a turn."""

    speaker: str | None
    start_ms: int | None
    text: str


def parse_plain_text(source: str) -> list[TurnCreate]:
    """Read a transcript where each turn starts with a speaker name, a timestamp or both.

    Other lines belong to the turn above them. Text before the first turn is kept without a speaker.
    """
    lines = source.splitlines()
    starts = [read_start(line) for line in lines]
    if not any(start and start.speaker for start in starts):
        raise TranscriptError("No speakers found. Start each turn with a name, like 'Candidate:'.")

    turns: list[Start] = []
    names = find_names(starts)
    for line, start in zip(lines, starts, strict=True):
        if start and (start.start_ms is not None or start.speaker in names):
            turns.append(start)
        elif turns:
            turns[-1].text += "\n" + line
        else:
            turns.append(Start(None, None, line))

    return [
        TurnCreate(speaker=turn.speaker, start_ms=turn.start_ms, text=turn.text)
        for turn in turns
        if turn.text.strip()
    ]


def find_names(starts: list[Start | None]) -> set[str]:
    """Decide which labels count as speakers when they come without a timestamp.

    If most turns have a timestamp, "Redis: fast, but in memory" is a line of someone's answer. If
    timestamps are rare, a label without one is a normal turn.
    """
    speakers = [start for start in starts if start and start.speaker]
    timed = {start.speaker for start in speakers if start.start_ms is not None}
    untimed = {start.speaker for start in speakers if start.start_ms is None}
    if sum(start.start_ms is not None for start in speakers) < len(speakers) / 2:
        return timed | untimed
    return timed | {name for name in untimed if is_role(name)}


def read_start(line: str) -> Start | None:
    if match := TIME_FIRST.fullmatch(line):
        speaker, text = split_speaker(match[3])
        # A bare time without a name is more likely speech, like "10:30 worked for everyone".
        if match[1] or speaker:
            return Start(speaker, to_ms(match[1] or match[2]), text)
    if (match := NAME_THEN_TIME.fullmatch(line)) and is_speaker_name(match[1]):
        return Start(match[1], to_ms(match[2]), match[3])
    if (match := HEADER.fullmatch(line)) and is_speaker_name(match[1]):
        return Start(match[1], to_ms(match[2]), "")
    speaker, text = split_speaker(line)
    return Start(speaker, None, text) if speaker else None
