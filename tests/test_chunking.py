import random

import pytest

from interview_evidence.chunking import MAX_CHUNK_CHARS, chunk_transcript, split_text
from interview_evidence.models import Transcript, TranscriptTurn
from interview_evidence.transcripts import CandidateError


def transcript(*turns, source_format="text", candidate="Candidate"):
    return Transcript(
        title="Round 1",
        source_format=source_format,
        candidate_speaker=candidate,
        turns=[
            TranscriptTurn(position=position, speaker=speaker, text=text)
            for position, (speaker, text) in enumerate(turns)
        ],
    )


def pieces(text, max_chars):
    return [text[start:end] for start, end in split_text(text, max_chars)]


def test_questions_are_context_and_never_chunk_text():
    chunks = chunk_transcript(
        transcript(
            ("Candidate", "Hello."),
            ("Interviewer", "Have you used Kafka?"),
            ("Candidate", "Yes, for two years."),
            ("Candidate", "Mostly for events."),
        )
    )

    assert [(chunk.turn_position, chunk.text, chunk.context) for chunk in chunks] == [
        (0, "Hello.", None),
        (2, "Yes, for two years.", "Have you used Kafka?"),
        (3, "Mostly for events.", "Have you used Kafka?"),
    ]
    assert chunks[1].search_text == "Have you used Kafka?\nYes, for two years."


def test_long_answers_keep_their_exact_positions():
    answer = "  " + " ".join(f"Point {number} is about caching." for number in range(100))
    chunks = chunk_transcript(transcript(("Candidate", answer)))

    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.text == answer[chunk.start_char : chunk.end_char]
        assert len(chunk.text) <= MAX_CHUNK_CHARS


def test_notes_are_chunked_without_context():
    notes = transcript((None, "SQL: strong"), (None, "No tests"), source_format="notes")

    assert [(chunk.text, chunk.context) for chunk in chunk_transcript(notes)] == [
        ("SQL: strong", None),
        ("No tests", None),
    ]


def test_an_unmarked_candidate_stops_chunking():
    with pytest.raises(CandidateError):
        chunk_transcript(transcript(("Candidate", "Hello."), candidate=None))


def test_neighbouring_chunks_share_a_sentence():
    assert pieces("One one. Two two. Three three.", 20) == ["One one. Two two.", "Three three."]
    assert pieces("One one. Two two. Six six.", 20) == ["One one. Two two.", "Two two. Six six."]


def test_text_without_sentences_is_cut_between_words():
    assert pieces("alpha beta gamma delta", 11) == ["alpha beta", "gamma delta"]
    assert pieces("x" * 25, 10) == ["x" * 10, "x" * 10, "x" * 5]


def test_a_line_break_ends_a_sentence_only_with_a_blank_line():
    assert pieces("I have never\nused it.\nNext one.", 22) == [
        "I have never\nused it.",
        "Next one.",
    ]
    assert pieces("First part\n\nSecond part", 12) == ["First part", "Second part"]


def test_version_numbers_do_not_end_a_sentence():
    assert pieces("We ran Python 3.12 there. It was fast.", 26) == [
        "We ran Python 3.12 there.",
        "It was fast.",
    ]


def test_no_words_are_lost_for_any_text():
    generator = random.Random(7)
    for _ in range(500):
        text = "".join(generator.choices("ab .!\n", k=generator.randint(1, 120)))
        max_chars = generator.randint(1, 30)
        spans = split_text(text, max_chars)

        covered = {index for start, end in spans for index in range(start, end)}
        assert {index for index, char in enumerate(text) if not char.isspace()} <= covered
        assert spans == sorted(set(spans))
        assert all(0 < end - start <= max_chars for start, end in spans)
