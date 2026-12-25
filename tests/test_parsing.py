import pytest

from interview_evidence.models import Transcript
from interview_evidence.parsing import TranscriptError, parse_transcript
from interview_evidence.schemas import TranscriptCreate, TranscriptFormat
from interview_evidence.transcripts import create_transcript

CUE = "00:00:01.000 --> 00:00:02.000\nCandidate: I used Redis."
SOURCES = {
    TranscriptFormat.TEXT: "[00:01] Candidate: I used Redis.",
    TranscriptFormat.VTT: f"WEBVTT\n\n{CUE}",
    TranscriptFormat.SRT: f"1\n{CUE}",
    TranscriptFormat.NOTES: "- I used Redis.",
}


def test_notes_become_one_turn_per_paragraph_or_list_item():
    source = """SQL: strong
explains indexes well

- Caching: used Redis,
  knew when to expire keys
- 3 years of Python
2) No testing examples
"""
    turns = parse_transcript(source, TranscriptFormat.NOTES)

    assert [turn.text for turn in turns] == [
        "SQL: strong\nexplains indexes well",
        "Caching: used Redis,\nknew when to expire keys",
        "3 years of Python",
        "No testing examples",
    ]
    assert all(turn.speaker is None and turn.start_ms is None for turn in turns)


@pytest.mark.parametrize("source_format", TranscriptFormat)
def test_every_format_can_be_parsed_and_saved(session, source_format):
    # Windows tools often put a byte order mark at the start of a file.
    turns = parse_transcript("\ufeff" + SOURCES[source_format], source_format)
    data = TranscriptCreate(title="Round 1", source_format=source_format, turns=turns)
    transcript_id = create_transcript(session, data).id
    session.commit()
    session.expunge_all()

    saved = session.get(Transcript, transcript_id)

    assert saved.source_format == source_format
    assert [turn.text for turn in saved.turns] == ["I used Redis."]


@pytest.mark.parametrize("source_format", TranscriptFormat)
@pytest.mark.parametrize("source", ["", " \n\n", "Candidate: \0"])
def test_empty_and_binary_input_is_rejected(source, source_format):
    with pytest.raises(TranscriptError):
        parse_transcript(source, source_format)


@pytest.mark.parametrize("source_format", [TranscriptFormat.TEXT, TranscriptFormat.NOTES])
def test_subtitles_sent_as_another_format_are_rejected(source_format):
    with pytest.raises(TranscriptError, match="looks like a subtitle file"):
        parse_transcript(SOURCES[TranscriptFormat.SRT], source_format)


def test_limit_errors_do_not_repeat_the_interview_text():
    source = "Candidate: " + "private words " * 10_000

    with pytest.raises(TranscriptError, match="too long text") as caught:
        parse_transcript(source, TranscriptFormat.TEXT)

    assert "private" not in str(caught.value)
