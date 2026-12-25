import html
import re
from dataclasses import dataclass

from interview_evidence.parsing.common import TIMESTAMP, TranscriptError, split_speaker, to_ms
from interview_evidence.schemas import TurnCreate

HOURS_TIMESTAMP = rf"(?:\d+:[0-5]\d:[0-5]\d[.,]\d{{3}}|{TIMESTAMP})"
TIMING = re.compile(rf"\s*({HOURS_TIMESTAMP})\s*-->\s*({HOURS_TIMESTAMP})(?:\s.*)?")
VOICE = re.compile(r"<v(?:\.[^\s>]*)?\s+([^>]+)>|</v>")
# Only real subtitle tags, so that code such as List<int> stays in the text.
TAGS = re.compile(r"</?(?:b|c|font|i|lang|rt|ruby|s|u|v)(?:[.\s][^>]*)?>|<[\d:.]+>|\{\\[^}]*\}")


@dataclass
class Piece:
    """Words from one cue, said by one person."""

    speaker: str | None
    start_ms: int
    end_ms: int
    text: str


def parse_vtt(source: str) -> list[TurnCreate]:
    (number, header), *blocks = split_blocks(source)
    if not re.match(r"WEBVTT(?:\s|$)", header[0]):
        raise TranscriptError("This is not a WebVTT file. It must start with WEBVTT.")
    if any(TIMING.fullmatch(line) for line in header):
        # Some tools leave out the empty line after the header. Don't lose the first cue.
        blocks.insert(0, (number + 1, header[1:]))
    cues = [
        block for block in blocks if not re.match(r"(?:NOTE|STYLE|REGION)(?:\s|$)", block[1][0])
    ]
    return to_turns(cues, unescape=True)


def parse_srt(source: str) -> list[TurnCreate]:
    return to_turns(split_blocks(source), unescape=False)


def split_blocks(source: str) -> list[tuple[int, list[str]]]:
    """Split a file at its empty lines. Each block comes with its first line number."""
    blocks: list[tuple[int, list[str]]] = []
    previous_empty = True
    for number, line in enumerate(source.splitlines(), start=1):
        if line.strip():
            if previous_empty:
                blocks.append((number, []))
            blocks[-1][1].append(line)
        previous_empty = not line.strip()
    if not blocks:
        raise TranscriptError("The file is empty.")
    return blocks


def to_turns(blocks: list[tuple[int, list[str]]], *, unescape: bool) -> list[TurnCreate]:
    # When a file marks speakers with <v Name>, "Redis: ..." in a cue is something that was said.
    has_voices = any(VOICE.search(line) for _, lines in blocks for line in lines)

    pieces: list[Piece] = []
    for number, lines in blocks:
        start_ms, end_ms, words = read_cue(number, lines)
        if has_voices:
            parts = read_voices(words)
        else:
            parts = [split_speaker(TAGS.sub("", line)) for line in words]
        for speaker, text in parts:
            text = TAGS.sub("", text)
            text = " ".join((html.unescape(text) if unescape else text).split())
            if text:
                add_piece(pieces, Piece(speaker, start_ms, end_ms, text))

    if not pieces:
        raise TranscriptError("The file has no spoken text.")
    return [TurnCreate(**vars(piece)) for piece in pieces]


def read_cue(number: int, lines: list[str]) -> tuple[int, int, list[str]]:
    # The timing is on the first line, or on the second one after a cue number or name.
    for index, line in enumerate(lines[:2]):
        if match := TIMING.fullmatch(line):
            start_ms, end_ms = to_ms(match[1]), to_ms(match[2])
            if end_ms < start_ms:
                raise TranscriptError(f"Line {number + index}: the cue ends before it starts.")
            return start_ms, end_ms, lines[index + 1 :]
    raise TranscriptError(f"Line {number}: expected a cue with a 'start --> end' line.")


def read_voices(lines: list[str]) -> list[tuple[str | None, str]]:
    text = "\n".join(lines)
    voices, speaker, position = [], None, 0
    for match in VOICE.finditer(text):
        voices.append((speaker, text[position : match.start()]))
        speaker = html.unescape(match[1]).strip() if match[1] else None
        position = match.end()
    return [*voices, (speaker, text[position:])]


def add_piece(pieces: list[Piece], piece: Piece) -> None:
    """Join cues that belong to one speaker, because a sentence often runs over several cues.

    Lines without a speaker are joined only inside one cue: the next cue may be someone else.
    """
    last = pieces[-1] if pieces else None
    same_cue = last and (last.start_ms, last.end_ms) == (piece.start_ms, piece.end_ms)
    if last and last.speaker == piece.speaker and (piece.speaker or same_cue):
        last.text += " " + piece.text
        last.end_ms = max(last.end_ms, piece.end_ms)
    else:
        pieces.append(piece)
