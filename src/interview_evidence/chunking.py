import re
from dataclasses import dataclass

from interview_evidence.models import Transcript
from interview_evidence.transcripts import candidate_turns

MAX_CHUNK_CHARS = 800
MAX_CONTEXT_CHARS = 300

# One line break is often just a wrapped line, so "I have never\nused it" must stay together.
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n\s*\n")

Span = tuple[int, int]


@dataclass(frozen=True)
class Chunk:
    """A piece of one candidate turn, small enough to search.

    `text` is always exactly `turn.text[start_char:end_char]`, so a quote found in a chunk can be
    traced back to its place in the transcript.
    """

    turn_position: int
    start_char: int
    end_char: int
    text: str
    # What was said before the answer. "Yes, for two years" can only be found with its question.
    # It is only for searching and must never be quoted.
    context: str | None

    @property
    def search_text(self) -> str:
        return f"{self.context}\n{self.text}" if self.context else self.text


def chunk_transcript(transcript: Transcript) -> list[Chunk]:
    """Split everything the candidate said into chunks. A chunk never crosses into another turn."""
    questions = questions_by_turn(transcript)
    return [
        Chunk(turn.position, start, end, turn.text[start:end], questions[turn.position])
        for turn in transcript.turns
        if turn.position in questions
        for start, end in split_text(turn.text)
    ]


def questions_by_turn(transcript: Transcript) -> dict[int, str | None]:
    """What was said before each candidate turn, by the position of that turn."""
    allowed = {turn.position for turn in candidate_turns(transcript)}
    questions = {}
    question = None
    for turn in transcript.turns:
        if turn.position in allowed:
            questions[turn.position] = question
        else:
            # The end of a long question is usually the part that gets answered.
            question = turn.text[-MAX_CONTEXT_CHARS:]
    return questions


def split_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[Span]:
    """Group whole sentences into spans of at most `max_chars` characters.

    Neighbouring spans share a sentence when it fits, so a thought is less often cut in half.
    """
    sentences = split_sentences(text, max_chars)
    spans: list[Span] = []
    first = 0
    while first < len(sentences):
        start = sentences[first][0]
        last = first
        while last + 1 < len(sentences) and sentences[last + 1][1] - start <= max_chars:
            last += 1
        spans.append((start, sentences[last][1]))

        # Repeat the last sentence only if the next one fits beside it. Otherwise the next span
        # would add nothing new and the loop would never end.
        following = last + 1
        has_room = (
            following < len(sentences) and sentences[following][1] - sentences[last][0] <= max_chars
        )
        first = last if has_room else following
    return spans


def split_sentences(text: str, max_chars: int) -> list[Span]:
    ends = [match.span() for match in SENTENCE_END.finditer(text)]
    starts = [0, *(end for _, end in ends)]
    stops = [*(start for start, _ in ends), len(text)]

    spans: list[Span] = []
    for start, stop in zip(starts, stops, strict=True):
        # Speech without punctuation can be one huge sentence. Cut it between words if possible.
        while stop - start > max_chars:
            space = text.rfind(" ", start + 1, start + max_chars + 1)
            cut = space if space != -1 else start + max_chars
            spans.append((start, cut))
            start = cut
        spans.append((start, stop))
    return [span for span in (trim(text, *span) for span in spans) if span[0] < span[1]]


def trim(text: str, start: int, end: int) -> Span:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end
